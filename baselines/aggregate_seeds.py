#!/usr/bin/env python
"""Aggregate multi-seed (seeds 1, 2, 3) results for 10M Iowa and 11.6M San Francisco at C=100.

Usage: python aggregate_seeds.py [RESULTS_DIR]
Default RESULTS_DIR is <repo>/results (the published tables). The reviewer launcher
passes <repo>/reproduced_results so that the published tables are not overwritten.
"""
import csv
import math
import os
import sys
import statistics

ROOT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "results"))

METRICS = [
    "size_cv",
    "max_over_mean",
    "rms_radius_m",
    "euc_halo_r2m",
    "euc_halo_r5m",
    "time_s",
    "peak_ram_mb",
]

DATASETS = [
    ("ia_10m_C100", ["ia_10m_C100", "ia_10m_C100_seed2", "ia_10m_C100_seed3"]),
    ("sf_11m_C100", ["sf_11m_C100", "sf_11m_C100_seed2", "sf_11m_C100_seed3"]),
]

METHOD_ORDER = [
    "hsm_t0", "hsm_t1", "hsm_t3", "hsm_t10",
    "minibatch_kmeans",
    "chipper_alt_axis", "kdtree_median", "hilbert_sfc", "morton_sfc", "quadtree",
]

def load_csv(path):
    rows = {}
    if not os.path.exists(path):
        return rows
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("status") == "ok":
                rows[r["method"]] = r
    return rows

out_rows = []
for ds_label, dirs in DATASETS:
    per_method = {}
    for d in dirs:
        p = os.path.join(ROOT, d, "benchmark_results.csv")
        for m, r in load_csv(p).items():
            per_method.setdefault(m, []).append(r)

    ordered = [m for m in METHOD_ORDER if m in per_method] + [m for m in per_method if m not in METHOD_ORDER]
    for m in ordered:
        runs = per_method[m]
        n = len(runs)
        row = {"dataset": ds_label, "method": m, "n_seeds": n}
        for k in METRICS:
            vals = [float(r[k]) for r in runs if r.get(k) not in (None, "", "nan")]
            if not vals:
                row[f"{k}_mean"] = float("nan")
                row[f"{k}_std"] = float("nan")
            elif len(vals) == 1:
                row[f"{k}_mean"] = vals[0]
                row[f"{k}_std"] = 0.0
            else:
                row[f"{k}_mean"] = statistics.mean(vals)
                row[f"{k}_std"] = statistics.stdev(vals)
        out_rows.append(row)

csv_path = os.path.join(ROOT, "multi_seed_summary.csv")
fieldnames = ["dataset", "method", "n_seeds"]
for k in METRICS:
    fieldnames.extend([f"{k}_mean", f"{k}_std"])

with open(csv_path, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=fieldnames)
    w.writeheader()
    w.writerows(out_rows)

def fmt(mean, std, n, prec=4):
    if math.isnan(mean):
        return "-"
    if n <= 1:
        return f"{mean:.{prec}f}"
    return f"{mean:.{prec}f} +/- {std:.{prec}f}"

md_lines = ["# Multi-Seed Summary (Seeds 1, 2, 3; C = 100)", ""]
for ds_label, _ in DATASETS:
    md_lines.append(f"## {ds_label}")
    md_lines.append("")
    md_lines.append("| Method | Seeds | Size CV | Max/Mean | RMS radius (m) | Euc halo r=2m | Euc halo r=5m | Time (s) | Peak RAM (MB) |")
    md_lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in [x for x in out_rows if x["dataset"] == ds_label]:
        n = r["n_seeds"]
        md_lines.append(
            f"| `{r['method']}` | {n} | "
            f"{fmt(r['size_cv_mean'], r['size_cv_std'], n, 3)} | "
            f"{fmt(r['max_over_mean_mean'], r['max_over_mean_std'], n, 3)} | "
            f"{fmt(r['rms_radius_m_mean'], r['rms_radius_m_std'], n, 2)} | "
            f"{fmt(r['euc_halo_r2m_mean'], r['euc_halo_r2m_std'], n, 4)} | "
            f"{fmt(r['euc_halo_r5m_mean'], r['euc_halo_r5m_std'], n, 4)} | "
            f"{fmt(r['time_s_mean'], r['time_s_std'], n, 2)} | "
            f"{fmt(r['peak_ram_mb_mean'], r['peak_ram_mb_std'], n, 1)} |"
        )
    md_lines.append("")

md_path = os.path.join(ROOT, "multi_seed_summary.md")
with open(md_path, "w", encoding="utf-8") as f:
    f.write("\n".join(md_lines))

print("Wrote", csv_path, "and", md_path)