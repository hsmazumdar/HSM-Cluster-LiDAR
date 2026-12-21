"""Seam verification in float64: tiled partitions vs untiled whole-cloud reference."""
import sys, json, math, csv
from pathlib import Path
import numpy as np, torch
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "baselines"))
import downstream_gpu_normals as D
from io_utils import load_labels, load_points

dev = torch.device("cuda:0")
x, y = load_points(str(ROOT / "data" / "sf_waterfront_11m.bin"))
z = np.load(ROOT / "data" / "sf_waterfront_11m_z.npy").astype(np.float32)
n = x.size
xyz = np.ascontiguousarray(np.column_stack((x, y, z)), dtype=np.float32)
radius = 5.0; h = radius / 3.0
origin = (float(x.min()), float(y.min()), float(z.min()))
stride = int(math.floor((float(y.max()) - origin[1]) / h)) + 3

outs = {}
orig = D.run_tile_gpu_kernel_3d
def run64(tile, nc, ret):
    # replicate kernel but capture float64 outputs by monkeypatching .cpu() path: recompute via wrapper
    return orig(tile, n_core=nc, cell_size=h, global_origin_xyz=origin, global_stride=stride, device=dev, return_outputs=ret)

# Patch: capture float64 by hooking Tensor.cpu for (n,3) normal tensors is fragile; instead re-run kernel math here.
@torch.no_grad()
def kernel64(tile_xyz, n_core):
    pts = torch.from_numpy(tile_xyz).to(dev)
    ox, oy, oz = origin
    rx = pts[:, 0].double() - ox; ry = pts[:, 1].double() - oy; rz = pts[:, 2].double() - oz
    gx = torch.floor(rx / h).long(); gy = torch.floor(ry / h).long()
    cell = (gx + 1) * stride + (gy + 1)
    sc, perm = torch.sort(cell)
    rxs, rys, rzs = rx[perm], ry[perm], rz[perm]
    uc, inv = torch.unique_consecutive(sc, return_inverse=True)
    ncell = uc.numel()
    pm = torch.stack((torch.ones_like(rxs), rxs, rys, rzs, rxs*rxs, rxs*rys, rxs*rzs, rys*rys, rys*rzs, rzs*rzs), 1)
    cm = torch.zeros((ncell, 10), device=dev, dtype=torch.float64); cm.index_add_(0, inv, pm)
    cc = cell[:n_core]; nb = torch.zeros((n_core, 10), device=dev, dtype=torch.float64)
    for dx, dy in D._OFFSETS:
        q = cc + (dx * stride + dy)
        idx = torch.searchsorted(uc, q).clamp_(max=ncell - 1)
        hit = uc[idx] == q
        nb.add_(cm[idx] * hit.unsqueeze(1))
    cnt = nb[:, 0].clamp(min=1.0)
    mx, my, mz = nb[:, 1]/cnt, nb[:, 2]/cnt, nb[:, 3]/cnt
    cxx = (nb[:, 4]/cnt - mx*mx).clamp(min=0); cxy = nb[:, 5]/cnt - mx*my; cxz = nb[:, 6]/cnt - mx*mz
    cyy = (nb[:, 7]/cnt - my*my).clamp(min=0); cyz = nb[:, 8]/cnt - my*mz; czz = (nb[:, 9]/cnt - mz*mz).clamp(min=0)
    Nrm = torch.empty((n_core, 3), dtype=torch.float64); Rgh = torch.empty(n_core, dtype=torch.float64)
    for s0 in range(0, n_core, 1_500_000):
        s1 = min(s0 + 1_500_000, n_core); m = s1 - s0
        cov = torch.empty((m, 3, 3), device=dev, dtype=torch.float64)
        cov[:,0,0]=cxx[s0:s1]; cov[:,0,1]=cxy[s0:s1]; cov[:,0,2]=cxz[s0:s1]
        cov[:,1,0]=cxy[s0:s1]; cov[:,1,1]=cyy[s0:s1]; cov[:,1,2]=cyz[s0:s1]
        cov[:,2,0]=cxz[s0:s1]; cov[:,2,1]=cyz[s0:s1]; cov[:,2,2]=czz[s0:s1]
        ev, evec = torch.linalg.eigh(cov)
        nn = evec[:, :, 0]; nn = nn * torch.where(nn[:, 2] < 0, -1.0, 1.0).unsqueeze(1)
        Nrm[s0:s1] = nn.cpu(); Rgh[s0:s1] = torch.sqrt(ev[:, 0].clamp(min=0)).cpu()
    return Nrm.numpy(), Rgh.numpy(), cnt.cpu().numpy()

