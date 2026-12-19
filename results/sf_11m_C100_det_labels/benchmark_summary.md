# LiDAR tiling benchmark

- Dataset: `I:\PaperSubmissions2026\Cluster\data\sf_waterfront_11m.bin`
- Points used: 11,601,627 of 11,601,627
- Target tiles C = 100; halo radii (m): 2, 5
- Run: 2026-12-19T10:10:28 on DESKTOP-2HSKBJF (Windows-11-10.0.26300-SP0), Python 3.12.10
- `chipper_alt_axis` is the PDAL filters.chipper logic re-implemented in NumPy (PDAL not installed); it splits the wider axis.
- time_s = method wall time in an isolated process (HSM includes MazCluster.exe start-up, load and output).
- peak_ram_mb = peak working set of that process (HSM: max of worker and MazCluster.exe peak).
- halo_ratio = total neighbour points inside tiles' bounding boxes expanded by r, divided by N.
- euc_halo = exact Euclidean boundary halo: sum over tiles of foreign points within distance r of the tile, divided by N.

| method | tiles_non_empty | size_min | size_max | size_cv | min_over_mean | max_over_mean | rms_radius_m | mean_dist_m | mean_aspect_ratio | median_aspect_ratio | halo_ratio_r2m | halo_ratio_r5m | euc_halo_r2m | euc_halo_r5m | time_s | peak_ram_mb | hsm_pass2_seeding_s | hsm_pass3_refinement_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| chipper_alt_axis | 100 | 116016 | 116017 | 0 | 1 | 1 | 19.8974 | 17.717 | 1.8051 | 1.6562 | 0.2031 | 0.5421 | 0.1979 | 0.5269 | 1.251 | 294.4062 |  |  |
| hilbert_sfc | 100 | 116016 | 116017 | 0 | 1 | 1 | 22.8195 | 19.3891 | 1.5069 | 1.3334 | 0.7373 | 1.1264 | 0.2548 | 0.6454 | 9.1971 | 1046.8 |  |  |
| morton_sfc | 100 | 116016 | 116017 | 0 | 1 | 1 | 35.171 | 25.9583 | 1.6211 | 1.446 | 2.2548 | 2.7496 | 0.2666 | 0.6929 | 3.2072 | 736.793 |  |  |
| quadtree | 209 | 926 | 111655 | 0.3915 | 0.0167 | 2.0114 | 13.3658 | 11.9534 | 1.0077 | 1 | 0.286 | 0.7868 | 0.2769 | 0.7548 | 0.8562 | 559.8086 |  |  |
