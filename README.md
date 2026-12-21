# HSM-Cluster: Capacity-Aware Spatial Partitioning of Massive Airborne LiDAR Point Clouds for Single-Workstation and GPU Terrain Analysis

Reproducibility repository for the manuscript

> **HSM-Cluster: Capacity-Aware Spatial Partitioning of Massive Airborne LiDAR Point Clouds for Single-Workstation and GPU Terrain Analysis**

submitted to ***Computers & Geosciences*** (Elsevier).

**Author:** Himanshu S. Mazumdar, Dharmsinh Desai University, Nadiad, Gujarat 387001, India. ORCID: [0000-0001-7561-8348](https://orcid.org/0000-0001-7561-8348)

## Problem

Survey-scale airborne LiDAR from the USGS 3D Elevation Program (3DEP) is routinely split into
spatial tiles before terrain and geomorphological analysis: local surface covariance, anisotropy,
surface normals, slope, roughness, ground classification and DEM generation. Neighbourhood
operations need a buffer (*halo*) of points from adjacent tiles, so every tile carries duplicated
halo points. A good tiling therefore needs two things at once:

* **balanced point counts**, so that memory, GPU batch size and worker load are bounded by the largest tile; and
* **compact tiles** with short boundaries, so that fewer halo points are duplicated.

Common partitioners trade one for the other. Chipper / median k-d tree splits and space-filling-curve
slices give equal counts but elongated tiles; Mini-Batch K-Means gives compact tiles but unbalanced
counts, which shows up as oversized tiles, VRAM spikes and straggler latency on the GPU.

**HSM-Cluster** (`MazCluster.exe`, C#) is the author's sequential-peeling spatial clustering method.
After loading the points (Pass 1), its two-stage core builds an exact-capacity partition by sequential
farthest-anchor peeling (Pass 2) and then applies at most *t* iterations of iteration-limited Lloyd-style
centroid-nearest-point refinement initialised from that exact-capacity partition (Pass 3). Pass 3 does not
enforce a hard capacity cap, so balance after refinement is empirical (max/mean at most 1.58 at C = 100 and
at most 1.72 at C = 500 in the experiments). The refinement budget *t* (`hsm_t0`, `hsm_t1`, `hsm_t3`,
`hsm_t10`) traces an empirical balance–halo trade-off curve: *t* = 0 keeps exact tile capacity
(CV = 0.000, max/mean = 1.000), while larger *t* gives more compact tiles. The intended use
is **tile once, process many**: the one-time partitioning cost is amortised over repeated
GPU-batched or multi-pass analyses of the same survey.

## Data

All data are public USGS 3DEP LiDAR from the AWS Open Data EPT mirror (no account needed).

| Key | Area | Character | Points N | Extent |
|---|---|---|---:|---|
| `ia` | Western Iowa 2020, tiles w7210n4782 + w7220n4782 | rural / agricultural, moderately uniform | 10,000,110 | 2.0 km x 1.0 km |
| `sf` | San Francisco B23, tile 05350285 | urban waterfront, strongly non-uniform | 11,601,627 | 0.5 km x 0.5 km |
| `50m` | Western Iowa 2020, 5 x 2 tile block | rural, scaling test | 51,480,356 | 5.0 km x 2.0 km |

The raw point files are not stored in this repository (80-412 MB each). `04_Download_USGS_3DEP_Data.bat`
rebuilds them from the public source; see [data/README.md](data/README.md).

## Key results

**Summary (as stated in the revised manuscript).** Across the five dataset–granularity configurations
(Iowa 10.0M, San Francisco 11.6M and Western Iowa 51.5M at C = 100; Iowa 10.0M and San Francisco 11.6M at
C = 500), `hsm_t10` has a 10.0–25.6% lower 5 m Euclidean boundary halo than Chipper-inspired recursive
spatial bisection / KD-tree and a 23.1–48.5% lower halo than Hilbert, Morton and Quadtree tilers, with
empirical max/mean <= 1.58 at C = 100 and <= 1.72 at C = 500. At *t* = 0, HSM-Cluster keeps exact balance and
cuts the 5 m halo by 11.4% versus Chipper-inspired bisection on Iowa at C = 100 and by 11.6–33.2% versus
Hilbert and Morton, but its halo slightly exceeds Chipper-inspired bisection on San Francisco (53.58% vs 52.69%)
and at C = 500. Partitioning is about 100x slower than bisection (598.1 s vs 5.9 s at 51.5M) and comparable to
Mini-Batch K-Means (598.1 s vs 588.5 s).

Metrics: **Size CV** = coefficient of variation of tile point counts; **Max/Mean** = largest tile / mean tile;
**RMS radius** = root-mean-square distance of points to their tile centroid (compactness, metres);
**Euc halo 5 m** = exact Euclidean boundary-halo overhead, the number of foreign points within 5 m of a tile,
summed over tiles and divided by N. Lower is better for all four.

### Multi-seed C = 100 (seeds 1, 2, 3; mean +/- sample std)

Source: [`results/multi_seed_summary.md`](results/multi_seed_summary.md)


#### Western Iowa 10.0M, C = 100

| Method | Seeds | Size CV | Max/Mean | RMS radius (m) | Euc halo r=2m | Euc halo r=5m | Time (s) | Peak RAM (MB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `hsm_t0` | 3 | 0.000 +/- 0.000 | 1.000 +/- 0.000 | 61.75 +/- 0.05 | 0.0539 +/- 0.0007 | 0.1442 +/- 0.0016 | 100.25 +/- 2.57 | 1362.3 +/- 127.9 |
| `hsm_t1` | 3 | 0.107 +/- 0.004 | 1.277 +/- 0.010 | 57.34 +/- 0.00 | 0.0475 +/- 0.0004 | 0.1279 +/- 0.0009 | 100.86 +/- 2.18 | 1390.9 +/- 43.5 |
| `hsm_t3` | 3 | 0.132 +/- 0.001 | 1.377 +/- 0.032 | 56.81 +/- 0.04 | 0.0459 +/- 0.0000 | 0.1236 +/- 0.0000 | 102.17 +/- 2.18 | 1379.9 +/- 60.6 |
| `hsm_t10` | 3 | 0.150 +/- 0.005 | 1.379 +/- 0.048 | 56.28 +/- 0.01 | 0.0449 +/- 0.0001 | 0.1211 +/- 0.0002 | 105.66 +/- 1.48 | 1370.4 +/- 69.7 |
| `minibatch_kmeans` | 3 | 0.220 +/- 0.020 | 1.568 +/- 0.057 | 56.55 +/- 0.24 | 0.0444 +/- 0.0005 | 0.1195 +/- 0.0012 | 57.40 +/- 1.67 | 549.3 +/- 0.1 |
| `chipper_alt_axis` | 1 | 0.000 | 1.000 | 63.96 | 0.0618 | 0.1627 | 1.09 | 257.5 |
| `kdtree_median` | 1 | 0.000 | 1.000 | 63.96 | 0.0618 | 0.1627 | 1.16 | 257.6 |
| `hilbert_sfc` | 1 | 0.000 | 1.000 | 71.86 | 0.0687 | 0.1827 | 7.96 | 906.0 |
| `morton_sfc` | 1 | 0.000 | 1.000 | 149.87 | 0.0770 | 0.2088 | 2.68 | 638.9 |
| `quadtree` | 1 | 0.524 | 2.248 | 42.93 | 0.0750 | 0.2058 | 0.77 | 486.4 |

#### San Francisco 11.6M, C = 100

| Method | Seeds | Size CV | Max/Mean | RMS radius (m) | Euc halo r=2m | Euc halo r=5m | Time (s) | Peak RAM (MB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `hsm_t0` | 3 | 0.000 +/- 0.000 | 1.000 +/- 0.000 | 19.39 +/- 0.00 | 0.2021 +/- 0.0000 | 0.5358 +/- 0.0000 | 115.56 +/- 2.31 | 1644.9 +/- 22.7 |
| `hsm_t1` | 3 | 0.104 +/- 0.000 | 1.270 +/- 0.000 | 18.01 +/- 0.00 | 0.1787 +/- 0.0000 | 0.4781 +/- 0.0000 | 116.90 +/- 2.31 | 1576.9 +/- 42.6 |
| `hsm_t3` | 3 | 0.144 +/- 0.000 | 1.368 +/- 0.000 | 17.78 +/- 0.00 | 0.1718 +/- 0.0000 | 0.4612 +/- 0.0000 | 118.30 +/- 2.21 | 1605.5 +/- 32.2 |
| `hsm_t10` | 3 | 0.192 +/- 0.000 | 1.580 +/- 0.001 | 17.53 +/- 0.00 | 0.1669 +/- 0.0000 | 0.4434 +/- 0.0000 | 124.36 +/- 2.16 | 1487.7 +/- 119.1 |
| `minibatch_kmeans` | 3 | 0.331 +/- 0.043 | 2.421 +/- 0.571 | 17.49 +/- 0.09 | 0.1600 +/- 0.0022 | 0.4254 +/- 0.0060 | 69.65 +/- 5.83 | 616.4 +/- 0.1 |
| `chipper_alt_axis` | 1 | 0.000 | 1.000 | 19.90 | 0.1979 | 0.5269 | 1.33 | 294.3 |
| `kdtree_median` | 1 | 0.000 | 1.000 | 19.90 | 0.1979 | 0.5269 | 1.33 | 294.2 |
| `hilbert_sfc` | 1 | 0.000 | 1.000 | 22.82 | 0.2548 | 0.6454 | 8.98 | 1046.6 |
| `morton_sfc` | 1 | 0.000 | 1.000 | 35.17 | 0.2666 | 0.6929 | 3.16 | 736.6 |
| `quadtree` | 1 | 0.392 | 2.011 | 13.37 | 0.2769 | 0.7548 | 0.83 | 559.9 |

### Tile granularity C = 500 (seed 1)

Sources: [`results/ia_10m_C500/benchmark_results.csv`](results/ia_10m_C500/benchmark_results.csv), [`results/sf_11m_C500/benchmark_results.csv`](results/sf_11m_C500/benchmark_results.csv)

**Western Iowa 10.0M, C = 500**

| Method | Tiles | Size CV | Max/Mean | RMS radius (m) | Euc halo 5 m | Time (s) | Peak RAM (MB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `hsm_t0` | 500 | 0.0000 | 1.000 | 27.73 | 0.3655 | 487.8 | 1,530 |
| `hsm_t1` | 500 | 0.0932 | 1.443 | 25.56 | 0.3217 | 487.3 | 1,504 |
| `hsm_t3` | 500 | 0.1231 | 1.568 | 25.35 | 0.3131 | 492.1 | 1,520 |
| `hsm_t10` | 500 | 0.1445 | 1.527 | 25.12 | 0.3057 | 496.6 | 1,518 |
| `chipper_alt_axis` | 500 | 0.0000 | 1.000 | 27.01 | 0.3633 | 1.3 | 258 |
| `kdtree_median` | 500 | 0.0000 | 1.000 | 27.01 | 0.3633 | 1.3 | 258 |
| `hilbert_sfc` | 500 | 0.0000 | 1.000 | 33.13 | 0.4503 | 7.4 | 906 |
| `morton_sfc` | 500 | 0.0000 | 1.000 | 73.40 | 0.5109 | 2.6 | 639 |
| `quadtree` | 1201 | 0.3966 | 2.360 | 18.54 | 0.5437 | 0.9 | 487 |
| `minibatch_kmeans` | 500 | 0.2203 | 1.774 | 25.09 | 0.3004 | 58.9 | 557 |

**San Francisco 11.6M, C = 500**

| Method | Tiles | Size CV | Max/Mean | RMS radius (m) | Euc halo 5 m | Time (s) | Peak RAM (MB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `hsm_t0` | 500 | 0.0000 | 1.000 | 8.76 | 1.3973 | 553.1 | 1,648 |
| `hsm_t1` | 500 | 0.0815 | 1.352 | 8.07 | 1.2657 | 554.8 | 1,869 |
| `hsm_t3` | 500 | 0.1036 | 1.470 | 8.00 | 1.2436 | 555.8 | 1,660 |
| `hsm_t10` | 500 | 0.1294 | 1.722 | 7.91 | 1.2153 | 569.5 | 1,648 |
| `chipper_alt_axis` | 500 | 0.0000 | 1.000 | 8.55 | 1.3496 | 1.5 | 294 |
| `kdtree_median` | 500 | 0.0000 | 1.000 | 8.55 | 1.3496 | 1.5 | 294 |
| `hilbert_sfc` | 500 | 0.0000 | 1.000 | 9.97 | 1.5806 | 8.5 | 1,047 |
| `morton_sfc` | 500 | 0.0000 | 1.000 | 20.06 | 1.7825 | 3.0 | 737 |
| `quadtree` | 1000 | 0.4258 | 1.996 | 6.04 | 1.9820 | 0.9 | 560 |
| `minibatch_kmeans` | 500 | 0.3086 | 2.588 | 7.80 | 1.1542 | 66.3 | 625 |

### 51.5M-point Western Iowa scaling (C = 100, seed 1)

Source: [`results/ia_50m_C100/benchmark_results.csv`](results/ia_50m_C100/benchmark_results.csv)

| Method | Tiles | Size CV | Max/Mean | RMS radius (m) | Euc halo 5 m | Time (s) | Peak RAM (GB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `hsm_t0` | 100 | 0.0000 | 1.000 | 139.55 | 0.0650 | 556.8 | 5.85 |
| `hsm_t10` | 100 | 0.1575 | 1.277 | 124.51 | 0.0501 | 598.1 | 6.22 |
| `chipper_alt_axis` | 100 | 0.0000 | 1.000 | 139.29 | 0.0613 | 5.9 | 1.18 |
| `kdtree_median` | 100 | 0.0000 | 1.000 | 139.29 | 0.0613 | 5.7 | 1.18 |
| `hilbert_sfc` | 100 | 0.0000 | 1.000 | 174.78 | 0.0877 | 40.2 | 4.44 |
| `morton_sfc` | 100 | 0.0000 | 1.000 | 362.57 | 0.0973 | 13.9 | 3.10 |
| `quadtree` | 248 | 0.5169 | 2.460 | 101.76 | 0.0949 | 4.0 | 2.33 |
| `minibatch_kmeans` | 100 | 0.1680 | 1.374 | 126.01 | 0.0508 | 588.5 | 2.24 |

At 51.5M points (C = 100) `hsm_t10` is better than `minibatch_kmeans` on balance (CV 0.1575 vs 0.1680), compactness
(124.51 m vs 126.01 m) and 5 m Euclidean halo (0.0501 vs 0.0508) at similar wall time (598 s vs 588 s), and
its 5 m halo is 18% lower than Chipper / k-d tree (0.0613) and 43% lower than Hilbert slicing (0.0877).

### Downstream GPU 3D surface-normal and roughness pass (San Francisco 11.6M, C = 100, 5 m halo, NVIDIA RTX 5060 Ti, v1.1.0)

Source: [`results/downstream_gpu_sf_11m/gpu_benchmark.md`](results/downstream_gpu_sf_11m/gpu_benchmark.md), [gpu_benchmark.csv](results/downstream_gpu_sf_11m/gpu_benchmark.csv), and the float64 seam check [seam_verification_float64.json](results/downstream_gpu_sf_11m/seam_verification_float64.json).

The v1.1.0 kernel uses the true 3D (X, Y, Z) coordinates. Neighborhoods are taken from one global fixed 2D grid with cell size h = r/3 = 1.6667 m, so the 3x3 stencil reaches at most 4.714 m, inside the exact 5 m Euclidean halo. Each partition and the untiled whole-cloud reference were timed for 10 synchronized runs after warm-up; the table gives medians (IQR).

| Method | Tiles | Halo (%) | Max tile+halo pts | Peak VRAM (MiB) | H2D total (MiB) | Worst tile (ms), median (IQR) | Total GPU (s), median (IQR) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `hsm_t0` | 100 | 53.58 | 241,315 | 1,004.98 | 203.91 | 42.81 (0.660) | 2.797 (0.015) |
| `hsm_t1` | 100 | 47.81 | 246,976 | 1,263.34 | 196.25 | 54.66 (1.066) | 2.928 (0.038) |
| `hsm_t3` | 100 | 46.12 | 259,257 | 1,358.36 | 194.00 | 57.29 (1.269) | 2.820 (0.087) |
| `hsm_t10` | 100 | 44.34 | 275,361 | 1,566.99 | 191.64 | 65.21 (0.671) | 2.761 (0.003) |
| `minibatch_kmeans` | 100 | 41.86 | 420,876 | 2,927.98 | 188.35 | 125.99 (3.749) | 2.919 (0.053) |
| `regular_grid` | 90 | 39.37 | 488,107 | 3,175.09 | 185.04 | 136.19 (1.242) | 2.978 (0.027) |
| `chipper_alt_axis` | 100 | 52.69 | 224,550 | 1,001.68 | 202.72 | 44.05 (0.313) | 2.802 (0.012) |
| `hilbert_sfc` | 100 | 64.54 | 299,159 | 1,016.26 | 218.47 | 42.79 (0.328) | 2.780 (0.009) |
| `morton_sfc` | 100 | 69.29 | 284,388 | 1,012.91 | 224.77 | 44.24 (0.742) | 2.818 (0.064) |
| `quadtree` | 209 | 75.48 | 208,384 | 961.69 | 232.99 | 40.68 (1.418) | 3.048 (0.069) |
| `untiled_ref` | 1 | 0.00 | 11,601,627 | 16,282.23 | 132.77 | 2928.04 (24.613) | 2.928 (0.025) |

Memory and transfer are in MiB (2^20 bytes). The regular-grid row is the buffered regular-grid tiling baseline (90 non-empty tiles of a 10x10 grid). `untiled_ref` is the whole cloud processed as one batch.

On this 3D kernel, `hsm_t0` avoids the 2.91x peak VRAM (2927.98 vs 1004.98 MiB) and the 2.94x worst-tile latency (125.99 vs 42.81 ms) of Mini-Batch K-Means. Regular-grid buffered tiling has the lowest 5 m halo (39.37%) but the most imbalanced tiles on this waterfront, so it has the highest peak VRAM (3175.09 MiB, 3.16x `hsm_t0`) and worst-tile latency (136.19 ms, 3.18x `hsm_t0`). `hsm_t10` has the lowest median total GPU time (2.761 s), 1.5% below Chipper-inspired bisection (2.802 s); `hsm_t0` (2.797 s) is within 0.2% of bisection. The untiled reference needs 16,282.23 MiB.

All ten tiled partitions reproduce the untiled whole-cloud normals and roughness at all 11,601,627 points: 0 neighborhood-count mismatches, maximum normal difference 2.6e-6 degrees, and maximum roughness difference 4.1e-10 m (float64). The seam columns of gpu_benchmark.md show about 0.023 degrees because those outputs were stored as float32; the float64 file is the authoritative seam result.

**Timing note.** Chipper / k-d tree tiling takes seconds, while HSM-Cluster takes minutes
(e.g. about 100 s vs 1 s on 10M points). HSM-Cluster is therefore positioned as a
*tile-once, process-many* partitioner for workflows that process the same tiles repeatedly, and at 51.5M points it matches
Mini-Batch K-Means in wall time while giving better balance.

## Quick start (Windows)

Double-click the launchers in this folder, in order, or run them from `cmd`:

| Launcher | What it does | Needs data? |
|---|---|---|
| `01_Check_Environment.bat` | Checks Python, packages, CUDA, `MazCluster.exe`, build tools; verifies the published result tables | no |
| `02_Quick_Smoke_Test.bat` | Halo-metric exactness test, `MazCluster.exe` on 20,000 synthetic points, mini benchmark | no |
| `03_Build_CSharp_Release.bat` | Rebuilds `MazCluster.exe` from source (optional) | no |
| `04_Download_USGS_3DEP_Data.bat` | Downloads and builds the USGS 3DEP `.bin` files (`all` adds the 51.5M set) | internet |
| `05_Run_10M_Benchmarks.bat` | Multi-seed C = 100 and C = 500 benchmarks (`quick` = seed 1 only) | yes |
| `06_Run_50M_Scaling.bat` | 51.5M Western Iowa scaling benchmark | yes (50m) |
| `07_Run_GPU_Downstream.bat` | Regenerates SF C = 100 labels and runs the GPU pass | yes + NVIDIA CUDA GPU |

Each launcher keeps its window open when double-clicked. For unattended runs add `--no-pause` or set `NO_PAUSE=1`.
Full reproduction writes to `reproduced_results\`, so the published tables in `results\` stay unchanged.

Step-by-step instructions for reviewers: [REVIEWER_GUIDE.md](REVIEWER_GUIDE.md).
Exact commands, seeds, URLs and versions: [REPRODUCIBILITY.md](REPRODUCIBILITY.md).

## Repository map

```
GitHub_mirror/
  01_...bat ... 07_...bat     one-click Windows launchers
  README.md                   this file
  REVIEWER_GUIDE.md           step-by-step guide for peer reviewers
  REPRODUCIBILITY.md          exact commands, seeds, data sources, versions
  LICENSE                     MIT License
  CITATION.cff                citation metadata
  requirements.txt            Python dependencies
  launchers/                  PowerShell scripts called by the .bat launchers
  src/MazClusterLiDAR/        C# source of HSM-Cluster + prebuilt bin/Release/MazCluster.exe
  baselines/                  Python benchmark driver, baseline tilings, metrics, GPU benchmark
  data/                       download/build scripts + dataset metadata (no large .bin files)
  results/                    published benchmark tables (CSV, JSON, MD) and trade-off plots
  tools/                      verify_published_results.py
```

## Hardware and software

* **Benchmarks (10M-51.5M):** Windows 11 workstation with 64 GB RAM (office PC); 51.5M run peak about 6.4 GB.
* **Quick checks:** any 64-bit Windows 10/11 PC with Python 3.12 or 3.13; a 16 GB laptop is sufficient for the 10M benchmarks.
* **GPU pass:** NVIDIA GeForce RTX 5060 Ti, PyTorch 2.14.0+cu130, CUDA 13.0.
* **Software:** .NET Framework 4.8 (C# build, Release x64); Python 3.12.10 / 3.13.1; numpy, scipy, scikit-learn, matplotlib; laspy[lazrs] and pyproj for download only; torch for the GPU pass only.

## License

MIT License, see [LICENSE](LICENSE). The USGS 3DEP LiDAR data are public-domain US Government data.

## Citation

See [CITATION.cff](CITATION.cff). Please cite the accompanying *Computers & Geosciences* article once published.
