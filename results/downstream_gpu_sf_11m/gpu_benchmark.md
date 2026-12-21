# Downstream 3D GPU LiDAR Surface-Normal & Roughness Benchmark (San Francisco 11.6M, C = 100)

- **GPU:** NVIDIA GeForce RTX 5060 Ti (PyTorch 2.14.0+cu130, CUDA 13.0)
- **Halo radius:** 5.0 m exact Euclidean buffer
- **Global fixed grid:** cell size h = r/3 = 1.6667 m (3x3 stencil = 5.0 x 5.0 m; max corner distance 4.714 m < 5.0 m)
- **Workload:** Per-tile H2D transfer of 3D (X, Y, Z) coordinates + GPU global-grid 3D 10-moment float64 covariance + torch.linalg.eigh 3D surface normals, plane-fit terrain roughness, surface variation, and local density across all 11,601,627 core points
- **Timing protocol:** 10 repeated synchronized runs per method after CUDA warm-up; median (IQR) reported

| Method | Tiles | Halo (%) | Max Tile+Halo | Max/Mean | Peak VRAM (MiB) | H2D (MiB) | Worst Tile Med (IQR) ms | Total GPU Med (IQR) s | Seam Cnt Err | Seam Max Normal Err (deg) | Seam Max Rough Err (m) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hsm_t0 | 100 | 53.58 | 241,315 | 1.35 | 1004.98 | 203.91 | 42.81 (0.66) | 2.797 (0.015) | 0 | 2.33e-02 | 5.96e-08 |
| hsm_t1 | 100 | 47.81 | 246,976 | 1.44 | 1263.34 | 196.25 | 54.66 (1.07) | 2.928 (0.038) | 0 | 2.32e-02 | 7.45e-09 |
| hsm_t3 | 100 | 46.12 | 259,257 | 1.53 | 1358.36 | 194.00 | 57.29 (1.27) | 2.820 (0.087) | 0 | 2.31e-02 | 7.45e-09 |
| hsm_t10 | 100 | 44.34 | 275,361 | 1.64 | 1566.99 | 191.64 | 65.21 (0.67) | 2.761 (0.003) | 0 | 2.34e-02 | 1.86e-09 |
| minibatch_kmeans | 100 | 41.86 | 420,876 | 2.56 | 2927.98 | 188.35 | 125.99 (3.75) | 2.919 (0.053) | 0 | 2.34e-02 | 5.96e-08 |
| regular_grid | 90 | 39.37 | 488,107 | 2.72 | 3175.09 | 185.04 | 136.19 (1.24) | 2.978 (0.027) | 0 | 2.33e-02 | 5.96e-08 |
| chipper_alt_axis | 100 | 52.69 | 224,550 | 1.27 | 1001.68 | 202.72 | 44.05 (0.31) | 2.802 (0.012) | 0 | 2.34e-02 | 1.86e-09 |
| hilbert_sfc | 100 | 64.54 | 299,159 | 1.57 | 1016.26 | 218.47 | 42.79 (0.33) | 2.780 (0.009) | 0 | 2.34e-02 | 7.45e-09 |
| morton_sfc | 100 | 69.29 | 284,388 | 1.45 | 1012.91 | 224.77 | 44.24 (0.74) | 2.818 (0.064) | 0 | 2.34e-02 | 7.45e-09 |
| quadtree | 209 | 75.48 | 208,384 | 2.14 | 961.69 | 232.99 | 40.68 (1.42) | 3.048 (0.069) | 0 | 2.34e-02 | 1.19e-07 |
| untiled_ref | 1 | 0.00 | 11,601,627 | 1.00 | 16282.23 | 132.77 | 2928.04 (24.61) | 2.928 (0.025) | 0 | 0.00e+00 | 0.00e+00 |
