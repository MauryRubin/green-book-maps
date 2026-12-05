---
name: green-book-maps
description: Build pocket green-book cards (slope %, downhill arrows, 0–7+ colour heat map) for a golf hole anywhere in Canada or the US from free LiDAR (Ontario DTM, NRCan HRDEM, USGS 3DEP, or a downloaded state/provincial tile), with the green and bunkers auto-traced from aerial photos; optional PuttView calibration. Use for "make a green map for Maple Downs hole 4" or "Torrey Pines South 3".
---

# Green book maps from LiDAR

Makes a 4¼ × 7 in card in the PuttView green-book style, Rules-of-Golf compliant (Rule 4.3, green drawn at 1:480):
- top panel: 1-yd grid, downhill arrows tinted by slope, slope % numbers, depth in orange, compass, P (front) and red dot (back) on the centreline;
- bottom panel: same arrows over a 0–7+ % heat map (grey→blue→green→orange→red→pink→purple), big orange hole number;
- colour bar, 3/8 in check bar ("print at 100% / Actual size"), data credits.

Outputs `<Course> Hole N green book.pdf` (print) and `.png` (phone). Send both with SendUserFile.

## Files
- `references/lidar-sources.md` — **which elevation source to use for every province, territory and state**, resolution rules, and download portals. Read it at the start of every job outside the GTA.
- `scripts/browser_fetch.js` — JS snippets for the built-in browser: (1) OSM green/bunker/hole outlines, (2) DEM crop from Ontario / NRCan / USGS / any ArcGIS ImageServer with coverage + native-resolution check, (3) read-out, (4) aerial photo capture (colour + near-infrared) for tracing.
- `scripts/decode_crop.py` — decodes and checksum-verifies the compressed DEM read-out.
- `scripts/trace_green.py` — **default outline method**: traces the green and bunkers from the captured photos, writes them into the config and makes a review image. Tuned against a PuttView trace: 0.5 m mean edge error with two photo years, ~0.6 m with one (OSM: 1.6 m).
- `scripts/locate.py` — green outline → UTM zone, EPSG, CX/CY, crop half-width. `python3 -I locate.py config.json` or `"lat,lon;lat,lon;..."`.
- `scripts/crop_local.py` — DEM crop from a downloaded GeoTIFF or LAS/LAZ (any CRS, metres or feet). Fallback when no web service covers the course at ≤ 1 m.
- `scripts/render_card.py` — config-driven renderer. `python3 -I render_card.py config.json outdir`
- `scripts/fit_puttview.py` — fits LiDAR to slope numbers read off a PuttView photo; `--write` stores the calibration in the config.
- `examples/maple-downs-h1.json` + `.dem.txt` — Maple Downs hole 1 (Ontario, 0.5 m LiDAR, OSM outline). Copy it as the template for new holes. `examples/*-card.jpg` / `*-outline.jpg` show finished output.

## Where the data comes from
- Elevation: see `references/lidar-sources.md`. Short version: Ontario → `ontario` (0.5 m); elsewhere in Canada → `nrcan` HRDEM Mosaic (1 m); any US state → `usgs` 3DEP (1 m where it exists). If those fail the coverage/resolution check, the user downloads a tile from the state/provincial portal and you run `crop_local.py`.
- Outlines: traced from aerial photos with `trace_green.py` (Ontario: provincial orthophotos 2023 + 2018, 16 cm, with near-infrared; US: USGS NAIP Plus, 0.3–0.6 m, one year). Elsewhere in Canada, no open photo service is wired in yet: use the OSM outline and say it's the weaker method.
- OpenStreetMap via Overpass (`golf=green|bunker|hole`) is still used to find the green (seed point) and the approach line: the hole way (`golf=hole`, `ref=N`) — use its second-to-last node as the approach point. Many courses only number some holes; then identify the green from the routing (tees next to the previous green) and the scorecard yardage, and say which green you picked. If OSM has no green there, find it by eye on a wider photo capture (H≈80) and pass its location as `--seed lat,lon`.
- **The cloud workspace cannot reach the elevation hosts or Overpass.** Fetch through the built-in browser on the user's computer (`mcp__remote-devices__Claude_Browser__*`; load the built-in-browser skill first). The computer must be awake with the Claude desktop app open; if the bridge is offline, say so and stop rather than drawing from memory — invented slope numbers are worse than nothing.

## Config fields (dem block)
`files`, `cx`, `cy` (crop centre, metres), `epsg` (NAD83 / UTM, 269xx; default 26917 for old configs), `half_m` (crop half-width, usually 25), `res_m` (0.5 Ontario, 1.0 NRCan/USGS), `chars` (2 or 3, from the snippet), `source` (credit line printed on the card).

