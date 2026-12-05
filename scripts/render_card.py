import numpy as np, matplotlib, json, sys, os
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.path import Path
from matplotlib.patches import Circle, PathPatch
from scipy.ndimage import gaussian_filter, map_coordinates
from pyproj import Transformer
from shapely.geometry import Polygon, LineString
# usage: python3 -I render_card.py config.json [outdir]
CFG=json.load(open(sys.argv[1])); OUT=(sys.argv[2] if len(sys.argv)>2 else '.').rstrip('/')+'/'
BASE=os.path.dirname(os.path.abspath(sys.argv[1]))
HOLE=CFG['hole']; COURSE=CFG['course']
D=CFG['dem']
def _p(f): return f if os.path.isabs(f) else (f if os.path.exists(f) else os.path.join(BASE,f))
enc=''.join(open(_p(f)).read().strip() for f in D['files'])
CH=D.get('chars',2); NODATA=36**CH-1          # 2 chars: 0-12.94 m relief, 3 chars: 0-466 m; all-'z' = no data
vals=[int(enc[i:i+CH],36) for i in range(0,len(enc),CH)]
N=int(round(len(vals)**0.5)); assert N*N==len(vals),'DEM length %d is not square (wrong chars?)'%len(vals)
z=np.array(vals,float).reshape(N,N); z[z==NODATA]=np.nan; z/=100.0
assert np.isfinite(z).mean()>0.8,'DEM is mostly no-data: no LiDAR coverage here'
cx,cy,HALF,RES=D['cx'],D['cy'],D['half_m'],D['res_m']
EPSG=D.get('epsg',26917)                        # NAD83 / UTM zone of the crop (26917 = zone 17N)
T=Transformer.from_crs(4326,EPSG,always_xy=True)
def utm(pts): return np.array([T.transform(lo,la) for la,lo in pts])
green=utm(CFG['osm']['green']); bunkers=[utm(b) for b in CFG['osm'].get('bunkers',[])]
approach=utm([CFG['osm']['approach']])[0]

# ---------- local frame (yards): up = direction of play ----------
YD=0.9144
gpoly=Polygon(green); c=np.array(gpoly.centroid.coords[0])
d=c-approach; d/=np.linalg.norm(d)          # play direction
r=np.array([d[1],-d[0]])                    # right-hand side
cl=LineString([c-d*60,c+d*60]).intersection(gpoly.exterior)
pts=np.array([p.coords[0] for p in cl.geoms])
s=(pts-c)@d; front=c+d*s.min(); back=c+d*s.max()
def loc(P): P=np.atleast_2d(P)-front; return np.c_[(P@r)/YD,(P@d)/YD]
G=loc(green); B=[loc(b) for b in bunkers]; depth=(s.max()-s.min())/YD
# ---- optional calibration + traced outline (from a PuttView/green-book photo) ----
C=CFG.get('calib',{}); SC=C.get('scale',1.0)
a=np.radians(C.get('rot_deg',0)); d2=np.cos(a)*d+np.sin(a)*r; r2=np.array([d2[1],-d2[0]])
front=front+C.get('du_yd',0)*YD*r2+C.get('dv_yd',0)*YD*d2; r,d=r2,d2
if not C: G=loc(green); B=[loc(b) for b in bunkers]
TR=CFG.get('trace')
if TR:
    k=TR['px_per_yd']; ox,oy=TR['origin_px']
    px=lambda L: np.array([((x-ox)/k*SC,(oy-y)/k*SC) for x,y in L])
    G=px(TR['green']); B=[px(b) for b in TR.get('bunkers',[])]
    B+=[px([(ex+rx*np.cos(t),ey+ry*np.sin(t)) for t in np.linspace(0,2*np.pi,40)]) for ex,ey,rx,ry in TR.get('bunker_ellipses',[])]
    depth=(oy-TR['back_px'][1])/k*SC
collar=np.array(Polygon(G).buffer(1.0,join_style=1).exterior.coords)

# DEM sampled on a 0.25 yd grid in the local frame
def world(u,v): return front[None,:]+np.outer(u*YD,r)+np.outer(v*YD,d)
h=0.25; us=np.arange(-23,23+h,h); vs=np.arange(-5,37+h,h)
UU,VV=np.meshgrid(us,vs); W=world(UU.ravel(),VV.ravel())
jj=(W[:,0]-(cx-HALF))/RES-0.5; ii=((cy+HALF)-W[:,1])/RES-0.5
zf=np.where(np.isnan(z),np.nanmean(z),z)
Z=map_coordinates(gaussian_filter(zf,CFG.get('sigma_m',2.5)/RES),[ii,jj],order=1,mode='nearest').reshape(UU.shape)
gv,gu=np.gradient(Z,h*YD,h*YD)
slope=np.hypot(gu,gv)*100
gpath=Path(G); inside=gpath.contains_points(np.c_[UU.ravel(),VV.ravel()]).reshape(UU.shape)
def at(u,v):
    k=np.clip(np.round((v-vs[0])/h).astype(int),0,len(vs)-1); m=np.clip(np.round((u-us[0])/h).astype(int),0,len(us)-1)
    return gu[k,m],gv[k,m],slope[k,m]
