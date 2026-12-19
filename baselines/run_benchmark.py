#!/usr/bin/env python
r"""
run_benchmark.py - benchmark HSM-Cluster against LiDAR tiling baselines.

Example (quick verification on a 200k subsample of Western Iowa):
  python run_benchmark.py --dataset ia --subsample 200000 --clusters 100 \
      --hsm-iters 0,1,3,10 --out-dir ..\results\verify_200k

Full pilot:
  python run_benchmark.py --dataset ia --clusters 100 --hsm-iters 0,1,3,10 --out-dir ..\results\ia_10m_C100
  python run_benchmark.py --dataset sf --clusters 100 --hsm-iters 0,1,3,10 --out-dir ..\results\sf_11m_C100

Each method runs in its own fresh child process, so its peak memory is not polluted by
earlier methods. The child reports its peak working set (Windows GetProcessMemoryInfo;
Linux ru_maxrss) measured after the method and before metrics. For HSM the clustering
happens inside MazCluster.exe, so the HSM peak is the larger of the child's peak and
MazCluster.exe's own peak_working_set_mb.

Timing: time_s is the wall time of the method call in the child (for HSM this includes
launching MazCluster.exe, its load, Pass 2, Pass 3 and writing labels).
"""
from __future__ import annotations

import argparse
import csv
import datetime as _dt
import json
import os
import platform
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402

from io_utils import (load_points, save_points, subsample_points, resolve_dataset)  # noqa: E402
import methods as M  # noqa: E402
from metrics import compute_metrics, radius_tag  # noqa: E402


