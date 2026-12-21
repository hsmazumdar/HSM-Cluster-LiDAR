# Reproducibility record

Repository for the *Computers & Geosciences* manuscript **HSM-Cluster: Capacity-Aware Spatial Partitioning of Massive Airborne LiDAR Point Clouds for Single-Workstation and GPU Terrain Analysis** (release v1.0.0).

## Software versions used

| Component | Version |
|---|---|
| OS for published benchmarks | Windows 11 (DESKTOP-2HSKBJF, 64 GB RAM) |
| Python | 3.12.10 (benchmarks on the office PC); 3.13.1 (Vivobook checks) |
| numpy | 2.5.5 |
| scipy | 1.18.1 |
| scikit-learn | 1.9.1 |
| matplotlib | 3.11.2 |
| laspy / lazrs (download only) | laspy 2.7.0 / lazrs 0.9.0 |
| pyproj (download only) | 3.8.0 |
| PyTorch (GPU pass) | 2.14.0+cu130, CUDA 13.0, NVIDIA GeForce RTX 5060 Ti |
| C# build | .NET Framework 4.8, Release x64 (Visual Studio 2022 MSBuild) |

The package versions for numpy/scipy/scikit-learn/matplotlib are those installed on the author's
Vivobook at packaging time (19 Dec 2026); the office-PC benchmark logs record Python 3.12.10.

## Datasets (public USGS 3DEP, AWS Open Data EPT mirror)

| File | Source EPT | Native CRS | Native bounds | Query bbox (EPSG:3857) | N |
|---|---|---|---|---|---:|
| `data/ia_western_10m.bin` | https://s3-us-west-2.amazonaws.com/usgs-lidar-public/IA_Western_1_2020/ept.json | EPSG:6343 | x 721000-723000, y 4782000-4783000 | -10718028.946887594, 5336033.915146254, -10715248.724681009, 5337496.188089816 | 10,000,110 |
| `data/sf_waterfront_11m.bin` | https://s3-us-west-2.amazonaws.com/usgs-lidar-public/CA_SanFrancisco_1_B23/ept.json | EPSG:7131 | x 53500-54000, y 28500-29000 | -13624120.682551133, 4549875.917979799, -13623488.31661987, 4550510.945280833 | 11,601,627 |
| `data/ia_western_50m.bin` | https://s3-us-west-2.amazonaws.com/usgs-lidar-public/IA_Western_1_2020/ept.json | EPSG:6343 | x 720000-725000, y 4781000-4783000 | -10719460.889693977, 5334551.10624948, -10712492.986246772, 5337560.700263931 | 51,480,356 |

Coordinates are reprojected from EPSG:3857 to the native CRS and shifted to a local origin, stored as
little-endian `int32 N` + `float32[N] X` + `float32[N] Y`.

Build commands (equivalent to `04_Download_USGS_3DEP_Data.bat`):

```
python data\download_usgs_3dep.py              # ia + sf
python data\download_usgs_3dep.py --which 50m  # 51.5M
```

## Seeds

* Seed 1: all "seed 1" runs (`ia_10m_C100`, `sf_11m_C100`, `ia_10m_C500`, `sf_11m_C500`, `ia_50m_C100`).
* Seeds 2 and 3: `*_seed2`, `*_seed3` folders (HSM variants and Mini-Batch K-Means).
* GPU pass labels: HSM t0/t1/t3/t10 and Mini-Batch K-Means from `sf_11m_C100_seed2` (seed 2);
  chipper, Hilbert, Morton, quadtree from `sf_11m_C100_det_labels` (seed 1).

## Benchmark commands (as run for the paper)

Run from the repository root. Replace `--out-dir results\...` by `reproduced_results\...` to keep the published tables.

```
python baselines\run_benchmark.py --dataset ia --clusters 100 --seed 1 --methods all --hsm-iters 0,1,3,10 --halo-radii 2,5 --out-dir results\ia_10m_C100
python baselines\run_benchmark.py --dataset sf --clusters 100 --seed 1 --methods all --hsm-iters 0,1,3,10 --halo-radii 2,5 --out-dir results\sf_11m_C100
python baselines\run_benchmark.py --dataset ia --clusters 100 --seed 2 --methods hsm,minibatch_kmeans --hsm-iters 0,1,3,10 --halo-radii 2,5 --out-dir results\ia_10m_C100_seed2
python baselines\run_benchmark.py --dataset ia --clusters 100 --seed 3 --methods hsm,minibatch_kmeans --hsm-iters 0,1,3,10 --halo-radii 2,5 --out-dir results\ia_10m_C100_seed3
python baselines\run_benchmark.py --dataset sf --clusters 100 --seed 2 --methods hsm,minibatch_kmeans --hsm-iters 0,1,3,10 --halo-radii 2,5 --save-labels --out-dir results\sf_11m_C100_seed2
python baselines\run_benchmark.py --dataset sf --clusters 100 --seed 3 --methods hsm,minibatch_kmeans --hsm-iters 0,1,3,10 --halo-radii 2,5 --out-dir results\sf_11m_C100_seed3
python baselines\run_benchmark.py --dataset sf --clusters 100 --seed 1 --methods chipper_alt_axis,hilbert_sfc,morton_sfc,quadtree --halo-radii 2,5 --save-labels --out-dir results\sf_11m_C100_det_labels
python baselines\run_benchmark.py --dataset ia --clusters 500 --seed 1 --methods all --hsm-iters 0,1,3,10 --halo-radii 2,5 --out-dir results\ia_10m_C500
python baselines\run_benchmark.py --dataset sf --clusters 500 --seed 1 --methods all --hsm-iters 0,1,3,10 --halo-radii 2,5 --out-dir results\sf_11m_C500
python baselines\run_benchmark.py --dataset data\ia_western_50m.bin --clusters 100 --seed 1 --methods all --hsm-iters 0,10 --halo-radii 2,5 --out-dir results\ia_50m_C100
python baselines\aggregate_seeds.py
python data\extract_sf_z.py
python baselines\run_regular_grid_all.py
python baselines\downstream_gpu_normals.py --repeats 10
python baselines\verify_seam_float64.py
```

HSM-Cluster is invoked by the driver as:

```
MazCluster.exe --input <points.bin> --clusters <C> --refine_iters <t> --seed <seed> --init_mode random --out_labels <labels.bin> --summary_json <summary.json>
```

## Determinism

`MazCluster.exe` honours `--seed` for file inputs (build of 19 Dec 2026), so repeated runs with the
same seed give identical labels. Chipper, k-d tree, Hilbert, Morton and quadtree are deterministic.
Mini-Batch K-Means depends on the seed.

## Units in the GPU benchmark

GPU memory and host-to-device transfer volumes are in MiB (2^20 bytes), matching Table 5 of the manuscript.
From v1.1.0 the GPU benchmark computes true 3D surface normals and plane-fit roughness on a global fixed
grid (cell size r/3 = 1.6667 m). Each partition and the untiled whole-cloud reference are timed for 10
synchronized runs after warm-up, and the median, IQR, minimum, maximum and standard deviation are saved in
`results/downstream_gpu_sf_11m/gpu_benchmark.csv` and .json. Each tile is bracketed by
`torch.cuda.synchronize()`; peak VRAM comes from `torch.cuda.max_memory_allocated()`.
The float64 seam check against the untiled reference is `baselines/verify_seam_float64.py`, which writes
`results/downstream_gpu_sf_11m/seam_verification_float64.json`. The regular-grid buffered tiling baseline
is produced by `baselines/run_regular_grid_all.py` (`results/regular_grid_summary.csv`).
