# Trace the green (and bunkers) from aerial photos — the default outline method.
# Tuned on Maple Downs #1 against a PuttView trace: 0.5 m mean edge error with two photo years, ~0.6 m with one
# (OSM outline: 1.6 m mean, 4.5 m worst).
#
# Input: one or more screenshots made with snippet 4 of browser_fetch.js. Each shows the colour photo (left) and the
# near-infrared band (right) of the same square window, on a black page; panels are found automatically.
#
# usage: python3 -I trace_green.py config.json --cap shot2023.png [--cap shot2018.png ...]
#            --cx CX --cy CY --half 22 --epsg EPSG [--seed lat,lon] [--source "photo credit"] [--write]
#   --seed: a point inside the green. Default = centroid of config osm.green.
#   --write: store green + bunkers in config["osm"], set outline_source; always writes <config>_outline.jpg for review.
#
# Method: for every photo and band (NIR, Lab L, Lab b, excess-green) build three candidate masks around the seed
# (Otsu threshold, seed-statistics threshold, watershed on edges), keep plausible ones (150–1500 m²), pick the band
# group whose edges are sharpest (NIR if within 70 % of colour, else colour), then majority-vote that group.
# A 2 m morphological opening cuts necks narrower than 4 m (leaks into approaches/collars).
import argparse, json, os, sys, warnings
warnings.filterwarnings('ignore')
import numpy as np, cv2
from PIL import Image, ImageDraw
from pyproj import Transformer
from scipy.ndimage import gaussian_filter, binary_fill_holes
from skimage.filters import threshold_otsu
from skimage.morphology import disk, opening, closing, dilation
from skimage.segmentation import watershed

ap = argparse.ArgumentParser()
ap.add_argument('config'); ap.add_argument('--cap', action='append', required=True)
ap.add_argument('--cx', type=float, required=True); ap.add_argument('--cy', type=float, required=True)
ap.add_argument('--half', type=float, default=22); ap.add_argument('--epsg', type=int, required=True)
ap.add_argument('--seed', default=None); ap.add_argument('--source', default='aerial photo, auto-traced')
ap.add_argument('--write', action='store_true')
ap.add_argument('--bands', choices=['auto', 'nir', 'rgb', 'both'], default='auto', help='force the band group (after a disagreement warning)')
A = ap.parse_args()
CFG = json.load(open(A.config))
T = Transformer.from_crs(4326, A.epsg, always_xy=True); Ti = Transformer.from_crs(A.epsg, 4326, always_xy=True)
OPEN = 2.0

def panels(path):
    """Find the two non-black square panels (colour, NIR) in a capture screenshot."""
    a = np.array(Image.open(path).convert('RGB')).astype(int)
    lit = a.sum(2) > 30
    cols = np.where(lit.mean(0) > 0.3)[0]; rows = np.where(lit.mean(1) > 0.3)[0]
    if len(cols) == 0: sys.exit(f'{path}: no image found')
    splits = np.where(np.diff(cols) > 3)[0]
    if len(splits) != 1: sys.exit(f'{path}: expected two panels side by side, found {len(splits)+1}')
    l0, l1 = cols[0], cols[splits[0]]; r0, r1 = cols[splits[0] + 1], cols[-1]
    t0, t1 = rows[0], rows[-1]
    n = min(l1 - l0, r1 - r0, t1 - t0) + 1
    rgb = a[t0:t0 + n, l0:l0 + n].astype(np.uint8); nir = a[t0:t0 + n, r0:r0 + n, 0].astype(np.uint8)
    return rgb, nir

caps = [panels(p) for p in A.cap]
n = min(c[0].shape[0] for c in caps)
caps = [(cv2.resize(r, (n, n), interpolation=cv2.INTER_AREA), cv2.resize(m, (n, n), interpolation=cv2.INTER_AREA)) for r, m in caps]
H = A.half; pix = 2 * H / n
def w2p(W): W = np.atleast_2d(W); return np.c_[(W[:, 0] - (A.cx - H)) / pix, ((A.cy + H) - W[:, 1]) / pix]
def p2w(P): return np.c_[A.cx - H + (P[:, 0] + 0.5) * pix, A.cy + H - (P[:, 1] + 0.5) * pix]
def p2ll(P): return [[round(la, 7), round(lo, 7)] for lo, la in (Ti.transform(x, y) for x, y in p2w(P))]

