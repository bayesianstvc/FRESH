# 让 AI 助手替你用 FRESH

[English](ai-assistant.md) · **[完整手册](ai-manual.zh-CN.md)** · [快速上手](quick-start.zh-CN.md) · [用户手册](user-manual.zh-CN.md)

**你只要给数据，剩下的交给你的 AI 助手**：装好 FRESH，把你的文件整理成 FRESH 能读的表，逐项检查，自动操作软件，保存结果，用留出的数据检验准确度，最后写出一份带地图的报告。不用编程，也不用自己点。

<p align="center"><img src="../images/ai-flow.zh-CN.png" alt="你的文件，不管多乱；助手清理、匹配、检查；FRESH 在你的电脑上计算；你得到带地图、表格和方法说明的报告" width="96%"></p>

靠的是一个“技能包”（skill）`fresh-hazard`：一个文件夹，里面是说明和工具，采用开放的 [Agent Skills](https://agentskills.io) 格式，多数 AI 助手都能读。

## 三步

**1. 把技能包给你的助手。** 对一个能在你 Windows 电脑上执行命令的助手说（Claude Code、Claude 桌面版的 Code 页、Codex、Cursor、Gemini CLI、GitHub Copilot、Kimi Code、Trae、Qoder 等）：

> 帮我安装这个技能包：https://github.com/bayesianstvc/FRESH/tree/main/skills/fresh-hazard

也可以自己装：下载 [fresh-hazard-setup.zip](https://github.com/bayesianstvc/FRESH/raw/main/skills/fresh-hazard-setup.zip)，解压，双击 **Install.cmd**，再重新打开助手。

**2. 下载 FRESH 安装包**（792 MB）：从[最新发布](https://github.com/bayesianstvc/FRESH/releases/latest)下载到“下载”文件夹。助手会自己找到它，核对校验码，完成安装；不需要管理员权限。

**3. 说一句话。**

> 用 FRESH 分析 D:\洪涝数据 里的数据，看看哪些因素重要、哪里最危险。

它先给你看一份计划，你确认一次（[确认时看哪五点](ai-manual.zh-CN.md#4-怎么说会发生什么)）。随后 FRESH 的窗口会打开并自己工作，你可以继续做别的事，只是不要关掉它。最后你得到 `report.html`（需要的话还有 Word 版），以及全部表格和图。

## 你会拿到什么

<p align="center"><img src="../images/ai-report.zh-CN.png" alt="报告的前几页：要点、各因子的贡献、作用分布图、逐年预测图、点名的地点" width="96%"></p>

## 什么样的数据都可以给

| 你手里的文件 | 助手把它变成 |
|---|---|
| 带标题行、合并单元格、合计行、数字里夹单位的 Excel | 干净的表，每处改动都记下来 |
| 只有日期和县名的灾情清单 | 每个县每年一行，没发生的也补上 0 |
| Shapefile、GeoJSON 边界 | 每个单元的面积（km²）和内部一点 |
| 栅格（GeoTIFF、NetCDF） | 每个单元、每个格子的平均值 |
| 一年一列的宽表 | 每个地点每年一行 |
| 只有灾害点，没有别的 | 补上用来对照的无灾害地点，从公开数据取地形、降水、气温、土壤水分、土地覆盖、岩性、距离等因子（会先问你），做出易发性图 |

## 数字为什么可信

- **计算的是 FRESH，不是 AI。** 助手按的就是你自己会按的那些按钮；报告里的每个数都与 FRESH 保存的文件核对，文字里出现结果中没有的数，报告就不生成。
- **按软件自己的规则检查数据。** 在 2,750 张随机生成的表上，技能包的检查与 FRESH 程序的判断每次都一致。
- **用没见过的数据检验。** FRESH 在没看过的五分之一地点上做预测，再与实际对照。
- **处处可查**：从原始文件到分析表的每一步、任务文件、日志、每张图背后的表，都留着。

## 你的数据

FRESH 在你的电脑上计算，不向外发送任何内容。助手读进对话的内容（列名、数值范围、少量示例值）会到达 AI 服务商，和你平时给它看的内容一样。数据敏感时，请让它不要读示例值，并留意服务商的条款。

## 说明

| | |
|---|---|
| 电脑 | 64 位 Windows 10 或 11。网页版助手，或 macOS、Linux 上的助手，可以整理数据、解释结果，但不能操作 FRESH |
| 许可 | 学术研究与教学免费；商业使用需要许可。安装前助手会先征得你同意 |
| 杀毒软件 | 如果它拦住了 FRESH，助手会告诉你，由你决定 |
| 助手操作不了软件时 | 它把做好的表和一页逐步点击说明给你，你保存结果后它接着做 |
| 复现论文 | “打开 FRESH 论文的汶川案例，讲给我听。” |

## 技能包放在哪

装了 Node.js 的话，可以用 [skills](https://github.com/vercel-labs/skills)：`npx skills add bayesianstvc/FRESH --skill fresh-hazard -g`。手动安装就把 `fresh-hazard` 文件夹复制到：

| 助手 | 你的用户文件夹下的位置 |
|---|---|
| Claude Code、Claude 桌面版的 Code 页 | `.claude\skills\`（或 `/plugin marketplace add bayesianstvc/FRESH`，再 `/plugin install fresh-hazard@fresh`） |
| Codex、Cursor、Gemini CLI、GitHub Copilot、Kimi Code | `.agents\skills\` |
| Trae | `.trae\skills\`（国内版 `.trae-cn\skills\`） |
| Qoder、通义灵码 | `.qoder\skills\`（国内版 `.qoder-cn\skills\`）、`.lingma\skills\` |
| 有“上传技能”按钮的助手 | [fresh-hazard.zip](https://github.com/bayesianstvc/FRESH/raw/main/skills/fresh-hazard.zip) |

怎么读懂报告、怎么接着问、出了问题怎么办，见[完整手册](ai-manual.zh-CN.md)。仍有问题请[提交 issue](https://github.com/bayesianstvc/FRESH/issues/new/choose)。
