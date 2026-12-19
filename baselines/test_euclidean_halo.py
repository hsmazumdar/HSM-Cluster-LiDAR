"""Exactness check for the halo metrics against brute force on small synthetic data.

Run:  python test_euclidean_halo.py
Checks, for several point distributions and tilings, that
  * euclidean_halo_counts (grid + per-tile cKDTree) equals a brute-force cKDTree over all points,
  * halo_counts (bbox sweep) equals a brute-force bounding-box count.
"""
import sys
import time

import numpy as np

from metrics import (_tile_index, euclidean_halo_counts, euclidean_halo_bruteforce,
                      halo_counts, halo_counts_bruteforce)
import methods as M


def check(name, x, y, labels, radii=(0.5, 2.0, 5.0, 20.0)):
    uniq, inv = _tile_index(labels)
    K = len(uniq)
    ok = True
    for r in radii:
        fast = euclidean_halo_counts(x, y, inv, K, r)
        bf = euclidean_halo_bruteforce(x, y, labels, r)
        ref = np.array([bf[int(k)] for k in uniq])
        same = np.array_equal(fast, ref)
        xmin = np.full(K, np.inf); xmax = np.full(K, -np.inf)
        ymin = np.full(K, np.inf); ymax = np.full(K, -np.inf)
        np.minimum.at(xmin, inv, x); np.maximum.at(xmax, inv, x)
        np.minimum.at(ymin, inv, y); np.maximum.at(ymax, inv, y)
        bfast = halo_counts(x, y, inv, K, xmin, xmax, ymin, ymax, r)
        bbf = halo_counts_bruteforce(x, y, labels, r)
        bref = np.array([bbf[int(k)] for k in uniq])
        bsame = np.array_equal(bfast, bref)
        ok &= same and bsame
        print(f"  {name:28s} r={r:5g}  euc fast={int(fast.sum()):7d} brute={int(ref.sum()):7d} "
              f"{'OK' if same else 'MISMATCH'} | bbox fast={int(bfast.sum()):7d} brute={int(bref.sum()):7d} "
              f"{'OK' if bsame else 'MISMATCH'}")
    return ok


def main():
    rng = np.random.default_rng(123)
    all_ok = True
    n = 2000
    cases = []
    # uniform
    x = rng.random(n) * 200; y = rng.random(n) * 100
    cases.append(("uniform", x, y))
    # clustered
    cx = rng.choice(200, 6)[rng.integers(0, 6, n)]; cy = rng.choice(100, 6)[rng.integers(0, 6, n)]
    cases.append(("clustered", np.clip(rng.normal(cx, 12), 0, 200), np.clip(rng.normal(cy, 12), 0, 100)))
    # grid with duplicates / ties exactly at distance r
    gx, gy = np.meshgrid(np.arange(50) * 2.0, np.arange(40) * 2.0)
    cases.append(("regular grid (ties at r)", gx.ravel() + 0.0, gy.ravel() + 0.0))
    # with duplicated coordinates
    xd = np.repeat(rng.random(n // 2) * 200, 2); yd = np.repeat(rng.random(n // 2) * 100, 2)
    cases.append(("duplicated points", xd, yd))

    for cname, x, y in cases:
        x = np.asarray(x, float); y = np.asarray(y, float)
        tilings = {
            "kdtree": M.kdtree_median(x, y, 10)[0],
            "hilbert": M.hilbert_sfc(x, y, 10)[0],
            "quadtree": M.quadtree(x, y, 10)[0],
            "kmeans": M.minibatch_kmeans(x, y, 10)[0],
            "random": rng.integers(0, 10, x.size),
            "random_noncontig": rng.integers(0, 10, x.size) * 7 - 3,
        }
        for tname, lab in tilings.items():
            all_ok &= check(f"{cname}/{tname}", x, y, np.asarray(lab))
    # single tile and two points edge cases
    all_ok &= check("single tile", np.array([0.0, 1, 2]), np.array([0.0, 1, 2]), np.zeros(3, int))
    print("ALL EXACT" if all_ok else "SOME MISMATCHES")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