def peak_memory_mb() -> float:
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class PMC(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
        c = PMC(); c.cb = ctypes.sizeof(PMC)
        # Declare argument/return types: without them the 64-bit pseudo-handle (-1)
        # is truncated and the call fails, returning 0.
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        fn = getattr(k32, "K32GetProcessMemoryInfo", None)
        if fn is None:
            fn = ctypes.WinDLL("psapi", use_last_error=True).GetProcessMemoryInfo
        fn.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
        fn.restype = wintypes.BOOL
        if not fn(k32.GetCurrentProcess(), ctypes.byref(c), c.cb):
            return float("nan")
        return c.PeakWorkingSetSize / 1048576.0
    import resource
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return rss / 1024.0 if sys.platform != "darwin" else rss / 1048576.0


def method_list(methods: str, hsm_iters: str):
    iters = [int(t) for t in hsm_iters.split(",") if t.strip() != ""]
    hsm = [f"hsm_t{t}" for t in iters]
    if methods.strip().lower() == "all":
        return hsm + M.BASELINE_METHODS
    out = []
    for name in [m.strip() for m in methods.split(",") if m.strip()]:
        if name == "hsm":
            out.extend(hsm)
        else:
            out.append(name)
    return out


# ------------------------------------------------------------------------- worker
def worker(a) -> int:
    x, y = load_points(a.points)
    C = a.clusters
    name = a.worker
    info = {}
    t0 = time.perf_counter()
    if name.startswith("hsm_t"):
        t = int(name[5:])
        labels, info = M.run_hsm(x, y, C, seed=a.seed, refine_iters=t, exe=a.hsm_exe,
                                 input_path=a.points, work_dir=a.work_dir)
    elif name in M.PY_METHODS:
        labels, info = M.PY_METHODS[name](x, y, C, seed=a.seed)
    else:
        raise ValueError(f"unknown method {name}")
    time_s = time.perf_counter() - t0
    peak = peak_memory_mb()
    labels = np.asarray(labels, dtype=np.int32)
    if a.save_labels:
        labels.astype("<i4").tofile(os.path.join(a.out_dir, f"labels_{name}.bin"))
    radii = [float(r) for r in a.halo_radii.split(",") if r.strip()]
    tm = time.perf_counter()
    met = compute_metrics(x, y, labels, halo_radii=radii, requested_clusters=C)
    metrics_s = time.perf_counter() - tm
    peak_report = peak
    if name.startswith("hsm_t") and "hsm_peak_working_set_mb" in info:
        peak_report = max(peak, float(info["hsm_peak_working_set_mb"]))
    row = {"method": name, "status": "ok", "time_s": time_s,
           "peak_ram_mb": peak_report, "worker_peak_ram_mb": peak,
           "metrics_s": metrics_s}
    row.update(met)
    row.update(info)
    with open(a.result_json, "w", encoding="utf-8") as f:
        json.dump(row, f, indent=1, default=_json_default)
    return 0


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    return str(o)


# ------------------------------------------------------------------------ outputs
BASE_COLS = ["method", "status", "tiles_non_empty", "size_min", "size_max", "size_mean",
             "size_cv", "min_over_mean", "max_over_mean", "sse", "rms_radius_m", "mean_dist_m",
             "mean_bbox_perimeter_m", "mean_bbox_area_m2", "mean_aspect_ratio"]
TAIL_COLS = ["time_s", "peak_ram_mb", "hsm_pass2_seeding_s", "hsm_pass3_refinement_s",
             "hsm_refine_iters_run", "hsm_peak_working_set_mb", "metrics_s", "error"]


def columns(rows, radii):
    halo = []
    for r in radii:
        halo += [f"halo_ratio_{radius_tag(r)}", f"halo_points_{radius_tag(r)}"]
    for r in radii:
        halo += [f"euc_halo_{radius_tag(r)}", f"euc_halo_points_{radius_tag(r)}"]
    cols = BASE_COLS + halo + TAIL_COLS
    extra = []
    for row in rows:
        for k in row:
            if k not in cols and k not in extra and k not in ("N", "requested_clusters", "hsm_cmd"):
                extra.append(k)
    return cols + extra


def fmt(v):
    if v is None:
        return ""
    if isinstance(v, float):
        if abs(v) >= 1e6:
            return f"{v:.4g}"
        return f"{v:.4f}".rstrip("0").rstrip(".") if abs(v) < 1000 else f"{v:.1f}"
    return str(v)


def write_outputs(rows, meta, out_dir, radii):
    cols = columns(rows, radii)
    with open(os.path.join(out_dir, "benchmark_results.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in cols})
    with open(os.path.join(out_dir, "benchmark_results.json"), "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "results": rows}, f, indent=1, default=_json_default)

    show = ["method", "tiles_non_empty", "size_min", "size_max", "size_cv", "min_over_mean",
            "max_over_mean", "rms_radius_m", "mean_dist_m", "mean_aspect_ratio", "median_aspect_ratio"] + \
           [f"halo_ratio_{radius_tag(r)}" for r in radii] + \
           [f"euc_halo_{radius_tag(r)}" for r in radii] + \
           ["time_s", "peak_ram_mb", "hsm_pass2_seeding_s", "hsm_pass3_refinement_s"]
    lines = ["# LiDAR tiling benchmark", "",
             f"- Dataset: `{meta['dataset_file']}`",
             f"- Points used: {meta['N_used']:,} of {meta['N_file']:,}"
             + (f" (deterministic subsample, seed {meta['seed']})" if meta["subsample"] else ""),
             f"- Target tiles C = {meta['clusters']}; halo radii (m): {', '.join(f'{r:g}' for r in radii)}",
             f"- Run: {meta['timestamp']} on {meta['host']} ({meta['platform']}), Python {meta['python']}",
             "- `chipper_alt_axis` is the PDAL filters.chipper logic re-implemented in NumPy (PDAL not installed); it splits the wider axis.",
             "- time_s = method wall time in an isolated process (HSM includes MazCluster.exe start-up, load and output).",
             "- peak_ram_mb = peak working set of that process (HSM: max of worker and MazCluster.exe peak).",
             "- halo_ratio = total neighbour points inside tiles' bounding boxes expanded by r, divided by N.",
             "- euc_halo = exact Euclidean boundary halo: sum over tiles of foreign points within distance r of the tile, divided by N.",
             "",
             "| " + " | ".join(show) + " |",
             "|" + "---|" * len(show)]
    for r in rows:
        if r.get("status") != "ok":
            lines.append("| " + r["method"] + " | FAILED: " + str(r.get("error", ""))[:200].replace("|", "/") + " |" + " |" * (len(show) - 2))
            continue
        lines.append("| " + " | ".join(fmt(r.get(c)) for c in show) + " |")
    with open(os.path.join(out_dir, "benchmark_summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return "\n".join(lines)


def make_plot(rows, meta, out_dir, radii):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ok = [r for r in rows if r.get("status") == "ok"]
    if not ok:
        return None
    r_pref = 5.0 if 5.0 in radii else radii[-1]
    hkey = f"halo_ratio_{radius_tag(r_pref)}"
    ekey = f"euc_halo_{radius_tag(r_pref)}"
    fig, axes = plt.subplots(1, 3, figsize=(19, 5.5))
    for ax, ykey, ylab in ((axes[0], hkey, f"Bounding-box halo duplication ratio ({radius_tag(r_pref)}, r = {r_pref:g} m)"),
                           (axes[1], ekey, f"Exact Euclidean boundary-halo ratio ({radius_tag(r_pref)}, r = {r_pref:g} m)"),
                           (axes[2], "rms_radius_m", "RMS radius to tile centroid (m)")):
        for r in ok:
            hsm = r["method"].startswith("hsm_")
            ax.scatter(r["size_cv"], r[ykey], s=70 if hsm else 50,
                       marker="*" if hsm else "o", zorder=3)
            ax.annotate(r["method"], (r["size_cv"], r[ykey]), textcoords="offset points",
                        xytext=(5, 4), fontsize=8)
        hsm_pts = sorted([r for r in ok if r["method"].startswith("hsm_")],
                         key=lambda r: int(r["method"][5:]))
        if len(hsm_pts) > 1:
            ax.plot([r["size_cv"] for r in hsm_pts], [r[ykey] for r in hsm_pts],
                    "--", lw=1, color="gray", zorder=2)
        ax.set_xlabel("Tile-size coefficient of variation (lower = more balanced)")
        ax.set_ylabel(ylab + "  (lower = better)")
        ax.grid(alpha=0.3)
        ax.margins(0.12)
    sub = f", subsample {meta['N_used']:,}" if meta["subsample"] else ""
    fig.suptitle(f"{os.path.basename(meta['dataset_file'])}: N = {meta['N_used']:,}{sub}, C = {meta['clusters']}")
    fig.tight_layout()
    p = os.path.join(out_dir, "tradeoff_plot.png")
    fig.savefig(p, dpi=150)
    plt.close(fig)
    return p


# --------------------------------------------------------------------------- main
def parse_args(argv=None):
    p = argparse.ArgumentParser(description="HSM-Cluster vs LiDAR tiling baselines")
    p.add_argument("--dataset", default="ia", help="ia | sf | path to a point .bin")
    p.add_argument("--clusters", type=int, default=100)
    p.add_argument("--hsm-iters", default="0,1,3,10")
    p.add_argument("--halo-radii", default="2,5")
    p.add_argument("--methods", default="all", help="all | comma list (hsm = all hsm_t<iters>)")
    p.add_argument("--subsample", type=int, default=0, help="0 = use all points")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--out-dir", default=None)
    p.add_argument("--hsm-exe", default=M.DEFAULT_HSM_EXE)
    p.add_argument("--save-labels", action="store_true")
    p.add_argument("--timeout", type=float, default=0, help="per-method timeout in s (0 = none)")
    # worker-only
    p.add_argument("--worker", default=None, help=argparse.SUPPRESS)
    p.add_argument("--points", default=None, help=argparse.SUPPRESS)
    p.add_argument("--result-json", default=None, help=argparse.SUPPRESS)
    p.add_argument("--work-dir", default=None, help=argparse.SUPPRESS)
    return p.parse_args(argv)


def main(argv=None):
    a = parse_args(argv)
    if a.worker:
        return worker(a)

    ds = resolve_dataset(a.dataset)
    if not os.path.isfile(ds):
        sys.exit(f"dataset not found: {ds}")
    stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = a.out_dir or os.path.join(HERE, "..", "results", f"bench_{os.path.splitext(os.path.basename(ds))[0]}_{stamp}")
    out_dir = os.path.abspath(out_dir)
    os.makedirs(out_dir, exist_ok=True)
    work_dir = os.path.join(out_dir, "_work")
    os.makedirs(work_dir, exist_ok=True)

    x, y = load_points(ds)
    n_file = int(x.size)
    xs, ys, idx = subsample_points(x, y, a.subsample, a.seed)
    if idx is None:
        points = os.path.abspath(ds)
    else:
        points = os.path.join(work_dir, f"subsample_{xs.size}_seed{a.seed}.bin")
        save_points(points, xs, ys)
    n_used = int(xs.size)
    del x, y, xs, ys

    radii = [float(r) for r in a.halo_radii.split(",") if r.strip()]
    names = method_list(a.methods, a.hsm_iters)
    meta = {"dataset_file": os.path.abspath(ds), "points_file_used": points, "N_file": n_file,
            "N_used": n_used, "subsample": idx is not None, "subsample_requested": a.subsample,
            "seed": a.seed, "clusters": a.clusters, "halo_radii_m": radii, "methods": names,
            "hsm_exe": a.hsm_exe, "timestamp": _dt.datetime.now().isoformat(timespec="seconds"),
            "host": platform.node(), "platform": platform.platform(), "python": platform.python_version()}
    print(f"Dataset {ds}: N={n_file:,}, using {n_used:,}; C={a.clusters}; methods: {', '.join(names)}", flush=True)

    rows = []
    for name in names:
        rj = os.path.join(work_dir, f"result_{name}.json")
        if os.path.exists(rj):
            os.remove(rj)
        cmd = [sys.executable, os.path.abspath(__file__), "--worker", name, "--points", points,
               "--clusters", str(a.clusters), "--seed", str(a.seed), "--halo-radii", a.halo_radii,
               "--result-json", rj, "--work-dir", work_dir, "--out-dir", out_dir, "--hsm-exe", a.hsm_exe]
        if a.save_labels:
            cmd.append("--save-labels")
        t0 = time.perf_counter()
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True,
                                  timeout=a.timeout if a.timeout > 0 else None)
            rc, err = proc.returncode, (proc.stderr or "") + (proc.stdout or "")
        except subprocess.TimeoutExpired:
            rc, err = -9, f"timeout after {a.timeout} s"
        if rc == 0 and os.path.isfile(rj):
            with open(rj, "r", encoding="utf-8") as f:
                row = json.load(f)
        else:
            row = {"method": name, "status": "failed", "error": err[-1500:]}
        rows.append(row)
        if row.get("status") == "ok":
            hk = f"halo_ratio_{radius_tag(5.0 if 5.0 in radii else radii[-1])}"
            ek = "euc_halo_" + hk[len("halo_ratio_"):]
            print(f"  {name:18s} tiles={row['tiles_non_empty']:5d}  cv={row['size_cv']:.4f}  "
                  f"max/mean={row['max_over_mean']:.3f}  rms={row['rms_radius_m']:.2f} m  "
                  f"{hk}={row[hk]:.4f}  {ek}={row.get(ek, float('nan')):.4f}  time={row['time_s']:.2f} s  peak={row['peak_ram_mb']:.0f} MB",
                  flush=True)
        else:
            print(f"  {name:18s} FAILED: {str(row.get('error'))[-300:]}", flush=True)

    table = write_outputs(rows, meta, out_dir, radii)
    try:
        plot = make_plot(rows, meta, out_dir, radii)
    except Exception as e:  # plot failure must not lose the tables
        plot = None
        print(f"plot failed: {e}")
    print()
    print(table)
    print(f"\nWrote results to {out_dir}" + (f" (plot: {os.path.basename(plot)})" if plot else ""))
    return 0 if all(r.get("status") == "ok" for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
