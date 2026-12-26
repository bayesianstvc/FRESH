<p align="center">
  <a href="README.zh-CN.md"><b>中文</b></a> ·
  <a href="https://github.com/bayesianstvc/FRESH/releases/latest"><b>Download for Windows</b></a> ·
  <a href="docs/quick-start.md">Quick start</a> ·
  <a href="#your-own-data">Your data</a> ·
  <a href="#let-your-ai-assistant-do-it">AI assistant</a> ·
  <a href="docs/for-reviewers.md">For reviewers</a>
</p>

<p align="center">
  <img src="images/banner.png" alt="FRESH, fine-resolution evaluation of spatial hazards. The Yangtze case maps heatwave probability from 471 observed cells to 47,100 fine grid cells." width="100%">
</p>

**FRESH** maps **where hazards occur, how often they occur and how large they are**. Use a table of observations to see how the relationship between a hazard and factors such as rainfall or terrain varies across places and years. The Windows app is free for academic research and teaching.

**Start with the Wenchuan landslide case.** The data and results are built in. No coding is required. To work from raw files with an assistant, [jump to the skill](#let-your-ai-assistant-do-it).

## Quick start

1. **Install FRESH.** Under **Assets** in the [latest release](https://github.com/bayesianstvc/FRESH/releases/latest), choose [FRESH-Setup-26.12.6.exe](https://github.com/bayesianstvc/FRESH/releases/download/v26.12.6/FRESH-Setup-26.12.6.exe) (about 792 MiB, 64-bit Windows 10 or 11). Keep the default folders and open **FRESH**. Switch languages in the upper right.
2. **Open your first map.** On the **Data** page, choose **Landslides triggered by the 2008 Wenchuan earthquake**. Click **Open the saved results** and select **Covered fraction**. The maps open without fitting a model.
3. **Try a new run (optional).** Go to **Model**, keep **Quick try: three leading factors** and click **Run**. When the results appear, click **Save all results**. The ZIP contains the figures, tables and a `README.txt` explaining each column.

[Watch the 40-second demo](images/demo.gif) · [Follow the illustrated guide](docs/quick-start.md) · [Installation help](docs/user-manual.md#2-install-and-start) · [Installer checksum](https://github.com/bayesianstvc/FRESH/releases/download/v26.12.6/SHA256SUMS.txt)

## One landslide case, three maps

The Wenchuan inventory records 55,613 landslides across 1,807 slope units. Open the saved results and select **Covered fraction** to compare these three views. Click any map to enlarge it.

| Observed | Fine 1 · Factor effects | Fine 2 · Predicted hazard |
|:---:|:---:|:---:|
| [![Observed landslide coverage by slope unit](images/07b-observed-wenchuan.png)](images/07b-observed-wenchuan.png) | [![Local coefficient of distance to fault, negative in blue and positive in red](images/05-fine1-wenchuan.png)](images/05-fine1-wenchuan.png) | [![Predicted landslide coverage in each grid cell](images/06-fine2-wenchuan.png)](images/06-fine2-wenchuan.png) |
| What fraction of each slope unit did landslides cover? | Where does coverage decrease with distance from a fault? | What is the predicted coverage in each grid cell? |

**Read the colors with the legends.** The left map shows observations by slope unit and the right map shows predictions for 109 m × 132 m cells. Darker blue means greater coverage on both maps, but their scales differ. In the middle, blue marks a negative association. In those areas, the model estimates less coverage farther from the fault, holding other factors constant.

Open **Contribution and summary** and switch responses. In the full model from the paper, distance to fault contributes **16.5%** for covered fraction and **4.8%** for occurrence. [Reading maps and credible intervals](docs/user-manual.md#6-reading-the-results)

## Your own data

**Practice with the two Guangxi flood tables first.** Download them under **Your own data** in FRESH or from [examples](examples/). Follow [step 5 of the quick start](docs/quick-start.md#5--your-own-data-in-five-minutes) to map annual flood probabilities using records from 111 counties in 2000–2022.

| What you want to do | What to prepare |
|---|---|
| Map factor effects | One [observations CSV](examples/guangxi-urban-flood-2000-2022.csv). Give each location or unit a row with two coordinates, one to three responses and at least one numeric factor. Add area in km<sup>2</sup> if units differ in size. |
| Predict on a finer grid | Add a [grid of factors](examples/guangxi-urban-flood-grid-2000-2022.csv) with one row per cell. Match the coordinate and factor column names to the observations. |
| Compare years | Use one observation per location and year. For annual predictions, give each grid cell a row per year and use the same year column name in both files. |

**Enter zero only when you know no event occurred.** Keep missing observations distinct from confirmed zeros. If you use random background points for comparison, interpret the map as relative susceptibility. Estimating annual probabilities requires a record of where and when observations were made, including years without events.

[Ten steps from open data to maps](docs/tutorial-own-data.md) · [CSV format and checks](docs/user-manual.md#5-your-own-data) · [Guangxi data sources](examples/guangxi-urban-flood-2000-2022.txt)

## Let your AI assistant do it

Working with spreadsheets, county boundaries or rainfall rasters? The [`fresh-hazard` skill](https://github.com/bayesianstvc/FRESH/tree/main/skills/fresh-hazard) helps an assistant prepare the tables, operate FRESH and write a report. The assistant needs permission to read and write files and run commands on your Windows computer.

<p align="center"><a href="docs/ai-assistant.md"><img src="images/ai-flow.png" alt="The assistant prepares and checks your files, FRESH computes locally, and you receive a report with maps and tables" width="100%"></a></p>

1. Save the [FRESH installer](https://github.com/bayesianstvc/FRESH/releases/latest) in Downloads. Skip this step if FRESH is already installed.
2. Download [fresh-hazard-setup.zip](https://github.com/bayesianstvc/FRESH/raw/main/skills/fresh-hazard-setup.zip), extract it, double-click `Install.cmd` and reopen the assistant. Alternatively, send it this request.

> Please install the fresh-hazard skill from this folder.<br>
> <https://github.com/bayesianstvc/FRESH/tree/main/skills/fresh-hazard>

3. Replace the sample path with your data folder and send the request below. [Check five details in the plan](docs/ai-manual.md#4-what-to-say-what-happens) before you approve the run.

```text
Use FRESH on the files in D:\floods.
Where are floods more likely?
Where does rainfall matter most?
Explain how you will treat years
with no records before you start.
```

Leave the FRESH window open while it runs. Open `report.html` to see the maps, factor contributions and prediction scores for locations held out of the analysis. You can also ask for a Word copy.

**Data privacy.** FRESH computes on your computer. Content the assistant reads into the conversation may reach its provider. For sensitive work, check what you may share or use the desktop program directly.

[One-page guide](docs/ai-assistant.md) · [Full skill manual](docs/ai-manual.md) · [Sample report](images/ai-report.png) · [Troubleshooting](docs/ai-manual.md#7-when-something-goes-wrong)

## Reproduce the paper

Choose a case on the **Data** page and click **Open the saved results** to see the values reported in the paper. To refit the model on your computer, go to **Model** and select **As in the paper: all factors**. New posterior samples can shift the percentages slightly.

| Built-in case | Observations and predictions | What to explore |
|---|---|---|
| Wenchuan landslides · GeoSVC | 1,807 slope units to 274,992 grid cells | Occurrence, number and covered fraction, with [factor contributions](images/07-contribution-wenchuan.png) |
| Yangtze summer heatwaves · GeoSTVC | 471 observed cells over 44 summers to 47,100 cells per summer | Compare [heatwave probabilities](images/09-fine2-yangtze.png) across summers and [contributions through space and time](images/11-contribution-yangtze.png) |

In version 26.12.6 the saved results matched the paper's tables to the reported precision in all 63 checks. [Guide for editors and reviewers](docs/for-reviewers.md) · [Desktop user manual](docs/user-manual.md)

## Citing FRESH

When publishing results from FRESH, please cite the accompanying paper and credit your data sources.

> Tang Z, Wang Z, Xie X, Tang X, Zhu Y, Huang X, Song Y, Wang N, Xu C, Wang C, Wang Z, Song C. FRESH: Fine-resolution evaluation of spatial hazards, from factor effects to occurrence, number, and size, in space and time. Manuscript, 2026.

## License

FRESH is free for academic research, teaching and peer review. Commercial use and redistribution require prior written permission. See the [license](LICENSE).

[Desktop troubleshooting](docs/user-manual.md#9-messages-and-what-to-do) · [Ask a question or report a problem](https://github.com/bayesianstvc/FRESH/issues/new/choose) · [BSTVC website](https://bayesianstvc.github.io/)
