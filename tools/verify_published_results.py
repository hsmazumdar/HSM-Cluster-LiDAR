#!/usr/bin/env python
"""Check that every published result table is present and matches the numbers reported in README.md.

Run from anywhere:  python tools/verify_published_results.py
Uses only the Python standard library. Exit code 0 = all checks passed.
"""
from __future__ import annotations

import csv
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "results")

REQUIRED = [
    "multi_seed_summary.csv", "multi_seed_summary.md",
    "ia_10m_C100/benchmark_results.csv", "ia_10m_C100_seed2/benchmark_results.csv",
    "ia_10m_C100_seed3/benchmark_results.csv", "sf_11m_C100/benchmark_results.csv",
    "sf_11m_C100_seed2/benchmark_results.csv", "sf_11m_C100_seed3/benchmark_results.csv",
    "sf_11m_C100_det_labels/benchmark_results.csv",
    "ia_10m_C500/benchmark_results.csv", "sf_11m_C500/benchmark_results.csv",
    "ia_50m_C100/benchmark_results.csv",
    "downstream_gpu_sf_11m/gpu_benchmark.csv", "downstream_gpu_sf_11m/gpu_benchmark.md",
    "downstream_gpu_sf_11m/seam_verification_float64.json", "regular_grid_summary.csv",
]

# (file, method, column, expected value, decimals used in the paper tables)
EXPECTED = [
    # multi-seed means, C = 100, seeds 1-3
    ("multi_seed_summary.csv", ("ia_10m_C100", "hsm_t10"), "size_cv_mean", 0.150, 3),
    ("multi_seed_summary.csv", ("ia_10m_C100", "hsm_t10"), "euc_halo_r5m_mean", 0.1211, 4),
    ("multi_seed_summary.csv", ("ia_10m_C100", "minibatch_kmeans"), "size_cv_mean", 0.220, 3),
    ("multi_seed_summary.csv", ("sf_11m_C100", "hsm_t0"), "euc_halo_r5m_mean", 0.5358, 4),
    ("multi_seed_summary.csv", ("sf_11m_C100", "hsm_t10"), "euc_halo_r5m_mean", 0.4434, 4),
    ("multi_seed_summary.csv", ("sf_11m_C100", "minibatch_kmeans"), "max_over_mean_mean", 2.421, 3),
    ("multi_seed_summary.csv", ("sf_11m_C100", "hilbert_sfc"), "euc_halo_r5m_mean", 0.6454, 4),
    # C = 500, seed 1
    ("ia_10m_C500/benchmark_results.csv", "hsm_t10", "euc_halo_r5m", 0.3057, 4),
    ("ia_10m_C500/benchmark_results.csv", "chipper_alt_axis", "euc_halo_r5m", 0.3633, 4),
    ("sf_11m_C500/benchmark_results.csv", "hsm_t0", "rms_radius_m", 8.76, 2),
    ("sf_11m_C500/benchmark_results.csv", "minibatch_kmeans", "max_over_mean", 2.588, 3),
    # 51.5M Western Iowa scaling, C = 100
    ("ia_50m_C100/benchmark_results.csv", "hsm_t0", "rms_radius_m", 139.55, 2),
    ("ia_50m_C100/benchmark_results.csv", "hsm_t10", "rms_radius_m", 124.51, 2),
    ("ia_50m_C100/benchmark_results.csv", "hsm_t10", "euc_halo_r5m", 0.0501, 4),
    ("ia_50m_C100/benchmark_results.csv", "hsm_t10", "size_cv", 0.1575, 4),
    ("ia_50m_C100/benchmark_results.csv", "minibatch_kmeans", "rms_radius_m", 126.01, 2),
    ("ia_50m_C100/benchmark_results.csv", "minibatch_kmeans", "euc_halo_r5m", 0.0508, 4),
    ("ia_50m_C100/benchmark_results.csv", "chipper_alt_axis", "euc_halo_r5m", 0.0613, 4),
    ("ia_50m_C100/benchmark_results.csv", "hilbert_sfc", "euc_halo_r5m", 0.0877, 4),
    ("ia_50m_C100/benchmark_results.csv", "hsm_t10", "time_s", 598.1, 1),
    # downstream GPU pass, SF 11.6M, C = 100, 5 m halo
    ("downstream_gpu_sf_11m/gpu_benchmark.csv", "hsm_t0", "peak_vram_mb", 1004.98, 2),
    ("downstream_gpu_sf_11m/gpu_benchmark.csv", "hsm_t0", "worst_tile_ms_median", 42.81, 2),
    ("downstream_gpu_sf_11m/gpu_benchmark.csv", "hsm_t10", "peak_vram_mb", 1566.99, 2),
    ("downstream_gpu_sf_11m/gpu_benchmark.csv", "hsm_t10", "total_gpu_s_median", 2.761, 3),
    ("downstream_gpu_sf_11m/gpu_benchmark.csv", "minibatch_kmeans", "peak_vram_mb", 2927.98, 2),
    ("downstream_gpu_sf_11m/gpu_benchmark.csv", "minibatch_kmeans", "worst_tile_ms_median", 125.99, 2),
    ("downstream_gpu_sf_11m/gpu_benchmark.csv", "minibatch_kmeans", "max_tile_total_pts", 420876, 0),
    ("downstream_gpu_sf_11m/gpu_benchmark.csv", "regular_grid", "peak_vram_mb", 3175.09, 2),
    ("downstream_gpu_sf_11m/gpu_benchmark.csv", "regular_grid", "worst_tile_ms_median", 136.19, 2),
    ("downstream_gpu_sf_11m/gpu_benchmark.csv", "untiled_ref", "peak_vram_mb", 16282.23, 2),
    ("downstream_gpu_sf_11m/gpu_benchmark.csv", "quadtree", "halo_overhead_pct", 75.48, 2),
    ("regular_grid_summary.csv", "sf_11m_C100", "euc_halo_5m", 0.3937, 4),
]


