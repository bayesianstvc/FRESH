<p align="center">
  <img src="images/banner.png" alt="FRESH: fine-resolution evaluation of spatial hazards, from factor effects to occurrence, number, and size, in space and time" width="100%">
</p>

<p align="center">
  <a href="https://github.com/bayesianstvc/FRESH/releases/latest"><img alt="Download for Windows" src="https://img.shields.io/badge/download-Windows%2010%20%7C%2011-0B5E91?style=for-the-badge&logo=windows&logoColor=white"></a>
  <a href="https://github.com/bayesianstvc/FRESH/releases/latest"><img alt="Version 26.12.6" src="https://img.shields.io/badge/version-26.12.6-1B2A41?style=for-the-badge"></a>
  <a href="docs/for-reviewers.md#the-numbers-are-the-papers-numbers"><img alt="Saved results equal the paper in 63 of 63 checks" src="https://img.shields.io/badge/paper%20checks-63%2F63%20equal-2E7D32?style=for-the-badge"></a>
  <a href="LICENSE"><img alt="Free for academic research" src="https://img.shields.io/badge/license-free%20for%20academic%20research-27B8A5?style=for-the-badge"></a>
  <a href="#citing-fresh"><img alt="Cite the paper" src="https://img.shields.io/badge/cite-the%20FRESH%20paper-8E1B5A?style=for-the-badge"></a>
</p>

<p align="center">
  <a href="docs/quick-start.md"><b>Quick start</b></a> &nbsp;·&nbsp;
  <a href="docs/user-manual.md"><b>User manual</b></a> &nbsp;·&nbsp;
  <a href="docs/tutorial-own-data.md"><b>Tutorial: your own data</b></a> &nbsp;·&nbsp;
  <a href="docs/ai-assistant.md"><b>With an AI assistant</b></a> &nbsp;·&nbsp;
  <a href="docs/for-reviewers.md"><b>For reviewers</b></a> &nbsp;·&nbsp;
  <a href="#citing-fresh"><b>Cite</b></a> &nbsp;·&nbsp;
  <a href="README.zh-CN.md"><b>中文</b></a>
</p>

---

**FRESH** is a general geospatial framework for the fine-resolution evaluation of spatial hazards over a whole region, and a free desktop program that puts it to work. From a table of hazard records, FRESH answers three successive questions within one framework: **whether** events occur, **how many**, and **how large**. It returns, on a grid finer than the record, the effect of every influencing factor (**Fine 1**), the predicted hazard (**Fine 2**), and the contribution of every factor, through space and through time.

No programming is needed. The two cases of the FRESH paper are built in with their results, they can be refitted on your own computer, and the same steps run on your own data.

> **Editors and reviewers:** ten minutes from download to every result of the paper, then a refit on your own computer. The saved results equal the result tables of the paper in all 63 checks, and about 500 automated checks pass for this release. **[Start here](docs/for-reviewers.md)**

> **New: let your AI assistant run FRESH.** Give it your files as they are. It installs FRESH, cleans, matches and checks the data, operates the program, and writes the report. **[How it works](docs/ai-assistant.md)**

<table>
<tr>
<td width="33%" align="center"><img src="images/05-fine1-wenchuan.png" alt="Fine 1: coefficient surface of distance to fault"><br><sub><b>Fine 1</b>: where a factor acts. Coefficient of distance to fault for the area covered by the 2008 Wenchuan landslides, on 274,992 grid cells.</sub></td>
<td width="33%" align="center"><img src="images/06-fine2-wenchuan.png" alt="Fine 2: predicted covered fraction"><br><sub><b>Fine 2</b>: the hazard itself. Predicted fraction of every 109 m × 132 m cell covered by landslides.</sub></td>
<td width="33%" align="center"><img src="images/09-fine2-yangtze.png" alt="Fine 2: predicted heatwave occurrence in summer 2013"><br><sub><b>In space and time</b>: probability of a hot spell on 47,100 cells of 0.05° in the Yangtze River Basin, summer 2013.</sub></td>
</tr>
</table>

