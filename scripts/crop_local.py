# Make a DEM crop file from a LiDAR file the user downloaded (state/provincial portal, USGS LiDAR Explorer,
# LidarBC, Forêt ouverte, GeoNB, ...). Use when no web service covers the course at ≤1 m.
# Input: a bare-earth DEM/DTM GeoTIFF (any CRS, any units if the CRS says so) or a LAS/LAZ point cloud
# (ground = ASPRS class 2). Output: <out>.dem.txt in the same encoding as the browser snippet, plus a
# "dem" block to paste into the config.
#
# usage: python3 -I crop_local.py FILE --cx 452424 --cy 4944246 --epsg 26920 [--half 25] [--res 0.5|1]
#                                       [--z-to-m 0.3048006096] [--out name] [--source "text for credits"]
# Needs: pip install --break-system-packages rasterio laspy lazrs pyproj scipy
import argparse, json, os, sys
import numpy as np
from pyproj import CRS, Transformer

ap = argparse.ArgumentParser()
ap.add_argument('file'); ap.add_argument('--cx', type=float, required=True); ap.add_argument('--cy', type=float, required=True)
ap.add_argument('--epsg', type=int, required=True); ap.add_argument('--half', type=float, default=25)
ap.add_argument('--res', type=float, default=None, help='output pixel, default 0.5 for LAS/LAZ, 1 for rasters')
ap.add_argument('--z-to-m', type=float, default=None, help='override vertical unit factor (US survey ft = 0.3048006096)')
ap.add_argument('--src-epsg', type=int, default=None, help='file CRS if the file does not declare one')
ap.add_argument('--out', default=None); ap.add_argument('--source', default=None)
A = ap.parse_args()
ext = os.path.splitext(A.file)[1].lower()
is_pc = ext in ('.las', '.laz')
RES = A.res or (0.5 if is_pc else 1.0); H = A.half; N = int(round(2 * H / RES))
dst = CRS.from_epsg(A.epsg)
# target pixel centres, row 0 = north (same layout as the browser snippet)
xs = A.cx - H + RES * (np.arange(N) + 0.5); ys = A.cy + H - RES * (np.arange(N) + 0.5)
GX, GY = np.meshgrid(xs, ys)

def unit_factor(crs, vertical=False):
    """metres per CRS unit (vertical axis if the CRS is compound and vertical=True)."""
    if crs is None: return 1.0
    c = crs
    if vertical and crs.is_compound: c = crs.sub_crs_list[-1]
    elif crs.is_compound: c = crs.sub_crs_list[0]
    ai = c.axis_info
    return ai[-1].unit_conversion_factor if (vertical and ai) else (ai[0].unit_conversion_factor if ai else 1.0)

if is_pc:
    import laspy
    from scipy.interpolate import griddata
    las = laspy.read(A.file)
    src = CRS.from_epsg(A.src_epsg) if A.src_epsg else las.header.parse_crs()
    if src is None: sys.exit('LAS/LAZ declares no CRS: pass --src-epsg')
    zf = A.z_to_m or unit_factor(src, vertical=True)
    g = las.classification == 2
    if g.sum() < 100: sys.exit('fewer than 100 ground (class 2) points in the file')
    px, py, pz = np.asarray(las.x)[g], np.asarray(las.y)[g], np.asarray(las.z)[g] * zf
    tf = Transformer.from_crs(src, dst, always_xy=True)
    # pre-filter in source CRS with a generous box, then transform
    inv = Transformer.from_crs(dst, src, always_xy=True)
    bx, by = inv.transform([A.cx - H - 5, A.cx + H + 5, A.cx - H - 5, A.cx + H + 5], [A.cy - H - 5, A.cy - H - 5, A.cy + H + 5, A.cy + H + 5])
    m = (px >= min(bx)) & (px <= max(bx)) & (py >= min(by)) & (py <= max(by))
    if m.sum() < 100: sys.exit('the crop is outside this tile (only %d ground points nearby)' % m.sum())
    X, Y = tf.transform(px[m], py[m]); Z = pz[m]
    # mean of ground points per cell, then linear fill of empty cells (TIN-like), nearest at the edges
    j = np.floor((X - (A.cx - H)) / RES).astype(int); i = np.floor(((A.cy + H) - Y) / RES).astype(int)
    k = (i >= 0) & (i < N) & (j >= 0) & (j < N)
    s = np.zeros((N, N)); c = np.zeros((N, N)); np.add.at(s, (i[k], j[k]), Z[k]); np.add.at(c, (i[k], j[k]), 1)
    z = np.where(c > 0, s / np.maximum(c, 1), np.nan)
    filled = np.isnan(z).mean()
    if filled > 0:
        z2 = griddata((X, Y), Z, (GX, GY), method='linear')
        z = np.where(np.isnan(z), z2, z)
        z3 = griddata((X, Y), Z, (GX, GY), method='nearest'); z = np.where(np.isnan(z), z3, z)
    note = 'ground points %d, density %.1f/m², cells interpolated %.0f%%' % (k.sum(), k.sum() / (2 * H) ** 2, filled * 100)
    native = (2 * H) ** 2 / max(k.sum(), 1)
    native = float(np.sqrt(native))                       # mean ground-point spacing in m
