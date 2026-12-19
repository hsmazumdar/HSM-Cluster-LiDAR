import io
import json
import os
import struct
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import laspy
import numpy as np
from pyproj import CRS, Transformer

BASE_URL = "https://s3-us-west-2.amazonaws.com/usgs-lidar-public/"
DS = "IA_Western_1_2020"
EPSG = 6343
# 5x2 Western Iowa block (10 tiles: w7200..w7240 x n4781..n4782, 5 km x 2 km, ~50-52M pts)
RECT = (720000.0, 4781000.0, 725000.0, 4783000.0)
# Output folder = the folder containing this script (<repo>/data), independent of drive letters.
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
if "--out-dir" in sys.argv:
    OUT_DIR = os.path.abspath(sys.argv[sys.argv.index("--out-dir") + 1])
os.makedirs(OUT_DIR, exist_ok=True)
OUT_BIN = os.path.join(OUT_DIR, "ia_western_50m.bin")
OUT_META = os.path.join(OUT_DIR, "ia_western_50m_meta.json")


def http_get(url: str) -> bytes:
    for i in range(8):
        try:
            return urllib.request.urlopen(url, timeout=120).read()
        except Exception as e:
            if i == 7:
                raise RuntimeError(f"failed {url}: {e}") from e
            time.sleep(1 + i)
    raise RuntimeError(f"failed {url}")


def node_bounds(cb, key: str):
    d, x, y, z = map(int, key.split("-"))
    size = (cb[3] - cb[0]) / (2 ** d)
    return (
        cb[0] + x * size,
        cb[1] + y * size,
        cb[2] + z * size,
        cb[0] + (x + 1) * size,
        cb[1] + (y + 1) * size,
        cb[2] + (z + 1) * size,
    )


def overlaps(nb, q) -> bool:
    return not (nb[3] < q[0] or nb[0] > q[2] or nb[4] < q[1] or nb[1] > q[3])


def density_stats(x: np.ndarray, y: np.ndarray, cell: float) -> dict:
    x0, y0 = float(x.min()), float(y.min())
    nx = int(np.floor((float(x.max()) - x0) / cell)) + 1
    ny = int(np.floor((float(y.max()) - y0) / cell)) + 1
    ix = np.minimum(((x - x0) / cell).astype(np.int64), nx - 1)
    iy = np.minimum(((y - y0) / cell).astype(np.int64), ny - 1)
    H = np.zeros((ny, nx), dtype=np.int64)
    np.add.at(H, (iy, ix), 1)
    h = H.ravel().astype(np.float64)
    return dict(
        cell_m=cell,
        cells=int(h.size),
        mean=float(h.mean()),
        cv=float(h.std() / h.mean()),
        min=int(h.min()),
        max=int(h.max()),
        p05=float(np.percentile(h, 5)),
        p95=float(np.percentile(h, 95)),
        empty_cells=int((h == 0).sum()),
    )


