# Fit LiDAR slopes to the slope numbers printed in a commercial green book (e.g. PuttView).
# usage: python3 -I fit_puttview.py config.json [--write]
# Needs in config: trace.px_per_yd, trace.origin_px (front-centre "P" pixel), puttview_numbers_px
# ("x y value;x y value;..." read off the photo's top panel).  Writes calib + sigma_m with --write.
import json, sys, os, numpy as np
cfgp=sys.argv[1]; CFG=json.load(open(cfgp))
src=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'render_card.py')).read()
geo=src.split('# ---------- style ----------')[0]
geo=geo.replace("CFG=json.load(open(sys.argv[1]))","CFG=json.load(open(sys.argv[1])); CFG.pop('calib',None); CFG.pop('trace_skip',None)")
geo=geo.split('# ---- optional calibration')[0]          # uncalibrated OSM frame only
exec(geo)
from scipy.ndimage import gaussian_filter, map_coordinates
TR=CFG['trace']; k=TR['px_per_yd']; ox,oy=TR['origin_px']
P=np.array([[float(t) for t in q.split()] for q in CFG['puttview_numbers_px'].strip().split(';')])
pu=(P[:,0]-ox)/k; pv=(oy-P[:,1])/k; pval=P[:,2]
_cache={}
def grads(sig):
    if sig not in _cache:
        zs=gaussian_filter(zf,sig/RES); gy,gx=np.gradient(zs,RES,RES); _cache[sig]=(gx,gy)
    return _cache[sig]
zf=np.where(np.isnan(z),np.nanmean(z),z)
def model(sig,rot,du,dv,sc):
    a=np.radians(rot); d2=np.cos(a)*d+np.sin(a)*r; r2=np.array([d2[1],-d2[0]])
    W=front[None,:]+np.outer((pu*sc+du)*YD,r2)+np.outer((pv*sc+dv)*YD,d2)
    jj=(W[:,0]-(cx-HALF))/RES-0.5; ii=((cy+HALF)-W[:,1])/RES-0.5
    gx,gy=grads(sig)
    return np.hypot(map_coordinates(gx,[ii,jj],order=1,mode='nearest'),map_coordinates(gy,[ii,jj],order=1,mode='nearest'))*100
rmse=lambda s: float(np.sqrt(np.mean((s-pval)**2)))
best=None
for sig in [1.5,2.0,2.5,3.0]:
  for sc in [0.9,0.93,0.96,1.0,1.04]:
    for rot in np.arange(-12,13,1):
      for du in np.arange(-3,3.01,0.5):
        for dv in np.arange(-3,3.01,0.5):
          e=rmse(model(sig,rot,du,dv,sc))
          if best is None or e<best[0]: best=(e,sig,rot,du,dv,sc)
e,sig,rot,du,dv,sc=best
# refine shifts
for du2 in np.arange(du-0.5,du+0.51,0.25):
  for dv2 in np.arange(dv-0.5,dv+0.51,0.25):
    e2=rmse(model(sig,rot,du2,dv2,sc))
    if e2<best[0]: best=(e2,sig,rot,du2,dv2,sc)
e,sig,rot,du,dv,sc=best
s=model(*best[1:])
print('points %d | uncalibrated rmse %.2f | best rmse %.2f corr %.2f max err %.1f'%(len(pval),rmse(model(2.5,0,0,0,1)),e,np.corrcoef(s,pval)[0,1],np.abs(s-pval).max()))
print('sigma_m %.1f scale %.2f rot_deg %.0f du_yd %.2f dv_yd %.2f'%(sig,sc,rot,du,dv))
if '--write' in sys.argv:
    C=json.load(open(cfgp)); C['sigma_m']=float(sig); C['calib']=dict(scale=float(sc),rot_deg=float(rot),du_yd=float(du),dv_yd=float(dv))
    json.dump(C,open(cfgp,'w'),indent=1); print('written to',cfgp)
