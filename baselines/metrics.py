"""
metrics.py - quality metrics for 2D LiDAR tiling (equal-count, compact tiles).

Inputs are (x, y, labels) for one point set. Cluster IDs may be arbitrary and
non-contiguous; only non-empty tiles are measured. All coordinates are metres.

Groups of metrics
-----------------
1. Count balance (per tile point counts n_k, mean m = N / tiles_non_empty):
     tiles_non_empty, size_min, size_max, size_mean, size_cv (population std / mean),
     min_over_mean, max_over_mean.
2. Geometric compactness, using each tile's true mean centroid in float64:
     sse (sum of squared distances to the tile centroid), rms_radius_m = sqrt(sse / N),
     mean_dist_m (mean distance to centroid), mean_bbox_perimeter_m = mean 2*(dx+dy),
     mean_bbox_area_m2 = mean dx*dy, mean_aspect_ratio = mean max(dx,dy)/max(min(dx,dy),1e-6).
3. LiDAR AABB halo duplication ratio at buffer radius r (metres):
     for every tile k with bounding box [xmin_k, xmax_k] x [ymin_k, ymax_k], count the
     points of OTHER tiles (label != k) that fall inside the box expanded by r,
     [xmin_k - r, xmax_k + r] x [ymin_k - r, ymax_k + r].  These are the neighbour
     points a tile-based LiDAR operator must load as its boundary buffer (halo).
     halo_ratio = (sum over tiles of halo counts) / N = average number of extra
     halo copies per point.  halo_points_rXm is the raw sum.

Halo speed: points are sorted once by X.  For each tile the X-interval of its
expanded box is located with np.searchsorted, and only that slice is tested on Y
and label.  Exact (inclusive boundaries), NumPy only, roughly O(N log N + C * slice).
"""
from __future__ import annotations

import numpy as np

__all__ = ["compute_metrics", "halo_counts", "radius_tag", "euclidean_halo_counts",
           "euclidean_halo_bruteforce", "halo_counts_bruteforce"]


def radius_tag(r: float) -> str:
    """2.0 -> 'r2m', 2.5 -> 'r2p5m' (column-name suffix)."""
    s = f"{float(r):g}".replace(".", "p").replace("-", "m")
    return f"r{s}m"


def _tile_index(labels: np.ndarray):
    lab = np.asarray(labels)
    if lab.ndim != 1:
        raise ValueError("labels must be 1-D")
    uniq, inv = np.unique(lab, return_inverse=True)
    inv = np.asarray(inv).ravel().astype(np.int64, copy=False)
    if uniq.size and (uniq[0] < 0):
        # negative IDs (e.g. -1 = unassigned) are kept as their own tile and flagged
        pass
    return uniq, inv


def halo_counts(x, y, inv, K, xmin, xmax, ymin, ymax, r, order=None, chunk_elems=4_000_000):
    """Halo point count of every tile at buffer radius r (see module docstring).

    x, y: float64 coordinates; inv: tile index 0..K-1 per point; bounding boxes per tile.
    Returns int64 array of length K.
    """
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    if order is None:
        order = np.argsort(x, kind="stable")
    xs = x[order]
    ys = y[order]
    ls = inv[order]
    # generous tolerance so float32 rounding never excludes a point lying on the boundary
    span = max(float(xs[-1] - xs[0]), float(y.max() - y.min()), 1.0) if x.size else 1.0
    eps = 1e-9 * span
    out = np.zeros(K, dtype=np.int64)
    for k in range(K):
        lo = np.searchsorted(xs, xmin[k] - r - eps, side="left")
        hi = np.searchsorted(xs, xmax[k] + r + eps, side="right")
        ylo = ymin[k] - r - eps
        yhi = ymax[k] + r + eps
        cnt = 0
        step = max(1, int(chunk_elems))
        for s in range(lo, hi, step):
            e = min(hi, s + step)
            ysl = ys[s:e]
            m = (ysl >= ylo) & (ysl <= yhi) & (ls[s:e] != k)
            cnt += int(np.count_nonzero(m))
        out[k] = cnt
    return out


