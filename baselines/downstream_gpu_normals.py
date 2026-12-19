"""
downstream_gpu_normals.py - Downstream GPU-batched LiDAR tile feature benchmark.

Evaluates 9 saved C=100 partitions of the San Francisco Waterfront 11.6M LiDAR
dataset on an RTX 5060 Ti (PyTorch CUDA):
  1. Builds exact 5 m Euclidean buffer halo point indices per tile (reusing the
     grid + cKDTree boundary-cell algorithm from baselines/metrics.py).
  2. For each tile k, transfers (core + 5 m halo) float32 coordinates to CUDA and
     executes a tile-local 2D spatial-grid neighborhood covariance, anisotropy,
     and local density kernel across all n_core query points against all n_total
     reference points, synchronized with torch.cuda.synchronize().
  3. Writes results/downstream_gpu_sf_11m/gpu_benchmark.csv and gpu_benchmark.md.
"""
from __future__ import annotations

import argparse
import csv
import os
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


# Repository root = parent of this baselines/ folder (portable across machines).
DEFAULT_ROOT = Path(__file__).resolve().parent.parent

METHODS: list[tuple[str, str]] = [
    ("hsm_t0", r"results\sf_11m_C100_seed2\labels_hsm_t0.bin"),
    ("hsm_t1", r"results\sf_11m_C100_seed2\labels_hsm_t1.bin"),
    ("hsm_t3", r"results\sf_11m_C100_seed2\labels_hsm_t3.bin"),
    ("hsm_t10", r"results\sf_11m_C100_seed2\labels_hsm_t10.bin"),
    ("minibatch_kmeans", r"results\sf_11m_C100_seed2\labels_minibatch_kmeans.bin"),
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
) -> tuple[list[np.ndarray], list[np.ndarray]]:
    """Return (core_indices_per_tile, halo_indices_per_tile) for exact Euclidean radius r.

    Uses the exact same grid + cKDTree boundary-cell algorithm as metrics.euclidean_halo_counts.
    """
    uniq_labels, inv = np.unique(labels, return_inverse=True)
    K = int(uniq_labels.size)
    n = int(x.size)

    # Core point indices per tile (contiguous slices of argsort(inv))
    inv_order = np.argsort(inv, kind="stable")
    counts = np.bincount(inv, minlength=K)
    ends = np.cumsum(counts)
    starts = ends - counts
    core_list = [inv_order[starts[k]:ends[k]] for k in range(K)]
    halo_list: list[np.ndarray] = [np.empty(0, dtype=np.int64) for _ in range(K)]

    if n == 0 or K <= 1 or not (radius > 0.0):
        return core_list, halo_list

    x64 = np.asarray(x, dtype=np.float64)
    y64 = np.asarray(y, dtype=np.float64)
    gx = np.floor((x64 - x64.min()) / radius).astype(np.int64)
    gy = np.floor((y64 - y64.min()) / radius).astype(np.int64)
    stride = int(gy.max()) + 3
    cell = (gx + 1) * stride + (gy + 1)
    inv64 = inv.astype(np.int64, copy=False)

    # Distinct (cell, label) pairs
    cl = np.unique(cell * np.int64(K) + inv64)
    p_cell = cl // K
    p_lab = cl % K

    # Boundary-adjacent cells: cells whose 3x3 neighbourhood contains >1 label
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

    order = np.argsort(cell, kind="stable")
    cell_sorted = cell[order]

    for k in range(K):
        kcells = bc_cell[bc_lab == k]
        if kcells.size == 0:
            continue
        tree_mask = bnd_pt & (inv64 == k)
        tree = cKDTree(np.column_stack((x64[tree_mask], y64[tree_mask])))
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
        halo_list[k] = cand[d <= radius]

    return core_list, halo_list