<p align="center">
  <img src="images/demo.gif" alt="FRESH in 40 seconds: the first page, the saved results of the Wenchuan case, the summers of the Yangtze case, and your own tables with a grid of factors" width="92%"><br>
  <sub>Forty seconds in FRESH: the saved results of the paper open at once, the Yangtze case moves through its summers, and your own tables give a prediction on every grid cell.</sub>
</p>

## Why FRESH

| | |
|---|---|
| **Three questions, one framework** | Occurrence (0 or 1), number (a count), and size (a fraction or a positive amount) share one exposure-based denominator, so the three answers are read together. |
| **A coefficient map for every factor** | In GeoSVC every factor has a coefficient that is a continuous surface in space; GeoSTVC, the new model of the paper, adds year deviations for data recorded over many years. The program picks GeoSTVC as soon as your observations carry a year. |
| **Fine resolution from coarse records** | Records on slope units, counties, or half-degree cells become maps on a grid finer than the record: about one hundred grid cells per observation unit in the two cases of the paper. |
| **Contribution of every factor** | The share of every factor in each response, with 50% and 95% credible intervals, split into a part through space and a part through time. |
| **Results you can take with you** | One button saves every figure and table, with a README that describes every column and says how each coefficient and each prediction is recomputed from the tables. |
| **Runs on an ordinary computer** | A Windows installer, no other software to install. The quick try of a built-in case completes in about two minutes on a computer with 8 logical processors and 16 GB of memory. English and Chinese interface. |

## From the paper to your computer

The program contains the two cases of the paper, each with its saved results: the maps, predictions, and contributions printed in the paper. A new run fits the same model again on your computer.

| | Landslides of the 2008 Wenchuan earthquake | Summer heatwaves in the Yangtze River Basin |
|---|---|---|
| Model | GeoSVC (spatial) | GeoSTVC (spatiotemporal) |
| Record | 55,613 landslides on 1,807 slope units | 21,200 hot spells on 471 half-degree cells over 44 summers |
| Responses | occurrence, number, covered fraction | occurrence, number, heat of a spell |
| Fine grid | 274,992 cells of 109 m × 132 m | 0.05°, every summer |
| A finding | distance to fault contributes 16.5% to the area covered by landslides against 4.8% to occurrence | soil water and rain together contribute 26.4% to the heat of a spell against 16.7% for elevation |

<p align="center">
  <img src="images/07-contribution-wenchuan.png" alt="Contribution of every factor to the covered fraction, Wenchuan" width="49%">
  <img src="images/11-contribution-yangtze.png" alt="Contribution of every factor to heatwave occurrence through space and through time, Yangtze" width="49%">
</p>
<p align="center"><sub>Contribution of every factor, with 50% and 95% credible intervals. Left: area covered by the Wenchuan landslides. Right: occurrence of hot spells in the Yangtze River Basin, through space (coefficient surfaces) and through time (year deviations).</sub></p>

## Four steps

<table>
<tr>
<td width="50%"><img src="images/02-data-wenchuan.png" alt="Data page"><br><b>1 · Data</b>: choose a case of the paper or read your own table; the observations appear as a map.</td>
<td width="50%"><img src="images/03-model-wenchuan.png" alt="Model page"><br><b>2 · Model</b>: the quick try with three leading factors, or all factors as in the paper; choose the threads for computing.</td>
</tr>
<tr>
<td><img src="images/14-own-run.png" alt="Run page"><br><b>3 · Run</b>: every stage with its time; the analysis runs in the background.</td>
<td><img src="images/04-results-wenchuan.png" alt="Results page"><br><b>4 · Results</b>: Observed, Fine 1, Fine 2, and the contribution of every factor; save everything with one button.</td>
</tr>
</table>

## Install