def halo_counts_bruteforce(x, y, labels, r):
    """Slow O(C*N) reference implementation used only for verification."""
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    labels = np.asarray(labels)
    out = {}
    for k in np.unique(labels):
        mk = labels == k
        x0, x1 = x[mk].min() - r, x[mk].max() + r
        y0, y1 = y[mk].min() - r, y[mk].max() + r
        out[int(k)] = int(np.count_nonzero((x >= x0) & (x <= x1) & (y >= y0) & (y <= y1) & ~mk))
    return out


def compute_metrics(x, y, labels, halo_radii=(2.0, 5.0), requested_clusters=None) -> dict:
    """Compute balance, compactness and halo metrics for one tiling."""
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    labels = np.asarray(labels)
    n = x.size
    if y.size != n or labels.size != n:
        raise ValueError(f"length mismatch: x={n}, y={y.size}, labels={labels.size}")
    uniq, inv = _tile_index(labels)
    K = int(uniq.size)
    counts = np.bincount(inv, minlength=K).astype(np.int64)

    # ---- balance
    mean = n / K
    res = {
        "N": int(n),
        "requested_clusters": None if requested_clusters is None else int(requested_clusters),
        "tiles_non_empty": K,
        "negative_label_points": int(np.count_nonzero(labels < 0)),
        "size_min": int(counts.min()),
        "size_max": int(counts.max()),
        "size_mean": float(mean),
        "size_cv": float(counts.std() / mean),
        "min_over_mean": float(counts.min() / mean),
        "max_over_mean": float(counts.max() / mean),
    }

    # ---- compactness (true mean centroids, float64)
    cx = np.bincount(inv, weights=x, minlength=K) / counts
    cy = np.bincount(inv, weights=y, minlength=K) / counts
    dx = x - cx[inv]
    dy = y - cy[inv]
    d2 = dx * dx + dy * dy
    sse = float(d2.sum())
    res["sse"] = sse
    res["rms_radius_m"] = float(np.sqrt(sse / n))
    res["mean_dist_m"] = float(np.sqrt(d2).mean())

    xmin = np.full(K, np.inf); xmax = np.full(K, -np.inf)
    ymin = np.full(K, np.inf); ymax = np.full(K, -np.inf)
    np.minimum.at(xmin, inv, x); np.maximum.at(xmax, inv, x)
    np.minimum.at(ymin, inv, y); np.maximum.at(ymax, inv, y)
    bw = xmax - xmin
    bh = ymax - ymin
    res["mean_bbox_perimeter_m"] = float((2.0 * (bw + bh)).mean())
    res["mean_bbox_area_m2"] = float((bw * bh).mean())
    ar = np.maximum(bw, bh) / np.maximum(np.minimum(bw, bh), 1e-6)
    res["mean_aspect_ratio"] = float(ar.mean())
    # the mean is dominated by degenerate tiles (a leaf whose points are collinear or a
    # single point has a zero-width box); the median is the robust summary
    res["median_aspect_ratio"] = float(np.median(ar))
    res["degenerate_bbox_tiles"] = int(np.count_nonzero(np.minimum(bw, bh) <= 1e-6))

    # ---- halo duplication (axis-aligned bounding boxes)
    import time as _time
    order = np.argsort(x, kind="stable")
    for r in halo_radii:
        hc = halo_counts(x, y, inv, K, xmin, xmax, ymin, ymax, float(r), order=order)
        tag = radius_tag(r)
        res[f"halo_points_{tag}"] = int(hc.sum())
        res[f"halo_ratio_{tag}"] = float(hc.sum() / n)
        res[f"halo_max_tile_{tag}"] = int(hc.max())

    # ---- exact Euclidean boundary halo
    t_e = _time.perf_counter()
    for r in halo_radii:
        ec = euclidean_halo_counts(x, y, inv, K, float(r))
        tag = radius_tag(r)
        res[f"euc_halo_{tag}"] = float(ec.sum() / n)
        res[f"euc_halo_points_{tag}"] = int(ec.sum())
        res[f"euc_halo_max_tile_{tag}"] = int(ec.max())
    res["euc_halo_s"] = float(_time.perf_counter() - t_e)
    return res


