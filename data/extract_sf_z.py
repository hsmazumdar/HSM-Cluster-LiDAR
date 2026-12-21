
import io, json, time, urllib.request, pathlib
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import laspy
from pyproj import Transformer

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
BIN_PATH = DATA / "sf_waterfront_11m.bin"
OUT_Z = DATA / "sf_waterfront_11m_z.npy"

B = "https://s3-us-west-2.amazonaws.com/usgs-lidar-public/"
DS = "CA_SanFrancisco_1_B23"
Q = [-13624120.682551133, 4549875.917979799, -13623488.31661987, 4550510.945280833]
RECT = (53500.0, 28500.0, 54000.0, 29000.0)
EPSG = 7131

def get(u):
    for i in range(8):
        try:
            return urllib.request.urlopen(u, timeout=120).read()
        except Exception as e:
            if i == 7:
                raise
            time.sleep(1 + i)

def node_bounds(cb, key):
    d, x, y, z = map(int, key.split("-"))
    size = (cb[3] - cb[0]) / (2 ** d)
    return (cb[0] + x * size, cb[1] + y * size, cb[2] + z * size,
            cb[0] + (x + 1) * size, cb[1] + (y + 1) * size, cb[2] + (z + 1) * size)

def overlaps(nb, q):
    return not (nb[3] < q[0] or nb[0] > q[2] or nb[4] < q[1] or nb[1] > q[3])

t0 = time.time()
ept = json.loads(get(B + DS + "/ept.json"))
CB = ept["bounds"]
nodes = []
def walk(hkey):
    h = json.loads(get(B + DS + "/ept-hierarchy/" + hkey + ".json"))
    for k, v in h.items():
        if not overlaps(node_bounds(CB, k), Q):
            continue
        if v == -1:
            walk(k)
        elif v > 0:
            nodes.append((k, v))

walk("0-0-0-0")
print(f"Walked EPT: {len(nodes)} nodes, {sum(v for _, v in nodes):,} pts in {time.time()-t0:.1f}s", flush=True)

def rd(kv):
    k, _ = kv
    raw = get(B + DS + "/ept-data/" + k + ".laz")
    las = laspy.read(io.BytesIO(raw))
    x = np.asarray(las.x, dtype=np.float64)
    y = np.asarray(las.y, dtype=np.float64)
    z = np.asarray(las.z, dtype=np.float64)
    m = (x >= Q[0]) & (x <= Q[2]) & (y >= Q[1]) & (y <= Q[3])
    return x[m], y[m], z[m], len(raw)

t1 = time.time()
xs, ys, zs = [], [], []
nbytes = 0
with ThreadPoolExecutor(8) as ex:
    for x, y, z, nb in ex.map(rd, nodes):
        xs.append(x); ys.append(y); zs.append(z); nbytes += nb
X = np.concatenate(xs); Y = np.concatenate(ys); Z = np.concatenate(zs)
print(f"Downloaded {len(X):,} pts ({nbytes/1e6:.1f} MB) in {time.time()-t1:.1f}s", flush=True)

tr = Transformer.from_crs(3857, EPSG, always_xy=True)
x, y = tr.transform(X, Y)
xmin, ymin, xmax, ymax = RECT
eps = 0.02
m = (x >= xmin - eps) & (x < xmax + eps) & (y >= ymin - eps) & (y < ymax + eps)
x = x[m]; y = y[m]; z = Z[m]
ox, oy = float(x.min()), float(y.min())
xf = (x - ox).astype("<f4")
yf = (y - oy).astype("<f4")
zf = z.astype("<f4")

# Verify exact 1-to-1 match against sf_waterfront_11m.bin
n_bin = int(np.fromfile(BIN_PATH, dtype="<i4", count=1)[0])
xy_bin = np.fromfile(BIN_PATH, dtype="<f4", count=2 * n_bin, offset=4)
xb = xy_bin[:n_bin]; yb = xy_bin[n_bin:]
assert len(xf) == n_bin, f"Count mismatch: {len(xf)} vs {n_bin}"
dx = float(np.max(np.abs(xf - xb)))
dy = float(np.max(np.abs(yf - yb)))
print(f"Alignment check: N={n_bin:,}, max|dx|={dx}, max|dy|={dy}", flush=True)
assert dx == 0.0 and dy == 0.0, f"Order/coord mismatch: dx={dx}, dy={dy}"

np.save(OUT_Z, zf)
print(f"Saved {OUT_Z}: shape={zf.shape}, dtype={zf.dtype}, min={zf.min():.3f}m, max={zf.max():.3f}m, mean={zf.mean():.3f}m, std={zf.std():.3f}m", flush=True)