print('depth yd %.1f  width yd %.1f'%(depth,np.ptp(G[:,0])))
print('slope on green p10/50/90',np.percentile(slope[inside],[10,50,90]).round(1))
_inner=Path(np.array(Polygon(G).buffer(-1.5).exterior.coords)).contains_points(np.c_[UU.ravel(),VV.ravel()]).reshape(UU.shape) if Polygon(G).buffer(-1.5).area>0 else inside
_edge=inside&~_inner
if _edge.any() and np.mean(slope[_edge]>10)>0.25:
    print('WARNING: %.0f%% of the outer 1.5 m of the green reads >10%% — part of the edge sits on a bank (real or outline too generous); tell the user where'%(100*np.mean(slope[_edge]>10)))

# ---------- style ----------
cmap=LinearSegmentedColormap.from_list('gb',[(0,'#7d8597'),(1/7,'#2c63d4'),(1.6/7,'#1d9ab8'),(2/7,'#2c9c6a'),(3/7,'#5c9a74'),(3.5/7,'#d08a4e'),(4/7,'#e4533f'),(5/7,'#e23d6c'),(6/7,'#a7369c'),(1,'#4a2381')])
INK='#1a1a1a'; GRID='#9aa0a6'; ORANGE='#ec6a46'; RED='#e0473a'
X0,X1,Y0,Y1=-21,21,-3,35
PW,PH=4.25,7.0; IN_PER_YD=0.375/5        # 1:480
aw=(X1-X0)*IN_PER_YD; ah=(Y1-Y0)*IN_PER_YD
fig=plt.figure(figsize=(PW,PH))
left=(PW-aw)/2/PW
axT=fig.add_axes([left,(PH-0.22-ah)/PH,aw/PW,ah/PH])
axB=fig.add_axes([left,(PH-0.22-2*ah-0.12)/PH,aw/PW,ah/PH])

def frame(ax,big=False):
    ax.set_xlim(X0,X1); ax.set_ylim(Y0,Y1); ax.set_aspect('equal'); ax.set_xticks([]); ax.set_yticks([])
    for sp in ax.spines.values(): sp.set_linewidth(0.6); sp.set_color('#555')
    for x in np.arange(-21,22,1): ax.axvline(x,color=GRID,lw=0.12 if x%5 else 0.45,ls=(0,(2,2)) if x%5 else '-',zorder=0)
    for y in np.arange(-3,36,1): ax.axhline(y,color=GRID,lw=0.12 if y%5 else 0.45,ls=(0,(2,2)) if y%5 else '-',zorder=0)
    for y in range(0,36,5):
        ax.text(X0-0.8,y,str(y),ha='right',va='center',fontsize=5.5,color='#333')
        ax.text(X1+0.8,y,str(y),ha='left',va='center',fontsize=5.5,color='#333')
    ax.add_patch(PathPatch(Path(G,closed=True),fill=False,lw=0.6,ec=INK,zorder=4))
    ax.plot(collar[:,0],collar[:,1],lw=0.45,color=INK,zorder=4)
    for b in B: ax.add_patch(PathPatch(Path(b,closed=True),fc='#fbfaf6',ec=INK,lw=0.55,zorder=5))
    ax.plot([0,0],[0,depth],color='white' if big else RED,lw=0.5 if big else 0.4,zorder=6)
    ax.add_patch(Circle((0,depth),0.55,fc=RED,ec='none',zorder=8))
    ax.add_patch(Circle((0,0),0.75,fc='white',ec=RED,lw=0.5,zorder=8))
    ax.text(0,-0.05,'P',ha='center',va='center',fontsize=4.2,color=RED,weight='bold',zorder=9)

def arrow(ax,u,v,col,ln=0.7,lw=0.35):
    gx,gy,sl=at(u,v); n=np.hypot(gx,gy)
    if n==0: return
    dx,dy=-gx/n*ln,-gy/n*ln
    ax.annotate('',xy=(u+dx/2,v+dy/2),xytext=(u-dx/2,v-dy/2),arrowprops=dict(arrowstyle='-|>,head_length=0.18,head_width=0.09',lw=lw,color=col,shrinkA=0,shrinkB=0),zorder=3)

# --- top panel: slope numbers + tinted arrows ---
frame(axT)
for u in np.arange(-20.5,21,1.0):
    for v in np.arange(-2.5,36,1.0):
        if np.hypot(u,v-depth/2)<2: pass
        ins=gpath.contains_point((u,v))
        _,_,sl=at(u,v)
        col=cmap(min(sl,7)/7) if ins else '#6a6f7a'
        arrow(axT,u,v,col,ln=0.62,lw=0.3)
