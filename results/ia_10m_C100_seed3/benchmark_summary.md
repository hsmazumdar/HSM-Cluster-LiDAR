# LiDAR tiling benchmark

- Dataset: `I:\PaperSubmissions2026\Cluster\data\ia_western_10m.bin`
- Points used: 10,000,110 of 10,000,110
- Target tiles C = 100; halo radii (m): 2, 5
- Run: 2026-12-19T09:41:26 on DESKTOP-2HSKBJF (Windows-11-10.0.26300-SP0), Python 3.12.10
- `chipper_alt_axis` is the PDAL filters.chipper logic re-implemented in NumPy (PDAL not installed); it splits the wider axis.
- time_s = method wall time in an isolated process (HSM includes MazCluster.exe start-up, load and output).
- peak_ram_mb = peak working set of that process (HSM: max of worker and MazCluster.exe peak).
- halo_ratio = total neighbour points inside tiles' bounding boxes expanded by r, divided by N.
- euc_halo = exact Euclidean boundary halo: sum over tiles of foreign points within distance r of the tile, divided by N.

| method | tiles_non_empty | size_min | size_max | size_cv | min_over_mean | max_over_mean | rms_radius_m | mean_dist_m | mean_aspect_ratio | median_aspect_ratio | halo_ratio_r2m | halo_ratio_r5m | euc_halo_r2m | euc_halo_r5m | time_s | peak_ram_mb | hsm_pass2_seeding_s | hsm_pass3_refinement_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| hsm_t0 | 100 | 100001 | 100002 | 0 | 1 | 1 | 61.7762 | 55.8766 | 1.3545 | 1.341 | 0.7837 | 0.8912 | 0.0535 | 0.1433 | 97.3218 | 1493.1 | 94.596 | 0 |
| hsm_t1 | 100 | 71365 | 127164 | 0.1052 | 0.7136 | 1.2716 | 57.3359 | 52.8692 | 1.1426 | 1.1018 | 0.4102 | 0.5063 | 0.0477 | 0.1284 | 98.3484 | 1359.0 | 94.605 | 1.019 |
| hsm_t3 | 100 | 64385 | 135831 | 0.1318 | 0.6438 | 1.3583 | 56.8373 | 52.5029 | 1.134 | 1.1005 | 0.3842 | 0.4774 | 0.0458 | 0.1237 | 99.6801 | 1333.5 | 94.629 | 2.321 |
| hsm_t10 | 100 | 66232 | 135174 | 0.153 | 0.6623 | 1.3517 | 56.2879 | 52.0989 | 1.1342 | 1.1069 | 0.3506 | 0.4418 | 0.0449 | 0.121 | 104.1203 | 1441.6 | 94.574 | 6.734 |
| minibatch_kmeans | 100 | 67299 | 151377 | 0.1967 | 0.673 | 1.5138 | 56.4319 | 52.2944 | 1.156 | 1.1074 | 0.4326 | 0.5224 | 0.0446 | 0.12 | 56.1216 | 549.4375 |  |  |
