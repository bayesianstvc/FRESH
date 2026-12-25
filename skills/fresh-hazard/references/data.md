# Making the tables

FRESH reads **observations.csv**, one row per observation (a point, a unit, or a unit in a year), and optionally **grid.csv**, one row per grid cell (and year) with the same coordinate and factor columns. The script below makes both; `freshkit.py check` says whether FRESH will take them.

**Contents**: 1 The script · 2 Spreadsheets as people make them · 3 Joining by place names · 4 A list of events · 5 Units from a map layer · 6 Factors from rasters · 7 Distances · 8 Years · 9 The grid table · 10 One row per event · 11 Before you go on

## 1 The script

Work in a folder of its own beside the data. Every call on `Study` writes what it did to `steps.json` and prints one line. Read those lines: they show rows lost and names not matched.

```python
import sys; sys.path.insert(0, r"SKILL\scripts")
from freshkit import Study
s = Study(r"D:\their data\fresh-work")
```

`s.note("what was done", rows=12)` records a step you do yourself with pandas. A script that runs again replaces its own steps; the steps of other scripts in the same folder stay. `Study(folder, fresh=True)` begins the diary anew. For sensitive data, `Study(folder, show=False)` prints and records counts only, never what stood in a cell; `freshkit.py check` still quotes the first cells that are no numbers.

## 2 Spreadsheets as people make them

```python
d = s.read(r"D:\their data\floods 2020.xlsx", sheet="Table 2")   # finds the header under title lines, fills merged cells, reads "1,234 mm" as 1234 and 30万 as 300000, 5千米 as 5
d = s.drop_rows(d, d["county"].isin(["Total", "合计"]), "rows of totals")
d = s.numbers(d, "rain")                    # stops and lists the cells that are not numbers; force=True makes them missing and counts them
d = s.degrees(d, ["lon", "lat"])            # 108°31'32"E, 东经108度31分 -> 108.5256
d = s.exchange(d, "lon", "lat")             # when the two are swapped
d = s.rename(d, {"降水量(mm)": "rain_mm"})   # only when it helps; the user's names may stay
```

- Two header rows: `s.read(path, header=[2, 3])` (counted from 0, empty rows not counted) joins them. `header=False` when no row holds names: the columns become `column_1`, `column_2` … (`header_row: none` says that this was seen). `rows_above_header_as_full_as_it` names rows that may be data: look at them. Always compare `header_row` with the first rows that `inspect` shows: a list of words alone (names, no numbers, no names of columns) cannot be told from a header.
- A decimal comma (`3,7`) is recognized in every column that shows it. Where `8,512` could be 8512 or 8.512, the column stays text and `left_as_text` says so: look at the source, then `s.numbers(d, "pop")` (8512) or `s.numbers(d, "pop", decimal_comma=True)` (8.512).
- Several units in one column (`800 m`, `1.2 km`) stay text: `s.numbers(d, "distance", units={"m": 1, "km": 1000})`; `""` stands for cells without a unit (`units={"": 1, "km": 1000}`). Chinese multipliers count by themselves: `1.2万亩` is 12,000 亩. The unit of a column is not written down anywhere else: note it for the labels of the report.
- `27.47S` and `78.4 West` stay text until `s.degrees` turns them into −27.47 and −78.4. `78.4 O` (east in German, west in Spanish) and `47,31` stay empty and are counted: correct them by the source, or give `decimal_comma=True`.
- `merged_numbers`: a number that stood once in a merged cell is now in every row of it. A total for three counties is not the value of each: split it or leave it out.
- The step names the encoding. When it says "a guess", look at a few names; if they are wrong, give `encoding="cp1251"` or what fits.
- Numbers with a remark (`12*`, `约30`) stay text. Decide with the notes of the source, and write it down with `s.note`.
- `read_as_missing` counts words such as 无 or none that became empty. In a column of events they often mean 0: then `d["n"] = d["n"].fillna(0)` and `s.note(...)`.
- `0` can mean "nothing happened" or "not recorded". Only the first stays 0; leave the other empty.

## 3 Joining by place names

```python
d = s.match(d, coords, left_on="county", right_on="name", take=["lon", "lat", "area_km2"])
```

