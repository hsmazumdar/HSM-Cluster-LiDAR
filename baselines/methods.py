"""
methods.py - tiling methods for the HSM-Cluster 2D LiDAR benchmark.

Every method has the signature  method(x, y, C, seed) -> (labels, info)
  x, y   : float32 coordinate arrays (metres, local origin)
  C      : target number of tiles
  labels : int32 tile ID per point
  info   : dict of method-specific facts (timings reported by MazCluster.exe, etc.)

Methods
-------
  hsm_t<t>          HSM-Cluster (MazCluster.exe): Pass-2 equal-size seeding, then t
                    Pass-3 refinement rounds (t = 0 means seeding only).
  chipper_alt_axis  PDAL filters.chipper logic re-implemented in NumPy (native PDAL is
                    not installed): recursive split along the WIDER axis; the number of
                    chips is ceil(N / capacity) with capacity = ceil(N / C); partition
                    boundaries by PDAL's cumulate-and-round rule; a block holding two
                    partitions is split once more along its wider axis. Despite the
                    historical name "alt_axis", PDAL chipper splits the wider axis.
  kdtree_median     recursive widest-axis split into C_left = C//2 and C - C_left
                    tiles, split index round(n * C_left / C)  -> sizes differ by <= 1.
  hilbert_sfc       20-bit/axis Hilbert key, sort, cut into C chunks of size N//C or +1.
  morton_sfc        20-bit/axis Morton (Z-order) key, sort, cut into C equal chunks.
  quadtree          adaptive quadtree: a square cell holding more than m = ceil(N / C)
                    points is split into 4 quadrants. Leaf count is whatever results.
  minibatch_kmeans  sklearn MiniBatchKMeans(n_clusters=C, batch_size=min(65536, N),
                    random_state=seed, n_init=3). No size control.

Memory: recursive splitters permute one int32 index array in place (np.argpartition),
so extra memory stays O(N).
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import tempfile
import time

import numpy as np

from io_utils import load_labels, save_points

DEFAULT_HSM_EXE = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "src", "MazClusterLiDAR",
    "MazCluster", "bin", "Release", "MazCluster.exe"))


# --------------------------------------------------------------------------- HSM
def run_hsm(x, y, C, seed=1, refine_iters=0, exe=None, input_path=None, work_dir=None,
           init_mode="random", timeout_s=None):
    """Run MazCluster.exe on the points and return (labels, info).

    If input_path is given (the original .bin and no subsampling) it is passed straight
    to the exe; otherwise the points are written to a temporary .bin first.
    MazCluster.exe (rebuilt 19 Dec 2026) applies --seed to --input runs as well, so a
    fixed seed gives bit-identical labels on repeated runs.
    """
    exe = exe or DEFAULT_HSM_EXE
    if not os.path.isfile(exe):
        raise FileNotFoundError(f"MazCluster.exe not found: {exe}")
    n = x.size
    tmp = None
    if input_path is None:
        tmp = tempfile.mkdtemp(prefix="hsm_", dir=work_dir)
        input_path = os.path.join(tmp, "points.bin")
        save_points(input_path, x, y)
    out_dir = tmp or tempfile.mkdtemp(prefix="hsm_", dir=work_dir)
    labels_path = os.path.join(out_dir, "labels.bin")
    summary_path = os.path.join(out_dir, "summary.json")
    cmd = [exe, "--input", input_path, "--clusters", str(int(C)),
           "--refine_iters", str(int(refine_iters)), "--seed", str(int(seed)),
           "--init_mode", init_mode,
           "--out_labels", labels_path, "--summary_json", summary_path]
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s)
    wall = time.perf_counter() - t0
    if proc.returncode != 0 or not os.path.isfile(labels_path):
        raise RuntimeError(f"MazCluster.exe failed (exit {proc.returncode}): "
                           f"{proc.stdout[-2000:]} {proc.stderr[-2000:]}")
    labels = load_labels(labels_path, n)
    info = {"hsm_refine_iters": int(refine_iters), "hsm_process_wall_s": wall,
            "hsm_cmd": " ".join(cmd)}
    if os.path.isfile(summary_path):
        with open(summary_path, "r", encoding="utf-8-sig") as f:
            s = json.load(f)
        for k in ("pass2_seeding_s", "pass3_refinement_s", "clustering_s", "load_s",
                  "total_s", "refine_iters_run", "peak_working_set_mb", "init_mode",
                  "clusters", "threads_logical"):
            if k in s:
                info["hsm_" + k] = s[k]
    for p in (labels_path, summary_path):
        try:
            os.remove(p)
        except OSError:
            pass
    if tmp:
        try:
            if os.path.dirname(input_path) == tmp and os.path.exists(input_path):
                os.remove(input_path)
            os.rmdir(tmp)
        except OSError:
            pass
    if out_dir != tmp:
        try:
            os.rmdir(out_dir)
        except OSError:
            pass
    return labels, info


# ------------------------------------------------------- recursive binary splitters
def _split_counts(idx, coord, n_left):
    """Partition idx in place so that its first n_left entries are the n_left smallest
    by coord (ties broken arbitrarily). Returns nothing; idx is modified."""
    part = np.argpartition(coord[idx], n_left - 1)
    idx[:] = idx[part]


def _bisect_recursive(x, y, C, rule):
    """Generic recursive binary split. rule(c_block, depth) -> (axis or None, left_tiles).
    axis None means 'choose the wider axis'. Returns labels."""
    n = x.size
    labels = np.empty(n, dtype=np.int32)
    idx = np.arange(n, dtype=np.int32)
    stack = [(0, n, C, 0, 0)]  # start, stop (in idx), tiles in block, next label, depth
    while stack:
        s, e, c, lab, depth = stack.pop()
        if c <= 1 or e - s <= 1:
            labels[idx[s:e]] = lab
            continue
        axis, c_left = rule(c, depth)
        n_blk = e - s
        if axis is None:
            xr = float(x[idx[s:e]].max()) - float(x[idx[s:e]].min())
            yr = float(y[idx[s:e]].max()) - float(y[idx[s:e]].min())
            axis = 0 if xr > yr else 1
        c_left = max(1, min(c - 1, c_left))
        n_left = int(round(n_blk * c_left / c))
        n_left = max(1, min(n_blk - 1, n_left))
        sub = idx[s:e]
        _split_counts(sub, x if axis == 0 else y, n_left)
        stack.append((s, s + n_left, c_left, lab, depth + 1))
        stack.append((s + n_left, e, c - c_left, lab + c_left, depth + 1))
    return labels


def kdtree_median(x, y, C, seed=1):
    C = int(max(1, min(C, x.size)))
    labels = _bisect_recursive(x, y, C, lambda c, d: (None, c // 2))
    return labels, {"split_axis": "wider"}


def _lround(v):
    return int(math.floor(v + 0.5))


def chipper_alt_axis(x, y, C, seed=1):
    """PDAL filters.chipper logic (see module docstring)."""
    n = int(x.size)
    C = int(max(1, min(C, n)))
    # capacity so that ceil(n / capacity) == C : capacity = ceil(n / C)
    capacity = max(1, -(-n // C))
    num_parts = n // capacity + (1 if n % capacity else 0)
    psize = n / num_parts
    parts = [0]
    total = 0.0
    for _ in range(num_parts):
        total += psize
        parts.append(_lround(total))
    parts[-1] = n
    parts = np.asarray(parts, dtype=np.int64)

    labels = np.empty(n, dtype=np.int32)
    idx = np.arange(n, dtype=np.int32)
    counter = [0]
    stack = [(0, n, 0, num_parts)]  # idx range, partition range [pleft, pright]
    while stack:
        s, e, pleft, pright = stack.pop()
        blk = idx[s:e]
        if pright - pleft <= 1:
            labels[blk] = counter[0]; counter[0] += 1
            continue
        xr = float(x[blk].max()) - float(x[blk].min())
        yr = float(y[blk].max()) - float(y[blk].min())
        coord = x if xr > yr else y
        if pright - pleft == 2:
            n_left = int(parts[pright - 1] - parts[pleft])
            n_left = max(1, min(blk.size - 1, n_left))
            _split_counts(blk, coord, n_left)
            labels[blk[:n_left]] = counter[0]; counter[0] += 1
            labels[blk[n_left:]] = counter[0]; counter[0] += 1
            continue
        pcenter = (pleft + pright) // 2
        n_left = int(parts[pcenter] - parts[pleft])
        n_left = max(1, min(blk.size - 1, n_left))
        _split_counts(blk, coord, n_left)
        stack.append((s, s + n_left, pleft, pcenter))
        stack.append((s + n_left, e, pcenter, pright))
    return labels, {"split_axis": "wider (PDAL chipper rule)", "chipper_capacity": int(capacity),
                    "chipper_partitions": int(num_parts)}


# ------------------------------------------------------------- space-filling curves
def _quantize(x, y, bits):
    levels = (1 << bits) - 1
    x = x.astype(np.float64); y = y.astype(np.float64)
    ex = float(x.max() - x.min()); ey = float(y.max() - y.min())
    qx = np.rint((x - x.min()) * (levels / ex)) if ex > 0 else np.zeros_like(x)
    qy = np.rint((y - y.min()) * (levels / ey)) if ey > 0 else np.zeros_like(y)
    return qx.astype(np.uint64), qy.astype(np.uint64)


def morton_keys(qx, qy, bits=20):
    """Interleave bits of qx (even bit positions) and qy (odd positions)."""
    key = np.zeros(qx.size, dtype=np.uint64)
    one = np.uint64(1)
    for b in range(bits):
        key |= ((qx >> np.uint64(b)) & one) << np.uint64(2 * b)
        key |= ((qy >> np.uint64(b)) & one) << np.uint64(2 * b + 1)
    return key


def hilbert_keys(qx, qy, bits=20):
    """2-D Hilbert distance of grid coordinates (vectorised Wikipedia xy2d)."""
    x = qx.astype(np.uint64).copy()
    y = qy.astype(np.uint64).copy()
    d = np.zeros(x.size, dtype=np.uint64)
    for i in range(bits - 1, -1, -1):
        s = np.uint64(1 << i)
        sm1 = np.uint64((1 << i) - 1)
        rx = (x & s) > 0
        ry = (y & s) > 0
        d += (s * s) * ((np.uint64(3) * rx.astype(np.uint64)) ^ ry.astype(np.uint64))
        ry0 = ~ry
        refl = ry0 & rx
        # reflection s-1-x acts on the low i bits only; keep the higher bits unchanged
        lowmask = sm1
        xr = np.where(refl, (x & ~lowmask) | ((sm1 - (x & lowmask)) & lowmask), x)
        yr = np.where(refl, (y & ~lowmask) | ((sm1 - (y & lowmask)) & lowmask), y)
        nx = np.where(ry0, yr, x)
        ny = np.where(ry0, xr, y)
        x, y = nx, ny
    return d


def _slice_equal(keys, C):
    n = keys.size
    C = int(max(1, min(C, n)))
    order = np.argsort(keys, kind="stable")
    rank = np.empty(n, dtype=np.int64)
    rank[order] = np.arange(n, dtype=np.int64)
    # chunk k covers ranks [k*n//C, (k+1)*n//C)
    labels = (rank * C) // n
    return labels.astype(np.int32)


def hilbert_sfc(x, y, C, seed=1, bits=20):
    qx, qy = _quantize(x, y, bits)
    return _slice_equal(hilbert_keys(qx, qy, bits), C), {"sfc_bits_per_axis": bits}


def morton_sfc(x, y, C, seed=1, bits=20):
    qx, qy = _quantize(x, y, bits)
    return _slice_equal(morton_keys(qx, qy, bits), C), {"sfc_bits_per_axis": bits}


# ------------------------------------------------------------------------ quadtree
def quadtree(x, y, C, seed=1, max_depth=24):
    n = int(x.size)
    C = int(max(1, C))
    m = -(-n // C)
    x = x.astype(np.float64); y = y.astype(np.float64)
    x0, y0 = float(x.min()), float(y.min())
    side = max(float(x.max()) - x0, float(y.max()) - y0, 1e-12)
    labels = np.empty(n, dtype=np.int32)
    idx = np.arange(n, dtype=np.int32)
    leaf = 0
    stack = [(0, n, x0, y0, side, 0)]
    while stack:
        s, e, cx0, cy0, cs, depth = stack.pop()
        if e - s <= m or depth >= max_depth:
            labels[idx[s:e]] = leaf; leaf += 1
            continue
        blk = idx[s:e]
        h = cs / 2.0
        qx = (x[blk] >= cx0 + h).astype(np.int8)
        qy = (y[blk] >= cy0 + h).astype(np.int8)
        q = qx + 2 * qy
        order = np.argsort(q, kind="stable")
        blk[:] = blk[order]
        qs = q[order]
        bounds = np.searchsorted(qs, [0, 1, 2, 3, 4])
        if bounds[1] - bounds[0] == blk.size or np.all(np.diff(bounds) == blk.size) or \
                max(np.diff(bounds)) == blk.size:
            # all points fall in one quadrant (coincident / identical points): stop
            labels[blk] = leaf; leaf += 1
            continue
        for k in range(4):
            a, b = int(bounds[k]), int(bounds[k + 1])
            if b > a:
                stack.append((s + a, s + b, cx0 + (k & 1) * h, cy0 + ((k >> 1) & 1) * h, h, depth + 1))
    return labels, {"quadtree_capacity_m": int(m), "quadtree_leaves": int(leaf)}


# ------------------------------------------------------------------ minibatch kmeans
def minibatch_kmeans(x, y, C, seed=1):
    from sklearn.cluster import MiniBatchKMeans
    n = int(x.size)
    X = np.empty((n, 2), dtype=np.float32)
    X[:, 0] = x; X[:, 1] = y
    km = MiniBatchKMeans(n_clusters=int(C), batch_size=min(65536, n), random_state=int(seed),
                         n_init=3)
    labels = km.fit_predict(X).astype(np.int32)
    return labels, {"kmeans_inertia": float(km.inertia_), "kmeans_n_iter": int(km.n_iter_)}




# ---------------------------------------------------------------------- regular grid
def regular_grid(x, y, C, seed=1):
    """Uniform regular XY square/near-square grid tiling (standard PDAL/lidR practice).

    Divides the XY bounding box into nx x ny equal cells with aspect ratio ~1 and
    nx * ny ~= C, drops empty cells, and remaps non-empty cells to contiguous IDs.
    """
    n = int(x.size)
    C = int(C)
    if n == 0:
        return np.empty(0, dtype=np.int32), {"grid_nx": 0, "grid_ny": 0}
    xmin = float(x.min()); xmax = float(x.max())
    ymin = float(y.min()); ymax = float(y.max())
    dx = max(xmax - xmin, 1e-6)
    dy = max(ymax - ymin, 1e-6)
    s = math.sqrt((dx * dy) / max(C, 1))
    nx = max(1, int(round(dx / s)))
    ny = max(1, int(round(dy / s)))
    cw = dx / nx
    ch = dy / ny
    ix = np.floor((x.astype(np.float64) - xmin) / cw).astype(np.int64)
    iy = np.floor((y.astype(np.float64) - ymin) / ch).astype(np.int64)
    np.clip(ix, 0, nx - 1, out=ix)
    np.clip(iy, 0, ny - 1, out=iy)
    raw = iy * nx + ix
    uniq, inv = np.unique(raw, return_inverse=True)
    labels = inv.astype(np.int32)
    total_cells = nx * ny
    non_empty = int(uniq.size)
    return labels, {
        "grid_nx": nx,
        "grid_ny": ny,
        "grid_cell_w_m": cw,
        "grid_cell_h_m": ch,
        "grid_total_cells": total_cells,
        "grid_empty_cells": total_cells - non_empty,
    }


BASELINE_METHODS = ["chipper_alt_axis", "kdtree_median", "hilbert_sfc", "morton_sfc",
                    "quadtree", "minibatch_kmeans"]

PY_METHODS = {
    "chipper_alt_axis": chipper_alt_axis,
    "kdtree_median": kdtree_median,
    "hilbert_sfc": hilbert_sfc,
    "morton_sfc": morton_sfc,
    "quadtree": quadtree,
    "minibatch_kmeans": minibatch_kmeans,
    "regular_grid": regular_grid,
}