@torch.no_grad()
def run_tile_gpu_kernel(
    tile_xy_cpu: np.ndarray,
    n_core: int,
    radius: float,
    device: torch.device,
) -> tuple[float, float, int]:
    """Transfer one tile (core + halo) to GPU and compute 2D local covariance features.

    For every core point i in [0, n_core), aggregates the exact 0th, 1st, and 2nd
    spatial moments over its 3x3 grid-cell neighbourhood (cell size = radius) across
    all n_total (core + halo) reference points, then computes the 2x2 covariance
    eigenvalues, local anisotropy/linearity, and point density.

    Returns (gpu_wall_ms, peak_vram_mb, h2d_bytes).
    """
    h2d_bytes = int(tile_xy_cpu.nbytes)
    torch.cuda.synchronize(device)
    torch.cuda.reset_peak_memory_stats(device)
    t0 = time.perf_counter()

    # Host-to-device transfer
    pts = torch.from_numpy(tile_xy_cpu).to(device=device, dtype=torch.float32, non_blocking=False)

    # Shift to tile-local origin for float32 numerical stability in second moments
    origin = pts.amin(dim=0)
    rel = pts - origin

    # Grid cell coordinates (cell size = radius)
    inv_r = 1.0 / float(radius)
    gx = torch.floor(rel[:, 0] * inv_r).to(torch.int64)
    gy = torch.floor(rel[:, 1] * inv_r).to(torch.int64)
    stride = gy.amax() + 3
    cell_id = (gx + 1) * stride + (gy + 1)

    # Sort all n_total points by cell_id on GPU
    sorted_cells, perm = torch.sort(cell_id)
    rel_sorted = rel[perm]

    # Unique populated cells and per-cell sufficient statistics: [1, x, y, x^2, xy, y^2]
    unique_cells, inv_idx = torch.unique_consecutive(sorted_cells, return_inverse=True)
    n_cells = int(unique_cells.numel())

    rx = rel_sorted[:, 0]
    ry = rel_sorted[:, 1]
    pt_mom = torch.stack(
        (
            torch.ones_like(rx),
            rx,
            ry,
            rx * rx,
            rx * ry,
            ry * ry,
        ),
        dim=1,
    )
    cell_mom = torch.zeros((n_cells, 6), device=device, dtype=torch.float32)
    cell_mom.index_add_(0, inv_idx, pt_mom)

    # Query 3x3 neighbourhood for all n_core core points
    core_cell = cell_id[:n_core]
    nb_mom = torch.zeros((n_core, 6), device=device, dtype=torch.float32)
    max_idx = n_cells - 1
    for dx, dy in _OFFSETS:
        q_cell = core_cell + (dx * stride + dy)
        idx = torch.searchsorted(unique_cells, q_cell)
        idx_clamped = idx.clamp_(max=max_idx)
        hit = unique_cells[idx_clamped] == q_cell
        nb_mom.add_(cell_mom[idx_clamped] * hit.unsqueeze(1))

    # Closed-form 2x2 local covariance eigenvalues, anisotropy, and density
    cnt = nb_mom[:, 0].clamp_(min=1.0)
    mx = nb_mom[:, 1] / cnt
    my = nb_mom[:, 2] / cnt
    cxx = (nb_mom[:, 3] / cnt - mx * mx).clamp_(min=0.0)
    cxy = nb_mom[:, 4] / cnt - mx * my
    cyy = (nb_mom[:, 5] / cnt - my * my).clamp_(min=0.0)

    tr = cxx + cyy
    diff = cxx - cyy
    disc = torch.sqrt((diff * diff + 4.0 * cxy * cxy).clamp_(min=0.0))
    lam1 = 0.5 * (tr + disc)
    lam2 = (0.5 * (tr - disc)).clamp_(min=0.0)
    anisotropy = (lam1 - lam2) / (lam1 + 1e-8)
    density = cnt / (9.0 * float(radius) * float(radius))

    # Stack output features (n_core, 4) to ensure nothing is dead-code eliminated
    feats = torch.stack((lam1, lam2, anisotropy, density), dim=1)
    _ = feats.shape

    torch.cuda.synchronize(device)
    gpu_ms = (time.perf_counter() - t0) * 1000.0
    peak_vram_mb = torch.cuda.max_memory_allocated(device) / (1024.0 * 1024.0)

    # Release GPU tensors before next tile
    del pts, origin, rel, gx, gy, stride, cell_id, sorted_cells, perm, rel_sorted
    del unique_cells, inv_idx, rx, ry, pt_mom, cell_mom, core_cell, nb_mom
    del cnt, mx, my, cxx, cxy, cyy, tr, diff, disc, lam1, lam2, anisotropy, density, feats

    return gpu_ms, peak_vram_mb, h2d_bytes