Exact names first, then names that differ only in the ending one list leaves out (南宁 = 南宁市, 恭城县 = 恭城瑶族自治县, Harris = Harris County). `taken_as` lists every such pair: read it, a short name can still mean another place. Places of different kinds are never joined by themselves (长沙市 and 长沙县, 临桂县 and 临桂区); "Baltimore" stays open when the list has both the city and the county. What does not match is printed with its nearest name. Correct those in the script, after making sure that they are the same place:

```python
d["county"] = d["county"].replace({"临桂县": "临桂区"}); s.note("renamed after the change of 2013", names="临桂县 -> 临桂区")
```

- Join by a **code** whenever both tables have one. Names repeat (鼓楼区 lies in four cities, Washington County in thirty states): otherwise join by province, city and county together, `d["key"] = d["city"] + d["county"]`.
- Units change over the years. Use the boundaries of one year and say which.
- Names only, no coordinates: look for a boundary file among the user's files, then in `open-data.md`.

## 4 A list of events

Events alone have no zeros. Decide the unit (county, slope unit, square) and count the events in **all** units, also those with none:

```python
units = s.unit_facts(s.layer("counties.shp"))                           # area_km2 and a point inside every unit
ev = s.points(s.year_of(s.read("events.xlsx"), "date"), "lon", "lat")   # crs="EPSG:32649" when the coordinates are not degrees
obs = s.count_in(units, ev, year="year", years=range(2000, 2023), name="floods", occurred="flood")   # without year= for one period
```

`outside_all_units`, `outside_the_years` and `without_a_year` tell which events are not in the result, `counted` how many are; find out why before going on.

Events that give a **place name** instead of coordinates:

```python
ev = s.year_of(s.read("events.xlsx"), "date"); ev = s.drop_rows(ev, ev["county"].isna(), "the row of totals")
ev = s.drop_copies(ev, ["county", "date"])                              # the same event entered twice: look at them first
ev = s.match(ev, units, left_on="county", right_on="NAME", take=["unit_no"])     # unit_no comes from unit_facts
obs = s.count_rows(units, ev, year="year", years=range(2010, 2023), name="floods", occurred="flood")
```

### Points of events, no units and no factors

Two ways. **Squares** as units, `s.squares(region, 10, unit="km")` and then `count_in` as above: the answer is events per km², the right choice when the user asks how many or how often. **Random places** beside the event points (`occurrence`, no area): the right choice for a susceptibility map, because every event keeps the slope and the rock of its own place.

```python
g = s.grid(region, 1/720)                                               # cells near the resolution of the terrain (5 seconds, about 150 m)
g["slope_deg"] = s.cell_means(g, T["slope"]); g["water"] = s.cell_means(g, "worldcover.tif", stat=("share", 80)); g = g[g["water"] < 0.5]   # ... all factors
no = s.random_points(region, 2 * len(ev), away_from=ev, km=0.5, seed=1, on=g)     # only on cells that are in the grid: no lakes, no cells without a value
obs = pd.concat([ev.assign(landslide=1), no.assign(landslide=0)]); obs = s.at_cells(obs, g, factors)   # points and map with one yardstick
```

- **Region**: the area in which an event would have been recorded: a district, a catchment, the frame of a survey. Without one, take the frame of the points with a small margin and say so. Too wide a region makes the map trivial (plains against mountains).
- **How many**: one to three random places per event. **How far**: farther than the error of the positions and the size of an event, some hundred meters for landslides, not kilometers, or the places near events are missing from the comparison.
- **What the level means**: it depends on how many places were drawn. The map ranks places; it gives no yearly probability. The report says this by itself after `s.random_points`; for a table that came with such places set `"zeros_drawn": true` in `about`.
- **Uneven recording**: events are found along roads and near towns. If the distance to a road matters most, the map may show where people looked. Keep that factor in the model, and name the doubt.
- **Another draw** (`seed=2`, a second run): when the order of the factors stays, the answer does not hang on the draw. Worth its few minutes when the result will be published.
- The same event from two sources is often a few dozen meters apart with other spelling: compare date and position before `s.drop_copies`.

## 5 Units from a map layer

`s.layer(path)` reads shapefiles, GeoJSON and GeoPackage in degrees and repairs shapes. `s.unit_facts(units)` adds `area_km2` (equal-area projection), `lon`, `lat` (a point inside the unit) and `unit_no`, the number by which events and yearly values find their unit. Run it **once, on the whole layer** (after joining the layers of several provinces), and use its result from then on.

