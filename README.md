# green-book-maps

Pocket green-book cards for any golf hole in Canada or the US, built from free government LiDAR and aerial photos. Each card shows slope percentages, downhill arrows and a 0–7 % heat map of the green, printed at the 1:480 scale the Rules of Golf allow (Rule 4.3).

It's packaged as a Claude skill: you ask Claude for "a green map for Maple Downs hole 18" and it fetches the data, traces the green, renders the card and sends you a print-ready PDF plus a phone-sized PNG. The scripts also run on their own if you want to drive them by hand.

| Card | Traced outline |
|---|---|
| ![Hole 18 card](examples/maple-downs-h18-card.jpg) | ![Hole 18 outline](examples/maple-downs-h18-outline.jpg) |

## How it works

1. **Find the green.** OpenStreetMap golf features give the green's location and the line of play.
2. **Get the ground.** A bare-earth LiDAR elevation tile around the green:
   - Ontario: provincial DTM, 0.5 m
   - Rest of Canada: NRCan HRDEM Mosaic, 1 m
   - United States: USGS 3DEP, 1 m where available
   - Anywhere else: a GeoTIFF or LAS/LAZ tile you download from a state or provincial portal

   The fetch checks coverage and the real resolution of what came back, and refuses coarse fill (for example 3DEP's 10 m fallback), because it flattens greens.
3. **Trace the green and bunkers from aerial photos.** Ontario uses the provincial orthophotos (16 cm, with near-infrared, 2023 and 2018). The US uses USGS NAIP Plus (0.3–0.6 m). Several segmentations run on each photo and band and vote. When colour and infrared both find the green, only the area they agree on is kept, because each tends to bleed into a different part of the collar.
4. **Render.** Slopes come from the elevation grid smoothed at 2.5 m, sampled on a 1-yard grid in a frame aligned with the direction of play.

### Accuracy

Scored against a hand-traced commercial green-book outline for Maple Downs #1:

| Outline source | Mean edge error | Worst point |
|---|---|---|
| OpenStreetMap | 1.6 m | 4.5 m |
| Photo trace, one year | 0.55 m | 2.0 m |
| Photo trace, two years | 0.48 m | 1.8 m |

LiDAR itself is good to about ±3–10 cm vertically. Treat the card as the big picture and read the fine break with your feet.

## Repo layout

```
SKILL.md                    instructions Claude follows (also the best step-by-step doc for humans)
references/lidar-sources.md which elevation and photo source to use for every province, territory and state
scripts/
  browser_fetch.js          snippets run in a browser tab: OSM features, DEM crop, compressed read-out, photo capture
  locate.py                 green outline → UTM zone, EPSG code, crop centre
  decode_crop.py            decodes and checksum-verifies the compressed DEM read-out
  crop_local.py             DEM crop from a downloaded GeoTIFF or LAS/LAZ (any CRS, metres or feet)
  trace_green.py            green + bunker outlines from photo captures, with a review image
  render_card.py            renders the card (PDF + PNG) from a JSON config
  fit_puttview.py           optional: calibrate against a photo of a commercial green-book page you own
examples/                   Maple Downs #1 config + DEM, sample outputs
```

## Using it as a Claude skill

Download the repo as a zip (or zip the folder yourself) and add it as a skill in Claude. The data hosts are fetched through a browser, so Claude needs browser access on your computer (the Claude desktop app's built-in browser, or Claude in Chrome).

## Running the scripts yourself

```bash
pip install numpy scipy matplotlib pyproj shapely opencv-python-headless scikit-image
# optional, for downloaded tiles:
pip install rasterio laspy lazrs

# render the bundled example
python3 scripts/render_card.py examples/maple-downs-h1.json out/
```

For a new hole:
1. Run `locate.py` on the OSM green to get the crop centre and UTM zone.
2. Fetch the DEM with snippet 2 in `browser_fetch.js` (or use `crop_local.py` on a downloaded tile).
3. Capture the photos with snippet 4 and run `trace_green.py`.
4. Render.

`SKILL.md` has the details, including the checks to make before trusting a card.

## Data sources and credits

- Elevation: Ontario Digital Terrain Model (Lidar-Derived), Open Government Licence – Ontario · NRCan HRDEM / CanElevation, Open Government Licence – Canada · USGS 3D Elevation Program, public domain
- Aerial photos: Ontario GEO imagery (SCOOP/SWOOP), Open Government Licence – Ontario · USGS/USDA NAIP, public domain
- Course features: © OpenStreetMap contributors, ODbL

Cards print these credits in their footer. The example DEM in `examples/` is Ontario DTM data under the OGL-Ontario.

## Rules note

Homemade green books are legal under Rule 4.3 when the green is drawn at 1:480 or smaller and the paper fits in a pocket (4¼ × 7 in), which is what the cards are built to. Some events adopt Local Rule G-11 and ban green-reading materials entirely, so check before you play a competition.

## Licence

Code: MIT (see `LICENSE`). Data and imagery keep their own licences, listed above.