for k,v in enumerate(np.arange(1.5,depth,2.5)):
    off=0 if k%2==0 else 1.5
    for u in np.arange(-21+off,21,3.0):
        if gpath.contains_point((u,v)) and Path(G).contains_point((u,v),radius=-1.2):
            _,_,sl=at(u,v)
            axT.text(u,v,'%.1f'%sl,ha='center',va='center',fontsize=4.3,color=INK,zorder=7,
                     bbox=dict(boxstyle='square,pad=0.05',fc='white',ec='none',alpha=0.75))
axT.text(X0+1.2,Y1-4.5,'%.1f'%depth,fontsize=8.5,color=ORANGE,weight='bold',va='center',zorder=9)
# compass (north in local frame)
nu=np.array([0,1.0]); nl=np.array([nu@r,nu@d]); el=np.array([np.array([1,0])@r,np.array([1,0])@d])
C=np.array([X1-3.2,Y1-3.2])
axT.add_patch(Circle(C,1.9,fc='white',ec=INK,lw=0.45,zorder=9))
axT.add_patch(plt.Polygon([C+nl*1.6,C+el*0.35,C-nl*1.6,C-el*0.35],closed=True,fc='#9aa',ec='none',zorder=10))
axT.add_patch(plt.Polygon([C+nl*1.6,C+el*0.35,C-el*0.35],closed=True,fc=RED,ec='none',zorder=11))
for lab,vv in [('N',nl),('E',el),('S',-nl),('W',-el)]:
    axT.text(*(C+vv*2.5),lab,fontsize=3.6,ha='center',va='center',zorder=11)

# --- bottom panel: heat map + black arrows ---
frame(axB,big=True)
S=np.where(inside,np.clip(slope,0,7),np.nan)
axB.pcolormesh(us,vs,S,cmap=cmap,vmin=0,vmax=7,shading='auto',alpha=0.72,zorder=1,rasterized=True)
for u in np.arange(-20.5,21,1.0):
    for v in np.arange(-2.5,36,1.0):
        ins=gpath.contains_point((u,v))
        if ins: arrow(axB,u,v,INK,ln=0.62,lw=0.33)
        elif (u*2)%3==0 or True: arrow(axB,u,v,'#55595f',ln=0.55,lw=0.25)
axB.text(X1-1.3,Y0+1.0,str(HOLE),fontsize=26,color=ORANGE,weight='bold',ha='right',va='bottom',zorder=12)
axB.text(X0+0.6,Y0+0.6,'Scale: 3/8" = 5yds',fontsize=3.8,color='#333',zorder=12,
         bbox=dict(fc='white',ec='none',pad=0.3))

# colour bar
bw=aw*0.78; cb=fig.add_axes([(PW-bw)/2/PW,(PH-0.22-2*ah-0.12-0.28)/PH,bw/PW,0.07/PH])
cb.imshow(np.linspace(0,7,400)[None,:],cmap=cmap,aspect='auto',extent=[0,7,0,1])
cb.set_yticks([]); cb.set_xticks(range(8)); cb.set_xticklabels(['0','1','2','3','4','5','6','7+'],fontsize=4.5)
cb.tick_params(length=1.5,width=0.4,pad=1)
for sp in cb.spines.values(): sp.set_linewidth(0.3)

# 3/8" check bar + footer
yb=(PH-0.22-2*ah-0.12-0.47)
fig.add_artist(plt.Line2D([0.5-0.1875/PW,0.5+0.1875/PW],[yb/PH,yb/PH],color='#2c63d4',lw=1.6))
fig.text(0.5,(yb-0.09)/PH,'this bar = 3/8 in = 5 yd · print at 100% / Actual size · slope %, arrows point downhill',ha='center',fontsize=4,color='#444')
fig.text(0.5,0.07/PH,'Data: '+D.get('source','LiDAR DTM')+' · outline: '+CFG.get('outline_source',('traced from green book' if TR else '© OpenStreetMap contributors'))+' · smoothed %.1f m'%CFG.get('sigma_m',2.5)+'\nPage 4¼ × 7 in · green at 1:480 (Rule 4.3, Clarification 4.3a/1)',ha='center',fontsize=3.6,color='#555',linespacing=1.3)
fig.text(0.5,(PH-0.12)/PH,(COURSE.split(' G&CC')[0]+' · HOLE %d'%HOLE).upper(),ha='center',fontsize=6,weight='bold',color='#333')
fig.savefig(OUT+'%s Hole %d green book.%s'%(COURSE.split(' G&CC')[0],HOLE,'pdf'))
fig.savefig(OUT+'%s Hole %d green book.%s'%(COURSE.split(' G&CC')[0],HOLE,'png'),dpi=400)
