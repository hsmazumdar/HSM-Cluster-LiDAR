# LiDAR tiling benchmark

- Dataset: `I:\PaperSubmissions2026\Cluster\data\ia_western_10m.bin`
- Points used: 10,000,110 of 10,000,110
- Target tiles C = 100; halo radii (m): 2, 5
- Run: 2026-12-19T09:04:03 on DESKTOP-2HSKBJF (Windows-11-10.0.26300-SP0), Python 3.12.10
- `chipper_alt_axis` is the PDAL filters.chipper logic re-implemented in NumPy (PDAL not installed); it splits the wider axis.
- time_s = method wall time in an isolated process (HSM includes MazCluster.exe start-up, load and output).
- peak_ram_mb = peak working set of that process (HSM: max of worker and MazCluster.exe peak).
- halo_ratio = total neighbour points inside tiles' bounding boxes expanded by r, divided by N.
- euc_halo = exact Euclidean boundary halo: sum over tiles of foreign points within distance r of the tile, divided by N.

| method | tiles_non_empty | size_min | size_max | size_cv | min_over_mean | max_over_mean | rms_radius_m | mean_dist_m | mean_aspect_ratio | median_aspect_ratio | halo_ratio_r2m | halo_ratio_r5m | euc_halo_r2m | euc_halo_r5m | time_s | peak_ram_mb | hsm_pass2_seeding_s | hsm_pass3_refinement_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| hsm_t0 | 100 | 100001 | 100002 | 0 | 1 | 1 | 61.7762 | 55.8766 | 1.3545 | 1.341 | 0.7837 | 0.8912 | 0.0535 | 0.1433 | 102.0956 | 1356.4 | 100.155 | 0 |
| hsm_t1 | 100 | 71365 | 127164 | 0.1052 | 0.7136 | 1.2716 | 57.3359 | 52.8692 | 1.1426 | 1.1018 | 0.4102 | 0.5063 | 0.0477 | 0.1284 | 102.2861 | 1440.5 | 98.351 | 0.975 |
| hsm_t3 | 100 | 64385 | 135831 | 0.1317 | 0.6438 | 1.3583 | 56.8373 | 52.5029 | 1.134 | 1.1005 | 0.3842 | 0.4774 | 0.0458 | 0.1236 | 103.6979 | 1448.4 | 98.538 | 2.413 |
| hsm_t10 | 100 | 66232 | 135174 | 0.153 | 0.6623 | 1.3517 | 56.2878 | 52.0989 | 1.1344 | 1.1076 | 0.3504 | 0.4416 | 0.0449 | 0.121 | 107.0803 | 1367.2 | 98.324 | 6.837 |
| chipper_alt_axis | 100 | 100001 | 100002 | 0 | 1 | 1 | 63.962 | 58.2236 | 1.7748 | 1.7644 | 0.0672 | 0.1682 | 0.0618 | 0.1627 | 1.0861 | 257.4766 |  |  |
| kdtree_median | 100 | 100001 | 100002 | 0 | 1 | 1 | 63.962 | 58.2236 | 1.7748 | 1.7644 | 0.0672 | 0.1682 | 0.0618 | 0.1627 | 1.1554 | 257.5859 |  |  |
| hilbert_sfc | 100 | 100001 | 100002 | 0 | 1 | 1 | 71.8636 | 63.1988 | 2.239 | 1.9999 | 0.4634 | 0.5669 | 0.0687 | 0.1827 | 7.9648 | 905.9727 |  |  |
| morton_sfc | 100 | 100001 | 100002 | 0 | 1 | 1 | 149.8669 | 103.6991 | 3.2778 | 2.9999 | 1.7543 | 1.8982 | 0.077 | 0.2088 | 2.6822 | 638.9453 |  |  |
| quadtree | 232 | 62 | 96894 | 0.5237 | 0.0014 | 2.2479 | 42.9299 | 38.348 | 421.9893 | 1 | 0.0845 | 0.2185 | 0.075 | 0.2058 | 0.7709 | 486.4297 |  |  |
| minibatch_kmeans | 100 | 56497 | 156376 | 0.2335 | 0.565 | 1.5637 | 56.8333 | 52.5874 | 1.2143 | 1.1715 | 0.4286 | 0.5183 | 0.0447 | 0.1204 | 59.2889 | 549.2305 |  |  |