if A.seed: la, lo = map(float, A.seed.split(',')); sw = np.array([T.transform(lo, la)])
else:
    g = CFG.get('osm', {}).get('green')
    if not g: sys.exit('no --seed and no osm.green in the config')
    sw = np.array([T.transform(lo, la) for la, lo in g]).mean(0, keepdims=True)
seed = w2p(sw)[0].astype(int)
if not (0 <= seed[0] < n and 0 <= seed[1] < n): sys.exit('seed is outside the captured window')
yy, xx = np.mgrid[:n, :n]; dist = np.hypot(xx - seed[0], yy - seed[1]) * pix
border = np.zeros((n, n), bool); border[:3] = border[-3:] = True; border[:, :3] = True; border[:, -3:] = True
R = lambda m: max(1, int(round(m / pix)))

def chans(rgb, nir):
    lab = cv2.cvtColor(cv2.GaussianBlur(rgb, (5, 5), 0), cv2.COLOR_RGB2LAB).astype(float)
    r, g, b = [rgb[..., i].astype(float) for i in range(3)]
    return {'nir': nir.astype(float), 'L': lab[..., 0], 'exg': 2 * g - r - b, 'b': lab[..., 2]}, lab

def sand_mask(lab):
    # bright and grey relative to this photo; keep only blobs with a core wider than 3.5 m (drops cart paths)
    L = lab[..., 0]; chroma = np.hypot(lab[..., 1] - 128, lab[..., 2] - 128); med = np.median(L)
    raw = opening((L > med + 0.55 * (L.max() - med)) & (chroma < 25) & (L > 130), disk(R(0.3)))
    core = opening(raw, disk(R(1.75)))
    nb, lbl = cv2.connectedComponents(raw.astype(np.uint8))
    keep = np.isin(lbl, np.unique(lbl[core])) & (lbl > 0)
    return binary_fill_holes(keep)

def keep_seed(m):
    _, lbl = cv2.connectedComponents(m.astype(np.uint8)); return binary_fill_holes(lbl == lbl[seed[1], seed[0]])

def cand(f, sand, kind):
    f = gaussian_filter(f, 0.35 / pix)
    if kind == 'otsu':
        th = threshold_otsu(f[(dist < 18) & ~sand]); m = (f < th) if f[seed[1], seed[0]] < th else (f >= th)
    elif kind == 'local':
        core = f[dist < 3]; mu = np.median(core); sd = 1.4826 * np.median(np.abs(core - mu)) + 1e-3
        m = np.abs(f - mu) < 2.5 * max(sd, 0.02 * np.ptp(f[dist < 18]))
    else:
        e = np.hypot(*np.gradient(f)); mk = np.zeros((n, n), np.int32); mk[dist < 3] = 1; mk[(dist > 20) | border | sand] = 2
        m = watershed(e, mk) == 1
    m &= (dist < 20) & ~sand; m = binary_fill_holes(m)
    m = closing(opening(m, disk(R(OPEN))), disk(R(1.0)))
    return keep_seed(m) if m[seed[1], seed[0]] else np.zeros_like(m)

def contrast(m, f):
    ring = dilation(m, disk(R(1.5))) & ~m; inn = m & ~dilation(~m, disk(R(1.0)))
    if ring.sum() < 10 or inn.sum() < 10: return 0.0
    a, b = f[inn], f[ring]; return float(abs(a.mean() - b.mean()) / np.sqrt(a.var() + b.var() + 1e-6))