def load(rel):
    with open(os.path.join(RES, rel), newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def find_row(rows, key):
    for r in rows:
        if isinstance(key, tuple):
            if r.get("dataset") == key[0] and r.get("method") == key[1]:
                return r
        elif r.get("method") == key or r.get("dataset_tag") == key:
            return r
    return None


def main():
    fails = 0
    print("Published result files:")
    for rel in REQUIRED:
        p = os.path.join(RES, rel)
        ok = os.path.isfile(p) and os.path.getsize(p) > 0
        fails += 0 if ok else 1
        print(f"  [{'OK' if ok else 'MISSING'}] results/{rel}")

    print("Key reported numbers:")
    cache = {}
    for rel, key, col, exp, dec in EXPECTED:
        if not os.path.isfile(os.path.join(RES, rel)):
            fails += 1
            print(f"  [MISSING] {rel}")
            continue
        rows = cache.setdefault(rel, load(rel))
        row = find_row(rows, key)
        name = "/".join(key) if isinstance(key, tuple) else key
        try:
            val = float(row[col])
            ok = round(val, dec) == round(float(exp), dec)
        except Exception:
            val, ok = None, False
        fails += 0 if ok else 1
        shown = "n/a" if val is None else (f"{val:.{max(dec, 0)}f}" if dec else f"{val:.0f}")
        print(f"  [{'OK' if ok else 'DIFF'}] {rel:42s} {name:28s} {col:20s} = {shown} (reported {exp})")

    # every benchmark row must have status ok
    bad = 0
    for rel in REQUIRED:
        if rel.endswith("benchmark_results.csv") and os.path.isfile(os.path.join(RES, rel)):
            for r in load(rel):
                if r.get("status") != "ok":
                    bad += 1
                    print(f"  [FAIL] {rel}: {r.get('method')} status={r.get('status')}")
    fails += bad
    print("All benchmark rows have status=ok" if bad == 0 else f"{bad} benchmark rows not ok")

    if fails:
        print(f"RESULT: {fails} check(s) FAILED")
        return 1
    print("RESULT: all published result checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