## 6 Factors from rasters

```python
units["elevation_m"] = s.zonal(units, "dem.tif")                        # mean, each cell weighted by its share inside the unit
units["forest_share"] = s.zonal(units, "landcover.tif", stat=("share", 10))
pts["elevation_m"] = s.sample(pts, "dem.tif")                           # observations that are points (with a grid table: s.at_cells, see 9)
T = s.terrain("dem.tif"); units["slope_deg"] = s.zonal(units, T["slope"]); units["relief_m"] = s.zonal(units, T["relief"])   # slope and relief from the heights (a list of tiles works too; `relief_km=` sets the window, `crs="EPSG:32648"` a system the file does not state)
obs = s.yearly(obs, units, {y: f"rain_{y}.tif" for y in years}, "rain_mm")   # one raster per year (or {y: ("rain.tif", band)}) onto the rows of unit and year
```

- Add the factors that do not change to `units` before `s.count_in`; it carries the columns of the units along, and `unit_no`, by which `s.yearly` finds them again after sorting or leaving out.
- NetCDF: `NETCDF:"file.nc":variable` as the path; or read it with `xarray` and write one GeoTIFF per year.
- `scale=0.1` when the file stores tenths. Look at the range that is printed: a temperature of 2,950 is tenths of a kelvin. A scale the file itself states is applied already (`stored_scale` in the step): do not give it again.
- Classes (land cover, rock type) are not numbers: use the share of the unit under a class, or 0/1 for a point.

## 7 Distances

```python
obs["river_km"] = s.distance(s.points(obs, "lon", "lat"), s.layer("rivers.shp"))   # to the nearest line, in km
```

The layer may cover a country or the world; it is cut to the surroundings by itself. Do not cut it at the border of the region, where the nearest line may lie just outside.

## 8 Years

One row per place and year. A wide table becomes long with `s.years_to_rows(d, keys=["code", "name"])`: columns `rain_2001 … rain_2020, temp_2001 …` become `rain` and `temp`; `columns_left_out` names what did not come along (add it to `keys` when it is needed). `s.year_of(d, "date")` takes the year from dates in any writing. Years in which nothing was recorded anywhere are gaps, not years without events: leave them out.

## 9 The grid table

The grid makes the prediction map. It needs **the same factors, measured the same way**, on cells finer than the units:

```python
g = s.grid(units, 0.05)                     # degrees; or s.grid(units, 1, unit="km"): cells whose centre lies in the region
g["elevation_m"] = s.cell_means(g, "dem.tif")                            # the mean of the raster over every cell
g["river_km"] = s.distance(s.points(g, "lon", "lat"), rivers)
g = s.yearly_cells(g, {y: f"rain_{y}.tif" for y in years}, "rain_mm")    # one row per cell and year
s.write(g, "grid.csv")
```

- **One yardstick.** When a county carries the mean of a raster, a cell carries the mean over the cell, not one pixel. Points take the values of the cell they lie in: `obs = s.at_cells(obs, g, ["slope_deg", "rain_mm"])`. `check` compares the ranges of both tables and says when they do not fit.
- A factor known per county only (income, people in the yearbook) may be given to all cells of the county; it adds no detail inside it. Say so. Even when all factors are of this kind a grid is worth making: the effects vary inside the counties, and the map becomes readable.
- Cell size: finer than the units, not finer than the factors. Rows are cells × years; some hundred thousand are fine.
- `occurrence_area` in the job file is the area of one cell (`check` prints it), so that the map shows the probability per cell.
- No factors on a grid: leave the grid out. FRESH maps the effects and the contributions without a prediction map.

## 10 One row per event

A size that belongs to a single event (the area of a landslide, the heat of a spell): put both kinds of rows in one table. Rows of units carry `occurred` and `events` with the size empty; rows of events carry the size with the other two empty; both carry coordinates, year and factors. Every response uses its own rows.

## 11 Before you go on

`freshkit.py propose observations.csv grid.csv`, read the guesses it lists (the area, the response, columns it kept out of the factors), edit `job.json`, `freshkit.py check job.json`. Then look at the table once yourself: the number of rows (units × years?), the share with events, the ranges, three rows against the source. A wrong join passes every rule.
