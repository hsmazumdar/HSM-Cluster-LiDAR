# Downstream GPU LiDAR Tile Benchmark (San Francisco 11.6M, C = 100)

- **GPU:** NVIDIA GeForce RTX 5060 Ti (PyTorch 2.14.0+cu130, CUDA 13.0)
- **Halo radius:** 5.0 m exact Euclidean buffer
- **Workload:** Per-tile H2D transfer + GPU spatial-grid 3x3 neighbourhood 2D covariance, eigenvalue anisotropy, and local density across all core points

| Method | Tiles | Core Pts | Halo Pts | Halo Overhead (%) | Max Tile Total | Mean Tile Total | Max/Mean | Peak VRAM (MB) | H2D Total (MB) | Worst Tile (ms) | Mean Tile (ms) | Total GPU (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hsm_t0 | 100 | 11,601,627 | 6,216,173 | 53.58 | 241,315 | 178,178.0 | 1.354 | 35.56 | 135.94 | 10.189 | 2.298 | 0.230 |
| hsm_t1 | 100 | 11,601,627 | 5,547,171 | 47.81 | 246,976 | 171,488.0 | 1.440 | 39.12 | 130.84 | 21.017 | 2.581 | 0.258 |
| hsm_t3 | 100 | 11,601,627 | 5,350,602 | 46.12 | 259,257 | 169,522.3 | 1.529 | 41.78 | 129.34 | 18.313 | 2.737 | 0.274 |
| hsm_t10 | 100 | 11,601,627 | 5,144,192 | 44.34 | 275,361 | 167,458.2 | 1.644 | 46.08 | 127.76 | 21.181 | 3.334 | 0.333 |
| minibatch_kmeans | 100 | 11,601,627 | 4,856,302 | 41.86 | 420,876 | 164,579.3 | 2.557 | 77.57 | 125.56 | 55.998 | 2.677 | 0.268 |
| chipper_alt_axis | 100 | 11,601,627 | 6,112,376 | 52.69 | 224,550 | 177,140.0 | 1.268 | 34.11 | 135.15 | 9.541 | 2.346 | 0.235 |
| hilbert_sfc | 100 | 11,601,627 | 7,488,263 | 64.54 | 299,159 | 190,898.9 | 1.567 | 42.07 | 145.64 | 26.952 | 3.393 | 0.339 |
| morton_sfc | 100 | 11,601,627 | 8,039,073 | 69.29 | 284,388 | 196,407.0 | 1.448 | 40.30 | 149.85 | 17.048 | 3.286 | 0.329 |
| quadtree | 209 | 11,601,627 | 8,756,960 | 75.48 | 208,384 | 97,409.5 | 2.139 | 31.63 | 155.32 | 13.540 | 2.862 | 0.598 |
