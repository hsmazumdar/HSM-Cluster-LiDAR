# LiDAR tiling benchmark

- Dataset: `I:\PaperSubmissions2026\Cluster\data\ia_western_10m.bin`
- Points used: 10,000,110 of 10,000,110
- Target tiles C = 500; halo radii (m): 2, 5
- Run: 2026-12-21T09:01:12 on DESKTOP-2HSKBJF (Windows-11-10.0.26300-SP0), Python 3.12.10
- `chipper_alt_axis` is the PDAL filters.chipper logic re-implemented in NumPy (PDAL not installed); it splits the wider axis.
- time_s = method wall time in an isolated process (HSM includes MazCluster.exe start-up, load and output).
- peak_ram_mb = peak working set of that process (HSM: max of worker and MazCluster.exe peak).
- halo_ratio = total neighbour points inside tiles' bounding boxes expanded by r, divided by N.
- euc_halo = exact Euclidean boundary halo: sum over tiles of foreign points within distance r of the tile, divided by N.

| method | tiles_non_empty | size_min | size_max | size_cv | min_over_mean | max_over_mean | rms_radius_m | mean_dist_m | mean_aspect_ratio | median_aspect_ratio | halo_ratio_r2m | halo_ratio_r5m | euc_halo_r2m | euc_halo_r5m | time_s | peak_ram_mb | hsm_pass2_seeding_s | hsm_pass3_refinement_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| regular_grid | 512 | 11232 | 41226 | 0.4025 | 0.5751 | 2.1107 | 25.1135 | 23.4364 | 1.0001 | 1.0001 | 0.1215 | 0.3175 | 0.1089 | 0.3018 | 0.7342 | 724.9492 |  |  |
