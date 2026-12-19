# LiDAR tiling benchmark

- Dataset: `I:\PaperSubmissions2026\Cluster\data\ia_western_10m.bin`
- Points used: 10,000,110 of 10,000,110
- Target tiles C = 500; halo radii (m): 2, 5
- Run: 2026-12-19T10:11:46 on DESKTOP-2HSKBJF (Windows-11-10.0.26300-SP0), Python 3.12.10
- `chipper_alt_axis` is the PDAL filters.chipper logic re-implemented in NumPy (PDAL not installed); it splits the wider axis.
- time_s = method wall time in an isolated process (HSM includes MazCluster.exe start-up, load and output).
- peak_ram_mb = peak working set of that process (HSM: max of worker and MazCluster.exe peak).
- halo_ratio = total neighbour points inside tiles' bounding boxes expanded by r, divided by N.
- euc_halo = exact Euclidean boundary halo: sum over tiles of foreign points within distance r of the tile, divided by N.

| method | tiles_non_empty | size_min | size_max | size_cv | min_over_mean | max_over_mean | rms_radius_m | mean_dist_m | mean_aspect_ratio | median_aspect_ratio | halo_ratio_r2m | halo_ratio_r5m | euc_halo_r2m | euc_halo_r5m | time_s | peak_ram_mb | hsm_pass2_seeding_s | hsm_pass3_refinement_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| hsm_t0 | 500 | 20000 | 20001 | 0 | 1 | 1 | 27.7313 | 24.9852 | 1.4152 | 1.4442 | 0.8889 | 1.1694 | 0.1343 | 0.3655 | 487.8321 | 1529.5 | 481.873 | 0 |
| hsm_t1 | 500 | 13384 | 28858 | 0.0932 | 0.6692 | 1.4429 | 25.5618 | 23.4968 | 1.1047 | 1.0733 | 0.5169 | 0.7664 | 0.1168 | 0.3217 | 487.2563 | 1504.3 | 479.319 | 2.523 |
| hsm_t3 | 500 | 10499 | 31354 | 0.1231 | 0.5249 | 1.5677 | 25.3542 | 23.3392 | 1.1101 | 1.078 | 0.5001 | 0.7428 | 0.1138 | 0.3131 | 492.0654 | 1520.1 | 479.768 | 6.819 |
| hsm_t10 | 500 | 12339 | 30533 | 0.1445 | 0.6169 | 1.5266 | 25.1245 | 23.1557 | 1.1248 | 1.0876 | 0.4917 | 0.7289 | 0.1111 | 0.3057 | 496.6078 | 1518.4 | 469.941 | 21.332 |
| chipper_alt_axis | 500 | 20000 | 20001 | 0 | 1 | 1 | 27.008 | 24.6125 | 1.5006 | 1.3903 | 0.1483 | 0.3808 | 0.1351 | 0.3633 | 1.2932 | 257.7734 |  |  |
| kdtree_median | 500 | 20000 | 20001 | 0 | 1 | 1 | 27.008 | 24.6125 | 1.5006 | 1.3903 | 0.1483 | 0.3808 | 0.1351 | 0.3633 | 1.3071 | 257.6953 |  |  |
| hilbert_sfc | 500 | 20000 | 20001 | 0 | 1 | 1 | 33.1306 | 28.8695 | 2.2401 | 2 | 0.6189 | 0.8888 | 0.1694 | 0.4503 | 7.4113 | 906.1719 |  |  |
| morton_sfc | 500 | 20000 | 20001 | 0 | 1 | 1 | 73.4023 | 47.7173 | 3.3062 | 2.6674 | 2.1297 | 2.5125 | 0.1861 | 0.5109 | 2.5812 | 639.0508 |  |  |
| quadtree | 1201 | 62 | 19652 | 0.3966 | 0.0074 | 2.3602 | 18.5351 | 16.3054 | 82.324 | 1.0002 | 0.2149 | 0.5824 | 0.1917 | 0.5437 | 0.8883 | 486.6328 |  |  |
| minibatch_kmeans | 500 | 11008 | 35489 | 0.2203 | 0.5504 | 1.7744 | 25.0917 | 23.1939 | 1.1548 | 1.1194 | 0.5368 | 0.7712 | 0.1093 | 0.3004 | 58.9294 | 556.5078 |  |  |