1. Download the installer from the [latest release](https://github.com/bayesianstvc/FRESH/releases/latest) (Windows 10 or 11, 64-bit).
2. Run it and keep the proposed folders, or choose a working folder whose path uses English letters and digits, without spaces, at most 60 characters.
3. Start **FRESH** from the Start menu. At every start the program checks its own files, then opens the first page.

Details, updates, and removal: [User manual, section 2](docs/user-manual.md#2-install-and-start).

## Quick start

1. On the **Data** page choose *Landslides triggered by the 2008 Wenchuan earthquake*.
2. Click **Open the saved results**: the results of the paper appear at once.
3. Go to **Model**, keep *Quick try: three leading factors*, and click **Run**.
4. Read the new results in the four views and click **Save all results**.

The full walk-through, with pictures: [Quick start](docs/quick-start.md).

## Let your AI assistant do it

<p align="center"><a href="docs/ai-assistant.md"><img src="images/ai-flow.png" alt="Your files as they are; the assistant cleans, matches and checks them; FRESH computes on your computer; you get a report with maps and tables" width="96%"></a></p>

Tell an assistant that can run commands on your Windows computer: *"Install the skill in https://github.com/bayesianstvc/FRESH/tree/main/skills/fresh-hazard for me"*, then *"Use FRESH to analyze the data in D:\floods"*. You confirm one plan and get a finished report. FRESH does the computing on your computer, and every number of the report is compared with the files it saved. [Guide for every assistant](docs/ai-assistant.md) · [Full manual](docs/ai-manual.md).

## Your own data

<img src="images/13-own-model.png" alt="Model page with own data" align="right" width="46%">

FRESH reads a CSV table with one row per observation, a point or a unit:

- two coordinate columns (longitude and latitude, or meters, or kilometers);
- up to three responses: **whether** (0 or 1), **how many** (a count), **how large** (a fraction from 0 to 1, or a positive amount);
- the influencing factors, one numeric column each;
- the area of the unit in km<sup>2</sup>, when the units differ in size;
- a column of years, when the observations are recorded over time (GeoSTVC).

A second table of gridded factors is optional: with it, FRESH predicts the hazard on your grid. Without it, the program lays a grid over your area and maps the coefficients.

**[Tutorial: your own data, from open sources to maps](docs/tutorial-own-data.md).** Ten steps build a real study yourself and run it: urban floods in the 111 counties of Guangxi, 2000 to 2022, from open flood records, rainfall, and soil moisture, ending with the flood probability on every 0.05° cell in every year. The finished tables can be downloaded on the first page of the program and from [examples/](examples/), with three synthetic tables that show the formats; all rules on the tables are in [User manual, section 5](docs/user-manual.md#5-your-own-data).

<br clear="right">

## What you get

| View | What it shows |
|---|---|
| **Observed** | the record, drawn in the frame of the grid |
| **Fine 1: factor effects** | the coefficient surface of every factor on the grid; with years, its deviation in every year |
| **Fine 2: predicted hazard** | the response predicted cell by cell, every year for GeoSTVC |
| **Contribution and summary** | the share of every factor and of the residual, with 50% and 95% credible intervals; the fixed terms and the model |

Under every map the page counts the grid cells that carry a value, and gives the reason for those that do not. The saved file holds every figure, every table, and a README for every column; numbers are written to read back as the same numbers.

## Citing FRESH

When you use the program, or results made with it, please cite the paper it accompanies:

> Tang Z, Wang Z, Xie X, Tang X, Zhu Y, Huang X, Song Y, Wang N, Xu C, Wang C, Wang Z, Song C. FRESH: Fine-resolution evaluation of spatial hazards, from factor effects to occurrence, number, and size, in space and time. Manuscript, 2026.

The sources of the data of the two cases are listed with each case on the Data page of the program and in the paper.

## License

FRESH is free for academic research and teaching, including analyses that lead to publications, theses, and peer review. See [LICENSE](LICENSE) for the terms.

## The BSTVC family

<img src="images/bstvc-logo.png" alt="BSTVC" width="44" align="left">

FRESH is a member of the BSTVC family (Bayesian spatiotemporally varying coefficients). Official website: [bayesianstvc.github.io](https://bayesianstvc.github.io/). Questions and reports are welcome as [GitHub issues](https://github.com/bayesianstvc/FRESH/issues).
