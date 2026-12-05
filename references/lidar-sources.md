# LiDAR sources for every province, territory and state

Pick the first tier that covers the green at ≤ 1 m. Snippet 2 in `scripts/browser_fetch.js` reports
`coverage` and `native_res_m`; move down a tier if coverage < 0.9 or native_res_m > 2.

| Resolution | Verdict |
|---|---|
| 0.5–1 m bare-earth DTM | Good. The card smooths at 2.5 m anyway, so 1 m reads the same as 0.5 m. |
| 2 m | Usable for the big shape only; say so on delivery. |
| > 2 m (3DEP 1/3 arc-second ≈ 10 m, Alaska IfSAR 5 m, MRDEM 30 m) | Don't make a card. Greens are flattened out of recognition; go to tier 3. |

## Tier 1 — web services the snippet fetches directly (tested Dec 2026)

| Where | `SRC` | Open the tab on | Native | Licence / credit for `dem.source` |
|---|---|---|---|---|
| Ontario | `ontario` | `https://ws.geoservices.lrc.gov.on.ca/arcgis5/rest/services/Elevation/Ontario_DTM_LidarDerived/ImageServer?f=json` | 0.5 m | Ontario DTM (Lidar-Derived), OGL-Ontario |
| Rest of Canada (and Ontario gaps) | `nrcan` | `https://datacube.services.geo.ca/ows/elevation?service=WCS&request=GetCapabilities&version=1.1.1` | 1 m (HRDEM Mosaic) | NRCan HRDEM Mosaic (CanElevation), OGL-Canada |
| All 50 states + DC, PR | `usgs` | `https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer?f=json` | 1 m where 3DEP 1 m exists (most of CONUS), else 10 m | USGS 3DEP, public domain |
| Any other ArcGIS ImageServer you find (state/provincial) | `arcgis` + `BASE` | that server's `.../ImageServer?f=json` | check `pixelSizeX` | per the server |

Notes:
- `nrcan` is a WCS that returns an uncompressed GeoTIFF; the snippet decodes it in the page. WCS 1.1.1 boxes are
  pixel centres, which the snippet handles (expect `info.corner` = `[0,0]`, `scale` = `[1,1]`).
- `usgs` throws intermittent 502s; the snippet retries 4×. Its seamless service silently falls back to 10 m where
  no 1 m DEM exists — that is what the `native_res_m` check catches.
- Elevations from all three are metres (`Z_TO_M=1`). A state ImageServer in feet needs `Z_TO_M=0.3048006096`.
- 3DEP coverage gaps worth knowing: much of Alaska is IfSAR only; parts of the mountain West and some urban
  cores are 1/3 arc-second only. HRDEM coverage is strongest in southern Canada; the North is sparse.

## Tier 2 — finer state/provincial products (optional upgrades)

Worth checking when tier 1 is 2 m or older than a recent green rebuild. These are download portals: the user
downloads the tile (DEM GeoTIFF or LAZ) and adds the folder; then use `scripts/crop_local.py`.

- Kentucky — KyFromAbove, ~2 ft (0.6 m) statewide: https://kyfromabove.ky.gov/
- Washington — DNR LiDAR Portal: https://lidarportal.dnr.wa.gov/
- Oregon — DOGAMI (~0.9 m DTMs): https://gis.dogami.oregon.gov/
- New York — NYS GIS LiDAR: https://gis.ny.gov/lidar
- Minnesota — MnGeo / Geospatial Commons: https://gisdata.mn.gov/
- British Columbia — LidarBC (LAZ + 1 m DEM): https://lidar.gov.bc.ca/
- Quebec — Forêt ouverte (LiDAR DTM): https://foretouverte.gouv.qc.ca/
- New Brunswick — GeoNB (province-wide 1 m DEM): https://geonb.snb.ca/
- US any state — USGS LiDAR Explorer (project-level LAZ/DEM, shows quality level): https://apps.nationalmap.gov/lidar-explorer/
- US coasts — NOAA Digital Coast: https://coast.noaa.gov/dataviewer/
- Anywhere — OpenTopography: https://opentopography.org/

## Tier 3 — discovery portals by jurisdiction (manual download → `crop_local.py`)

These are starting points, not guarantees of LiDAR coverage. Some host downloads; others point to federal,
county or regional collections. Unverified beyond the links working at the time of writing.

