# Decode the compressed DEM read-out from snippet 3b (base64 → deflate-raw → Int32 deltas → base-36 crop file).
# usage: python3 -I decode_crop.py OUT.dem.txt --chars 2 --checksum 3285801 piece1.txt [piece2.txt ...]
# Verifies the checksum the snippet printed; exits non-zero on any mismatch so a bad copy is never rendered.
import argparse, base64, sys, zlib
import numpy as np
ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('pieces', nargs='+')
ap.add_argument('--chars', type=int, required=True); ap.add_argument('--checksum', type=int, required=True)
A = ap.parse_args()
s = ''.join(open(p).read().strip() for p in A.pieces)
try:
    raw = zlib.decompress(base64.b64decode(s, validate=True), -15)
except Exception as e:
    sys.exit(f'corrupt read-out ({e}): re-read the pieces from window._z and copy them exactly')
v = np.cumsum(np.frombuffer(raw, dtype='<i4').astype(np.int64))
if int(v.sum()) != A.checksum: sys.exit(f'checksum {int(v.sum())} != {A.checksum}: a piece was mis-copied')
D = '0123456789abcdefghijklmnopqrstuvwxyz'
def b36(x):
    o = ''
    for _ in range(A.chars): o = D[x % 36] + o; x //= 36
    return o
open(A.out, 'w').write(''.join(b36(int(x)) for x in v))
print(f'ok: {len(v)} pixels ({int(round(len(v) ** 0.5))}²), checksum matches → {A.out}')
