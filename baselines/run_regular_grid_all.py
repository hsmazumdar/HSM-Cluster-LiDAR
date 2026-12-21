"""run_regular_grid_all.py - Evaluate uniform regular-grid buffered tiling across all datasets."""
import csv
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

meta = json.loads((ROOT / "results" / "ia_10m_C100" / "benchmark_results.json").read_text(encoding="utf-8"))
radii = meta["meta"]["halo_radii_m"]
radii_str = ",".join(str(r) for r in radii)
print("Using halo_radii_m:", radii_str, flush=True)

configs = [
    ("ia_10m_C100", ROOT / "data" / "ia_western_10m.bin", 100),
    ("ia_10m_C500", ROOT / "data" / "ia_western_10m.bin", 500),
    ("sf_11m_C100", ROOT / "data" / "sf_waterfront_11m.bin", 100),
    ("sf_11m_C500", ROOT / "data" / "sf_waterfront_11m.bin", 500),
    ("ia_50m_C100", ROOT / "data" / "ia_western_50m.bin", 100),
]

summary = []
for tag, ds_path, C in configs:
    out_dir = ROOT / "results" / f"regular_grid_{tag}"
    res_json = out_dir / "benchmark_results.json"
    labels_bin = out_dir / "labels_regular_grid.bin"
    if res_json.is_file() and labels_bin.is_file():
        res = json.loads(res_json.read_text(encoding="utf-8"))
        if res.get("results") and res["results"][0].get("status") == "ok":
            row = res["results"][0]
            row["dataset_tag"] = tag
            row["requested_C"] = C
            summary.append(row)
            print(f"CACHED {tag}: tiles={row['tiles_non_empty']} time={row['time_s']:.3f}s", flush=True)
            continue

    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable,
        str(ROOT / "baselines" / "run_benchmark.py"),
        "--dataset", str(ds_path),
        "--clusters", str(C),
        "--methods", "regular_grid",
        "--halo-radii", radii_str,
        "--seed", "1",
        "--out-dir", str(out_dir),
        "--save-labels",
    ]
    print(f"\n>>> Running regular_grid on {tag} (C={C}) ...", flush=True)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        print("FAILED:", proc.stdout[-1000:], proc.stderr[-1000:], flush=True)
        sys.exit(proc.returncode)
    res = json.loads(res_json.read_text(encoding="utf-8"))
    row = res["results"][0]
    row["dataset_tag"] = tag
    row["requested_C"] = C
    summary.append(row)
    print(
        f"DONE {tag}: tiles={row['tiles_non_empty']} ({row.get('grid_nx')}x{row.get('grid_ny')}, empty={row.get('grid_empty_cells')}) | "
        f"time={row['time_s']:.3f}s | peak={row['peak_ram_mb']:.1f} MiB | "
        f"cv={row['size_cv']:.4f} | max/mean={row['max_over_mean']:.3f} | "
        f"min={row['size_min']} max={row['size_max']} | rms={row['rms_radius_m']:.2f} m | "
        f"euc_5m={row.get('euc_halo_5m', float('nan')):.4f}",
        flush=True,
    )

out_summary = ROOT / "results" / "regular_grid_summary.json"
out_summary.write_text(json.dumps(summary, indent=2), encoding="utf-8")

csv_path = ROOT / "results" / "regular_grid_summary.csv"
cols = [
    "dataset_tag", "requested_C", "tiles_non_empty", "grid_nx", "grid_ny", "grid_empty_cells",
    "grid_cell_w_m", "grid_cell_h_m", "time_s", "peak_ram_mb",
    "size_min", "size_max", "size_mean", "size_cv", "min_over_mean", "max_over_mean",
    "rms_radius_m", "mean_dist_m", "halo_ratio_5m", "euc_halo_5m", "euc_halo_points_5m"
]
with open(csv_path, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    w.writerows(summary)

print(f"\nSaved {out_summary} and {csv_path}", flush=True)