### Canada
| Province / territory | Portal |
|---|---|
| Alberta | https://geodiscover.alberta.ca/ |
| British Columbia | https://lidar.gov.bc.ca/ · https://catalogue.data.gov.bc.ca/ |
| Manitoba | https://mli2.gov.mb.ca/ |
| New Brunswick | https://geonb.snb.ca/ |
| Newfoundland & Labrador | https://geohub-gnl.hub.arcgis.com/ |
| Nova Scotia | https://geonova.novascotia.ca/ |
| Ontario | https://geohub.lio.gov.on.ca/ (tiles: https://data.ontario.ca/dataset/ontario-digital-terrain-model-lidar-derived) |
| Prince Edward Island | https://data.princeedwardisland.ca/ |
| Quebec | https://foretouverte.gouv.qc.ca/ · https://www.donneesquebec.ca/ |
| Saskatchewan | https://geohub.saskatchewan.ca/ |
| Yukon | https://open.yukon.ca/data/ |
| Northwest Territories | https://www.geomatics.gov.nt.ca/ |
| Nunavut | NRCan only (limited LiDAR) |
| National (project-level HRDEM, point clouds) | https://open.canada.ca/data/en/dataset/957782bf-847c-4644-a757-e383c0057995 |

### United States (check 3DEP first in every state)
| State | Portal | State | Portal |
|---|---|---|---|
| Alabama | https://geodata.alabama.gov/ | Montana | https://nris.mt.gov/ |
| Alaska | https://alaskamapped.org/ | Nebraska | https://gis.ne.gov/ |
| Arizona | https://azgeo.az.gov/ | Nevada | https://nsdi.nv.gov/ |
| Arkansas | https://gis.arkansas.gov/ | New Hampshire | https://granit.unh.edu/ |
| California | https://gis.data.ca.gov/ | New Jersey | https://njgin.nj.gov/ |
| Colorado | https://data.colorado.gov/ | New Mexico | https://rgis.unm.edu/ |
| Connecticut | https://cteco.uconn.edu/ | New York | https://gis.ny.gov/ |
| Delaware | https://firstmap.delaware.gov/ | North Carolina | https://www.nconemap.gov/ |
| Florida | https://geodata.floridagio.gov/ | North Dakota | https://gishubdata.nd.gov/ |
| Georgia | https://data.georgiaspatial.org/ | Ohio | https://ogrip.oit.ohio.gov/ |
| Hawaii | https://geoportal.hawaii.gov/ | Oklahoma | https://oklahoma.gov/okmaps.html |
| Idaho | https://gis.idaho.gov/ | Oregon | https://gis.dogami.oregon.gov/ |
| Illinois | https://data.isgs.illinois.edu/ | Pennsylvania | https://www.pasda.psu.edu/ |
| Indiana | https://gisdata.in.gov/ | Rhode Island | https://www.rigis.org/ |
| Iowa | https://geodata.iowa.gov/ | South Carolina | https://gis.sc.gov/ |
| Kansas | https://www.kansasgis.org/ | South Dakota | https://gis.sd.gov/ |
| Kentucky | https://kyfromabove.ky.gov/ | Tennessee | https://www.tngis.org/ |
| Louisiana | https://atlas.ga.lsu.edu/ | Texas | https://tnris.org/ |
| Maine | https://www.maine.gov/geolib/ | Utah | https://gis.utah.gov/ |
| Maryland | https://imap.maryland.gov/ | Vermont | https://vcgi.vermont.gov/ |
| Massachusetts | https://www.mass.gov/orgs/massgis-bureau-of-geographic-information | Virginia | https://vgin.vdem.virginia.gov/ |
| Michigan | https://gis-michigan.opendata.arcgis.com/ | Washington | https://lidarportal.dnr.wa.gov/ |
| Minnesota | https://gisdata.mn.gov/ | West Virginia | https://wvgis.wvu.edu/ |
| Mississippi | https://www.maris.state.ms.us/ | Wisconsin | https://dnrmaps.wi.gov/ |
| Missouri | https://msdis.missouri.edu/ | Wyoming | https://www.uwyo.edu/wygisc/ |

Directory of all state GIS portals: https://www.gtc3.org/data

## What to download from a portal
Bare-earth DTM/DEM GeoTIFF at ≤ 1 m (not a DSM — it includes trees and flagsticks), or the LAZ point cloud
(crop_local uses ASPRS class 2 ground only). Check the CRS and vertical units in the metadata; US state data is
often State Plane in US survey feet — crop_local reads that from the file and converts, and prints a note when
it has to assume the vertical unit.

## Aerial photos for outlines (trace_green.py)

| Where | Snippet 4 `SRC` | Resolution | Bands | Years | Licence |
|---|---|---|---|---|---|
| Ontario (south/central; most golf areas) | `ontario2023`, `ontario2018` | 0.16 m (2023) | RGB + NIR | capture both; the vote across years is the most accurate | OGL-Ontario |
| All US states (lower 48 + HI; AK partial) | `naip` | 0.3–0.6 m | RGB + NIR | latest only | public domain |
| Rest of Canada | — | — | — | — | not wired in yet: use OSM outline |

Tested Dec 2026: Maple Downs #1/#3 (Ontario, NIR chosen automatically), Torrey Pines #3 (NAIP, colour chosen
automatically — NAIP's NIR is weak at 0.6 m). Both services are ArcGIS ImageServers; the capture goes through a
screenshot because image bytes can't be copied out of the browser efficiently.
