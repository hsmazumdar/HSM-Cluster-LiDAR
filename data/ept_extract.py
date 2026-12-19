import sys, json, io, time, urllib.request, os
import numpy as np, laspy
from concurrent.futures import ThreadPoolExecutor
B='https://s3-us-west-2.amazonaws.com/usgs-lidar-public/'
def get(u):
    for i in range(8):
        try: return urllib.request.urlopen(u, timeout=120).read()
        except Exception as e:
            time.sleep(1+i)
    raise RuntimeError('failed '+u)

def node_bounds(cb, key):
    d,x,y,z = map(int, key.split('-'))
    size = (cb[3]-cb[0]) / (2**d)
    return (cb[0]+x*size, cb[1]+y*size, cb[2]+z*size, cb[0]+(x+1)*size, cb[1]+(y+1)*size, cb[2]+(z+1)*size)

def overlaps(nb, q):
    return not (nb[3] < q[0] or nb[0] > q[2] or nb[4] < q[1] or nb[1] > q[3])

os.chdir(os.path.dirname(os.path.abspath(__file__)))
ds=sys.argv[1]; q=[float(v) for v in sys.argv[2].split(',')]
ept=json.loads(get(B+ds+'/ept.json')); CB=ept['bounds']
nodes=[]
def walk(hkey):
    h=json.loads(get(B+ds+'/ept-hierarchy/'+hkey+'.json'))
    for k,v in h.items():
        if not overlaps(node_bounds(CB, k), q): continue
        if v == -1: walk(k)
        elif v > 0: nodes.append((k,v))
t=time.time()
walk('0-0-0-0')
print(ds,'nodes',len(nodes),'points in nodes',sum(v for k,v in nodes),'hierarchy s',round(time.time()-t,1), flush=True)
def rd(kv):
    k,v=kv
    data=get(B+ds+'/ept-data/'+k+'.laz')
    las=laspy.read(io.BytesIO(data))
    x=np.asarray(las.x); y=np.asarray(las.y)
    m=(x>=q[0])&(x<=q[2])&(y>=q[1])&(y<=q[3])
    return x[m], y[m], len(data)
t=time.time(); xs=[]; ys=[]; nbytes=0
with ThreadPoolExecutor(8) as ex:
    for x,y,nb in ex.map(rd, nodes):
        xs.append(x); ys.append(y); nbytes+=nb
X=np.concatenate(xs); Y=np.concatenate(ys)
print('kept',len(X),'downloaded MB',round(nbytes/1e6,1),'s',round(time.time()-t,1))
np.save(ds+'_X3857.npy', X); np.save(ds+'_Y3857.npy', Y)
