<p align="center"><img src="../images/fresh-logo.png" alt="FRESH" width="96"></p>

# FRESH quick start

Ten minutes from download to your first maps: the results of the paper, a new run on your computer, and a first look at your own data.

[User manual](user-manual.md) · [Back to the repository](../README.md) · [中文](quick-start.zh-CN.md)

## 1 · Install and open

1. Download the installer from the [latest release](https://github.com/bayesianstvc/FRESH/releases/latest). FRESH runs on Windows 10 and 11, 64-bit.
2. Run the installer. Keep the proposed folders, or choose a working folder whose path uses English letters and digits, without spaces, at most 60 characters.
3. Start **FRESH** from the Start menu or the desktop. The program checks its files, then opens its first page.
4. If antivirus software blocks FRESH or makes a run slow, add the program folder and the working folder as exclusions: [manual, Antivirus software](user-manual.md#antivirus-software).

<p align="center"><img src="../images/01-home.png" alt="The first page of FRESH" width="90%"></p>

The four steps run along the top: **Data → Model → Run → Results**. **Runs** lists every analysis made on this computer, **Guide** explains the views, and the buttons at the right switch between English and 中文.

## 2 · The results of the paper, at once

1. On the first page, under *The two cases of the paper*, choose **Landslides triggered by the 2008 Wenchuan earthquake** (GeoSVC) or **Summer heatwaves in the Yangtze River Basin** (GeoSTVC).
2. The Data page shows the observations as a map, with the variables and their sources.
3. Click **Open the saved results**.

<p align="center"><img src="../images/04-results-wenchuan.png" alt="Saved results of the Wenchuan case" width="90%"></p>

The pills under the title choose the response (Occurrence, Number, Covered fraction); the views below show **Observed**, **Fine 1: factor effects**, **Fine 2: predicted hazard**, and **Contribution and summary**. These are the results printed in the paper.

## 3 · A new run on your computer

1. Go to **Model**. Keep **Quick try: three leading factors** for a first run, or choose **As in the paper: all factors**.
2. Under *Threads for computing*, keep the number proposed or choose another even number up to the logical processors of your computer.
3. Click **Run**. The Run page shows every stage with its time; the analysis runs in the background, and the Results page opens by itself when it is done.

<p align="center"><img src="../images/03-model-wenchuan.png" alt="Model page" width="90%"></p>

The quick try of the Wenchuan case takes about two minutes on a computer with 8 logical processors and 16 GB of memory. A new run draws new posterior samples, so its percentages differ from the saved results by a few tenths of a percentage point.

## 4 · Save everything

On the Results page click **Save all results**. The file holds every figure, every table, and a `README.txt` that describes every column. Figures from the Yangtze case are saved for the summer chosen on the page.

## 5 · Your own data in five minutes

1. On the first page, under *Your own data*, download the practice tables of the [tutorial](tutorial-own-data.md) (also in [examples/](../examples/)): `guangxi-urban-flood-2000-2022.csv` (urban floods in 111 counties of Guangxi, 2000 to 2022) and `guangxi-urban-flood-grid-2000-2022.csv` (its grid of factors). The tutorial shows how to build such tables yourself from open data.
2. On the first page, under *Your own data*, click **Choose file** under *Observations (CSV)* and select the table; under *Grid of factors (CSV, optional)* select the grid of factors; click **Use these data**.
3. On the Model page FRESH proposes `lon` and `lat` as coordinates in degrees and `year` as the column of years. Choose:
   - Response 1: `flood`, **whether**;
   - Exposure: `area_km2`;
   - Influencing factors: `rain_year_mm`, `rain_3day_share_pct`, `soil_moisture`;
   - Factors with year deviations: `rain_year_mm`;
   - Area for the probability of occurrence: `30` km<sup>2</sup>, about one grid cell of 0.05°.
4. Click **Run**. GeoSTVC is fitted, because the table carries a year, and the flood is predicted on 8,372 cells of 0.05° in every year from 2000 to 2022.

<p align="center"><img src="../images/13-own-model.png" alt="Model page with the Guangxi table" width="90%"></p>

Your own tables follow the same pattern: one row per observation, two coordinate columns, up to three responses, the factors, the area of the unit when units differ in size, and a column of years when the record runs over time. How to build them from your GIS layers: [User manual, section 5](user-manual.md#5-your-own-data).