ref_n, ref_r, ref_c = kernel64(xyz, n)
# Compare against library path to ensure equivalence of implementation
_,_,_,lib = orig(xyz, n_core=n, cell_size=h, global_origin_xyz=origin, global_stride=stride, device=dev, return_outputs=True)
print("lib vs kernel64 ref normals max abs diff:", float(np.abs(lib[0].astype(np.float64) - ref_n).max()), "cnt equal:", bool(np.array_equal(lib[2], np.rint(ref_c).astype(np.int32))))

rows = []
for name, rel in D.METHODS:
    labels = load_labels(str(ROOT / rel), n=n)
    core_list, halo_list, seam = D.build_tile_core_and_halo_indices(x, y, labels, radius)
    tn = np.empty((n, 3)); tr = np.empty(n); tc = np.empty(n)
    tn32 = np.empty((n, 3), np.float32); tr32 = np.empty(n, np.float32)
    for c_idx, h_idx in zip(core_list, halo_list):
        nc = c_idx.size
        t = np.empty((nc + h_idx.size, 3), np.float32); t[:nc] = xyz[c_idx]
        if h_idx.size: t[nc:] = xyz[h_idx]
        a, b, c = kernel64(t, nc)
        tn[c_idx] = a; tr[c_idx] = b; tc[c_idx] = c
        _,_,_,o = orig(t, n_core=nc, cell_size=h, global_origin_xyz=origin, global_stride=stride, device=dev, return_outputs=True)
        tn32[c_idx] = o[0]; tr32[c_idx] = o[1]
    dots = np.clip(np.abs((ref_n * tn).sum(1)), 0, 1)
    ang = np.degrees(np.arccos(dots))
    # robust angle via atan2 of cross/dot
    cr = np.linalg.norm(np.cross(ref_n, tn), axis=1); ang2 = np.degrees(np.arctan2(cr, np.abs((ref_n*tn).sum(1))))
    re = np.abs(ref_r - tr)
    valid = ref_c >= 3; sv = seam & valid
    d32 = np.clip(np.abs((lib[0].astype(np.float64) * tn32.astype(np.float64)).sum(1)), 0, 1)
    ang32 = np.degrees(np.arccos(d32))
    # float32 self-consistency: same computation twice?
    row = dict(method=name, seam_points=int(seam.sum()), cnt_mismatch_all=int((np.rint(tc) != np.rint(ref_c)).sum()),
        f64_max_normal_deg_all=float(ang[valid].max()), f64_mean_normal_deg_all=float(ang[valid].mean()),
        f64_max_normal_deg_seam=float(ang[sv].max()), f64_mean_normal_deg_seam=float(ang[sv].mean()),
        f64_max_normal_deg_interior=float(ang[valid & ~seam].max()),
        atan2_max_normal_deg_all=float(ang2[valid].max()),
        f64_max_rough_m_all=float(re.max()), f64_mean_rough_m_all=float(re.mean()),
        f64_max_rough_m_seam=float(re[seam].max()), f64_mean_rough_m_seam=float(re[seam].mean()),
        f64_max_normal_component_absdiff=float(np.abs(ref_n - tn).max()),
        f32_pipeline_max_normal_deg_all=float(ang32[valid].max()),
        n_valid=int(valid.sum()), ref_rough_max=float(ref_r.max()), ref_rough_median=float(np.median(ref_r)))
    rows.append(row); print(json.dumps(row), flush=True)

# float32 floor estimate: compare reference float64 normals to their float32 rounding
rn32 = ref_n.astype(np.float32).astype(np.float64)
d = np.clip(np.abs((rn32 * ref_n).sum(1)), 0, 1)
print("float32 rounding of reference normals: max arccos angle deg =", float(np.degrees(np.arccos(d)).max()), "mean", float(np.degrees(np.arccos(d)).mean()))

out = ROOT / "results" / "downstream_gpu_sf_11m" / "seam_verification_float64.json"
out.write_text(json.dumps(rows, indent=2), encoding="utf-8")
print("saved", out)
