# LiDAR tiling benchmark

- Dataset: `I:\PaperSubmissions2026\Cluster\data\sf_waterfront_11m.bin`
- Points used: 11,601,627 of 11,601,627
- Target tiles C = 100; halo radii (m): 2, 5
- Run: 2026-12-19T10:00:00 on DESKTOP-2HSKBJF (Windows-11-10.0.26300-SP0), Python 3.12.10
- `chipper_alt_axis` is the PDAL filters.chipper logic re-implemented in NumPy (PDAL not installed); it splits the wider axis.
- time_s = method wall time in an isolated process (HSM includes MazCluster.exe start-up, load and output).
- peak_ram_mb = peak working set of that process (HSM: max of worker and MazCluster.exe peak).
- halo_ratio = total neighbour points inside tiles' bounding boxes expanded by r, divided by N.
- euc_halo = exact Euclidean boundary halo: sum over tiles of foreign points within distance r of the tile, divided by N.

| method | tiles_non_empty | size_min | size_max | size_cv | min_over_mean | max_over_mean | rms_radius_m | mean_dist_m | mean_aspect_ratio | median_aspect_ratio | halo_ratio_r2m | halo_ratio_r5m | euc_halo_r2m | euc_halo_r5m | time_s | peak_ram_mb | hsm_pass2_seeding_s | hsm_pass3_refinement_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| hsm_t0 | 100 | 116016 | 116017 | 0 | 1 | 1 | 19.3937 | 17.3217 | 1.3141 | 1.2923 | 0.9328 | 1.3347 | 0.2021 | 0.5358 | 114.2545 | 1663.4 | 111.215 | 0 |
| hsm_t1 | 100 | 91345 | 147335 | 0.1035 | 0.7873 | 1.27 | 18.0109 | 16.369 | 1.1069 | 1.0904 | 0.6509 | 1.0198 | 0.1787 | 0.4781 | 115.5383 | 1567.2 | 112.147 | 1.242 |
| hsm_t3 | 100 | 85654 | 158711 | 0.1438 | 0.7383 | 1.368 | 17.7786 | 16.2118 | 1.1003 | 1.0803 | 0.6238 | 0.9884 | 0.1718 | 0.4612 | 117.1024 | 1628.5 | 111.31 | 2.763 |
| hsm_t10 | 100 | 71771 | 183375 | 0.192 | 0.6186 | 1.5806 | 17.5341 | 16.0734 | 1.0891 | 1.0696 | 0.6053 | 0.9636 | 0.1669 | 0.4434 | 124.4285 | 1443.8 | 113.083 | 8.269 |
| minibatch_kmeans | 100 | 59225 | 212210 | 0.2895 | 0.5105 | 1.8291 | 17.3997 | 16.0741 | 1.1293 | 1.1026 | 0.6699 | 1.0227 | 0.1614 | 0.4275 | 74.2853 | 616.4609 |  |  |
