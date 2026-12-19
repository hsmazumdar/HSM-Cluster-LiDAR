# Datasets

The benchmark point files are derived from public USGS 3DEP LiDAR served as Entwine Point Tiles (EPT)
on the AWS Open Data registry (`usgs-lidar-public`). No account is required.

| File (not in repo) | Description | N | Metadata |
|---|---|---:|---|
| `ia_western_10m.bin` | Western Iowa 2020, rural/agricultural | 10,000,110 | `datasets.json` (first entry) |
| `sf_waterfront_11m.bin` | San Francisco B23 waterfront, urban | 11,601,627 | `datasets.json` (second entry) |
| `ia_western_50m.bin` | Western Iowa 2020, 5 km x 2 km block | 51,480,356 | `ia_western_50m_meta.json` |

## How to rebuild

Double-click `04_Download_USGS_3DEP_Data.bat` (Iowa 10M + SF 11.6M) or
`04_Download_USGS_3DEP_Data.bat all` (also the 51.5M set), or run:

```
python -m pip install "laspy[lazrs]" pyproj numpy
python data\download_usgs_3dep.py --which pilots
python data\download_usgs_3dep.py --which 50m
```

`download_usgs_3dep.py` calls the original preparation scripts in this folder:

* `ept_extract.py <EPT dataset> <xmin,ymin,xmax,ymax in EPSG:3857>` walks the EPT hierarchy, downloads the
  overlapping `.laz` nodes, clips to the query box and saves `<dataset>_X3857.npy` / `_Y3857.npy`.
* `make_bins.py` reprojects the pilot points to the native CRS (EPSG:6343 for Iowa, EPSG:7131 for
  San Francisco), clips to the tile rectangle (2 cm tolerance), shifts to a local origin, writes the
  `.bin` files and regenerates `datasets.json`.
* `build_ia_50m.py` does the same for the 5 x 2 Western Iowa block in one streaming pass and writes
  `ia_western_50m_meta.json`. Optional: `--out-dir <folder>`.

All scripts resolve paths relative to their own folder.

## Binary format

Little-endian `int32 N`, then `float32[N]` X, then `float32[N]` Y (4 + 8N bytes), in metres.
