# Open environmental factor data

Use this when the user has hazard points or county-level hazard records but no factors. Every source below needs no login and no key, and can be read for a small area. Read `Rules` first: each request reveals the study area to an outside service. `bbox` is always (west, south, east, north) in degrees. "Tested" means the code shown here returned real values on 2026-12-24.

| Need | First choice | Resolution / years | How | Fallback |
|---|---|---|---|---|
| Elevation, slope, relief | Copernicus DEM GLO-30 | 30 m / static (2011-2015) | `cog` | Terrain Tiles |
| Rainfall | CHIRPS v3 (60S-60N) | 0.05 deg / daily, monthly, 1981 on | `cog` | TerraClimate `ppt` |
| Air temperature | TerraClimate `tmax`, `tmin` | 1/30 deg / monthly, 1950 on | `terra` | NASA POWER (daily) |
| Soil moisture | TerraClimate `soil` | 1/30 deg / monthly, 1950 on | `terra` | NASA POWER (daily) |
| Land cover | ESA WorldCover | 10 m / 2021 | `cog` | MCD12Q1 (yearly) |
| Vegetation index | MODIS MOD13Q1 NDVI | 250 m / 16-day, 2000 on | `modis` | none tested |
| Population | WorldPop R2025A | 1 km / yearly, 2015-2030 | file | WorldPop 2000-2020 service |
| Roads, rivers | OpenStreetMap | vector / current | Overpass | Natural Earth |
| Rock type | Macrostrat | regional maps (Americas, Europe, others); only a world map in much of Asia | `rocks` | none tested |
| Faults | GEM Global Active Faults | vector / static | bbox read | none |
| Boundaries | geoBoundaries gbOpen | ADM0-ADM5 | API | GADM 4.1 |

