<p align="center"><img src="../images/fresh-logo.png" alt="FRESH" width="96"></p>

# FRESH user manual

FRESH: fine-resolution evaluation of spatial hazards, from factor effects to occurrence, number, and size, in space and time.

[Quick start](quick-start.md) · [Back to the repository](../README.md) · [中文](user-manual.zh-CN.md)

**Contents**

1. [What FRESH does](#1-what-fresh-does)
2. [Install and start](#2-install-and-start)
3. [The four steps](#3-the-four-steps)
4. [The two cases of the paper](#4-the-two-cases-of-the-paper)
5. [Your own data](#5-your-own-data)
6. [Reading the results](#6-reading-the-results)
7. [Saving the results](#7-saving-the-results)
8. [Threads, time, and earlier runs](#8-threads-time-and-earlier-runs)
9. [Messages and what to do](#9-messages-and-what-to-do)
10. [Citation, data sources, and license](#10-citation-data-sources-and-license)

---

## 1. What FRESH does

FRESH is a general geospatial framework for the fine-resolution evaluation of spatial hazards over a whole region. It answers three successive questions within one framework:

| Question | Response | Example |
|---|---|---|
| **whether** a hazard occurs | occurrence, 0 or 1 | a slope unit with or without landslides |
| **how many** events it produces | number, a count | landslides per slope unit, hot spells per summer |
| **how large** they are | size, a fraction from 0 to 1 or a positive amount | the share of a unit covered by landslides; the heat of a spell |

Occurrence and number are modeled per unit of exposure, the area of the unit, and size as a share of it: the three responses share **one exposure-based denominator**.

Every factor has a regression coefficient that is a **continuous surface in space**:

- **GeoSVC** (spatial): one coefficient surface per factor;
- **GeoSTVC** (spatiotemporal): the coefficient surface plus a deviation for every year, for the factors you choose.

FRESH returns its answers on a grid finer than the record, in two senses:

- **Fine 1, factor effects**: the coefficient of every factor read on the grid, so the question of where a factor matters receives a map as its answer;
- **Fine 2, predicted hazard**: the response predicted cell by cell from the coefficients and the factor values of each cell.

It also reports the **contribution** of every factor to each response, as a percentage with 50% and 95% credible intervals, split into a part through space and a part through time in GeoSTVC.

The program carries out these steps without programming. It reads a table of hazard observations and, for prediction on a grid, a table of gridded factors; it fits GeoSVC, or GeoSTVC when the observations carry a year, for up to three responses; and it returns the coefficient maps, the predicted hazard, and the contribution of each factor as figures and tables.

## 2. Install and start

### Requirements

- Windows 10 or Windows 11, 64-bit.
- No other software: the installer brings everything the program needs.
- Memory: the program has been tested on a computer with 8 logical processors and 16 GB of memory.

### Install

1. Download `FRESH-Setup-<version>.exe` from the [latest release](https://github.com/bayesianstvc/FRESH/releases/latest).
2. Run it and accept the license (free for academic research).
3. Keep the proposed program folder and working folder, or choose others. The working folder holds the working files of the analyses; its path must use English letters and digits, without spaces, at most 60 characters (for example `C:\FRESH-work`).
4. Start **FRESH** from the Start menu or the desktop.

### Antivirus software

Some antivirus programs do not know a new program yet and may stop FRESH, move one of its files to quarantine, or scan every working file during a run, which makes the run slower. Add two **folder exclusions** in your antivirus software, once, after installing:

| Folder | Default |
|---|---|
| program folder | `C:\FRESH` |
| working folder | `%LOCALAPPDATA%\FRESH\work` (type this into the address bar of File Explorer to open it) |

When the Windows user name contains spaces or characters beyond English letters and digits, the working folder is `C:\ProgramData\FRESH\work` instead. If you chose other folders during installation, exclude the folders you chose.

**Windows Security** (built into Windows 10 and 11): *Start* → *Windows Security* → *Virus & threat protection* → under *Virus & threat protection settings*, *Manage settings* → *Exclusions*: *Add or remove exclusions* → *Add an exclusion* → *Folder*, and choose the folder. Repeat for the second folder.

**Other antivirus programs** call this setting *exclusions*, *allowed list*, or *trust zone*; add both folders there.

If a file was already removed, restore it from the quarantine of the antivirus software, or install FRESH again; saved runs are kept.

### At every start

The window shows the starting page while the program checks its files, then opens the first page at full size. If a file of the program has been changed or is missing, the program says so and asks you to install FRESH again; saved runs are kept.

### Language

The buttons **English** and **中文** at the top right switch every page, menu, and message. The words inside the figures stay in English in both languages, so a saved figure reads the same wherever it is shown.

### Update and remove

Install a new version over the old one: earlier runs stay available on the **Runs** page. To remove FRESH, use *Apps and features* of Windows; the uninstaller also removes the working folder of the program.

## 3. The four steps

The steps run along the top of every page: **1 Data → 2 Model → 3 Run → 4 Results**.

<p align="center"><img src="../images/01-home.png" alt="First page" width="92%"></p>

### 3.1 Data

The first page offers the two cases of the paper and your own data. Choosing a case opens its Data page: the observations as a map, the mesh with the observations, the variables with their units and sources, and, for the spatiotemporal case, their course over the summers with a slider for the year.

<p align="center"><img src="../images/08-data-yangtze.png" alt="Data page of the Yangtze case" width="92%"></p>

### 3.2 Model

For a case of the paper, the Model page offers two choices:

- **Quick try: three leading factors**, a short first run;
- **As in the paper: all factors**, the model of the paper.

The page lists the terms of the model: a global intercept and the coefficient surfaces of the factors. Every continuous factor is standardized to zero mean and unit variance over the observations. The panel *This analysis* sums up the data, the model, and the responses, and shows the time the same choice took the last time on this computer.

<p align="center"><img src="../images/03-model-wenchuan.png" alt="Model page" width="92%"></p>

### 3.3 Run

**Run** starts the analysis in the background. The Run page lists the stages (checking the data and setting up the model, the fit of every response, Fine 1 and Fine 2 on the grid, saving the result tables), each with its time, the threads used, and the size of the model. You can leave the page, read other results, or cancel the run. When the run completes, the Results page opens by itself.

<p align="center"><img src="../images/14-own-run.png" alt="Run page" width="92%"></p>

### 3.4 Results

The Results page shows one analysis: the pills under the title choose the response, and four views follow (section 6). **Save all results** writes everything into one file (section 7).

## 4. The two cases of the paper

| | Wenchuan | Yangtze River Basin |
|---|---|---|
| Hazard | landslides triggered by the 2008 Wenchuan earthquake | summer heatwaves |
| Model | GeoSVC | GeoSTVC |
| Record | 55,613 landslides on 1,807 slope units | 21,200 hot spells on 471 half-degree cells, 44 summers |
| Responses | occurrence; number; covered fraction | occurrence; number; heat of a spell |
| Factors | 8 (aspect in two columns) | 5 |
| Fine grid | 274,992 cells of 109 m × 132 m | 0.05°, every summer |

**Saved results.** *Open the saved results* shows the coefficient maps, predictions, and contributions of the paper. They are computed from the posterior draws of its final fits and are the numbers printed in the paper.

**A new run.** *Run* fits the same model again on your computer and draws new posterior samples; its percentages differ from the saved ones by a few tenths of a percentage point. The quick try uses three leading factors and is meant as a first run; *As in the paper* uses all factors.

## 5. Your own data

FRESH needs one table, and a second one when you want the hazard predicted on your own grid.

<p align="center"><img src="../images/12-own-data.png" alt="Reading your own tables" width="92%"></p>

### 5.1 The table of observations

A CSV file with a header row and one row per observation. An observation is a **point** (an event location, a station, a sampling site) or a **unit** (a slope unit, a county, a grid cell of the record).

| Column | Required | Content |
|---|---|---|
| coordinate 1 | yes | east-west: longitude in degrees, or x in meters or kilometers |
| coordinate 2 | yes | north-south: latitude in degrees, or y in meters or kilometers |
| response 1 | yes | see 5.2 |
| response 2, response 3 | no | further responses of the same observations |
| factors | at least one | one numeric column per influencing factor |
| area | for units of unequal size | the area of the unit in km<sup>2</sup> |
| year | for a record over time | a whole number such as 2015 |
| identifiers | no | any further columns are carried along and ignored by the model |

A small example (synthetic) with points of unequal area:

```csv
"id","x_m","y_m","area_km2","elevation_m","river_distance_m","events","occurred"
1,21988,22909,1.541,778,2550,4,1
2,59457,30585,1.145,1053,15202,0,0
```

and with a year (GeoSTVC):

```csv
"id","x_m","y_m","area_km2","year","elevation_m","rain_anomaly_mm","events","occurred"
1,4576,13321,1.384,2011,530,-20.2,3,1
2,2178,13481,0.792,2011,623,44.8,0,0
```

Both tables, and a grid table for the first, can be downloaded from the first page of the program (*Synthetic tables*) and from the [examples](../examples/) folder of this repository.

### 5.2 Responses: whether, how many, how large

| Type on the Model page | Values | Uses the area | Example |
|---|---|---|---|
| **whether** | 0 or 1 | yes, as exposure | a landslide occurred on the slope unit |
| **how many** | a whole number from 0 | yes, as exposure | number of landslides; number of hot spells in a summer |
| **how large**: a fraction | from 0 to 1 | no: a fraction is already a share of its unit | share of the unit covered by landslides |
| **how large**: a positive amount | above 0 | no | heat of a spell, burned area, loss |

Up to three responses are fitted from the same table, each with its own model; they share the coordinates, the factors, and the exposure. A row with a missing value is left out of the model of that response only.

When the area column is given, the Model page also asks for the **area for the probability of occurrence**: the predicted probability of occurrence is that of at least one event on an area of this size.

### 5.3 Coordinates

Choose on the Model page whether the coordinates are **degrees of longitude and latitude**, **meters**, or **kilometers**. Projected coordinates in meters (for example UTM or an Albers projection of your country) are the safest choice for a region; degrees are converted by the program. For units, use a point inside each unit, such as its centroid.

### 5.4 Factors

Every factor is a numeric column; the program standardizes it over the observations, so factors in different units can be compared. Choose the factors that describe the process: terrain, distances to faults, rivers or roads, vegetation indices, rainfall, soil moisture, and the like. For two strongly related factors (for example two measures of rainfall), choose one.

### 5.5 A record over time: GeoSTVC

When the table has a column of years, choose it under **When (optional)**: GeoSTVC is fitted. Every factor keeps its coefficient surface; under **Factors with year deviations** you choose the factors whose effect may also change from year to year. The deviations follow a random walk over the years and sum to zero, so the surface remains the effect common to all years. Year deviations need at least two different years in the observations.

### 5.6 The grid table (optional)

What the grid table must hold depends on what you want from it:

| You want | Grid table |
|---|---|
| coefficient maps (Fine 1) only | none: the program lays a grid over the area of the observations; or a table with the two coordinate columns only |
| the predicted hazard (Fine 2) | one row per grid cell, with the **same coordinate columns** and the **same factor columns** as the observations |
| the predicted hazard every year (GeoSTVC) | one row per cell **and year**, with the same column of years and the factor values of that year |

A small grid table:

```csv
"x_m","y_m","elevation_m","river_distance_m"
250,250,635,19886
750,250,683,20159
```

Each cell is listed once (once per year). The grid can be much finer than the record: the two cases of the paper use about one hundred grid cells per observation unit.

### 5.7 Building the tables from GIS layers

The steps below work in any GIS, for example QGIS or ArcGIS.

**Observations as units (polygons).**

1. Start from the polygon layer of the units (slope units, counties, cells).
2. Count or measure the hazard per unit: *Count points in polygon* for the number of events; a 0/1 field for occurrence (number > 0); *Intersection* plus *Calculate area* for the covered fraction.
3. Add the area of every unit in km<sup>2</sup>.
4. Summarize every factor raster over the units with *Zonal statistics* (mean, or another statistic that describes the unit).
5. Add the coordinates of a point inside every unit (*Centroids*, or *Point on surface* for irregular units).
6. Export the attribute table as CSV.

**Observations as points.** Sample the factor rasters at the points (*Sample raster values*), add the coordinates, and export as CSV. Leave the area column out.

**Observations over time.** Make one row per unit and year, with the response and the factor values of that year (for example the rainfall of that summer), and a column `year`.

**The grid table.**

1. Bring all factor rasters to the same grid: same projection, extent, and cell size (*Align rasters*, or *Warp* with a common reference).
2. Convert the grid to points at the cell centers (*Raster pixels to points*) and sample every factor raster at these points.
3. Keep the coordinate columns and the factor columns with the **same names as in the table of observations**; for a record over time, repeat the table for every year with that year's factor values and a column `year`.
4. Export as CSV.

### 5.8 What a table must satisfy

The program checks the tables before anything is computed and names the reason when a table is refused:

- every column has its own name, and every row has as many fields as the header;
- coordinates, responses, factors, areas, and years are numbers (identifiers can be text; start them with a letter so they are read as text);
- at least three observations at different places, which do not all lie on one line;
- latitude within ±90° and longitude within ±180° when the coordinates are degrees;
- a response that answers *whether* holds both 0 and 1;
- years are whole numbers; the grid table lists every cell once (once per year);
- some cells of the grid table lie in the area of the observations.

Save the CSV in UTF-8 when names contain characters beyond the basic Latin letters.

### 5.9 Walkthrough: from open data to maps

The [tutorial](tutorial-own-data.md) applies this section to one real study, step by step: urban floods in the 111 counties of Guangxi, China, 2000 to 2022, built only from open data. Part A builds the table of observations and a grid of factors of 0.05° for every year in any GIS; Part B reads them in FRESH, sets the model, runs it, and reads the flood predicted on every cell in every year. The finished tables can be downloaded on the first page, under *Your own data*, and from [examples/](../examples/).

<p align="center"><img src="../images/19-own-fine2.png" alt="Guangxi: probability of an urban flood on every 0.05-degree cell" width="80%"></p>

## 6. Reading the results

<p align="center"><img src="../images/04-results-wenchuan.png" alt="Results page" width="92%"></p>

### Observed

What was observed, drawn in the frame of the grid: every grid cell takes the value of its unit. In GeoSTVC the year is chosen above the maps.

### Fine 1: factor effects

The coefficient surface of the chosen factor on the grid: the change of the linear predictor per standard deviation of the factor at that place. Blue is negative, berry positive, pale near zero; every factor has its own color limits. *All factors at a glance* shows every surface side by side. In GeoSTVC, *Fine 1 in time* shows the year deviations of the factors that have them.

<p align="center">
  <img src="../images/05-fine1-wenchuan.png" alt="Fine 1, one factor" width="36%">
  <img src="../images/05b-fine1-all-wenchuan.png" alt="Fine 1, all factors" width="54%">
</p>

### Fine 2: predicted hazard

The response predicted in every grid cell: the global intercept plus every coefficient times the cell's own factor value, turned into the response (a probability, an expected number, an expected fraction, or an expected amount). The spatial detail comes from the gridded factors, each multiplied by its local coefficient.

<p align="center">
  <img src="../images/06-fine2-wenchuan.png" alt="Fine 2, Wenchuan" width="40%">
  <img src="../images/09-fine2-yangtze.png" alt="Fine 2, Yangtze" width="52%">
</p>

### Which cells carry a value

Under every map the page counts the grid cells with a value and, for the others, the reason:

- **outside the area of the observations**: a response has values within the area of its observations (their convex hull, widened by a strip of one mesh edge), so maps do not reach far beyond the data;
- **a missing factor value** in the grid table;
- **a year the model does not cover** (GeoSTVC);
- cells whose factor value lies outside the range seen in the observations are counted separately: their prediction extrapolates in the factor.

### Contribution and summary

The contribution of every factor: the amplitude of its local effect over the observations, as a percentage of the sum of the amplitudes of all factors and the residual. Bars show the posterior mean, thick lines the 50% and thin lines the 95% credible interval. In GeoSTVC every bar is split into the part through space (coefficient surface) and the part through time (year deviations). The summary lists the fixed terms and the setting of the model.

These are associations estimated from observational data, not causal effects.

## 7. Saving the results

**Save all results** prepares one ZIP file and offers it for download. It holds:

| Item | Content |
|---|---|
| `README.txt` | what every file and every column means; how each coefficient is recomputed from the tables, and each prediction from the coefficients and the factor values of a grid cell |
| `figures/` | every view of the program as PNG; `figures.csv` lists each with its response, factor, and year |
| `factors.csv`, `responses.csv` | the factors and responses of the analysis |
| `observation_factors.csv`, `grid_factors.csv` | the factor values of the observations and of the grid |
| `mesh_nodes.csv`, `mesh_triangles.csv` | the triangular mesh |
| `tables/<response>/` | coefficients at the mesh nodes (mean and standard deviation), coefficients of every unit, the prediction on the grid, the contributions, the fixed terms, and the scaling of the factors |

Numbers are written so that they read back as the same numbers (up to 17 significant digits). For GeoSTVC, the maps and grid tables are those of the year shown on the page; the tables of observations and of year deviations hold every year.

## 8. Threads, time, and earlier runs

**Threads for computing.** The Model page offers the even numbers from 2 to the number of logical processors of your computer, and shows the processors and memory of the computer. Untouched, the program uses all logical processors but two, at most 20. The number chosen is used for every fit of the next run and kept for the runs after it.

**Time.** The time of a fit grows with the number of observations, of factors, and of mesh nodes; the Run page shows all three. Measured times:

| Analysis | Computer | Time |
|---|---|---|
| Guangxi tutorial (GeoSTVC, one response, grid of factors) | 8 logical processors, 16 GB | about 45 seconds |
| Wenchuan, quick try (three responses) | 8 logical processors, 16 GB | about two minutes |
| Wenchuan, as in the paper | workstation, 48 logical processors | about 13.5 minutes |
| Yangtze, as in the paper | workstation, 48 logical processors | about 7.7 minutes |

The Model page of a case shows how long the same choice took the last time on your computer.

**Runs.** The **Runs** page lists every analysis made on this computer, newest first, with its state and time. Open any completed run to read and save its results again.

<p align="center"><img src="../images/17-runs.png" alt="Runs page" width="92%"></p>

## 9. Messages and what to do

| Message (short) | What to do |
|---|---|
| *The table could not be read as a CSV file with at least four columns* | Save the table as CSV with a header row; it needs two coordinates, a response, and a factor, all numbers. |
| *Two columns of the table have the same name* / *A column has no name* | Give every column its own name. |
| *Some rows do not have as many fields as the header* | Look for a separator or a quote inside a text field in the line named. |
| *A longitude beyond 180 or a latitude beyond 90 degrees* | The coordinates are not degrees: choose meters or kilometers. |
| *The places of the observations lie on one line* | A coefficient surface needs places that spread in two directions. |
| *The places lie too close together for a mesh* | Check the unit of the coordinates (meters versus kilometers). |
| *A response that answers whether must hold both answers* | The 0/1 column holds only one value in the rows with coordinates. |
| *The column of years must hold whole numbers* | Write years as 2015, not 2015.5 or a date. |
| *The grid table gives the same place more than once* | List every cell once (once per year). |
| *No cell of the grid table lies in the area of the observations* | Use the same coordinate system and unit in both tables. |
| *Windows did not start a small program that FRESH needs … within a minute* | Restart the computer, then start FRESH again. |
| *Some files of the program are missing or were changed* | Install FRESH again; saved runs are kept. If antivirus software removed the file, first add the exclusions of section 2 (*Antivirus software*). |

## 10. Citation, data sources, and license

**Citation.** When you use the program, or results made with it, please cite:

> Tang Z, Wang Z, Xie X, Tang X, Zhu Y, Huang X, Song Y, Wang N, Xu C, Wang C, Wang Z, Song C. FRESH: Fine-resolution evaluation of spatial hazards, from factor effects to occurrence, number, and size, in space and time. Manuscript, 2026.

**Data sources.** The sources of the data of the two cases are listed with each case on the Data page (*Variables* and *Sources*) and in the paper. The tables of the tutorial come with a file that names their columns and sources.

**License.** FRESH is free for academic research and teaching. See [LICENSE](../LICENSE).

**Contact.** Questions and reports: [GitHub issues](https://github.com/bayesianstvc/FRESH/issues). FRESH is a member of the BSTVC family: [bayesianstvc.github.io](https://bayesianstvc.github.io/).
