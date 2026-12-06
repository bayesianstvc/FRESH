# Tutorial: your own data, from open sources to maps

[中文](tutorial-own-data.zh-CN.md) · [User manual](user-manual.md) · [Quick start](quick-start.md)

This tutorial builds a study of your own and runs it in FRESH, step by step. The study: **urban floods in the 111 counties of Guangxi, China, 2000 to 2022**, built only from open data. It is not one of the built-in cases: you make the two tables yourself, or download the finished ones, and read them like any table of yours. Swap the region, the hazard, and the factors, and the same ten steps give your own study.

<p align="center"><img src="../images/19-own-fine2.png" alt="Where this tutorial ends: the probability of an urban flood on every 0.05-degree cell of Guangxi in one year" width="80%"></p>

```mermaid
flowchart LR
  subgraph A["Part A · build the tables (any GIS)"]
    direction TB
    a1["1 · question and unit"] --> a2["2 · open data"]
    a2 --> a3["3 · table of observations"]
    a2 --> a4["4 · grid of factors"]
    a3 --> a5["5 · check"]
    a4 --> a5
  end
  subgraph B["Part B · run them in FRESH"]
    direction TB
    b6["6 · Data page"] --> b7["7 · Model page"] --> b8["8 · Run"] --> b9["9 · read the results"] --> b10["10 · save"]
  end
  a5 --> b6
```

The finished tables can be downloaded on the first page of FRESH, under *Your own data* (**observations**, **grid of factors, every year**, **columns and sources**), and from [examples/](../examples/): compare yours with them, or skip Part A and start at step 6.

---

## Part A · Build the two tables

### Step 1 · Decide the question and the unit

| Decision | In this tutorial | In your study |
|---|---|---|
| hazard | urban flood | landslide, flood, heat wave, wildfire, ... |
| question | **whether** a flood was recorded (0 or 1) | whether, how many (a count), how large (a fraction or an amount) |
| unit of the record | county, by year | point, slope unit, county, cell |
| period | 2000 to 2022 | one period, or a column of years |
| factors | annual rain, share of the largest three-day rain, soil moisture | the drivers of your process |
| grid for prediction | 0.05° cells, about 30 km<sup>2</sup> | finer than the unit of the record |

Counties differ in size, so the table needs the **area** of every county: FRESH uses it as exposure, and a large county is not more prone to floods only because it is large.

### Step 2 · Collect the open data

