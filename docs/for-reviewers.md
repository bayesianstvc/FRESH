# FRESH for editors and reviewers

[中文](for-reviewers.zh-CN.md) · [Quick start](quick-start.md) · [User manual](user-manual.md) · [Tutorial: your own data](tutorial-own-data.md)

The FRESH paper proposes a framework; this program puts it to work. Its purpose here is to let you **see every result of the paper on your own computer in a few minutes, refit both cases, and run the framework on data the authors never saw**.

## Ten minutes with the paper

<p align="center"><img src="../images/flow-reviewers.png" alt="Install (2 min), open the saved results (1 click per case), read the four views (Observed, Fine 1, Fine 2, Contribution), run the analysis now (refit on your computer), your own data (the Guangxi tutorial, about 45 s)." width="100%"></p>

1. **Install** `FRESH-Setup-26.12.6.exe` from the [latest release](https://github.com/bayesianstvc/FRESH/releases/latest) (Windows 10 or 11, 64-bit; nothing else to install).
2. On the first page choose **Landslides triggered by the 2008 Wenchuan earthquake** or **Summer heatwaves in the Yangtze River Basin**, then **Open the saved results**: the results of the paper appear at once.
3. **Run the analysis now** fits the same model again on your computer and draws new posterior samples.
4. Under **Your own data**, download the Guangxi practice tables and follow the [tutorial](tutorial-own-data.md): a study the paper does not contain, from open data to a prediction on every grid cell.

## Where each result of the paper lives in the program

| In the paper | In FRESH |
|---|---|
| Three questions of one framework: **whether**, **how many**, **how large** | Model page: four response types (whether; how many; how large as a fraction or as a positive amount); up to three responses fitted from one table |
| One exposure-based denominator for units of unequal size | Model page: *Exposure: area of the unit* |
| **GeoSVC**: coefficient surfaces in space (Wenchuan, 1,807 slope units, three responses) | Wenchuan case → Results → *Fine 1: factor effects* |
| **GeoSTVC**: surfaces plus year deviations (Yangtze, 471 cells × 44 summers, three responses) | Yangtze case → Results → *Fine 1*, by summer |
| **Fine 1** on a grid finer than the record | *Fine 1* maps on 274,992 cells (Wenchuan) and 47,100 cells (Yangtze) |
| **Fine 2**: the hazard predicted cell by cell | *Fine 2: predicted hazard*, for every response, and every summer of the Yangtze case |
| Contribution of every factor, through space and through time | *Contribution and summary*, with 50% and 95% credible intervals |
| Every number reproducible | **Save all results**: one ZIP with every figure, every table, and a README that says how each number is recomputed from the tables |

## The numbers are the paper's numbers

The saved results of the two cases are computed by the program from the posterior draws of the final fits of the paper. Before every release they are checked against the result tables of the paper:

| Check | Items | Result for 26.12.6 |
|---|---|---|
| Wenchuan: contributions, Fine 1, Fine 2 against the paper | 37 | all equal to rounding |
| Yangtze: contributions, Fine 1, Fine 2 against the paper | 26 | all equal to rounding |
| Wenchuan: coefficients, linear predictor, and Fine 2 of every grid cell recomputed from the saved ZIP alone | every cell | equal |
| Yangtze: the same, for every fine cell of a summer | every cell | equal |

A new run on your computer draws new samples; its percentages differ from the saved ones by a few tenths of a percentage point.

## How FRESH was built and tested

| | |
|---|---|
| **Automated checks** | about 500 for this release: 208 on the computations and tables, 230 that drive the pages as a user does (English and Chinese), 63 against the paper |
| **Independent testing** | testers who did not write the program tested the installed program in several rounds; every finding was fixed or answered before this release |
| **Ordinary computers** | each installer candidate is installed and run on a virtual computer with 8 logical processors and 16 GB of memory (Windows 10) and in a clean Windows 11 sandbox |
| **Measured times** | Guangxi tutorial about 45 seconds and the Wenchuan quick try about two minutes on 8 logical processors and 16 GB; the full Wenchuan and Yangtze fits as in the paper about 13.5 and 7.7 minutes on a workstation ([manual, section 8](user-manual.md#8-threads-time-and-earlier-runs)) |
| **Long runs** | a run continues in the background while you read other pages; every run stays on the *Runs* page and opens again without refitting |
| **Two languages** | every page, menu, message, and the user manual in English and Chinese |
| **Integrity** | the program checks its own files at every start; the installer comes with a SHA-256 checksum |

## Questions

Open an [issue](https://github.com/bayesianstvc/FRESH/issues/new/choose) (*Ask a question* or *Report a problem*) or write to the corresponding author of the paper.