else:
    import rasterio
    from rasterio.warp import reproject, Resampling
    from rasterio.transform import from_origin
    with rasterio.open(A.file) as r:
        src = r.crs if r.crs else (rasterio.crs.CRS.from_epsg(A.src_epsg) if A.src_epsg else None)
        if src is None: sys.exit('raster declares no CRS: pass --src-epsg')
        pc = CRS.from_user_input(src.to_wkt())
        if A.z_to_m: zf = A.z_to_m
        elif pc.is_compound: zf = unit_factor(pc, vertical=True)
        else:
            zf = unit_factor(pc)
            if zf != 1.0:
                print('NOTE: CRS units are not metres (factor %.7f); assuming elevations use the same unit — '
                      'check the metadata and pass --z-to-m 1 if they are in metres' % zf)
        out = np.full((N, N), np.nan, dtype='float64')
        reproject(source=rasterio.band(r, 1), destination=out, src_transform=r.transform, src_crs=src,
                  src_nodata=r.nodata, dst_transform=from_origin(A.cx - H, A.cy + H, RES, RES), dst_crs=f'EPSG:{A.epsg}',
                  dst_nodata=np.nan, resampling=Resampling.bilinear)
        z = out * zf
        native = abs(r.transform.a) * unit_factor(pc)
        note = 'raster pixel %.2f m' % native

z[(z < -1000) | (z > 10000)] = np.nan
cover = np.isfinite(z).mean()
if cover < 0.9: sys.exit('only %.0f%% of the crop has data: the file does not cover this green' % (cover * 100))
mn, mx = np.nanmin(z), np.nanmax(z); CH = 2 if mx - mn <= 12.94 else 3; CAP = 36 ** CH - 2
digs = '0123456789abcdefghijklmnopqrstuvwxyz'
def b36(v):
    s = ''
    for _ in range(CH): s = digs[v % 36] + s; v //= 36
    return s
cm = np.where(np.isfinite(z), np.clip(np.round((z - mn) * 100), 0, CAP), 36 ** CH - 1).astype(int)
enc = ''.join(b36(v) for v in cm.ravel())
name = A.out or os.path.splitext(os.path.basename(A.file))[0]
open(name + '.dem.txt', 'w').write(enc)
dem = dict(files=[os.path.basename(name) + '.dem.txt'], cx=A.cx, cy=A.cy, epsg=A.epsg, half_m=H, res_m=RES, chars=CH,
           source=A.source or os.path.basename(A.file))
print(note, '| coverage %.0f%% | relief %.2f m | native ~%.2f m' % (cover * 100, mx - mn, native))
if native > 2: print('WARNING: source is coarser than 2 m — greens will be smoothed beyond use; find a finer product')
print(json.dumps({'dem': dem}))