| Layer | Source | What you download |
|---|---|---|
| county boundaries | standard map service of China (review number GS(2024)0650) | polygons of the 111 counties |
| flood records | Urban Flood Inventory in China (Fu et al., *Hydrology and Earth System Sciences* 2025; [doi 10.5281/zenodo.14000094](https://doi.org/10.5281/zenodo.14000094), CC BY 4.0) | recorded urban floods with place and date |
| precipitation | CHIRPS v2.0 daily, 0.05° (Funk et al., *Scientific Data* 2015; [chc.ucsb.edu/data/chirps](https://www.chc.ucsb.edu/data/chirps)) | daily rain over the region, 2000 to 2022 |
| soil moisture | CPC global monthly soil moisture, 0.5° (Fan and van den Dool, *Journal of Geophysical Research* 2004; [psl.noaa.gov](https://psl.noaa.gov/data/gridded/data.cpcsoil.html)) | monthly soil water, 2000 to 2022 |

Cut every raster to a window around the region before downloading; for Guangxi, longitude 104.3 to 112.2 and latitude 20.8 to 26.5.

### Step 3 · Build the table of observations

One row per county and year: 111 × 23 = 2,553 rows.

1. **Yearly factor rasters.** From the daily rain of every year make two rasters: the annual total (`rain_year_mm`) and the largest total of three consecutive days as a percentage of the annual total (`rain_3day_share_pct`). From the twelve monthly soil moisture grids make the annual mean (`soil_moisture`, mm of water in the soil column), and bring it onto the 0.05° grid of the rain.
2. **Factors per county.** *Zonal statistics* (mean) of every yearly raster over the county polygons.
3. **Response.** Join the flood records to the counties by place and year; `flood` is 1 when at least one urban flood was recorded in the county in that year, else 0.
4. **Area and a point.** *Calculate area* in km<sup>2</sup> (`area_km2`) and *Point on surface* for a point inside every county (`lon`, `lat`, degrees).
5. **Export** as CSV with one row per county and year:

```csv
"county","lon","lat","area_km2","year","flood","rain_year_mm","rain_3day_share_pct","soil_moisture"
"450102",108.5256,22.9698,726.5,2000,0,1253.2,7.8,450.1
```

### Step 4 · Build the grid of factors

The grid lets FRESH predict the flood on every cell, not only on every county.

1. Take the cells of the 0.05° rain grid whose center lies inside Guangxi: 8,372 cells.
2. For every year, sample the three yearly rasters of step 3 at the cell centers.
3. Keep `lon`, `lat`, `year`, and the three factors, **with the same names as in the table of observations**: one row per cell and year, 8,372 × 23 rows.

```csv
"lon","lat","year","rain_year_mm","rain_3day_share_pct","soil_moisture"
109.125,21.025,2000,1825.4,7.85,185.3
```

The factors of a county in step 3 are the means of these same cells, so the two tables describe the same quantities at two resolutions.

### Step 5 · Check before reading

- [ ] both tables are CSV with a header row and UTF-8 text;
- [ ] coordinates, response, factors, area, and years are numbers; no empty cells in the factor columns of the grid;
- [ ] the response holds both 0 and 1;
- [ ] the grid has the same names for the coordinates, the factors, and the year as the table of observations;
- [ ] every cell appears once per year, and the grid covers every year of the observations.

FRESH checks the same points when it reads the tables and names the reason when one is refused ([manual, 5.8](user-manual.md#58-what-a-table-must-satisfy)).

---

## Part B · Run them in FRESH

### Step 6 · Data page: read both tables

Under **Your own data**, choose the table of observations under *Observations (CSV)* and the grid under *Grid of factors (CSV, optional)*. FRESH shows how many rows it read from each table: 2,553 observations and 192,556 rows of the grid (8,372 cells × 23 years). Click **Use these data**.

<p align="center"><img src="../images/12-own-data.png" alt="Data page: the table of observations and the grid of factors are read" width="90%"></p>

### Step 7 · Model page: say what each column is

FRESH proposes the coordinates, the column of years, and the area from their names; check them and set the rest:

| Setting | Value |
|---|---|
| coordinates | `lon`, `lat`, **degrees of longitude and latitude** |
| When (optional) | `year`: GeoSTVC, coefficient surfaces with year deviations |
| Response 1 | `flood`, **whether** |
| area (exposure) | `area_km2` |
| factors | `rain_year_mm`, `rain_3day_share_pct`, `soil_moisture` |
| factors with year deviations | `rain_year_mm` |
| area for the probability of occurrence | `30` km<sup>2</sup>, about one grid cell |

<p align="center"><img src="../images/13-own-model.png" alt="Model page with the Guangxi tables" width="90%"></p>

### Step 8 · Run

Click **Run**. The Run page shows every stage as it finishes; the thread setting on that page lets the run use more of your computer. On a computer with 8 logical processors and 16 GB of memory, the run takes about 45 seconds ([manual, section 8](user-manual.md#8-threads-time-and-earlier-runs)).

<p align="center"><img src="../images/14-own-run.png" alt="Run page" width="90%"></p>

### Step 9 · Read the results

| View | What it shows here |
|---|---|
| **Observed** | which counties recorded a flood in each year |
| **Fine 1** | how strongly each factor raises or lowers the chance of a flood, place by place; for `rain_year_mm` also year by year |
| **Fine 2** | the probability of an urban flood on every 0.05° cell, in the year you choose (2000 to 2022) |
| **Contribution and summary** | the share of the explained variation that each factor carries |

<p align="center">
  <img src="../images/16b-own-fine1.png" alt="Fine 1: effect of each factor, place by place" width="49%">
  <img src="../images/16-own-contribution.png" alt="Contribution of each factor" width="49%">
</p>

How to read every view: [manual, section 6](user-manual.md#6-reading-the-results).

### Step 10 · Save

**Save all results** writes one ZIP file with every view as PNG and the tables behind it: coefficients, the prediction on the grid, contributions, and a README that names every column. For GeoSTVC the maps are those of the year shown on the page ([manual, section 7](user-manual.md#7-saving-the-results)). Every run is listed under *Runs on this computer* and opens again without refitting.

---

## Your own study

Keep the ten steps and change the content:

- **points instead of units** (event locations, stations): sample the factor rasters at the points in step 3 and leave out the area;
- **a count or a size** instead of 0/1: choose *how many* or *how large* in step 7;
- **one period** instead of years: leave out the column of years in both tables;
- **no grid**: skip step 4; FRESH lays its own grid over the area of the observations and draws the coefficient maps (Fine 1); the predicted hazard (Fine 2) needs a grid of factors.

All rules on the tables: [user manual, section 5](user-manual.md#5-your-own-data). Questions: [open an issue](https://github.com/bayesianstvc/FRESH/issues/new/choose).
