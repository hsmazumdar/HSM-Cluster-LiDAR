
"""
downstream_gpu_normals.py - True 3D surface-normal and terrain-roughness GPU benchmark (v1.1.0).

Evaluates 10 saved C=100 partitions of the San Francisco Waterfront 11.6M USGS 3DEP
3D LiDAR point cloud (including regular-grid buffered tiling) plus an untiled
whole-cloud GPU reference on an NVIDIA GeForce RTX 5060 Ti (PyTorch CUDA):

  1. Loads true 3D (X, Y, Z) coordinates (sf_waterfront_11m.bin + sf_waterfront_11m_z.npy).
  2. Builds exact 5.0 m Euclidean buffer halo indices per tile.
  3. Executes an exact, partition-invariant 3D GPU terrain-feature kernel using a
     global fixed 2D spatial grid with cell size h = r / 3 (1.6667 m for r = 5.0 m).
     A 3x3 stencil spans 5.0 m x 5.0 m with maximum corner-to-corner XY distance
     2*sqrt(2)*h = 4.714 m < 5.0 m, guaranteeing 100% neighborhood containment within
     the exact 5.0 m Euclidean halo. Per-cell 3D moments [1, x, y, z, x^2, xy, xz,
     y^2, yz, z^2] are accumulated in float64 relative to the global cloud origin,
     and torch.linalg.eigh computes exact 3D surface normals (n_x, n_y, n_z),
     terrain roughness (plane-fit residual RMS sqrt(lambda_3)), surface variation,
     and local density for every core point.
  4. Performs an untiled whole-cloud reference seam verification test across all
     11,601,627 points (and specifically across boundary/seam points) for all 10
     tiled partitions.
  5. Performs 10 repeated synchronized timing runs (after CUDA warm-up) per method
     and for the untiled reference, reporting median, IQR, min, max, and std.
  6. Writes results/downstream_gpu_sf_11m/gpu_benchmark.{csv,md,json}.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree
import torch

_BASE_DIR = Path(__file__).resolve().parent
if str(_BASE_DIR) not in sys.path:
    sys.path.insert(0, str(_BASE_DIR))

from io_utils import load_labels, load_points  # noqa: E402


DEFAULT_ROOT = Path(__file__).resolve().parent.parent

METHODS: list[tuple[str, str]] = [
    ("hsm_t0", r"results\sf_11m_C100_seed2\labels_hsm_t0.bin"),
    ("hsm_t1", r"results\sf_11m_C100_seed2\labels_hsm_t1.bin"),
    ("hsm_t3", r"results\sf_11m_C100_seed2\labels_hsm_t3.bin"),
    ("hsm_t10", r"results\sf_11m_C100_seed2\labels_hsm_t10.bin"),
    ("minibatch_kmeans", r"results\sf_11m_C100_seed2\labels_minibatch_kmeans.bin"),
    ("regular_grid", r"results\regular_grid_sf_11m_C100\labels_regular_grid.bin"),
    ("chipper_alt_axis", r"results\sf_11m_C100_det_labels\labels_chipper_alt_axis.bin"),
    ("hilbert_sfc", r"results\sf_11m_C100_det_labels\labels_hilbert_sfc.bin"),
    ("morton_sfc", r"results\sf_11m_C100_det_labels\labels_morton_sfc.bin"),
    ("quadtree", r"results\sf_11m_C100_det_labels\labels_quadtree.bin"),
]

_OFFSETS = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]


def _shift_keys(keys: np.ndarray, dx: int, dy: int, stride: int) -> np.ndarray:
    return keys + dx * stride + dy


def build_tile_core_and_halo_indices(
    x: np.ndarray,
    y: np.ndarray,
    labels: np.ndarray,
    radius: float,
) -> tuple[list[np.ndarray], list[np.ndarray], np.ndarray]:
    """Return (core_indices_per_tile, halo_indices_per_tile, seam_point_mask).

    seam_point_mask is a boolean mask of length N marking core points that lie
    within Euclidean distance radius of at least one point in another tile
    (i.e. points whose 5 m neighborhood actually crosses a tile seam).
    """
    uniq_labels, inv = np.unique(labels, return_inverse=True)
    K = int(uniq_labels.size)
    n = int(x.size)

    inv_order = np.argsort(inv, kind="stable")
    counts = np.bincount(inv, minlength=K)
    ends = np.cumsum(counts)
    starts = ends - counts
    core_list = [inv_order[starts[k]:ends[k]] for k in range(K)]
    halo_list: list[np.ndarray] = [np.empty(0, dtype=np.int64) for _ in range(K)]
    seam_mask = np.zeros(n, dtype=bool)

    if n == 0 or K <= 1 or not (radius > 0.0):
        return core_list, halo_list, seam_mask

    x64 = np.asarray(x, dtype=np.float64)
    y64 = np.asarray(y, dtype=np.float64)
    gx = np.floor((x64 - x64.min()) / radius).astype(np.int64)
    gy = np.floor((y64 - y64.min()) / radius).astype(np.int64)
    stride = int(gy.max()) + 3
    cell = (gx + 1) * stride + (gy + 1)
    inv64 = inv.astype(np.int64, copy=False)

    cl = np.unique(cell * np.int64(K) + inv64)
    p_cell = cl // K
    p_lab = cl % K

    exp_cell = np.concatenate([_shift_keys(p_cell, dx, dy, stride) for dx, dy in _OFFSETS])
    exp_lab = np.tile(p_lab, len(_OFFSETS))
    seen = np.unique(exp_cell * np.int64(K) + exp_lab)
    s_cell = seen // K
    uc, cnt = np.unique(s_cell, return_counts=True)
    multi_cells = uc[cnt > 1]
    bnd_pt = np.isin(cell, multi_cells)

    keep = np.isin(p_cell, multi_cells)
    bc_cell = p_cell[keep]
    bc_lab = p_lab[keep]

    order = np.argsort(cell, kind="mergesort")
    cell_sorted = cell[order]

    for k in range(K):
        kcells = bc_cell[bc_lab == k]
        if kcells.size == 0:
            continue
        tree_mask = bnd_pt & (inv64 == k)
        tree_idx = np.flatnonzero(tree_mask)
        tree = cKDTree(np.column_stack((x64[tree_idx], y64[tree_idx])))
        cand_cells = np.unique(
            np.concatenate([_shift_keys(kcells, dx, dy, stride) for dx, dy in _OFFSETS])
        )
        lo = np.searchsorted(cell_sorted, cand_cells, side="left")
        hi = np.searchsorted(cell_sorted, cand_cells, side="right")
        parts = [order[a:b] for a, b in zip(lo, hi) if b > a]
        if not parts:
            continue
        cand = np.concatenate(parts)
        cand = cand[inv64[cand] != k]
        if cand.size == 0:
            continue
        d, _ = tree.query(np.column_stack((x64[cand], y64[cand])), k=1, distance_upper_bound=radius)
        hit_halo = cand[d <= radius]
        halo_list[k] = hit_halo
        if hit_halo.size > 0:
            halo_tree = cKDTree(np.column_stack((x64[hit_halo], y64[hit_halo])))
            d_core, _ = halo_tree.query(
                np.column_stack((x64[tree_idx], y64[tree_idx])),
                k=1,
                distance_upper_bound=radius,
            )
            seam_mask[tree_idx[d_core <= radius]] = True

    return core_list, halo_list, seam_mask


@torch.no_grad()
def run_tile_gpu_kernel_3d(
    tile_xyz_cpu: np.ndarray,
    n_core: int,
    cell_size: float,
    global_origin_xyz: tuple[float, float, float],
    global_stride: int,
    device: torch.device,
    return_outputs: bool = False,
) -> tuple[float, float, int, tuple[np.ndarray, np.ndarray, np.ndarray] | None]:
    """Transfer one tile (core + halo) of 3D (x, y, z) float32 points to CUDA and
    compute exact 3D surface normals, terrain roughness, surface variation, and density
    on the global fixed grid (cell_size = r / 3, 3x3 stencil).

    Returns (gpu_wall_ms, peak_vram_mb, h2d_bytes, optional (normals, roughness, counts)).
    """
    h2d_bytes = int(tile_xyz_cpu.nbytes)
    torch.cuda.synchronize(device)
    torch.cuda.reset_peak_memory_stats(device)
    t0 = time.perf_counter()

    pts = torch.from_numpy(tile_xyz_cpu).to(device=device, dtype=torch.float32, non_blocking=False)

    ox, oy, oz = global_origin_xyz
    inv_h = 1.0 / float(cell_size)
    rx64 = pts[:, 0].to(torch.float64) - ox
    ry64 = pts[:, 1].to(torch.float64) - oy
    rz64 = pts[:, 2].to(torch.float64) - oz

    gx = torch.floor(rx64 * inv_h).to(torch.int64)
    gy = torch.floor(ry64 * inv_h).to(torch.int64)
    cell_id = (gx + 1) * int(global_stride) + (gy + 1)

    sorted_cells, perm = torch.sort(cell_id)
    rx_s = rx64[perm]
    ry_s = ry64[perm]
    rz_s = rz64[perm]

    unique_cells, inv_idx = torch.unique_consecutive(sorted_cells, return_inverse=True)
    n_cells = int(unique_cells.numel())

    pt_mom = torch.stack(
        (
            torch.ones_like(rx_s),
            rx_s,
            ry_s,
            rz_s,
            rx_s * rx_s,
            rx_s * ry_s,
            rx_s * rz_s,
            ry_s * ry_s,
            ry_s * rz_s,
            rz_s * rz_s,
        ),
        dim=1,
    )
    cell_mom = torch.zeros((n_cells, 10), device=device, dtype=torch.float64)
    cell_mom.index_add_(0, inv_idx, pt_mom)

    core_cell = cell_id[:n_core]
    nb_mom = torch.zeros((n_core, 10), device=device, dtype=torch.float64)
    max_idx = n_cells - 1
    stride_i = int(global_stride)
    for dx, dy in _OFFSETS:
        q_cell = core_cell + (dx * stride_i + dy)
        idx = torch.searchsorted(unique_cells, q_cell)
        idx_clamped = idx.clamp_(max=max_idx)
        hit = unique_cells[idx_clamped] == q_cell
        nb_mom.add_(cell_mom[idx_clamped] * hit.unsqueeze(1))

    cnt = nb_mom[:, 0].clamp(min=1.0)
    mx = nb_mom[:, 1] / cnt
    my = nb_mom[:, 2] / cnt
    mz = nb_mom[:, 3] / cnt

    cxx = (nb_mom[:, 4] / cnt - mx * mx).clamp(min=0.0)
    cxy = nb_mom[:, 5] / cnt - mx * my
    cxz = nb_mom[:, 6] / cnt - mx * mz
    cyy = (nb_mom[:, 7] / cnt - my * my).clamp(min=0.0)
    cyz = nb_mom[:, 8] / cnt - my * mz
    czz = (nb_mom[:, 9] / cnt - mz * mz).clamp(min=0.0)

    chunk_sz = 1_500_000
    if n_core <= chunk_sz:
        cov = torch.empty((n_core, 3, 3), device=device, dtype=torch.float64)
        cov[:, 0, 0] = cxx; cov[:, 0, 1] = cxy; cov[:, 0, 2] = cxz
        cov[:, 1, 0] = cxy; cov[:, 1, 1] = cyy; cov[:, 1, 2] = cyz
        cov[:, 2, 0] = cxz; cov[:, 2, 1] = cyz; cov[:, 2, 2] = czz
        evals, evecs = torch.linalg.eigh(cov)
        lam3 = evals[:, 0].clamp(min=0.0)
        lam_sum = evals.clamp(min=0.0).sum(dim=1) + 1e-12
        normals = evecs[:, :, 0]
        flip = torch.where(normals[:, 2] < 0.0, -1.0, 1.0).unsqueeze(1)
        normals = normals * flip
        roughness = torch.sqrt(lam3)
        surf_var = lam3 / lam_sum
        density = cnt / (9.0 * cell_size * cell_size)
        feats = torch.cat(
            (normals, roughness.unsqueeze(1), surf_var.unsqueeze(1), density.unsqueeze(1)),
            dim=1,
        )
        _ = feats.shape
        out_tuple = None
        if return_outputs:
            out_tuple = (
                normals.to(torch.float32).cpu().numpy(),
                roughness.to(torch.float32).cpu().numpy(),
                cnt.to(torch.int32).cpu().numpy(),
            )
        del cov, evals, evecs, lam3, lam_sum, normals, flip, roughness, surf_var, density, feats
    else:
        out_normals = np.empty((n_core, 3), dtype=np.float32) if return_outputs else None
        out_rough = np.empty(n_core, dtype=np.float32) if return_outputs else None
        out_cnt = cnt.to(torch.int32).cpu().numpy() if return_outputs else None
        for s0 in range(0, n_core, chunk_sz):
            s1 = min(s0 + chunk_sz, n_core)
            m = s1 - s0
            cov = torch.empty((m, 3, 3), device=device, dtype=torch.float64)
            cov[:, 0, 0] = cxx[s0:s1]; cov[:, 0, 1] = cxy[s0:s1]; cov[:, 0, 2] = cxz[s0:s1]
            cov[:, 1, 0] = cxy[s0:s1]; cov[:, 1, 1] = cyy[s0:s1]; cov[:, 1, 2] = cyz[s0:s1]
            cov[:, 2, 0] = cxz[s0:s1]; cov[:, 2, 1] = cyz[s0:s1]; cov[:, 2, 2] = czz[s0:s1]
            evals, evecs = torch.linalg.eigh(cov)
            lam3 = evals[:, 0].clamp(min=0.0)
            lam_sum = evals.clamp(min=0.0).sum(dim=1) + 1e-12
            normals = evecs[:, :, 0]
            flip = torch.where(normals[:, 2] < 0.0, -1.0, 1.0).unsqueeze(1)
            normals = normals * flip
            roughness = torch.sqrt(lam3)
            surf_var = lam3 / lam_sum
            density = cnt[s0:s1] / (9.0 * cell_size * cell_size)
            feats = torch.cat(
                (normals, roughness.unsqueeze(1), surf_var.unsqueeze(1), density.unsqueeze(1)),
                dim=1,
            )
            _ = feats.shape
            if return_outputs:
                out_normals[s0:s1] = normals.to(torch.float32).cpu().numpy()
                out_rough[s0:s1] = roughness.to(torch.float32).cpu().numpy()
            del cov, evals, evecs, lam3, lam_sum, normals, flip, roughness, surf_var, density, feats
        out_tuple = (out_normals, out_rough, out_cnt) if return_outputs else None

    torch.cuda.synchronize(device)
    gpu_ms = (time.perf_counter() - t0) * 1000.0
    peak_vram_mb = torch.cuda.max_memory_allocated(device) / (1024.0 * 1024.0)

    del pts, rx64, ry64, rz64, gx, gy, cell_id, sorted_cells, perm, rx_s, ry_s, rz_s
    del unique_cells, inv_idx, pt_mom, cell_mom, core_cell, nb_mom
    del cnt, mx, my, mz, cxx, cxy, cxz, cyy, cyz, czz

    return gpu_ms, peak_vram_mb, h2d_bytes, out_tuple


def warmup_cuda(device: torch.device, cell_size: float) -> None:
    rng = np.random.default_rng(0)
    dummy = rng.uniform(0.0, 100.0, size=(32768, 3)).astype(np.float32)
    for _ in range(5):
        run_tile_gpu_kernel_3d(
            dummy,
            n_core=24000,
            cell_size=cell_size,
            global_origin_xyz=(0.0, 0.0, 0.0),
            global_stride=100,
            device=device,
            return_outputs=False,
        )
    torch.cuda.empty_cache()
    torch.cuda.synchronize(device)


def summarize_runs(vals: list[float]) -> dict[str, float]:
    arr = np.asarray(vals, dtype=np.float64)
    q25, med, q75 = np.percentile(arr, [25.0, 50.0, 75.0])
    return {
        "median": float(med),
        "iqr": float(q75 - q25),
        "min": float(arr.min()),
        "max": float(arr.max()),
        "std": float(arr.std(ddof=1)) if arr.size > 1 else 0.0,
        "mean": float(arr.mean()),
    }


def compute_seam_errors(
    ref_normals: np.ndarray,
    ref_rough: np.ndarray,
    ref_cnt: np.ndarray,
    til_normals: np.ndarray,
    til_rough: np.ndarray,
    til_cnt: np.ndarray,
    seam_mask: np.ndarray,
) -> dict[str, float | int]:
    cnt_diff_all = int(np.count_nonzero(til_cnt != ref_cnt))
    cnt_diff_seam = int(np.count_nonzero(til_cnt[seam_mask] != ref_cnt[seam_mask]))

    dots = np.abs(np.sum(ref_normals.astype(np.float64) * til_normals.astype(np.float64), axis=1))
    dots = np.clip(dots, 0.0, 1.0)
    ang_deg = np.degrees(np.arccos(dots))
    rough_err = np.abs(ref_rough.astype(np.float64) - til_rough.astype(np.float64))

    valid = ref_cnt >= 3
    seam_valid = seam_mask & valid

    return {
        "seam_points": int(np.count_nonzero(seam_mask)),
        "seam_pct": float(100.0 * np.count_nonzero(seam_mask) / ref_cnt.size),
        "cnt_mismatches_all": cnt_diff_all,
        "cnt_mismatches_seam": cnt_diff_seam,
        "max_normal_err_deg_all": float(ang_deg[valid].max()) if np.any(valid) else 0.0,
        "mean_normal_err_deg_all": float(ang_deg[valid].mean()) if np.any(valid) else 0.0,
        "max_normal_err_deg_seam": float(ang_deg[seam_valid].max()) if np.any(seam_valid) else 0.0,
        "mean_normal_err_deg_seam": float(ang_deg[seam_valid].mean()) if np.any(seam_valid) else 0.0,
        "max_rough_err_m_all": float(rough_err.max()),
        "mean_rough_err_m_all": float(rough_err.mean()),
        "max_rough_err_m_seam": float(rough_err[seam_mask].max()) if np.any(seam_mask) else 0.0,
        "mean_rough_err_m_seam": float(rough_err[seam_mask].mean()) if np.any(seam_mask) else 0.0,
    }


def format_markdown_table(rows: list[dict], gpu_name: str, radius: float, cell_size: float, repeats: int) -> str:
    lines = [
        "# Downstream 3D GPU LiDAR Surface-Normal & Roughness Benchmark (San Francisco 11.6M, C = 100)",
        "",
        f"- **GPU:** {gpu_name} (PyTorch {torch.__version__}, CUDA {torch.version.cuda})",
        f"- **Halo radius:** {radius:.1f} m exact Euclidean buffer",
        f"- **Global fixed grid:** cell size h = r/3 = {cell_size:.4f} m (3x3 stencil = 5.0 x 5.0 m; max corner distance 4.714 m < 5.0 m)",
        "- **Workload:** Per-tile H2D transfer of 3D (X, Y, Z) coordinates + GPU global-grid 3D 10-moment float64 covariance + torch.linalg.eigh 3D surface normals, plane-fit terrain roughness, surface variation, and local density across all 11,601,627 core points",
        f"- **Timing protocol:** {repeats} repeated synchronized runs per method after CUDA warm-up; median (IQR) reported",
        "",
        "| Method | Tiles | Halo (%) | Max Tile+Halo | Max/Mean | Peak VRAM (MiB) | H2D (MiB) | Worst Tile Med (IQR) ms | Total GPU Med (IQR) s | Seam Cnt Err | Seam Max Normal Err (deg) | Seam Max Rough Err (m) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        lines.append(
            f"| {r['method']} | {r['tiles']} | {r['halo_overhead_pct']:.2f} | "
            f"{r['max_tile_total_pts']:,} | {r['max_over_mean_total']:.2f} | "
            f"{r['peak_vram_mb']:.2f} | {r['h2d_total_mb']:.2f} | "
            f"{r['worst_tile_ms_median']:.2f} ({r['worst_tile_ms_iqr']:.2f}) | "
            f"{r['total_gpu_s_median']:.3f} ({r['total_gpu_s_iqr']:.3f}) | "
            f"{r['cnt_mismatches_seam']} | {r['max_normal_err_deg_seam']:.2e} | {r['max_rough_err_m_seam']:.2e} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="True 3D GPU LiDAR surface-normal & roughness benchmark (v1.1.0)")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--dataset", type=Path, default=None)
    parser.add_argument("--z-file", type=Path, default=None)
    parser.add_argument("--radius", type=float, default=5.0)
    parser.add_argument("--repeats", type=int, default=10)
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument("--labels-root", type=Path, default=None,
                        help="root holding results\\<folder>\\labels_*.bin (default: --root)")
    args = parser.parse_args()

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU is required")

    device = torch.device("cuda:0")
    gpu_name = torch.cuda.get_device_name(device)
    dataset_path = args.dataset or (args.root / "data" / "sf_waterfront_11m.bin")
    z_path = args.z_file or (args.root / "data" / "sf_waterfront_11m_z.npy")
    out_dir = args.out_dir or (args.root / "results" / "downstream_gpu_sf_11m")
    out_dir.mkdir(parents=True, exist_ok=True)

    cell_size = float(args.radius) / 3.0
    print(f"GPU: {gpu_name} | PyTorch {torch.__version__} | CUDA {torch.version.cuda}", flush=True)
    print(f"Loading 3D cloud: {dataset_path} + {z_path}", flush=True)
    x, y = load_points(str(dataset_path))
    z = np.load(z_path).astype(np.float32, copy=False)
    n = int(x.size)
    assert z.size == n, f"Z length {z.size} != XY length {n}"
    xyz = np.ascontiguousarray(np.column_stack((x, y, z)), dtype=np.float32)

    ox, oy, oz = float(x.min()), float(y.min()), float(z.min())
    global_origin = (ox, oy, oz)
    max_gy = int(math.floor((float(y.max()) - oy) / cell_size))
    global_stride = max_gy + 3
    print(f"Loaded N={n:,} 3D pts | cell_size={cell_size:.4f} m | global_stride={global_stride}", flush=True)

    warmup_cuda(device, cell_size)

    print("\n>>> Running UNTILED whole-cloud GPU reference (seam truth + 10 timed runs)...", flush=True)
    _, _, _, ref_out = run_tile_gpu_kernel_3d(
        xyz, n_core=n, cell_size=cell_size, global_origin_xyz=global_origin,
        global_stride=global_stride, device=device, return_outputs=True
    )
    assert ref_out is not None
    ref_normals, ref_rough, ref_cnt = ref_out
    print(
        f"Untiled ref stats: mean_cnt={ref_cnt.mean():.1f}, min_cnt={ref_cnt.min()}, "
        f"mean_rough={ref_rough.mean():.3f} m, mean_nz={ref_normals[:,2].mean():.3f}",
        flush=True,
    )

    ref_total_s: list[float] = []
    ref_peak_vram: list[float] = []
    ref_h2d_bytes = int(xyz.nbytes)
    for rep in range(args.repeats):
        torch.cuda.empty_cache()
        ms, vram, _, _ = run_tile_gpu_kernel_3d(
            xyz, n_core=n, cell_size=cell_size, global_origin_xyz=global_origin,
            global_stride=global_stride, device=device, return_outputs=False
        )
        ref_total_s.append(ms / 1000.0)
        ref_peak_vram.append(vram)
    ref_s_stat = summarize_runs(ref_total_s)
    ref_row = {
        "method": "untiled_ref",
        "tiles": 1,
        "total_core_pts": n,
        "total_halo_pts": 0,
        "halo_overhead_pct": 0.0,
        "max_tile_total_pts": n,
        "mean_tile_total_pts": float(n),
        "max_over_mean_total": 1.0,
        "peak_vram_mb": float(max(ref_peak_vram)),
        "h2d_total_mb": ref_h2d_bytes / (1024.0 * 1024.0),
        "worst_tile_ms_median": ref_s_stat["median"] * 1000.0,
        "worst_tile_ms_iqr": ref_s_stat["iqr"] * 1000.0,
        "worst_tile_ms_min": ref_s_stat["min"] * 1000.0,
        "worst_tile_ms_max": ref_s_stat["max"] * 1000.0,
        "worst_tile_ms_std": ref_s_stat["std"] * 1000.0,
        "mean_tile_ms_median": ref_s_stat["median"] * 1000.0,
        "total_gpu_s_median": ref_s_stat["median"],
        "total_gpu_s_iqr": ref_s_stat["iqr"],
        "total_gpu_s_min": ref_s_stat["min"],
        "total_gpu_s_max": ref_s_stat["max"],
        "total_gpu_s_std": ref_s_stat["std"],
        "seam_points": 0,
        "seam_pct": 0.0,
        "cnt_mismatches_all": 0,
        "cnt_mismatches_seam": 0,
        "max_normal_err_deg_all": 0.0,
        "mean_normal_err_deg_all": 0.0,
        "max_normal_err_deg_seam": 0.0,
        "mean_normal_err_deg_seam": 0.0,
        "max_rough_err_m_all": 0.0,
        "mean_rough_err_m_all": 0.0,
        "max_rough_err_m_seam": 0.0,
        "mean_rough_err_m_seam": 0.0,
        "raw_total_gpu_s": ref_total_s,
        "raw_worst_tile_ms": [v * 1000.0 for v in ref_total_s],
    }
    print(
        f"DONE untiled_ref | peak_vram={ref_row['peak_vram_mb']:.2f} MiB | "
        f"total={ref_row['total_gpu_s_median']:.3f}s (IQR {ref_row['total_gpu_s_iqr']:.3f}s, "
        f"range {ref_row['total_gpu_s_min']:.3f}-{ref_row['total_gpu_s_max']:.3f}s)",
        flush=True,
    )

    rows: list[dict] = []
    for method_name, rel_lab in METHODS:
        lab_path = (args.labels_root or args.root) / rel_lab
        print(f"\n>>> [{method_name}] loading labels & building 5.0 m halos...", flush=True)
        labels = load_labels(str(lab_path), n=n)
        core_list, halo_list, seam_mask = build_tile_core_and_halo_indices(x, y, labels, args.radius)
        K = len(core_list)

        tile_arrays: list[tuple[np.ndarray, int, np.ndarray]] = []
        total_core = 0
        total_halo = 0
        tile_totals: list[int] = []
        for k in range(K):
            c_idx = core_list[k]
            h_idx = halo_list[k]
            nc = int(c_idx.size)
            nh = int(h_idx.size)
            total_core += nc
            total_halo += nh
            tile_totals.append(nc + nh)
            if nh > 0:
                t_xyz = np.empty((nc + nh, 3), dtype=np.float32)
                t_xyz[:nc] = xyz[c_idx]
                t_xyz[nc:] = xyz[h_idx]
            else:
                t_xyz = np.ascontiguousarray(xyz[c_idx], dtype=np.float32)
            tile_arrays.append((t_xyz, nc, c_idx))

        til_normals = np.empty((n, 3), dtype=np.float32)
        til_rough = np.empty(n, dtype=np.float32)
        til_cnt = np.empty(n, dtype=np.int32)
        for t_xyz, nc, c_idx in tile_arrays:
            _, _, _, out_t = run_tile_gpu_kernel_3d(
                t_xyz, n_core=nc, cell_size=cell_size, global_origin_xyz=global_origin,
                global_stride=global_stride, device=device, return_outputs=True
            )
            assert out_t is not None
            tn, tr, tc = out_t
            til_normals[c_idx] = tn
            til_rough[c_idx] = tr
            til_cnt[c_idx] = tc
        seam_stats = compute_seam_errors(
            ref_normals, ref_rough, ref_cnt, til_normals, til_rough, til_cnt, seam_mask
        )
        del til_normals, til_rough, til_cnt

        run_total_s: list[float] = []
        run_worst_ms: list[float] = []
        run_mean_ms: list[float] = []
        peak_vram_max = 0.0
        h2d_total_bytes = 0
        for rep in range(args.repeats):
            torch.cuda.empty_cache()
            tile_ms_list: list[float] = []
            rep_h2d = 0
            for t_xyz, nc, _ in tile_arrays:
                ms, vram, h2d_b, _ = run_tile_gpu_kernel_3d(
                    t_xyz, n_core=nc, cell_size=cell_size, global_origin_xyz=global_origin,
                    global_stride=global_stride, device=device, return_outputs=False
                )
                tile_ms_list.append(ms)
                if vram > peak_vram_max:
                    peak_vram_max = vram
                rep_h2d += h2d_b
            h2d_total_bytes = rep_h2d
            run_total_s.append(sum(tile_ms_list) / 1000.0)
            run_worst_ms.append(max(tile_ms_list))
            run_mean_ms.append(sum(tile_ms_list) / len(tile_ms_list))

        tot_stat = summarize_runs(run_total_s)
        worst_stat = summarize_runs(run_worst_ms)
        mean_stat = summarize_runs(run_mean_ms)

        mean_tile_tot = float(np.mean(tile_totals))
        max_tile_tot = int(np.max(tile_totals))
        row = {
            "method": method_name,
            "tiles": K,
            "total_core_pts": total_core,
            "total_halo_pts": total_halo,
            "halo_overhead_pct": 100.0 * total_halo / total_core,
            "max_tile_total_pts": max_tile_tot,
            "mean_tile_total_pts": mean_tile_tot,
            "max_over_mean_total": max_tile_tot / mean_tile_tot,
            "peak_vram_mb": peak_vram_max,
            "h2d_total_mb": h2d_total_bytes / (1024.0 * 1024.0),
            "worst_tile_ms_median": worst_stat["median"],
            "worst_tile_ms_iqr": worst_stat["iqr"],
            "worst_tile_ms_min": worst_stat["min"],
            "worst_tile_ms_max": worst_stat["max"],
            "worst_tile_ms_std": worst_stat["std"],
            "mean_tile_ms_median": mean_stat["median"],
            "total_gpu_s_median": tot_stat["median"],
            "total_gpu_s_iqr": tot_stat["iqr"],
            "total_gpu_s_min": tot_stat["min"],
            "total_gpu_s_max": tot_stat["max"],
            "total_gpu_s_std": tot_stat["std"],
            **seam_stats,
            "raw_total_gpu_s": run_total_s,
            "raw_worst_tile_ms": run_worst_ms,
        }
        rows.append(row)
        print(
            f"DONE {method_name:16s} | tiles={K:3d} | halo={row['halo_overhead_pct']:5.2f}% | "
            f"max_tot={max_tile_tot:7,d} ({row['max_over_mean_total']:.2f}x) | "
            f"vram={peak_vram_max:6.2f} MiB | worst={worst_stat['median']:6.2f} ms (IQR {worst_stat['iqr']:.2f}) | "
            f"total={tot_stat['median']:.3f} s (IQR {tot_stat['iqr']:.3f}) | "
            f"seam_cnt_err={seam_stats['cnt_mismatches_seam']} | "
            f"seam_norm_max={seam_stats['max_normal_err_deg_seam']:.2e} deg | "
            f"seam_rough_max={seam_stats['max_rough_err_m_seam']:.2e} m",
            flush=True,
        )
        del tile_arrays

    rows.append(ref_row)

    json_path = out_dir / "gpu_benchmark.json"
    meta = {
        "gpu_name": gpu_name,
        "pytorch_version": torch.__version__,
        "cuda_version": torch.version.cuda,
        "dataset": str(dataset_path.name),
        "N": n,
        "radius_m": args.radius,
        "cell_size_m": cell_size,
        "stencil_max_diag_m": 2.0 * math.sqrt(2.0) * cell_size,
        "repeats": args.repeats,
        "rows": rows,
    }
    json_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    csv_cols = [k for k in rows[0].keys() if not k.startswith("raw_")]
    csv_path = out_dir / "gpu_benchmark.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=csv_cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

    md_path = out_dir / "gpu_benchmark.md"
    md_path.write_text(format_markdown_table(rows, gpu_name, args.radius, cell_size, args.repeats), encoding="utf-8")
    print(f"\nSaved {csv_path}, {md_path}, and {json_path}", flush=True)


if __name__ == "__main__":
    main()

