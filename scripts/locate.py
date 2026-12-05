# Green centroid → NAD83 / UTM zone, EPSG code and rounded CX/CY for the DEM snippet.
# usage: python3 -I locate.py "lat,lon;lat,lon;..."      (the OSM golf=green way, any order)
#        python3 -I locate.py config.json                 (reads osm.green)
# Works anywhere in Canada and the US (zones 1-23 → EPSG 26901-26923).
import sys, json, math
from pyproj import Transformer
from shapely.geometry import Polygon
a = sys.argv[1]
if a.endswith('.json'):
    pts = json.load(open(a))['osm']['green']
else:
    pts = [[float(t) for t in p.split(',')] for p in a.strip(' ;').split(';')]
lat = sum(p[0] for p in pts) / len(pts); lon = sum(p[1] for p in pts) / len(pts)
zone = int(math.floor((lon + 180) / 6)) + 1
if not 1 <= zone <= 23 or lat < 0:
    sys.exit('outside North American NAD83 UTM zones (lat %.4f lon %.4f)' % (lat, lon))
epsg = 26900 + zone
T = Transformer.from_crs(4326, epsg, always_xy=True)
xy = [T.transform(lo, la) for la, lo in pts]
c = Polygon(xy).centroid if len(xy) >= 3 else None
cx, cy = (round(c.x), round(c.y)) if c else tuple(round(v) for v in xy[0])
span = max(max(abs(x - cx), abs(y - cy)) for x, y in xy)
H = 25 if span < 22 else int(math.ceil((span + 8) / 5) * 5)   # crop half-width with margin for the collar
print(json.dumps(dict(zone=zone, epsg=epsg, cx=cx, cy=cy, half_m=H, green_radius_m=round(span, 1))))