# ------------------------------------------------ exact Euclidean boundary halo
def _shift_keys(keys, dx, dy, stride):
    """Neighbour cell keys; keys encode (gx + 1) * stride + (gy + 1)."""
    return keys + dx * stride + dy


def euclidean_halo_counts(x, y, inv, K, r):
    """Exact Euclidean boundary-halo count of every tile at radius r.

    For tile k: number of points j with label[j] != k that lie within Euclidean
    distance r of at least one point of tile k.

    Grid method (cell size r): a point can be within r of a foreign tile only if the
    3x3 block of grid cells around its own cell contains more than one distinct label
    ("boundary-adjacent" cells). For each tile k a cKDTree is built on tile k's points
    in boundary-adjacent cells, and it is queried (distance_upper_bound = r) with the
    foreign points lying in the 3x3 neighbourhood of those cells. Exact because any
    pair within distance r differs by at most one cell along each axis.
    """
    from scipy.spatial import cKDTree

    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    n = x.size
    out = np.zeros(K, dtype=np.int64)
    if n == 0 or K <= 1 or not (r > 0):
        return out
    gx = np.floor((x - x.min()) / r).astype(np.int64)
    gy = np.floor((y - y.min()) / r).astype(np.int64)
    stride = int(gy.max()) + 3
    cell = (gx + 1) * stride + (gy + 1)
    inv = np.asarray(inv, dtype=np.int64)

    # distinct (cell, label) pairs
    cl = np.unique(cell * np.int64(K) + inv)
    p_cell = cl // K
    p_lab = cl % K

    # labels seen in the 3x3 neighbourhood of every cell touched by the expansion
    offs = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
    exp_cell = np.concatenate([_shift_keys(p_cell, dx, dy, stride) for dx, dy in offs])
    exp_lab = np.tile(p_lab, len(offs))
    seen = np.unique(exp_cell * np.int64(K) + exp_lab)
    s_cell = seen // K
    uc, cnt = np.unique(s_cell, return_counts=True)
    multi_cells = uc[cnt > 1]                      # boundary-adjacent cells
    bnd_pt = np.isin(cell, multi_cells)             # points in boundary-adjacent cells

    # (cell, label) pairs where the cell is boundary-adjacent and holds that label
    keep = np.isin(p_cell, multi_cells)
    bc_cell = p_cell[keep]
    bc_lab = p_lab[keep]

    order = np.argsort(cell, kind="stable")
    cell_sorted = cell[order]

    for k in range(K):
        kcells = bc_cell[bc_lab == k]
        if kcells.size == 0:
            continue
        tree_mask = bnd_pt & (inv == k)
        tree = cKDTree(np.column_stack((x[tree_mask], y[tree_mask])))
        # candidate cells: 3x3 neighbourhood of tile k's boundary cells
        cand_cells = np.unique(np.concatenate([_shift_keys(kcells, dx, dy, stride) for dx, dy in offs]))
        lo = np.searchsorted(cell_sorted, cand_cells, side="left")
        hi = np.searchsorted(cell_sorted, cand_cells, side="right")
        parts = [order[a:b] for a, b in zip(lo, hi) if b > a]
        if not parts:
            continue
        cand = np.concatenate(parts)
        cand = cand[inv[cand] != k]
        if cand.size == 0:
            continue
        d, _ = tree.query(np.column_stack((x[cand], y[cand])), k=1, distance_upper_bound=r)
        out[k] = int(np.count_nonzero(d <= r))
    return out


def euclidean_halo_bruteforce(x, y, labels, r):
    """Reference: for each tile, count foreign points within r of any of its points."""
    from scipy.spatial import cKDTree
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    labels = np.asarray(labels)
    pts = np.column_stack((x, y))
    out = {}
    for k in np.unique(labels):
        mk = labels == k
        tree = cKDTree(pts[mk])
        d, _ = tree.query(pts[~mk], k=1, distance_upper_bound=r)
        out[int(k)] = int(np.count_nonzero(d <= r))
    return out
