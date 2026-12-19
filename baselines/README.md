# LiDAR tiling baseline benchmark suite

Compares HSM-Cluster (MazCluster.exe) with standard 2-D tiling baselines on the
USGS 3DEP pilot point sets in `..\data`.

| File | Purpose |
|---|---|
| `io_utils.py` | Load/save the point `.bin` (`int32 N` + `float32[N] X` + `float32[N] Y`) and `labels.bin` (`int32[N]`); deterministic subsample; `ia` / `sf` aliases. |
| `metrics.py` | Count balance, compactness (true centroids, float64) and AABB halo duplication ratio at radii r (default 2 m and 5 m). Halo uses one sort by X plus `searchsorted` per tile. |
| `methods.py` | `hsm_t<t>` (MazCluster.exe), `chipper_alt_axis`, `kdtree_median`, `hilbert_sfc`, `morton_sfc`, `quadtree`, `minibatch_kmeans`. |
| `test_euclidean_halo.py` | Exactness check of both halo metrics against brute force on small synthetic data. |
| `run_benchmark.py` | CLI driver; each method runs in an isolated child process; writes CSV, JSON, Markdown table and `tradeoff_plot.png`. |

## Run

```powershell
cd <repo>\baselines
# quick check
python run_benchmark.py --dataset ia --subsample 200000 --clusters 100 --hsm-iters 0,1,3,10 --out-dir ..\results\verify_200k
# full pilots
python run_benchmark.py --dataset ia --clusters 100 --hsm-iters 0,1,3,10 --out-dir ..\results\ia_10m_C100
python run_benchmark.py --dataset sf --clusters 100 --hsm-iters 0,1,3,10 --out-dir ..\results\sf_11m_C100
```

Options: `--dataset ia|sf|<path>`, `--clusters C`, `--hsm-iters 0,1,3,10`, `--halo-radii 2,5`,
`--methods all|<comma list>` (`hsm` expands to the `--hsm-iters` variants), `--subsample N` (0 = all),
`--seed`, `--out-dir`, `--hsm-exe`, `--save-labels`, `--timeout` (seconds per method).

## Methods

* **hsm_t<t>**: Pass-2 equal-size seeding plus t Pass-3 refinement rounds (t = 0: seeding only).
  MazCluster.exe (rebuilt 19 Dec 2026) honours `--seed` for `--input` runs, so repeated
  runs with the same seed give bit-identical labels.
* **chipper_alt_axis**: PDAL `filters.chipper` logic re-implemented in NumPy (PDAL is not installed).
  PDAL chipper recursively splits along the *wider* axis; capacity = ceil(N / C) gives C chips.
  Because `kdtree_median` also splits the wider axis, the two usually give the same tiling.
* **kdtree_median**: widest-axis split into C//2 and C - C//2 tiles at index round(n * C_left / C).
* **hilbert_sfc**, **morton_sfc**: 20-bit per axis keys, sort, cut into C chunks of N//C or N//C + 1 points.
* **quadtree**: square cells with more than m = ceil(N / C) points split into 4; the leaf count is reported as `tiles_non_empty`.
* **minibatch_kmeans**: sklearn MiniBatchKMeans, batch 65536, n_init 3; no size control.

## Metrics

* Balance: `tiles_non_empty`, `size_min`, `size_max`, `size_mean`, `size_cv`, `min_over_mean`, `max_over_mean`.
* Compactness: `sse`, `rms_radius_m`, `mean_dist_m`, `mean_bbox_perimeter_m`, `mean_bbox_area_m2`, `mean_aspect_ratio`.
* Halo: for each tile, neighbour-tile points inside its bounding box expanded by r; `halo_ratio_r2m`,
  `halo_ratio_r5m` = sum over tiles / N (extra halo copies per point).
* Exact Euclidean boundary halo: `euc_halo_r2m`, `euc_halo_r5m` = (1/N) * sum over tiles k of the number of
  foreign points lying within Euclidean distance r of at least one point of tile k (plus `euc_halo_points_r*`,
  `euc_halo_max_tile_r*`, `euc_halo_s`). Computed exactly with a grid of cell size r and one cKDTree per tile
  restricted to boundary cells. Check it with `python test_euclidean_halo.py`.
* Cost: `time_s` (method wall time in the child process; HSM includes exe start-up, load and output),
  `peak_ram_mb` (peak working set; HSM: max of the worker and MazCluster.exe's own peak), plus
  `hsm_pass2_seeding_s`, `hsm_pass3_refinement_s`.
