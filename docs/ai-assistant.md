# Let your AI assistant run FRESH for you

[中文](ai-assistant.zh-CN.md) · **[Full manual](ai-manual.md)** · [Quick start](quick-start.md) · [User manual](user-manual.md)

**You give the data. Your assistant does the rest**: it installs FRESH, turns your files into the tables FRESH reads, checks them, operates the program, saves the results, tests the accuracy on data left out, and writes a report with maps. No programming, no clicking.

<p align="center"><img src="../images/ai-flow.png" alt="Your files, whatever they look like; the assistant cleans, matches and checks them; FRESH computes on your computer; you get a report with maps, tables and a methods paragraph" width="96%"></p>

It works through one *skill*, `fresh-hazard`: a folder with instructions and tools in the open [Agent Skills](https://agentskills.io) format, which most assistants read.

## Three steps

**1. Give your assistant the skill.** Say this to an assistant that can run commands on your Windows computer (Claude Code, the Code tab of the Claude desktop app, Codex, Cursor, Gemini CLI, GitHub Copilot, Kimi Code, Trae, Qoder and others):

> Install the skill in https://github.com/bayesianstvc/FRESH/tree/main/skills/fresh-hazard for me.

Or do it yourself: download [fresh-hazard-setup.zip](https://github.com/bayesianstvc/FRESH/raw/main/skills/fresh-hazard-setup.zip), unpack it, double-click **Install.cmd**, and start the assistant again.

**2. Download FRESH** (792 MB) from the [latest release](https://github.com/bayesianstvc/FRESH/releases/latest) into your Downloads folder. The assistant finds it, compares its checksum and installs it. No administrator rights are needed.

**3. Say what you want.**

> Use FRESH to analyze the data in D:\floods. Which factors matter, and where is the hazard highest?

It shows you one plan to confirm ([five things to look at](ai-manual.md#4-what-to-say-what-happens)). Then a window of FRESH opens and works by itself while you go on with other things; please do not close it. At the end you get `report.html`, a Word file if you like, and all tables and figures.

## What you get

<p align="center"><img src="../images/ai-report.png" alt="The first pages of a report: the answer in short, the contribution of every factor, maps of its effect, the predicted hazard year by year, places by name" width="96%"></p>

## What you can throw at it

| Your files | What the assistant makes of them |
|---|---|
| spreadsheets with title lines, merged cells, totals, units inside the numbers | clean tables, every change written down |
| a list of events with dates and place names | one row per unit and year, zeros included |
| shapefiles, GeoJSON | areas in km², a point inside every unit |
| rasters (GeoTIFF, NetCDF) | means over every unit and every grid cell |
| one column per year | one row per place and year |
| hazard points and nothing else | places without an event to compare them with, factors from open sources (terrain, rain, temperature, soil water, land cover, rock type, distances; it asks first), and a susceptibility map |

## Why you can trust the numbers

- **FRESH computes, not the assistant.** The assistant presses the buttons of the same program you would use, and every number of the report is compared with the files FRESH saved. A text with a number that is not in the results is refused.
- **The data are checked by the rules of the program.** On 2,750 generated tables, the checks of the skill and the code of FRESH gave the same answer every time.
- **Accuracy on data left out.** FRESH predicts a fifth of the places without having seen them.
- **Everything can be followed**: each step from raw file to table, the job file, the log, and the tables behind every figure.

## Your data

FRESH works on your computer and sends nothing. What the assistant reads into the conversation, such as column names, ranges and a few example values, goes to the provider of the assistant, as with everything you show it. For sensitive data ask it to leave out example values, and look at the terms of your provider.

## Good to know

| | |
|---|---|
| Computer | 64-bit Windows 10 or 11. An assistant in a web page, or on macOS and Linux, can prepare the data and explain results, but cannot operate FRESH |
| License | free for academic research and teaching; commercial use needs permission. The assistant asks for your consent before it installs |
| Antivirus software | if it stops FRESH, the assistant tells you and leaves the decision to you |
| If the assistant cannot operate the program | it gives you the finished tables and a page with every click, and goes on when the results are saved |
| Reproducing the paper | "Open the Wenchuan case of the FRESH paper and explain it to me." |

## Where skills live

`npx skills add bayesianstvc/FRESH --skill fresh-hazard -g` installs it with [skills](https://github.com/vercel-labs/skills) if you have Node.js. By hand, copy the folder `fresh-hazard` to:

| Assistant | Folder in your user folder |
|---|---|
| Claude Code, Code tab of the Claude desktop app | `.claude\skills\` (or `/plugin marketplace add bayesianstvc/FRESH`, then `/plugin install fresh-hazard@fresh`) |
| Codex, Cursor, Gemini CLI, GitHub Copilot, Kimi Code | `.agents\skills\` |
| Trae | `.trae\skills\` (`.trae-cn\skills\` for the edition in China) |
| Qoder, Lingma | `.qoder\skills\` (`.qoder-cn\skills\`), `.lingma\skills\` |
| Assistants with an upload button | [fresh-hazard.zip](https://github.com/bayesianstvc/FRESH/raw/main/skills/fresh-hazard.zip) |

How to read the report, what to ask next, and what to do when something goes wrong: see the [full manual](ai-manual.md). Problems and questions: [open an issue](https://github.com/bayesianstvc/FRESH/issues/new/choose).