def main():
    if os.path.exists(OUT_BIN) and os.path.getsize(OUT_BIN) > 100_000_000:
        print(f"Already exists: {OUT_BIN} ({os.path.getsize(OUT_BIN)} bytes)", flush=True)
        return

    xmin, ymin, xmax, ymax = RECT
    tr_to_3857 = Transformer.from_crs(EPSG, 3857, always_xy=True)
    corners = [tr_to_3857.transform(cx, cy) for cx in (xmin, xmax) for cy in (ymin, ymax)]
    pad = 20.0
    q3857 = [
        min(p[0] for p in corners) - pad,
        min(p[1] for p in corners) - pad,
        max(p[0] for p in corners) + pad,
        max(p[1] for p in corners) + pad,
    ]
    print(f"Query bbox EPSG:3857: {q3857}", flush=True)

    ept = json.loads(http_get(BASE_URL + DS + "/ept.json"))
    CB = ept["bounds"]
    nodes = []

    def walk(hkey: str):
        h = json.loads(http_get(BASE_URL + DS + "/ept-hierarchy/" + hkey + ".json"))
        for k, v in h.items():
            if not overlaps(node_bounds(CB, k), q3857):
                continue
            if v == -1:
                walk(k)
            elif v > 0:
                nodes.append((k, v))

    t0 = time.time()
    walk("0-0-0-0")
    print(
        f"{DS}: {len(nodes)} nodes, {sum(v for _, v in nodes):,} points in nodes, hierarchy {time.time()-t0:.1f}s",
        flush=True,
    )

    _tls = threading.local()
    eps = 0.02

    def get_tr():
        tr = getattr(_tls, "tr", None)
        if tr is None:
            tr = Transformer.from_crs(3857, EPSG, always_xy=True)
            _tls.tr = tr
        return tr

    def fetch_and_clip(kv):
        k, _ = kv
        data = http_get(BASE_URL + DS + "/ept-data/" + k + ".laz")
        las = laspy.read(io.BytesIO(data))
        X = np.asarray(las.x, dtype=np.float64)
        Y = np.asarray(las.y, dtype=np.float64)
        m3857 = (X >= q3857[0]) & (X <= q3857[2]) & (Y >= q3857[1]) & (Y <= q3857[3])
        if not np.any(m3857):
            return np.empty(0, dtype=np.float64), np.empty(0, dtype=np.float64), len(data)
        x, y = get_tr().transform(X[m3857], Y[m3857])
        m = (x >= xmin - eps) & (x < xmax + eps) & (y >= ymin - eps) & (y < ymax + eps)
        return x[m], y[m], len(data)

    t1 = time.time()
    xs, ys = [], []
    nbytes = 0
    done = 0
    with ThreadPoolExecutor(max_workers=10) as ex:
        for x, y, nb in ex.map(fetch_and_clip, nodes):
            if x.size:
                xs.append(x)
                ys.append(y)
            nbytes += nb
            done += 1
            if done % 200 == 0 or done == len(nodes):
                pts_so_far = sum(a.size for a in xs)
                print(
                    f"  progress {done}/{len(nodes)} nodes, {pts_so_far:,} pts, {nbytes/1e6:.1f} MB, {time.time()-t1:.1f}s",
                    flush=True,
                )

    x_all = np.concatenate(xs)
    y_all = np.concatenate(ys)
    del xs, ys
    N = int(x_all.size)
    ox, oy = float(x_all.min()), float(y_all.min())
    xl = x_all - ox
    yl = y_all - oy
    xf = xl.astype("<f4")
    yf = yl.astype("<f4")
    err = float(np.max(np.abs(xf.astype(np.float64) - xl)))

    tmp_bin = OUT_BIN + ".tmp"
    with open(tmp_bin, "wb") as f:
        f.write(struct.pack("<i", N))
        f.write(xf.tobytes())
        f.write(yf.tobytes())
    os.replace(tmp_bin, OUT_BIN)

    tiles = [
        f"USGS_LPC_IA_WesternIA_2020_D21_w{w}n{n}"
        for n in (4781, 4782)
        for w in (7200, 7210, 7220, 7230, 7240)
    ]
    info = dict(
        name="USGS 3DEP IA_WesternIA_2020_D21 / IA_Western_1_2020, 5x2 block w7200-w7240 x n4781-n4782",
        source_ept=BASE_URL + DS + "/ept.json",
        source_tiles=tiles,
        tile_bounds_native=dict(crs=f"EPSG:{EPSG}", xmin=xmin, ymin=ymin, xmax=xmax, ymax=ymax),
        ept_query_bbox_epsg3857=q3857,
        downloaded_mb=round(nbytes / 1e6, 1),
        N=N,
        output_crs=f"EPSG:{EPSG} ({CRS.from_epsg(EPSG).name}), shifted to local origin",
        origin_min_xy_native=[ox, oy],
        extent_m=[float(xl.max()), float(yl.max())],
        float32_max_rounding_error_m=err,
        file="ia_western_50m.bin",
        density_10m=density_stats(xl, yl, 10.0),
        density_25m=density_stats(xl, yl, 25.0),
        density_50m=density_stats(xl, yl, 50.0),
    )
    with open(OUT_META, "w") as f:
        json.dump(info, f, indent=2)
    print(f"Wrote {OUT_BIN}: N={N:,}, extent={info['extent_m']}, err={err:.2e} m, total {time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
