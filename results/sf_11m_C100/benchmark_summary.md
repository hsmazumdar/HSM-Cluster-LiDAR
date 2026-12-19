# LiDAR tiling benchmark

- Dataset: `I:\PaperSubmissions2026\Cluster\data\sf_waterfront_11m.bin`
- Points used: 11,601,627 of 11,601,627
- Target tiles C = 100; halo radii (m): 2, 5
- Run: 2026-12-19T09:14:30 on DESKTOP-2HSKBJF (Windows-11-10.0.26300-SP0), Python 3.12.10
- `chipper_alt_axis` is the PDAL filters.chipper logic re-implemented in NumPy (PDAL not installed); it splits the wider axis.
- time_s = method wall time in an isolated process (HSM includes MazCluster.exe start-up, load and output).
- peak_ram_mb = peak working set of that process (HSM: max of worker and MazCluster.exe peak).
- halo_ratio = total neighbour points inside tiles' bounding boxes expanded by r, divided by N.
- euc_halo = exact Euclidean boundary halo: sum over tiles of foreign points within distance r of the tile, divided by N.

| method | tiles_non_empty | size_min | size_max | size_cv | min_over_mean | max_over_mean | rms_radius_m | mean_dist_m | mean_aspect_ratio | median_aspect_ratio | halo_ratio_r2m | halo_ratio_r5m | euc_halo_r2m | euc_halo_r5m | time_s | peak_ram_mb | hsm_pass2_seeding_s | hsm_pass3_refinement_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| hsm_t0 | 100 | 116016 | 116017 | 0 | 1 | 1 | 19.3937 | 17.3217 | 1.3141 | 1.2923 | 0.9328 | 1.3347 | 0.2021 | 0.5358 | 118.2336 | 1651.7 | 115.14 | 0 |
| hsm_t1 | 100 | 91345 | 147335 | 0.1035 | 0.7873 | 1.27 | 18.0109 | 16.369 | 1.1069 | 1.0904 | 0.6509 | 1.0198 | 0.1787 | 0.4781 | 119.5623 | 1623.5 | 115.159 | 1.235 |
| hsm_t3 | 100 | 85654 | 158711 | 0.1438 | 0.7383 | 1.368 | 17.7786 | 16.2118 | 1.1003 | 1.0803 | 0.6238 | 0.9884 | 0.1718 | 0.4612 | 120.8472 | 1619.4 | 114.846 | 2.842 |
| hsm_t10 | 100 | 71494 | 183243 | 0.1919 | 0.6162 | 1.5795 | 17.5341 | 16.0733 | 1.0892 | 1.0696 | 0.6052 | 0.9635 | 0.1669 | 0.4434 | 126.4801 | 1396.8 | 115.169 | 8.248 |
| chipper_alt_axis | 100 | 116016 | 116017 | 0 | 1 | 1 | 19.8974 | 17.717 | 1.8051 | 1.6562 | 0.2031 | 0.5421 | 0.1979 | 0.5269 | 1.326 | 294.2773 |  |  |
| kdtree_median | 100 | 116016 | 116017 | 0 | 1 | 1 | 19.8974 | 17.717 | 1.8051 | 1.6562 | 0.2031 | 0.5421 | 0.1979 | 0.5269 | 1.3301 | 294.1523 |  |  |
| hilbert_sfc | 100 | 116016 | 116017 | 0 | 1 | 1 | 22.8195 | 19.3891 | 1.5069 | 1.3334 | 0.7373 | 1.1264 | 0.2548 | 0.6454 | 8.9827 | 1046.6 |  |  |
| morton_sfc | 100 | 116016 | 116017 | 0 | 1 | 1 | 35.171 | 25.9583 | 1.6211 | 1.446 | 2.2548 | 2.7496 | 0.2666 | 0.6929 | 3.1627 | 736.6367 |  |  |
| quadtree | 209 | 926 | 111655 | 0.3915 | 0.0167 | 2.0114 | 13.3658 | 11.9534 | 1.0077 | 1 | 0.286 | 0.7868 | 0.2769 | 0.7548 | 0.8337 | 559.9219 |  |  |
| minibatch_kmeans | 100 | 60601 | 285962 | 0.3278 | 0.5223 | 2.4648 | 17.5798 | 16.2707 | 1.1069 | 1.0833 | 0.6887 | 1.0419 | 0.161 | 0.4301 | 63.0986 | 616.4219 |  |  |