C_all = []; sands = []
for rgb, nir in caps:
    C, lab = chans(rgb, nir); sand = sand_mask(lab); sands.append(sand)
    has_nir = nir.std() > 2 and np.corrcoef(nir.ravel(), lab[..., 0].ravel())[0, 1] < 0.995
    for cn, f in C.items():
        if cn == 'nir' and not has_nir: continue
        for kind in ('otsu', 'local', 'ws'):
            m = cand(f, sand, kind); area = m.sum() * pix * pix
            if 150 < area < 1500:
                C_all.append(('nir' if cn == 'nir' else 'rgb', m, contrast(m, gaussian_filter(f, 0.35 / pix)) ** 2))
if not C_all: sys.exit('no plausible green found around the seed — check the seed point or the photo')
best = {g: max([c[2] for c in C_all if c[0] == g], default=0.0) for g in ('nir', 'rgb')}
# Each band group tends to over-include (colour: lighter collar; NIR: wet/dense collar). When both groups find the
# green with comparable edge sharpness, keep only what both agree on; otherwise use the sharper group.
if A.bands != 'auto': grp = A.bands
elif min(best.values()) >= 0.4 * max(best.values()) and min(best.values()) > 0: grp = 'both'
else: grp = max(best, key=best.get)
def group_vote(g):
    S = [c[1] for c in C_all if c[0] == g]
    if not S: sys.exit(f'no plausible {g} candidates')
    return np.mean(S, 0)
if grp == 'both':
    vn, vr = group_vote('nir'), group_vote('rgb'); vote = np.minimum(vn, vr); S = [1, 1]
else:
    vote = group_vote(grp); S = [c for c in C_all if c[0] == grp]
green = keep_seed(binary_fill_holes(opening(vote > 0.5, disk(R(OPEN)))))
agree = float((np.minimum(vote, 1 - vote) * dilation(green, disk(R(2)))).sum() / max(green.sum(), 1))

def poly(m, simp=0.12):
    cs, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    c = max(cs, key=cv2.contourArea)[:, 0, :].astype(np.float32)
    c = cv2.approxPolyDP(c, simp / pix, True)[:, 0, :].astype(float)
    for _ in range(2):
        q = np.roll(c, -1, 0); c = np.concatenate([(0.75*c + 0.25*q)[:, None], (0.25*c + 0.75*q)[:, None]], 1).reshape(-1, 2)
    return c

# bunkers: sand blobs within 30 m present in the first (most recent) photo, > 4 m²
sand = sands[0] & (dist < 30); nb, lbl = cv2.connectedComponents(sand.astype(np.uint8))
bunkers = [binary_fill_holes(lbl == k) for k in range(1, nb) if (lbl == k).sum() * pix * pix > 4]

gp = poly(green); area = green.sum() * pix * pix
print(json.dumps(dict(bands=grp, edge_sharpness={k: round(v, 1) for k, v in best.items()}, candidates=len(S),
                      area_m2=round(area), disagreement=round(agree, 3), bunkers=len(bunkers))))
if agree > 0.15: print('WARNING: the candidate outlines disagree a lot — look closely at the review image')

# review image: colour photo with the outline, bunkers and seed
im = Image.fromarray(caps[0][0]).resize((n * 2, n * 2), Image.LANCZOS); d = ImageDraw.Draw(im)
g2 = [tuple(p) for p in gp * 2]; d.line(g2 + [g2[0]], fill=(255, 255, 0), width=3)
for b in bunkers:
    bp = [tuple(p) for p in poly(b, 0.2) * 2]; d.line(bp + [bp[0]], fill=(255, 60, 60), width=3)
s2 = seed * 2; d.ellipse([s2[0]-6, s2[1]-6, s2[0]+6, s2[1]+6], outline=(255, 0, 0), width=2)
d.text((8, 8), f'{CFG.get("course","")} {CFG.get("hole","")}  green {area:.0f} m²  ({grp} bands)', fill=(255, 255, 255))
out = os.path.splitext(A.config)[0] + '_outline.jpg'; im.save(out, quality=90); print('review image:', out)

if A.write:
    CFG.setdefault('osm', {})
    CFG['osm']['green'] = p2ll(gp); CFG['osm']['bunkers'] = [p2ll(poly(b, 0.2)) for b in bunkers]
    CFG['outline_source'] = A.source
    json.dump(CFG, open(A.config, 'w'), indent=1); print('written to', A.config)
