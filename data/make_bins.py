import numpy as np, json, struct, os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
from pyproj import Transformer, CRS

def density_stats(x, y, cell):
    x0, y0 = x.min(), y.min()
    nx = int(np.floor((x.max()-x0)/cell))+1; ny = int(np.floor((y.max()-y0)/cell))+1
    ix = np.minimum(((x-x0)/cell).astype(int), nx-1); iy = np.minimum(((y-y0)/cell).astype(int), ny-1)
    H = np.zeros((ny, nx), dtype=np.int64)
    np.add.at(H, (iy, ix), 1)
    # drop border cells that are partial? keep all cells inside extent
    h = H.ravel().astype(float)
    return dict(cell_m=cell, cells=int(h.size), mean=float(h.mean()), cv=float(h.std()/h.mean()), min=int(h.min()), max=int(h.max()),
                p05=float(np.percentile(h,5)), p95=float(np.percentile(h,95)), empty_cells=int((h==0).sum()))

def process(ds, epsg, rect, outname, name, tiles, srcbox):
    X=np.load(ds+'_X3857.npy').astype(np.float64); Y=np.load(ds+'_Y3857.npy').astype(np.float64)
    tr=Transformer.from_crs(3857, epsg, always_xy=True)
    x, y = tr.transform(X, Y)
    xmin, ymin, xmax, ymax = rect
    eps = 0.02
    m = (x >= xmin-eps) & (x < xmax+eps) & (y >= ymin-eps) & (y < ymax+eps)
    x = x[m]; y = y[m]
    n_before = len(X)
    ox, oy = float(x.min()), float(y.min())
    xl = x - ox; yl = y - oy
    xf = xl.astype('<f4'); yf = yl.astype('<f4')
    N = len(xf)
    with open(outname, 'wb') as f:
        f.write(struct.pack('<i', N)); f.write(xf.tobytes()); f.write(yf.tobytes())
    # roundtrip check
    back_x = xf.astype(np.float64); err = float(np.max(np.abs(back_x - xl)))
    info = dict(name=name, source_ept='https://s3-us-west-2.amazonaws.com/usgs-lidar-public/'+ds+'/ept.json',
                source_tiles=tiles, tile_bounds_native=dict(crs='EPSG:%d'%epsg, xmin=xmin, ymin=ymin, xmax=xmax, ymax=ymax),
                ept_query_bbox_epsg3857=srcbox, points_in_ept_query_bbox=int(n_before), N=int(N),
                output_crs='EPSG:%d (%s), shifted to local origin'%(epsg, CRS.from_epsg(epsg).name),
                origin_min_xy_native=[ox, oy], extent_m=[float(xl.max()), float(yl.max())],
                float32_max_rounding_error_m=err, file=outname,
                density_10m=density_stats(xl, yl, 10.0), density_25m=density_stats(xl, yl, 25.0), density_50m=density_stats(xl, yl, 50.0))
    return info

ia = process('IA_Western_1_2020', 6343, (721000.0, 4782000.0, 723000.0, 4783000.0), 'ia_western_10m.bin',
             'USGS 3DEP IA_WesternIA_2020_D21 / IA_Western_1_2020, tiles w7210n4782 + w7220n4782',
             ['USGS_LPC_IA_WesternIA_2020_D21_w7210n4782', 'USGS_LPC_IA_WesternIA_2020_D21_w7220n4782'],
             [-10718028.946887594, 5336033.915146254, -10715248.724681009, 5337496.188089816])
sf = process('CA_SanFrancisco_1_B23', 7131, (53500.0, 28500.0, 54000.0, 29000.0), 'sf_waterfront_11m.bin',
             'USGS 3DEP CA_SanFrancisco_B23 / CA_SanFrancisco_1_B23, tile 05350285',
             ['USGS_LPC_CA_SanFrancisco_B23_05350285'],
             [-13624120.682551133, 4549875.917979799, -13623488.31661987, 4550510.945280833])
json.dump([ia, sf], open('datasets.json','w'), indent=2)
for d in (ia, sf):
    print(json.dumps(d, indent=1))
