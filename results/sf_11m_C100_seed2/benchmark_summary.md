# LiDAR tiling benchmark

- Dataset: `I:\PaperSubmissions2026\Cluster\data\sf_waterfront_11m.bin`
- Points used: 11,601,627 of 11,601,627
- Target tiles C = 100; halo radii (m): 2, 5
- Run: 2026-12-19T09:49:36 on DESKTOP-2HSKBJF (Windows-11-10.0.26300-SP0), Python 3.12.10
- `chipper_alt_axis` is the PDAL filters.chipper logic re-implemented in NumPy (PDAL not installed); it splits the wider axis.
- time_s = method wall time in an isolated process (HSM includes MazCluster.exe start-up, load and output).
- peak_ram_mb = peak working set of that process (HSM: max of worker and MazCluster.exe peak).
- halo_ratio = total neighbour points inside tiles' bounding boxes expanded by r, divided by N.
- euc_halo = exact Euclidean boundary halo: sum over tiles of foreign points within distance r of the tile, divided by N.

| method | tiles_non_empty | size_min | size_max | size_cv | min_over_mean | max_over_mean | rms_radius_m | mean_dist_m | mean_aspect_ratio | median_aspect_ratio | halo_ratio_r2m | halo_ratio_r5m | euc_halo_r2m | euc_halo_r5m | time_s | peak_ram_mb | hsm_pass2_seeding_s | hsm_pass3_refinement_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| hsm_t0 | 100 | 116016 | 116017 | 0 | 1 | 1 | 19.3937 | 17.3217 | 1.3141 | 1.2923 | 0.9328 | 1.3347 | 0.2021 | 0.5358 | 114.1968 | 1619.6 | 111.142 | 0 |
| hsm_t1 | 100 | 91345 | 147335 | 0.1035 | 0.7873 | 1.27 | 18.0109 | 16.369 | 1.1069 | 1.0904 | 0.6509 | 1.0198 | 0.1787 | 0.4781 | 115.5869 | 1539.9 | 111.238 | 1.203 |
| hsm_t3 | 100 | 85654 | 158711 | 0.1437 | 0.7383 | 1.368 | 17.7786 | 16.2118 | 1.1003 | 1.0803 | 0.6239 | 0.9885 | 0.1718 | 0.4612 | 116.9523 | 1568.7 | 111.222 | 2.714 |
| hsm_t10 | 100 | 71578 | 183243 | 0.1919 | 0.617 | 1.5795 | 17.5341 | 16.0734 | 1.0891 | 1.0688 | 0.6054 | 0.9637 | 0.1669 | 0.4434 | 122.1686 | 1622.5 | 111.321 | 7.801 |
| minibatch_kmeans | 100 | 52592 | 344483 | 0.375 | 0.4533 | 2.9693 | 17.5055 | 16.212 | 1.1272 | 1.1034 | 0.714 | 1.0685 | 0.1575 | 0.4186 | 71.5581 | 616.2422 |  |  |
