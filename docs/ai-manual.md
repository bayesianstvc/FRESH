# The FRESH skill: user manual

[中文](ai-manual.zh-CN.md) · [One-page guide](ai-assistant.md) · [FRESH user manual](user-manual.md)

This manual is for people who hand their data to an AI assistant and let it operate FRESH. For a first analysis, sections 1 to 4 are enough. Read section 5 when you have the report, and section 7 when something goes wrong.

[1 Before you start](#1-before-you-start) · [2 Install](#2-install) · [3 Your data](#3-your-data) · [4 What to say, what happens](#4-what-to-say-what-happens) · [5 Read the report](#5-read-the-report) · [6 Ask further](#6-ask-further) · [7 When something goes wrong](#7-when-something-goes-wrong) · [8 Where the files are](#8-where-the-files-are) · [9 Update and remove](#9-update-and-remove) · [10 Cite and report](#10-cite-and-report)

## 1 Before you start

| You need | |
|---|---|
| A computer | 64-bit Windows 10 or 11 |
| An AI assistant | one that can run commands and read files on this computer. Most coding assistants can; the [one-page guide](ai-assistant.md) names them |
| The FRESH installer | 792 MB, from the [latest release](https://github.com/bayesianstvc/FRESH/releases/latest), saved in your Downloads folder |
| Data | records of a hazard or another event, with a way to tell where it happened |

With an assistant in a web page, or on macOS or Linux, half of it works: the assistant prepares the data and explains the results, and you operate FRESH on a Windows computer by a page that lists every click.

FRESH is free for academic research and teaching. Commercial use needs written permission. The assistant asks for your consent before it installs the program.

## 2 Install

**Let the assistant do it.** Say:

> Install the skill in https://github.com/bayesianstvc/FRESH/tree/main/skills/fresh-hazard for me.

**Or do it yourself.** Download [fresh-hazard-setup.zip](https://github.com/bayesianstvc/FRESH/raw/main/skills/fresh-hazard-setup.zip), unpack it first, then double-click **Install.cmd**. It copies the skill to the folders where assistants look for skills. No administrator rights are needed.

Then **start the assistant again** and ask:

> Do you have the skill fresh-hazard?

If it can say what the skill does, all is well. You do not install FRESH yourself: the assistant finds the installer you downloaded, compares its checksum, and installs it.

## 3 Your data

**Put every file that belongs to the question into one folder, as it is.** Do not rename columns, delete totals, or join tables first. If you have notes about units, sources, or the meaning of a column, put them there too; a text file will do. The assistant does not change your files.

The data should tell:

| | For example | If you do not have it |
|---|---|---|
| **What happened** | whether, how often, the share affected, the size of the loss | this is needed |
| **Where** | longitude and latitude, names or codes of counties, a boundary file | with names alone, add a boundary file or a list of coordinates with the same names or codes |
| **When** | a year or a date | the analysis is then about places only |
| **What may explain it** | rain, slope, soil moisture, population | the assistant can take open data; it asks you first |
| **The factors over the whole region** | GeoTIFF, NetCDF | without them there is no prediction map; everything else stays |

Three things matter most for the result:

- **Places without an event are data too.** With a list of events only, tell the assistant which units and years the list covers, so that it can enter the zeros. Say which years were not surveyed: those are missing, not zero.
- **Units.** Hectares or acres, millimeters or inches: if the files do not say, add a line.
- **Factors come before the event.** Losses, relief spending and anything else measured afterwards cannot explain it.

**For sensitive data**, begin with: "The data are sensitive. Do not read any cell; look only at column names, types and counts of missing values." FRESH computes on your computer and sends nothing. What the assistant reads into the conversation, column names and ranges included, reaches its provider.

## 4 What to say, what happens

### One sentence is enough

> Use FRESH to analyze the data in D:\floods. Which factors matter, and where is the hazard highest?

The more you say about your question, the closer the report comes to it:

| Your situation | You might say |
|---|---|
| Counties and years | Use FRESH on D:\floods, 2000 to 2022, one row per county and year. I want to know where rain matters most |
| A list of events | The list holds every landslide reported in the state from 2010 to 2020; counties and years that are not in it had none |
| Points and no factors | D:\landslides holds only coordinates. Take terrain and rain from open data and make a susceptibility map |
| Several questions at once | Analyze whether it happens, how often, and the share of the area affected |
| Certain factors | Use only rain, slope and the distance to the river |
| A Word file | Write the report in English and give me a Word file as well |
| A first look | Open the Wenchuan case of the FRESH paper and explain it to me |

### What happens then

1. **It looks at the data**, file by file, and finds totals among the rows, years across the columns, units inside the numbers.
2. **It shows you one plan to confirm.** This is where your time is best spent; use the list below.
3. **It makes the tables and checks them** by the rules of FRESH. Nothing starts before they pass.
4. **It opens FRESH and runs it.** The window works by itself. Go on with other things, minimize it if you like, but **do not close it**.
5. **It tests the accuracy**: FRESH predicts a fifth of the places without having seen them. This takes a second run.
6. **It writes the report** and tells you the answer, the decisions it took for you, and where the files are.

The assistant may ask you to allow commands on the way. That is its own safety setting.

**Five things to look at in the plan:**

- What is one row: a county in a year, or a single landslide?
- Is it the right response: do you ask whether it happens, how often, or how large it is?
- Are the years and the region right?
- Which records will be left out or merged, and do you agree with the reason?
- Is any factor a result of the event, or nearly the same thing as the response?

**How long?** Most runs take from a minute to half an hour, longer with many rows and factors or when the computer is busy with other work. On a computer with 8 processors and 16 GB, 2,553 rows with 3 factors took about 2 minutes, and everything from installing the program to the report about 15 minutes, with the installer downloaded beforehand. Slow is not broken: let it finish, and ask "Which stage is it at?" whenever you like.

## 5 Read the report

Double-click `report.html`. It needs no connection, and you can send it to others as one file. The example is urban floods in Guangxi, China, 2000 to 2022.

### Which factor matters more: the contribution

<p align="center"><img src="../images/ai-contributions.png" alt="Contributions: annual rain 40.4%, soil moisture 14.3%, share of the wettest three days 11.0%, unexplained 34.3%" width="80%"></p>

Add up the size of the effects that all factors have over the places and years: the contribution is the share of one factor in that sum. Annual rain accounts for 40.4%, with a 95% credible interval from 37.7% to 42.8%: given the model and the data, the value lies in that range with a probability of 95%. The gray bar is what the factors do not explain.

- A few percent, with coefficients on both sides of zero: the data show no clear effect of this factor.
- A contribution is not the share of events that a factor caused.

### Where it matters: the coefficient maps

<p align="center"><img src="../images/ai-coefficients.png" alt="Coefficients of three factors over Guangxi; berry red is positive, blue is negative" width="96%"></p>

In berry-red places, more of the factor goes with more hazard; in blue places it is the other way round. A deeper color is a stronger relation. Every factor has a color scale of its own, so do not compare the depth of color between two maps.

A factor that works in opposite directions in different places is no mistake, and often the finding of the analysis. Where the report says that the direction changes from place to place, do not sum it up as "the higher, the more".

### Where the hazard is highest: the prediction

With years, the map gives for every cell the probability in a year, or the expected number or size. A cell is small, so its probability looks small; compare places with each other.

When the places without an event were drawn at random, the report speaks of **susceptibility**: it ranks places and is not a yearly probability.

There are two rankings. **Per area** answers "where is a square kilometer most exposed?"; **whole units** answers "which county will report most events?". Large counties tend to lead the second.

### How good the prediction is

| Measure | How to read it |
|---|---|
| AUC | the chance that a place with an event gets a higher prediction than one without. 0.5 is guessing, 1 is perfect |
| Brier score | the mean squared error of the probabilities; smaller is better. The report sets it beside the score of one rate for all places, which it should beat |
| Correlation | whether predicted and observed numbers or sizes are high and low in the same places; closer to 1 is better |

In the example the AUC is 0.648: better than guessing for counties it had never seen, and far from exact. Read the broad pattern then, and do not decide by the value of a single cell.

### Before it goes into a paper

- The report ends with a methods paragraph and the citation, ready to use.
- Write "is associated with" or "is higher where", not "causes"; call the intervals credible intervals.
- Read the section on data and processing, and make sure that you could explain every step to a reviewer.

## 6 Ask further

Once the report is there, ask in plain words:

| You want | You might say |
|---|---|
| To understand a result | Why is soil moisture positive in the southwest and negative in the northeast? What in the data supports that? |
| A scenario | If rain rises by 10%, where does the hazard rise most? |
| A coming year | Here is a table of the factors for 2030; apply the estimated relations to it |
| A harder test | Leave out whole blocks of the region and see how good the map is where nothing was recorded |
| Another model | Run it again without population and compare the two |
| Changes over the years | Is the effect of rain the same in every year? |
| Maps for a GIS | Where are the GeoTIFF files of the prediction? |
| Another reader | Rewrite the summary for an emergency office, without statistics |

A scenario takes seconds and needs no new run. It supposes that the relations stay as they were observed. The assistant tells you how many places go beyond the range of the data; do not lean on those.

## 7 When something goes wrong

Give the assistant the message as you see it. It can deal with most cases by itself.

| What you see | What to do |
|---|---|
| The assistant does not seem to know the skill | Start it again. If that does not help, say "use the skill fresh-hazard", or tell it where the folder is |
| It says that it cannot run commands | It runs in a web page, or has no access to your computer. Use an edition that has, or ask for the tables and the page with every click |
| The installer is not found | Give the full path of the file |
| The checksum does not match | The download is incomplete. Download it again, and do not install the file |
| Windows says "unknown publisher" | The installer has no commercial signature. A matching checksum shows that it is the file we published; whether to go on is your decision |
| Antivirus software stops FRESH, or a run is unusually slow | Section 2 of the [FRESH user manual](user-manual.md) shows the exclusions. The assistant does not change these settings for you |
| The FRESH window was closed | Say "run it again" |
| The assistant stopped or lost its connection | FRESH goes on, and keeps the result on its **Runs** page. Say "go on"; the assistant continues from what is there |
| Nothing seems to happen for a long time | Ask "Is FRESH still computing? How busy is the computer?" Closing other demanding programs helps |
| The assistant wants to cancel a slow run | Say "do not cancel, let it finish" |
| Names of places do not match | The assistant lists them, and you say which belongs to which. It does not guess |
| The map has empty places | A factor is missing there, or they lie outside the area of the observations |
| A result contradicts what you know | Ask "Are the units right? Does another factor carry the same information? Does it agree with the comparison between years at one place?" |

If you doubt a number, ask "Which column of which file does this come from?" The numbers of the report can be traced to the tables FRESH saved.

## 8 Where the files are

The assistant makes a folder `fresh-work` beside your data:

| File | What it holds |
|---|---|
| `run\report.html` | the report |
| `run\report.docx` | the Word file, if you asked for one |
| `run\maps` | GeoTIFF maps for QGIS or ArcGIS |
| `run\report-figures` | the figures of the report |
| `run\FRESH-results…` | every table and figure FRESH saved; `README.txt` explains each column |
| `observations.csv`, `grid.csv` | the finished tables, which you can also open in FRESH yourself |
| `prepare.py`, `steps.json` | every step from the raw files to the tables |
| `job.json` | the settings of the model |

Names may differ a little; the assistant gives the exact paths at the end. To let others repeat the analysis, give them `fresh-work` together with the raw files.

## 9 Update and remove

- **Update the skill**: download [fresh-hazard-setup.zip](https://github.com/bayesianstvc/FRESH/raw/main/skills/fresh-hazard-setup.zip) again, unpack it, and double-click **Install.cmd**. The new version replaces the old one.
- **Remove the skill**: tell the assistant "remove the skill fresh-hazard", or open a terminal in the unpacked folder and run `.\Install.cmd -Remove`.
- **Remove FRESH**: Windows Settings → Apps. Save the results you want to keep first, because the working folder of the program is removed with it. The files in `fresh-work` stay.
- **Python for the data work**: if the computer has none that fits, the assistant keeps one of its own in `%LOCALAPPDATA%\FRESH-assistant`. Delete that folder to remove it; no other program uses it.

## 10 Cite and report

Please cite FRESH in your paper. The citation stands at the end of the report and under **Cite this repository** on the front page of the repository. If open data for terrain, rain or other factors were used, cite their sources too; the report lists them.

For problems and questions, [open an issue](https://github.com/bayesianstvc/FRESH/issues/new/choose) with your version of Windows, the name of your assistant, and the message you saw. Please do not upload your data.
