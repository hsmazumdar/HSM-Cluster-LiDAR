# Reviewer guide

Thank you for reviewing our *Computers & Geosciences* submission:

> **HSM-Cluster: Capacity-Aware Spatial Partitioning of Massive Airborne LiDAR Point Clouds for Single-Workstation and GPU Terrain Analysis**

This repository contains the
HSM-Cluster source code (C#), the benchmark driver and baseline implementations (Python), the
dataset download scripts for public USGS 3DEP LiDAR, and all published result tables.

All launchers are Windows `.bat` files in the repository root. They can be **double-clicked in
File Explorer** (the window stays open at the end) or run from `cmd`/PowerShell. For unattended runs,
add `--no-pause` or `set NO_PAUSE=1`. Every path is resolved relative to the repository folder, so the
repository can live anywhere on disk.

## 1. Two-minute quick verification (no data download)

1. Double-click **`01_Check_Environment.bat`**.
   It reports the Python version and packages, CUDA availability, the prebuilt `MazCluster.exe`,
   available build tools, and runs `tools/verify_published_results.py`, which checks that every
   published CSV is present and that key numbers match those quoted in `README.md`.
   Expected last line: `ENVIRONMENT CHECK PASSED`.
2. Double-click **`02_Quick_Smoke_Test.bat`** (a few seconds).
   It runs
   * `baselines/test_euclidean_halo.py`: exact Euclidean and bounding-box halo counts against brute force (expected `ALL EXACT`);
   * `MazCluster.exe` twice on 20,000 synthetic points (C = 20, seed 1, `refine_iters = 0`): checks exactly equal tile sizes (CV = 0.000) and bit-identical labels between the two runs;
   * `baselines/run_benchmark.py` on a 20,000-point synthetic set with all methods.
   Expected last line: `SMOKE TEST PASSED`.

Requirements for this step: 64-bit Windows 10/11, Python 3.12 or 3.13 with
`python -m pip install -r requirements.txt`. The prebuilt `src\MazClusterLiDAR\MazCluster\bin\Release\MazCluster.exe`
(about 50 KB, .NET Framework 4.8, present on Windows 10/11) needs no Visual Studio.

## 2. Rebuild the C# binary from source (optional)

Double-click **`03_Build_CSharp_Release.bat`**. It finds MSBuild through `vswhere` or the standard
Visual Studio 2022/2019 folders and builds `src\MazClusterLiDAR\MazCluster\MazCluster.csproj`
(`Release|x64`). If MSBuild is missing it falls back to the .NET Framework 4.x compiler
`csc.exe`. It then runs a short self-check of the rebuilt executable.

## 3. Full USGS 3DEP reproduction (public AWS mirror, no account)

| Step | Launcher | What happens | Approximate time |
|---|---|---|---|
| 3a | `04_Download_USGS_3DEP_Data.bat` | Downloads Iowa 10.0M and San Francisco 11.6M from `usgs-lidar-public` EPT and writes `data\ia_western_10m.bin`, `data\sf_waterfront_11m.bin` | 5-15 min, depends on network |
| 3b | `04_Download_USGS_3DEP_Data.bat 50m` (or `... all`) | Builds `data\ia_western_50m.bin` (about 262 MB download) | about 6 min on our office PC |
| 3c | `05_Run_10M_Benchmarks.bat` | C = 100 seed 1 (both scenes, all methods), seeds 2 and 3 (HSM + Mini-Batch K-Means), C = 500 (both scenes), then multi-seed aggregation | roughly 2-3 h |
| | `05_Run_10M_Benchmarks.bat quick` | Only C = 100 seed 1 for both scenes | roughly 30-40 min |
| 3d | `06_Run_50M_Scaling.bat` | 51.5M Western Iowa, C = 100, all methods | roughly 30-40 min |
| 3e | `07_Run_GPU_Downstream.bat` | Regenerates the SF C = 100 label arrays (seed 2 HSM/K-Means and deterministic baselines) and runs the GPU pass | label regeneration about 15-20 min, GPU pass under 1 min |

Resource notes:

* **16 GB laptop:** sufficient for the 10M / 11.6M benchmarks (peak below 2 GB per method) and for the
  51.5M run (peak about 6.4 GB for HSM). Timings will differ from the 64 GB office workstation used for the paper.
* **64 GB workstation:** matches the hardware used for the published timings.
* **GPU step:** needs an NVIDIA GPU and a CUDA build of PyTorch (`pip install torch --index-url https://download.pytorch.org/whl/cu130`).
  Absolute milliseconds depend on the GPU; relative comparisons (VRAM spike, worst-tile latency) are the quantities of interest.
* Disk: allow about 1 GB for data and regenerated labels.

All reproduction outputs are written to **`reproduced_results\`**, so the published tables in `results\`
are never overwritten and can be compared side by side. Quality metrics (CV, max/mean, RMS radius, halo)
should reproduce closely; HSM and the deterministic baselines are seeded/deterministic. Wall-clock
times and peak RAM depend on hardware and system load.

## Headline claims in the revised manuscript

* At *t* = 10, HSM-Cluster has a 10.0–25.6% lower 5 m Euclidean boundary halo than Chipper-inspired
  recursive spatial bisection / KD-tree and a 23.1–48.5% lower halo than Hilbert, Morton and Quadtree
  tilers, across five dataset–granularity configurations.
* At *t* = 0 it gives exact tile capacity (CV = 0.000, max/mean = 1.000). Pass 3 refinement has no hard
  capacity cap; balance after refinement is empirical (max/mean <= 1.58 at C = 100, <= 1.72 at C = 500).
* GPU pass (RTX 5060 Ti, v1.1.0 true 3D surface normals and roughness, medians of 10 runs; memory in MiB):
  `hsm_t0` avoids the 2.91x peak VRAM (2927.98 vs 1004.98 MiB) and the 2.94x worst-tile latency
  (125.99 vs 42.81 ms) of Mini-Batch K-Means, and the 3.16x peak VRAM and 3.18x worst-tile latency of
  regular-grid buffered tiling (3175.09 MiB, 136.19 ms). `hsm_t10` has the lowest median total GPU time
  (2.761 s), and `hsm_t0` matches Chipper-inspired bisection (2.797 s vs 2.802 s). All tiled partitions
  match the untiled whole-cloud reference (float64 seam check).

`tools/verify_published_results.py` (run by `01_Check_Environment.bat`) checks the published tables
against these numbers.

## 4. Inspect the pre-computed results directly

| Paper item | File(s) in this repository |
|---|---|
| Multi-seed C = 100, seeds 1-3, Iowa 10M and SF 11.6M | `results/multi_seed_summary.csv`, `results/multi_seed_summary.md` |
| Iowa 10M, C = 100, seed 1 / 2 / 3 | `results/ia_10m_C100/`, `results/ia_10m_C100_seed2/`, `results/ia_10m_C100_seed3/` |
| SF 11.6M, C = 100, seed 1 / 2 / 3 | `results/sf_11m_C100/`, `results/sf_11m_C100_seed2/`, `results/sf_11m_C100_seed3/` |
| SF 11.6M, C = 100, deterministic baselines with saved labels (GPU inputs) | `results/sf_11m_C100_det_labels/` |
| Iowa 10M and SF 11.6M, C = 500 | `results/ia_10m_C500/`, `results/sf_11m_C500/` |
| Western Iowa 51.5M scaling, C = 100 | `results/ia_50m_C100/` |
| Downstream GPU 3D pass, SF 11.6M, C = 100, 5 m halo | `results/downstream_gpu_sf_11m/gpu_benchmark.csv`, `.md`, `.json`; float64 seam check `seam_verification_float64.json` |
| Regular-grid buffered tiling baseline | `results/regular_grid_summary.csv`, `results/regular_grid_<dataset>/` |

Each benchmark folder contains `benchmark_results.csv` (one row per method), `benchmark_results.json`
(same data plus run metadata), `benchmark_summary.md` (formatted table), `tradeoff_plot.png`, and
`_work/result_<method>.json` (per-method raw output).

Dataset provenance: `data/datasets.json` (Iowa 10M, SF 11.6M) and `data/ia_western_50m_meta.json`
(Western Iowa 51.5M).
