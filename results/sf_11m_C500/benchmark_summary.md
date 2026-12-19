# LiDAR tiling benchmark

- Dataset: `I:\PaperSubmissions2026\Cluster\data\sf_waterfront_11m.bin`
- Points used: 11,601,627 of 11,601,627
- Target tiles C = 500; halo radii (m): 2, 5
- Run: 2026-12-19T10:48:38 on DESKTOP-2HSKBJF (Windows-11-10.0.26300-SP0), Python 3.12.10
- `chipper_alt_axis` is the PDAL filters.chipper logic re-implemented in NumPy (PDAL not installed); it splits the wider axis.
- time_s = method wall time in an isolated process (HSM includes MazCluster.exe start-up, load and output).
- peak_ram_mb = peak working set of that process (HSM: max of worker and MazCluster.exe peak).
- halo_ratio = total neighbour points inside tiles' bounding boxes expanded by r, divided by N.
- euc_halo = exact Euclidean boundary halo: sum over tiles of foreign points within distance r of the tile, divided by N.

| method | tiles_non_empty | size_min | size_max | size_cv | min_over_mean | max_over_mean | rms_radius_m | mean_dist_m | mean_aspect_ratio | median_aspect_ratio | halo_ratio_r2m | halo_ratio_r5m | euc_halo_r2m | euc_halo_r5m | time_s | peak_ram_mb | hsm_pass2_seeding_s | hsm_pass3_refinement_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| hsm_t0 | 500 | 23203 | 23204 | 0 | 1 | 1 | 8.7566 | 7.7602 | 1.3872 | 1.4147 | 1.3127 | 2.428 | 0.4971 | 1.3973 | 553.1143 | 1647.6 | 547.066 | 0 |
| hsm_t1 | 500 | 16903 | 31371 | 0.0815 | 0.7285 | 1.352 | 8.0749 | 7.3023 | 1.0926 | 1.0713 | 0.9775 | 2.0098 | 0.4427 | 1.2657 | 554.7863 | 1868.9 | 545.561 | 3.159 |
| hsm_t3 | 500 | 15687 | 34111 | 0.1036 | 0.6761 | 1.4701 | 8.0037 | 7.2535 | 1.0837 | 1.0665 | 0.9585 | 1.9828 | 0.4343 | 1.2436 | 555.7707 | 1659.5 | 542.112 | 7.74 |
| hsm_t10 | 500 | 12887 | 39961 | 0.1294 | 0.5554 | 1.7222 | 7.9117 | 7.1939 | 1.079 | 1.0612 | 0.9575 | 1.9737 | 0.4241 | 1.2153 | 569.5355 | 1648.0 | 538.684 | 24.928 |
| chipper_alt_axis | 500 | 23203 | 23204 | 0 | 1 | 1 | 8.5543 | 7.6345 | 1.4757 | 1.3712 | 0.4975 | 1.4281 | 0.4776 | 1.3496 | 1.4638 | 294.2656 |  |  |
| kdtree_median | 500 | 23203 | 23204 | 0 | 1 | 1 | 8.5543 | 7.6345 | 1.4757 | 1.3712 | 0.4975 | 1.4281 | 0.4776 | 1.3496 | 1.4771 | 294.332 |  |  |
| hilbert_sfc | 500 | 23203 | 23204 | 0 | 1 | 1 | 9.9689 | 8.4399 | 1.5117 | 1.4895 | 1.0756 | 2.1392 | 0.5984 | 1.5806 | 8.5378 | 1046.7 |  |  |
| morton_sfc | 500 | 23203 | 23204 | 0 | 1 | 1 | 20.0638 | 12.5226 | 1.7243 | 1.4966 | 2.8683 | 4.2365 | 0.6449 | 1.7825 | 3.0255 | 736.7461 |  |  |
| quadtree | 1000 | 28 | 23153 | 0.4258 | 0.0024 | 1.9957 | 6.0376 | 5.4524 | 1.0116 | 1.0001 | 0.7063 | 2.1375 | 0.67 | 1.982 | 0.9283 | 559.707 |  |  |
| minibatch_kmeans | 500 | 6360 | 60054 | 0.3086 | 0.2741 | 2.5882 | 7.8041 | 7.2192 | 1.1038 | 1.0752 | 1.0177 | 1.9951 | 0.4064 | 1.1542 | 66.2766 | 625.4141 |  |  |
