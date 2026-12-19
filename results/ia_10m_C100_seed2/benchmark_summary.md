# LiDAR tiling benchmark

- Dataset: `I:\PaperSubmissions2026\Cluster\data\ia_western_10m.bin`
- Points used: 10,000,110 of 10,000,110
- Target tiles C = 100; halo radii (m): 2, 5
- Run: 2026-12-19T09:33:01 on DESKTOP-2HSKBJF (Windows-11-10.0.26300-SP0), Python 3.12.10
- `chipper_alt_axis` is the PDAL filters.chipper logic re-implemented in NumPy (PDAL not installed); it splits the wider axis.
- time_s = method wall time in an isolated process (HSM includes MazCluster.exe start-up, load and output).
- peak_ram_mb = peak working set of that process (HSM: max of worker and MazCluster.exe peak).
- halo_ratio = total neighbour points inside tiles' bounding boxes expanded by r, divided by N.
- euc_halo = exact Euclidean boundary halo: sum over tiles of foreign points within distance r of the tile, divided by N.

| method | tiles_non_empty | size_min | size_max | size_cv | min_over_mean | max_over_mean | rms_radius_m | mean_dist_m | mean_aspect_ratio | median_aspect_ratio | halo_ratio_r2m | halo_ratio_r5m | euc_halo_r2m | euc_halo_r5m | time_s | peak_ram_mb | hsm_pass2_seeding_s | hsm_pass3_refinement_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| hsm_t0 | 100 | 100001 | 100002 | 0 | 1 | 1 | 61.6962 | 55.9128 | 1.3658 | 1.3949 | 0.7771 | 0.8873 | 0.0547 | 0.1461 | 101.3364 | 1237.5 | 98.44 | 0 |
| hsm_t1 | 100 | 69650 | 128824 | 0.1116 | 0.6965 | 1.2882 | 57.3422 | 52.9112 | 1.1189 | 1.0844 | 0.4489 | 0.5465 | 0.0471 | 0.1268 | 101.9365 | 1373.3 | 98.218 | 0.962 |
| hsm_t3 | 100 | 69723 | 141341 | 0.1338 | 0.6972 | 1.4134 | 56.7628 | 52.4728 | 1.12 | 1.0935 | 0.4156 | 0.5101 | 0.0459 | 0.1236 | 103.1372 | 1357.7 | 98.004 | 2.371 |
| hsm_t10 | 100 | 69538 | 143484 | 0.1436 | 0.6954 | 1.4348 | 56.2753 | 52.0585 | 1.1346 | 1.1039 | 0.3815 | 0.4735 | 0.045 | 0.1214 | 105.7785 | 1302.3 | 96.373 | 6.671 |
| minibatch_kmeans | 100 | 59591 | 162732 | 0.2303 | 0.5959 | 1.6273 | 56.3956 | 52.1721 | 1.2051 | 1.1499 | 0.4134 | 0.5029 | 0.0438 | 0.1182 | 56.775 | 549.332 |  |  |
