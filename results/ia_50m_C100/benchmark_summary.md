# LiDAR tiling benchmark

- Dataset: `I:\PaperSubmissions2026\Cluster\data\ia_western_50m.bin`
- Points used: 51,480,356 of 51,480,356
- Target tiles C = 100; halo radii (m): 2, 5
- Run: 2026-12-19T11:39:25 on DESKTOP-2HSKBJF (Windows-11-10.0.26300-SP0), Python 3.12.10
- `chipper_alt_axis` is the PDAL filters.chipper logic re-implemented in NumPy (PDAL not installed); it splits the wider axis.
- time_s = method wall time in an isolated process (HSM includes MazCluster.exe start-up, load and output).
- peak_ram_mb = peak working set of that process (HSM: max of worker and MazCluster.exe peak).
- halo_ratio = total neighbour points inside tiles' bounding boxes expanded by r, divided by N.
- euc_halo = exact Euclidean boundary halo: sum over tiles of foreign points within distance r of the tile, divided by N.

| method | tiles_non_empty | size_min | size_max | size_cv | min_over_mean | max_over_mean | rms_radius_m | mean_dist_m | mean_aspect_ratio | median_aspect_ratio | halo_ratio_r2m | halo_ratio_r5m | euc_halo_r2m | euc_halo_r5m | time_s | peak_ram_mb | hsm_pass2_seeding_s | hsm_pass3_refinement_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| hsm_t0 | 100 | 514803 | 514804 | 0 | 1 | 1 | 139.551 | 126.9733 | 1.3855 | 1.4187 | 0.7825 | 0.8315 | 0.0246 | 0.065 | 556.8318 | 5993.8 | 546.172 | 0 |
| hsm_t10 | 100 | 355152 | 657175 | 0.1575 | 0.6899 | 1.2766 | 124.5108 | 115.6978 | 1.1399 | 1.1128 | 0.2781 | 0.3143 | 0.0187 | 0.0501 | 598.0778 | 6369.8 | 551.352 | 36.098 |
| chipper_alt_axis | 100 | 514803 | 514804 | 0 | 1 | 1 | 139.2898 | 127.4857 | 1.741 | 1.5766 | 0.0251 | 0.0632 | 0.023 | 0.0613 | 5.9132 | 1207.1 |  |  |
| kdtree_median | 100 | 514803 | 514804 | 0 | 1 | 1 | 139.2898 | 127.4857 | 1.741 | 1.5766 | 0.0251 | 0.0632 | 0.023 | 0.0613 | 5.6975 | 1207.0 |  |  |
| hilbert_sfc | 100 | 514803 | 514804 | 0 | 1 | 1 | 174.7817 | 152.228 | 2.6262 | 2.5 | 0.5301 | 0.5777 | 0.033 | 0.0877 | 40.2067 | 4545.4 |  |  |
| morton_sfc | 100 | 514803 | 514804 | 0 | 1 | 1 | 362.5711 | 252.6241 | 3.8276 | 3.3333 | 1.7067 | 1.7758 | 0.0363 | 0.0973 | 13.9097 | 3170.7 |  |  |
| quadtree | 248 | 75973 | 510632 | 0.5169 | 0.366 | 2.4599 | 101.7584 | 87.7833 | 1.129 | 1 | 0.0388 | 0.0984 | 0.0354 | 0.0949 | 3.9518 | 2385.3 |  |  |
| minibatch_kmeans | 100 | 327290 | 707578 | 0.168 | 0.6358 | 1.3745 | 126.0102 | 116.6073 | 1.2008 | 1.1752 | 0.3183 | 0.3555 | 0.019 | 0.0508 | 588.4875 | 2289.9 |  |  |