def warmup_cuda(device: torch.device, radius: float) -> None:
    """Warm up CUDA context, allocator, and kernels deterministically."""
    rng = np.random.default_rng(0)
    dummy = rng.uniform(0.0, 100.0, size=(16384, 2)).astype(np.float32)
    for _ in range(3):
        run_tile_gpu_kernel(dummy, n_core=12000, radius=radius, device=device)
    torch.cuda.empty_cache()
    torch.cuda.synchronize(device)


def format_markdown_table(rows: list[dict[str, object]], gpu_name: str, radius: float) -> str:
    lines = [
        "# Downstream GPU LiDAR Tile Benchmark (San Francisco 11.6M, C = 100)",
        "",
        f"- **GPU:** {gpu_name} (PyTorch {torch.__version__}, CUDA {torch.version.cuda})",
        f"- **Halo radius:** {radius:.1f} m exact Euclidean buffer",
        "- **Workload:** Per-tile H2D transfer + GPU spatial-grid 3x3 neighbourhood 2D covariance, eigenvalue anisotropy, and local density across all core points",
        "",
        "| Method | Tiles | Core Pts | Halo Pts | Halo Overhead (%) | Max Tile Total | Mean Tile Total | Max/Mean | Peak VRAM (MB) | H2D Total (MB) | Worst Tile (ms) | Mean Tile (ms) | Total GPU (s) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        lines.append(
            f"| {r['method']} | {r['tiles']} | {r['total_core_pts']:,} | {r['total_halo_pts']:,} | "
            f"{r['halo_overhead_pct']:.2f} | {r['max_tile_total_pts']:,} | {r['mean_tile_total_pts']:,.1f} | "
            f"{r['max_over_mean_total']:.3f} | {r['peak_vram_mb']:.2f} | {r['h2d_total_mb']:.2f} | "
            f"{r['worst_tile_gpu_ms']:.3f} | {r['mean_tile_gpu_ms']:.3f} | {r['total_gpu_s']:.3f} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Downstream GPU-batched LiDAR tile benchmark")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="Cluster workspace root")
    parser.add_argument(
        "--dataset",
        type=Path,
        default=None,
        help="Path to sf_waterfront_11m.bin (default: <root>/data/sf_waterfront_11m.bin)",
    )
    parser.add_argument(
        "--labels-root",
        type=Path,
        default=None,
        help="Folder that contains results/sf_11m_C100_seed2 and results/sf_11m_C100_det_labels label files "
             "(default: --root). Use the folder written by the label-regeneration step.",
    )
    parser.add_argument("--radius", type=float, default=5.0, help="Exact Euclidean halo radius in metres")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Output directory (default: <root>/results/downstream_gpu_sf_11m)",
    )
    args = parser.parse_args()

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU is required for downstream_gpu_normals.py")

    device = torch.device("cuda:0")
    gpu_name = torch.cuda.get_device_name(device)
    dataset_path = args.dataset or (args.root / "data" / "sf_waterfront_11m.bin")
    out_dir = args.out_dir or (args.root / "results" / "downstream_gpu_sf_11m")
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"GPU: {gpu_name} | PyTorch {torch.__version__} | CUDA {torch.version.cuda}", flush=True)
    print(f"Loading dataset: {dataset_path}", flush=True)
    x, y = load_points(str(dataset_path))
    n_pts = int(x.size)
    xy = np.ascontiguousarray(np.column_stack((x, y)), dtype=np.float32)
    print(f"Loaded N={n_pts:,} points ({xy.nbytes / (1024**2):.2f} MB float32)", flush=True)

    # Verify all label files exist up front
    method_paths: list[tuple[str, Path]] = []
    for name, rel_path in METHODS:
        p = (args.labels_root or args.root) / rel_path
        if not p.is_file():
            raise FileNotFoundError(f"Missing label file for {name}: {p}")
        method_paths.append((name, p))

    print("Warming up CUDA...", flush=True)
    warmup_cuda(device, args.radius)

    fieldnames = [
        "method",
        "tiles",
        "total_core_pts",
        "total_halo_pts",
        "halo_overhead_pct",
        "max_tile_total_pts",
        "mean_tile_total_pts",
        "max_over_mean_total",
        "peak_vram_mb",
        "h2d_total_mb",
        "worst_tile_gpu_ms",
        "mean_tile_gpu_ms",
        "total_gpu_s",
    ]
    rows: list[dict[str, object]] = []

    for method_name, label_path in method_paths:
        t_m0 = time.perf_counter()
        labels = load_labels(str(label_path), n=n_pts)
        core_list, halo_list = build_tile_core_and_halo_indices(x, y, labels, args.radius)
        t_halo = time.perf_counter() - t_m0

        n_tiles = len(core_list)
        tile_totals = np.empty(n_tiles, dtype=np.int64)
        tile_gpu_ms = np.empty(n_tiles, dtype=np.float64)
        total_core = 0
        total_halo = 0
        peak_vram_mb = 0.0
        h2d_total_bytes = 0

        for k in range(n_tiles):
            c_idx = core_list[k]
            h_idx = halo_list[k]
            n_core = int(c_idx.size)
            n_halo = int(h_idx.size)
            n_tot = n_core + n_halo
            total_core += n_core
            total_halo += n_halo
            tile_totals[k] = n_tot

            if n_core == 0:
                tile_gpu_ms[k] = 0.0
                continue

            if n_halo > 0:
                tile_xy = np.empty((n_tot, 2), dtype=np.float32)
                tile_xy[:n_core] = xy[c_idx]
                tile_xy[n_core:] = xy[h_idx]
            else:
                tile_xy = np.ascontiguousarray(xy[c_idx], dtype=np.float32)

            gms, vram_mb, h2d_b = run_tile_gpu_kernel(tile_xy, n_core=n_core, radius=args.radius, device=device)
            tile_gpu_ms[k] = gms
            if vram_mb > peak_vram_mb:
                peak_vram_mb = vram_mb
            h2d_total_bytes += h2d_b

        mean_total = float(tile_totals.mean()) if n_tiles > 0 else 0.0
        max_total = int(tile_totals.max()) if n_tiles > 0 else 0
        row = {
            "method": method_name,
            "tiles": n_tiles,
            "total_core_pts": total_core,
            "total_halo_pts": total_halo,
            "halo_overhead_pct": round(100.0 * total_halo / max(total_core, 1), 4),
            "max_tile_total_pts": max_total,
            "mean_tile_total_pts": round(mean_total, 2),
            "max_over_mean_total": round(max_total / max(mean_total, 1e-9), 4),
            "peak_vram_mb": round(peak_vram_mb, 3),
            "h2d_total_mb": round(h2d_total_bytes / (1024.0 * 1024.0), 3),
            "worst_tile_gpu_ms": round(float(tile_gpu_ms.max()) if n_tiles > 0 else 0.0, 4),
            "mean_tile_gpu_ms": round(float(tile_gpu_ms.mean()) if n_tiles > 0 else 0.0, 4),
            "total_gpu_s": round(float(tile_gpu_ms.sum()) / 1000.0, 4),
        }
        rows.append(row)
        torch.cuda.empty_cache()
        print(
            f"[{method_name:17s}] halo_prep={t_halo:.2f}s | halo={row['halo_overhead_pct']:.2f}% | "
            f"max/mean={row['max_over_mean_total']:.3f} | peak_vram={row['peak_vram_mb']:.2f} MB | "
            f"worst_tile={row['worst_tile_gpu_ms']:.3f} ms | total_gpu={row['total_gpu_s']:.3f} s",
            flush=True,
        )

    csv_path = out_dir / "gpu_benchmark.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    md_path = out_dir / "gpu_benchmark.md"
    md_path.write_text(format_markdown_table(rows, gpu_name, args.radius), encoding="utf-8")

    print(f"Wrote {csv_path} and {md_path}", flush=True)


if __name__ == "__main__":
    main()