## Helper: read a window of a remote GeoTIFF
`SKILL/scripts/hz.py` (needs `requests`, `rasterio`) fetches only the blocks it needs, several at a time: `values, transform, crs = cog(url, bbox)`. Put the scripts folder on `sys.path` as in `data.md`. The shorter `rasterio.open("/vsicurl/" + url)` also works, but was slow on a throttled line and failed on some Windows machines ("revocation status is unknown").
## Elevation: Copernicus DEM GLO-30
Metres, surface model (includes trees and buildings). One file per 1-degree tile: loop over tiles if the bbox crosses one. A few tiles are withheld; use the fallback there. Licence: free for any use with the notice "(c) DLR e.V. 2010-2014 and (c) Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved". Fallback, Terrain Tiles (tested): `/vsicurl/https://s3.amazonaws.com/elevation-tiles-prod/geotiff/{z}/{x}/{y}.tif`, standard web-map tile numbers, 512 x 512 px, metres, EPSG:3857. Web Mercator cells are stretched by 1/cos(latitude): `s.terrain` allows for that. Mixed sources; list their credits. For a province take zoom 9 or 10 (about 300 or 150 m at the equator) instead of the 30 m model: save the tiles, `s.terrain([files])`. They also hold the depth of the sea: along a coast set heights below 0 to no value first.
```python
import math, numpy as np
from hz import cog; bbox = (103.42, 31.02, 103.46, 31.06)
la, lo = math.floor(bbox[1]), math.floor(bbox[0])
t = f"Copernicus_DSM_COG_10_{'N' if la>=0 else 'S'}{abs(la):02d}_00_{'E' if lo>=0 else 'W'}{abs(lo):03d}_00_DEM"
z, tr, crs = cog(f"https://copernicus-dem-30m.s3.amazonaws.com/{t}/{t}.tif", bbox, threads=16)
dy, dx = np.gradient(z.filled(np.nan), -tr.e*111320, tr.a*111320*math.cos(math.radians(sum(bbox[1::2])/2)))
slope = np.degrees(np.arctan(np.hypot(dx, dy))); print(z.shape, z.min(), z.max(), slope.mean())    # relief = max - min in a moving window
```
Keep each tile as a GeoTIFF in your folder and `s.terrain([tiles])` of freshkit makes slope and relief from them, over the borders of the tiles.
## Rainfall: CHIRPS v3
Millimetres per month or per day, land only, 60S-60N. Daily values are pentad totals split by reanalysis timing, so prefer 5-day or monthly totals; do not over-read a single day. Licence CC BY 4.0. Cite Funk et al. 2026, doi:10.1038/s41597-026-07096-4; data doi:10.15780/G2JQ0P. Old `CHIRPS-2.0/` paths no longer work.
```python
from hz import cog
root, bbox = "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/", (103, 30.5, 104, 31.5)
month = root + "monthly/global/cogs/chirps-v3.0.2020.08.cog"
day = root + "daily/final/rnl/cogs/2020/chirps-v3.0.rnl.2020.08.16.cog"
p, tr, crs = cog(month, bbox, threads=6); print(p.shape, p.min(), p.max())    # more threads trigger HTTP 429
```
Totals of a whole year are ready in `annual/global/tifs/chirps-v3.0.{year}.tif` (same `cog`): for a long-term mean read ten of these, not 120 months.
## Temperature, soil moisture, monthly rainfall: TerraClimate v1.1
`ppt` mm per month, `tmax`/`tmin` deg C, `soil` mm at month end (modelled, whole root zone). One file per variable and year. Take the grid from the file: v1.1 is 1/30 deg, older code assumes 1/24. Licence CC BY 4.0. Cite data doi:10.5281/zenodo.23961197 and Abatzoglou et al. 2018, doi:10.1038/sdata.2017.191.
```python
import netCDF4, time
def terra(var, year, bbox):                                 # returns 12 x rows x cols, lat, lon, unit
    u = f"http://thredds.northwestknowledge.net:8080/thredds/dodsC/TERRACLIMATE_ALL/data/TerraClimate_{var}_{year}.nc"
    for k in range(5):
        try: d = netCDF4.Dataset(u); break
        except OSError: time.sleep(2 + k)
    la0, lo0 = float(d["lat"][0]), float(d["lon"][0]); ix = lambda x: int(round(x / (float(d["lon"][1]) - lo0)))
    r, c = slice(ix(la0-bbox[3]), ix(la0-bbox[1])+1), slice(ix(bbox[0]-lo0), ix(bbox[2]-lo0)+1)
    return d[var][:, r, c], d["lat"][r], d["lon"][c], d[var].units
a, lat, lon, unit = terra("soil", 2020, (103, 31, 103.5, 31.5)); print(a.shape, a.min(), a.max(), unit, lat[[0, -1]], lon[[0, -1]])
```
## Daily temperature and soil wetness at a point: NASA POWER
MERRA-2, about 0.5 x 0.625 deg, 1981 on. `T2M` deg C, `PRECTOTCORR` mm/day, `GWETTOP`/`GWETROOT` 0-1 (relative wetness), -999 = missing. Too coarse to separate neighbouring points or small counties. Open data; acknowledge the NASA Langley POWER project with version and access date. Cite Gelaro et al. 2017, doi:10.1175/JCLI-D-16-0758.1.
```python
import requests, pandas as pd
q = dict(parameters="T2M,PRECTOTCORR,GWETTOP,GWETROOT", community="AG", latitude=31.05, longitude=103.45, start="20200801", end="20200831", format="JSON")
j = requests.get("https://power.larc.nasa.gov/api/temporal/daily/point", params=q, timeout=60).json()
d = pd.DataFrame(j["properties"]["parameter"]).replace(-999, float("nan")); print(d.describe())
```
## Land cover: ESA WorldCover 2021
Codes: 10 tree, 20 shrub, 30 grass, 40 crop, 50 built, 60 bare, 70 snow/ice, 80 water, 90 wetland, 95 mangrove, 100 moss/lichen. Use class shares per unit, never the mean code. The 2020 map (v100) used another algorithm: do not read 2020-2021 differences as change. Licence CC BY 4.0. Cite Zanaga et al. 2022, doi:10.5281/zenodo.7254221.
```python
import numpy as np
from hz import cog; bbox = (103.42, 31.02, 103.46, 31.06)
la, lo = int(bbox[1]//3*3), int(bbox[0]//3*3)               # 3-degree tiles
t = f"{'N' if la>=0 else 'S'}{abs(la):02d}{'E' if lo>=0 else 'W'}{abs(lo):03d}"
c, tr, crs = cog(f"https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{t}_Map.tif", bbox); k, n = np.unique(c.compressed(), return_counts=True); print(dict(zip(k.tolist(), (n/n.sum()).round(3).tolist())))
```
## NDVI and yearly land cover: MODIS subsets (ORNL DAAC)
Centre point plus a half-width of up to 100 km, at most 10 dates per request. `MOD13Q1` NDVI: multiply by 0.0001, below -2000 = missing. `MCD12Q1` band `LC_Type1`: IGBP classes 1-17, 500 m, yearly from 2001, date `A{year}001`. Open NASA data. Cite doi:10.5067/MODIS/MOD13Q1.061 or doi:10.5067/MODIS/MCD12Q1.061, and the service doi:10.3334/ORNLDAAC/1600.
```python
import requests, numpy as np
def modis(product, band, lat, lon, start, end, km=1):       # dates as AYYYYDDD (day of year)
    q = dict(latitude=lat, longitude=lon, band=band, startDate=start, endDate=end, kmAboveBelow=km, kmLeftRight=km)
    r = requests.get(f"https://modis.ornl.gov/rst/api/v1/{product}/subset", params=q, headers={"Accept": "application/json"}, timeout=60)
    r.raise_for_status(); return {s["calendar_date"]: np.array(s["data"], float) for s in r.json()["subset"]}
for day, v in modis("MOD13Q1", "250m_16_days_NDVI", 31.05, 103.45, "A2020209", "A2020241").items(): print(day, v.size, np.nanmean(np.where(v < -2000, np.nan, v)) * 1e-4)
```
## Population: WorldPop
Persons per cell, so sum over a unit, never average. The R2025A country file is downloaded whole (0.6 MB for Nepal, more for large countries). Before 2015 (tested): GET `https://worldpop.arcgis.com/arcgis/rest/services/WorldPop_Total_Population_1km/ImageServer/exportImage` with `bbox`, `bboxSR=4326`, `imageSR=4326`, `time` (1 January of the year, UTC, in ms), `size` (degrees x 120), `format=tiff`, `pixelType=F32`, `interpolation=RSP_NearestNeighbor`, `f=image`; values above 1e30 are missing. Never join the two series: for the window above, 2020 is 1.47 million in R2025A but 5.18 million in the older one. Check totals against a census. Licence CC BY 4.0. Cite doi:10.5258/SOTON/WP00840 (R2025A) or doi:10.5258/SOTON/WP00647 (2000-2020).
```python
import io, requests, rasterio; from rasterio.windows import from_bounds
iso, year, bbox = "NPL", 2020, (85.3, 27.65, 85.4, 27.75)
u = f"https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/{year}/{iso}/v1/1km_ua/constrained/{iso.lower()}_pop_{year}_CN_1km_R2025A_UA_v1.tif"
with rasterio.open(io.BytesIO(requests.get(u, timeout=120).content)) as r:
    p = r.read(1, window=from_bounds(*bbox, r.transform), masked=True); print(p.shape, p.sum(), r.res)
```
## Distance to roads and rivers: OpenStreetMap
Current map, not the map at the time of the hazard. Mapping is less complete in remote areas. Buffer the bbox so the nearest line outside it is not lost, and project to metres before measuring. Licence ODbL, credit "(c) OpenStreetMap contributors". Public server: under about 10,000 requests and 1 GB a day. Fallback for large regions (tested, public domain): `https://naciscdn.org/naturalearth/10m/physical/ne_10m_rivers_lake_centerlines.zip`, 2.3 MB, major rivers only; `gpd.read_file(io.BytesIO(hz.Remote(u, threads=16).read()), bbox=...)`.
```python
import requests, geopandas as gpd
from shapely.geometry import LineString, Point
w, s, e, n = 103.45, 31.00, 103.50, 31.05; b = f"({s},{w},{n},{e})"; q = f'[out:json][timeout:50];(way["highway"~"^(motorway|trunk|primary|secondary|tertiary)$"]{b};way["waterway"="river"]{b};);out geom tags;'
r = requests.post("https://overpass-api.de/api/interpreter", data={"data": q}, headers={"User-Agent": "hazard-factors/1.0"}, timeout=60)
g = gpd.GeoDataFrame([{"road": x["tags"].get("highway"), "river": x["tags"].get("waterway"), "geometry": LineString([(p["lon"], p["lat"]) for p in x["geometry"]])} for x in r.json()["elements"]], crs=4326)
m = g.estimate_utm_crs(); pt = gpd.GeoSeries([Point(103.47, 31.02)], crs=4326).to_crs(m)[0]
print(len(g), g[g.road.notna()].to_crs(m).distance(pt).min(), g[g.river.notna()].to_crs(m).distance(pt).min())
```
## Rock type: Macrostrat
Polygons with `name`, `age`, `lith_class1` (sedimentary, igneous, metamorphic) and `lith_type1`, put together from published maps. Read `attrs["scale"]` first: in China, Nepal and much of Asia only a world map at 1:50 million is there, too coarse to explain single slopes; ask the user for a geological map, or leave rock out. Fields can be empty; `name` then decides. Use a 0/1 column or the share of the unit per class. Licence CC BY 4.0; cite Peters et al. 2018, doi:10.1029/2018GC007467, and the source map (`ref_title`, `ref_authors`, `ref_year`).
```python
from hz import rocks                                        # also needs geopandas
g = rocks((-75.95, 6.05, -75.15, 6.65)); print(len(g), g.attrs["scale"], g["lith_class1"].value_counts(dropna=False).to_dict())
```
## Distance to faults: GEM Global Active Faults
Active faults only; gaps in parts of the world (e.g. Canada, Madagascar, Malay Archipelago), so "no fault nearby" may mean "not mapped". Licence CC BY-SA 4.0. Cite Styron & Pagani 2020, doi:10.1177/8755293020944182.
```python
import geopandas as gpd
u = "/vsicurl/https://raw.githubusercontent.com/GEMScienceTools/gem-global-active-faults/master/geopackage/gem_active_faults_harmonized.gpkg"
g = gpd.read_file(u, bbox=(102, 30, 105, 33)); print(len(g), g["slip_type"].value_counts().to_dict())
```
## Boundaries: geoBoundaries
Check `boundaryYearRepresented`: units may be older than the hazard records. Join on codes, not names. Licence differs by country (`boundaryLicense`). Cite Runfola et al. 2020, doi:10.1371/journal.pone.0231866. Fallback (tested): `https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_{ISO3}_{level}.json.zip`, academic and non-commercial use only, no redistribution. For published maps, follow the national rules on boundary depiction.
```python
import io, requests, geopandas as gpd
m = requests.get("https://www.geoboundaries.org/api/current/gbOpen/NPL/ADM2/", timeout=60).json()
g = gpd.read_file(io.BytesIO(requests.get(m["simplifiedGeometryGeoJSON"], timeout=60).content)); print(len(g), m["boundaryYearRepresented"], m["boundaryLicense"])     # full detail: m["gjDownloadURL"]
```
## Rules
1. **Ask before sending.** Bounding boxes and coordinates go to outside services and reveal the study area. Say which service gets what, and wait for a yes. If the locations are sensitive, request a larger region, or let the user download the files.
2. **One definition per factor.** Same product, version, resolution and statistic for all units and years. Never fill gaps of one product with another without saying so.
3. **Match the years.** Dynamic factors must cover the response years, and precede the event for event-level work. Static layers may be used across years, but say so. Do not use a 2021 map as if it were yearly data.
4. **Match the scale.** Do not give neighbouring points different meanings from one coarse cell. For counties: mean for climate and terrain, class shares for land cover, sum for population.
5. **Record it.** Save source, version, URL, variable, unit, bbox, years, licence and download date beside the factor table.
6. **Check it.** Print shape, minimum, maximum, missing share and coordinates. Stop if a value is implausible. If a source fails twice, use the fallback and tell the user. Never invent values.