## Steps
1. Identify the jurisdiction from the course name and pick the source from `references/lidar-sources.md`.
2. Open a browser tab on that source's URL with `preview_start` so the DEM fetch is same-origin.
3. Run snippet 1 with the green's lat/lon (it tries several Overpass mirrors; they are flaky — retry a minute later if all fail). Pick the `golf=green` way, nearby bunkers, and the `golf=hole ref=N` way. If several courses share the property (e.g. North/South), match the hole by its course tag or by position.
4. Write the config (copy the example; set `course`, `hole`, `osm` with the OSM green, bunkers and approach), then `python3 -I scripts/locate.py config.json` for `epsg`, `cx`, `cy`, `half_m`.
4a. Trace the outline from photos: open the photo service tab (snippet 4 header), run snippet 4 with the same CX/CY/EPSG for each year available, capture each with `zoom` and copy the saved screenshot. Then
   `python3 -I scripts/trace_green.py config.json --cap y2023.png [--cap y2018.png] --cx CX --cy CY --half 22 --epsg EPSG --source "<photo credit>, auto-traced" --write`.
   Needs `pip install --break-system-packages opencv-python-headless scikit-image` if missing. If the snippet reports innerWidth < 1020, shrink both panels (500→400 px, second at left 410) so they fit side by side.
   When colour and NIR both find the green, the script keeps only what both agree on (each tends to over-include a different side of the collar); `--bands nir|rgb|both` overrides. A disagreement WARNING means look harder, not that it failed.
   Read the review image (`<config>_outline.jpg`): the yellow line should sit on the edge of the putting surface (not the collar) and red on each bunker. If it printed a disagreement WARNING, or the line is visibly off, re-seed (`--seed`) or fall back to OSM and say so.
5. Run snippet 2 with SRC/CX/CY/EPSG/H. Check the result:
   - `coverage` ≥ 0.9 and `native_res_m` ≤ 1 → go on. `native_res_m` = 2 → go on but tell the user it's a coarse read.
   - otherwise → next tier (Ontario gap → `nrcan`; 3DEP at 10 m → state portal download + `crop_local.py`).
   Note `chars`, `length` and `checksum`.
6. Read the DEM out with snippet 3 (compressed): copy `window._z` in ≤9,000-char slices into files, then `python3 -I scripts/decode_crop.py <name>.dem.txt --chars CH --checksum CS slice*.txt` — it refuses anything that doesn't match the snippet's checksum. (Uncompressed fallback: 5,000-char slices of `window._crop` concatenated.)
7. Fill the `dem` block (including `epsg`, `res_m`, `chars`, `source`). Remove `calib`, `trace`, `puttview_numbers_px` unless you have a PuttView photo. Keep `sigma_m: 2.5`.
8. Render, then Read the PNG to check it before sending. If the renderer warns that the green's edge sits on a bank (>10 % readings over a quarter of the outer 1.5 m), check the elevation profile there before sending: if the ground really does keep rising past the outline, keep the card and tell the user which edge reads steep and why. Send the card (PDF + PNG) **and the review image**, so the user can see at a glance that the right green was traced and say if anything should be nudged.

### Local file path (tier 2/3 sources)
When the user has downloaded a DEM GeoTIFF or LAZ tile (ask them to add the folder in the desktop app, then stage the file): `pip install --break-system-packages rasterio laspy lazrs` if missing, then
`python3 -I scripts/crop_local.py TILE --cx CX --cy CY --epsg EPSG --half 25 --res 0.5 --out <name> --source "<credit>"`.
It reprojects from any CRS, converts feet to metres (printing a note when it assumes the vertical unit — check the metadata), keeps only class-2 ground points for LAZ, refuses tiles that don't cover the green, and prints the `dem` block to paste. Use `--res 0.5` for LAZ ≥ 4 pts/m², else 1.

## Calibrating to a PuttView page (optional — only when the user happens to have the photo)
The user normally won't have PuttView for courses they visit; the photo-traced outline is the default and needs no calibration. When a PuttView page is available:
With OSM outlines, uncalibrated cards were ~1.8 % off per point on hole 1. Three causes:
- OSM outlines are hand-traced and can be ~2 yd too long / shifted 1–2 yd, so edge points land on collar banks (fake 10–12 % readings).
- The fairway-based centreline can be a few degrees off PuttView's.
- Smoothing: 2.5 m matches PuttView's numbers; 0.8 m shows LiDAR noise and inflates peaks. Don't go below 2 m.

How:
1. From the photo's top panel, measure px per yard from the axis labels (0 and 30), and the pixel of the front "P" (= `trace.origin_px`) and back red dot (`trace.back_px`).
2. Trace the inner green outline as ~35 pixel points (`trace.green`) and the bunkers (`trace.bunkers` polygons, or `trace.bunker_ellipses` as [cx, cy, rx, ry]).
3. Read every printed slope number as `x y value;` into `puttview_numbers_px` (60-ish points).
4. `python3 -I scripts/fit_puttview.py config.json --write`, then render. Expect rmse ≈ 0.4–0.6 % and correlation ≈ 0.95. If rmse stays above ~1 %, the trace or the green identification is wrong — check before sending.
5. The fitted `scale` is usually < 1 (photo perspective). Keep the card in real yards (as the script does); drawing at PuttView's scale would make the green larger than 1:480 and break Rule 4.3. The orange depth label will then read a bit under PuttView's number — explain that if asked.

## Explaining results
Tell the user how the green reads in a few bullets (steep zones, flattest band, where balls collect), and flag edge artefacts (thin streaks along the collar). Say which LiDAR source and year fed the card — a green rebuilt after the flight won't match. Note that LiDAR is ±3–10 cm (1 m products sit at the rough end), so treat the card as the big picture and let feet do the fine read. Remind them to print at 100% and check that the blue bar measures 3/8 in, and that a Local Rule G-11 event may ban homemade books.
