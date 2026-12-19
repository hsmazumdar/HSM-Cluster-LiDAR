"""
io_utils.py - binary I/O for the HSM-Cluster LiDAR tiling benchmark.

Point file format (written by data/make_bins.py, read by MazCluster.exe --input):
    little-endian int32 N, then float32[N] X, then float32[N] Y      (4 + 8*N bytes)
Label file format (MazCluster.exe --out_labels):
    little-endian int32[N] cluster IDs                               (4*N bytes)

Coordinates are local metric coordinates (metres, shifted to a local origin), so
all distances computed by metrics.py are in metres.
"""
from __future__ import annotations

import os
import struct

import numpy as np

__all__ = [
    "load_points", "save_points", "load_labels", "save_labels",
    "subsample_indices", "subsample_points", "resolve_dataset",
    "DATASET_ALIASES",
]

# Short names accepted by run_benchmark.py --dataset
DATASET_ALIASES = {
    "ia": "ia_western_10m.bin",
    "sf": "sf_waterfront_11m.bin",
}
_DATA_DIR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data"))


def resolve_dataset(name: str) -> str:
    """Map 'ia' / 'sf' to the pilot .bin in ../data, otherwise return the given path."""
    key = name.strip().lower()
    if key in DATASET_ALIASES:
        return os.path.join(_DATA_DIR, DATASET_ALIASES[key])
    return name


def load_points(path: str) -> tuple[np.ndarray, np.ndarray]:
    """Load a point .bin file. Returns (x, y) as float32 arrays of length N.

    Uses np.fromfile so a 10M-point file (80 MB) loads in a fraction of a second.
    """
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        head = f.read(4)
    if len(head) < 4:
        raise ValueError(f"{path}: file too short to contain N")
    (n,) = struct.unpack("<i", head)
    if n <= 0:
        raise ValueError(f"{path}: invalid N = {n}")
    expected = 4 + 8 * n
    if size < expected:
        raise ValueError(f"{path}: {size} bytes, expected {expected} for N={n}")
    xy = np.fromfile(path, dtype="<f4", count=2 * n, offset=4)
    x = np.ascontiguousarray(xy[:n])
    y = np.ascontiguousarray(xy[n:])
    return x, y


def save_points(path: str, x: np.ndarray, y: np.ndarray) -> None:
    """Write (x, y) in the int32 N + float32 X + float32 Y format."""
    x = np.asarray(x, dtype="<f4")
    y = np.asarray(y, dtype="<f4")
    if x.shape != y.shape or x.ndim != 1:
        raise ValueError("x and y must be 1-D arrays of equal length")
    with open(path, "wb") as f:
        f.write(struct.pack("<i", int(x.size)))
        x.tofile(f)
        y.tofile(f)


def load_labels(path: str, n: int | None = None) -> np.ndarray:
    """Load int32 cluster IDs. If n is given, check that the file holds exactly n labels."""
    lab = np.fromfile(path, dtype="<i4")
    if n is not None and lab.size != n:
        raise ValueError(f"{path}: {lab.size} labels, expected {n}")
    return lab.astype(np.int32, copy=False)


def save_labels(path: str, labels: np.ndarray) -> None:
    """Write int32 cluster IDs as raw little-endian binary."""
    np.asarray(labels, dtype="<i4").tofile(path)


def subsample_indices(n: int, n_sub: int, seed: int = 1) -> np.ndarray | None:
    """Deterministic uniform random subsample indices (sorted, so the original point
    order is preserved). Returns None when no subsampling is needed."""
    if n_sub is None or n_sub <= 0 or n_sub >= n:
        return None
    rng = np.random.default_rng(seed)
    idx = rng.choice(n, size=int(n_sub), replace=False)
    idx.sort()
    return idx


def subsample_points(x: np.ndarray, y: np.ndarray, n_sub: int, seed: int = 1):
    """Return (x_sub, y_sub, idx) with idx=None if the full set is kept."""
    idx = subsample_indices(x.size, n_sub, seed)
    if idx is None:
        return x, y, None
    return np.ascontiguousarray(x[idx]), np.ascontiguousarray(y[idx]), idx
