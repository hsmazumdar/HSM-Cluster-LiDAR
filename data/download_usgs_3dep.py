#!/usr/bin/env python
r"""
download_usgs_3dep.py - rebuild the public USGS 3DEP benchmark point files.

Downloads the exact pilot areas from the public USGS 3DEP Entwine Point Tile (EPT)
mirror on AWS Open Data (no account or API key needed) and writes the compact
binary point files used by the benchmarks:

    ia  -> data/ia_western_10m.bin     Western Iowa, rural/agricultural, N = 10,000,110
    sf  -> data/sf_waterfront_11m.bin  San Francisco waterfront, urban,  N = 11,601,627
    50m -> data/ia_western_50m.bin     Western Iowa 5 km x 2 km block,   N = 51,480,356

Usage (from any folder):
    python data/download_usgs_3dep.py                 # ia + sf (about 150 MB download)
    python data/download_usgs_3dep.py --which ia
    python data/download_usgs_3dep.py --which 50m     # about 262 MB download
    python data/download_usgs_3dep.py --which all
    python data/download_usgs_3dep.py --force         # rebuild even if the .bin exists

This script simply calls the original preparation scripts that sit next to it:
    ept_extract.py + make_bins.py   (10M Iowa and 11.6M San Francisco)
    build_ia_50m.py                 (51.5M Western Iowa)
All paths are resolved relative to this file, so no drive letters are needed.
Requires: numpy, laspy[lazrs], pyproj.
"""
from __future__ import annotations

import argparse
import json
import os
import struct
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))

# EPT query bounding boxes (EPSG:3857) exactly as used for the published runs
IA_DS = "IA_Western_1_2020"
IA_BBOX = "-10718028.946887594,5336033.915146254,-10715248.724681009,5337496.188089816"
SF_DS = "CA_SanFrancisco_1_B23"
SF_BBOX = "-13624120.682551133,4549875.917979799,-13623488.31661987,4550510.945280833"

FILES = {
    "ia": ("ia_western_10m.bin", 10000110),
    "sf": ("sf_waterfront_11m.bin", 11601627),
    "50m": ("ia_western_50m.bin", 51480356),
}


def bin_n(path: str):
    """Return N stored in a point .bin, or None if missing/invalid."""
    try:
        with open(path, "rb") as f:
            (n,) = struct.unpack("<i", f.read(4))
        if os.path.getsize(path) >= 4 + 8 * n:
            return n
    except Exception:
        pass
    return None


def run(cmd):
    print("  >", " ".join(os.path.basename(c) if c.endswith(".py") else c for c in cmd), flush=True)
    rc = subprocess.run(cmd, cwd=HERE).returncode
    if rc != 0:
        sys.exit(f"command failed with exit code {rc}: {' '.join(cmd)}")


def check_deps():
    missing = []
    for mod in ("numpy", "laspy", "lazrs", "pyproj"):
        try:
            __import__(mod)
        except ImportError:
            missing.append(mod)
    if missing:
        sys.exit("Missing Python packages: " + ", ".join(missing) +
                 '\nInstall them with:  python -m pip install -r requirements.txt'
                 '\n(or: python -m pip install numpy "laspy[lazrs]" pyproj)')


def done(key: str, force: bool) -> bool:
    name, n_exp = FILES[key]
    p = os.path.join(HERE, name)
    n = bin_n(p)
    if n is not None and not force:
        tag = "OK" if n == n_exp else f"WARNING expected N={n_exp:,}"
        print(f"[{key}] {name} already present: N={n:,} ({tag}); use --force to rebuild", flush=True)
        return True
    return False


def report(key: str) -> bool:
    name, n_exp = FILES[key]
    n = bin_n(os.path.join(HERE, name))
    ok = n == n_exp
    print(f"[{key}] {name}: N={n if n is None else format(n, ',')} "
          f"(published N={n_exp:,}) -> {'MATCH' if ok else 'MISMATCH'}", flush=True)
    return ok


def main():
    ap = argparse.ArgumentParser(description="Download and build USGS 3DEP benchmark point files")
    ap.add_argument("--which", default="pilots", choices=["pilots", "ia", "sf", "50m", "all"],
                    help="pilots = ia + sf (default); all = ia + sf + 50m")
    ap.add_argument("--force", action="store_true", help="rebuild even if the .bin already exists")
    ap.add_argument("--keep-npy", action="store_true", help="keep intermediate *_3857.npy files")
    a = ap.parse_args()

    check_deps()
    want = {"pilots": ["ia", "sf"], "all": ["ia", "sf", "50m"]}.get(a.which, [a.which])
    t0 = time.time()
    ok = True

    pilots = [k for k in want if k in ("ia", "sf")]
    todo = [k for k in pilots if not done(k, a.force)]
    if todo:
        # ept_extract writes <dataset>_X3857.npy / _Y3857.npy; make_bins reads both datasets,
        # so extract both whenever either pilot file must be rebuilt.
        for k in pilots:
            ds, bb = (IA_DS, IA_BBOX) if k == "ia" else (SF_DS, SF_BBOX)
            npy_x = os.path.join(HERE, ds + "_X3857.npy")
            if k in todo or not os.path.isfile(npy_x):
                print(f"[{k}] downloading {ds} from the public USGS 3DEP AWS EPT mirror ...", flush=True)
                run([sys.executable, os.path.join(HERE, "ept_extract.py"), ds, bb])
        print("Building pilot .bin files (reprojection to native CRS, local origin) ...", flush=True)
        run([sys.executable, os.path.join(HERE, "make_bins.py")])
        if not a.keep_npy:
            for ds in (IA_DS, SF_DS):
                for ax in ("X", "Y"):
                    p = os.path.join(HERE, f"{ds}_{ax}3857.npy")
                    if os.path.isfile(p):
                        os.remove(p)
        for k in pilots:
            ok &= report(k)

    if "50m" in want and not done("50m", a.force):
        print("[50m] downloading Western Iowa 5 km x 2 km block ...", flush=True)
        cmd = [sys.executable, os.path.join(HERE, "build_ia_50m.py")]
        if a.force:
            # build_ia_50m.py skips when the .bin already exists; rebuild via a temp name is not
            # supported, so remove only when the user explicitly asked for --force.
            p = os.path.join(HERE, FILES["50m"][0])
            if os.path.isfile(p):
                os.remove(p)
        run(cmd)
        ok &= report("50m")

    print(f"Finished in {time.time() - t0:.1f} s", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
