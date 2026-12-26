<p align="center">
  <img src="images/banner.png" alt="FRESH：空间灾害的精细尺度评价" width="100%">
</p>

<p align="center">
  <a href="https://github.com/bayesianstvc/FRESH/releases/latest"><img alt="下载 Windows 版" src="https://img.shields.io/badge/%E4%B8%8B%E8%BD%BD-Windows%2010%20%7C%2011-0B5E91?style=for-the-badge&logo=windows&logoColor=white"></a>
  <a href="https://github.com/bayesianstvc/FRESH/releases/latest"><img alt="版本 26.12.6" src="https://img.shields.io/badge/version-26.12.6-1B2A41?style=for-the-badge"></a>
  <a href="docs/for-reviewers.zh-CN.md#程序里的数就是论文里的数"><img alt="已算好的结果与论文 63 项核对全部相等" src="https://img.shields.io/badge/%E5%AF%B9%E8%AE%BA%E6%96%87%E6%A0%B8%E5%AF%B9-63%2F63%20%E7%9B%B8%E7%AD%89-2E7D32?style=for-the-badge"></a>
  <a href="LICENSE"><img alt="学术研究免费" src="https://img.shields.io/badge/%E8%AE%B8%E5%8F%AF-%E5%AD%A6%E6%9C%AF%E7%A0%94%E7%A9%B6%E5%85%8D%E8%B4%B9-27B8A5?style=for-the-badge"></a>
</p>

<p align="center">
  <a href="docs/quick-start.zh-CN.md"><b>快速上手</b></a> &nbsp;·&nbsp;
  <a href="docs/user-manual.zh-CN.md"><b>用户手册</b></a> &nbsp;·&nbsp;
  <a href="docs/tutorial-own-data.zh-CN.md"><b>教程：自己的数据</b></a> &nbsp;·&nbsp;
  <a href="docs/ai-assistant.zh-CN.md"><b>用 AI 助手</b></a> &nbsp;·&nbsp;
  <a href="docs/for-reviewers.zh-CN.md"><b>写给审稿人</b></a> &nbsp;·&nbsp;
  <a href="README.md"><b>English</b></a>
</p>

---

**FRESH** 是一个在整个区域上对空间灾害做精细尺度评价的通用地理空间框架，也是把它落地的免费桌面程序。从一张灾害记录表出发，FRESH 在同一个框架里依次回答三个问题：**是否发生**、**发生多少**、**规模多大**；并在比记录更细的栅格上给出每个影响因子的作用（**精细一**）、预测的危险性（**精细二**），以及每个因子在空间与时间上的贡献百分比。

不需要编程。论文的两个案例连同结果内置在程序里，可在自己的电脑上重新拟合；同样的步骤也能用于你自己的数据。

> **编辑与审稿人：** 从下载到看到论文的每一个结果只要十分钟，随后可在自己的电脑上重新拟合。已算好的结果与论文结果表 63 项核对全部相等，本版约 500 项自动检查全部通过。**[从这里开始](docs/for-reviewers.zh-CN.md)**

> **新功能：让 AI 助手替你用 FRESH。** 把手里的文件原样给它，它会装好 FRESH，清理、匹配、检查数据，自动操作软件，写出报告。**[看看怎么用](docs/ai-assistant.zh-CN.md)**

<table>
<tr>
<td width="33%" align="center"><img src="images/05-fine1-wenchuan.png" alt="精细一"><br><sub><b>精细一</b>：因子在哪里起作用。汶川地震滑坡覆盖比例中“距断层距离”的系数面，274,992 个栅格。</sub></td>
<td width="33%" align="center"><img src="images/06-fine2-wenchuan.png" alt="精细二"><br><sub><b>精细二</b>：危险性本身。每个 109 m × 132 m 栅格被滑坡覆盖的预测比例。</sub></td>
<td width="33%" align="center"><img src="images/09-fine2-yangtze.png" alt="时空"><br><sub><b>时空</b>：长江流域 2013 年夏季，47,100 个 0.05° 栅格上出现热浪的概率。</sub></td>
</tr>
</table>

<p align="center">
  <img src="images/demo.gif" alt="FRESH 四十秒：首页、汶川案例的已算好结果、长江案例的各个夏季、读入自己的表和栅格因子表" width="92%"><br>
  <sub>四十秒看 FRESH：论文的已算好结果一点即开，长江案例逐个夏季切换，读入自己的表就能在每个格子上预测。</sub>
</p>

## 亮点

| | |
|---|---|
| **三个问题，一个框架** | 是否发生（0 或 1）、发生多少（计数）、规模多大（比例或正值）共用一个以暴露量为基础的分母，三个答案放在一起读。 |
| **每个因子一张系数图** | GeoSVC 里每个因子的系数是空间上连续的曲面；论文的新模型 GeoSTVC 再加上逐年偏差。观测带年份时程序自动用 GeoSTVC。 |
| **由粗记录到细栅格** | 坡单元、县、半度格上的记录，变成比记录更细的栅格地图：论文两个案例约为每个观测单元一百个栅格。 |
| **每个因子的贡献** | 每个因子对每个响应的贡献百分比，带 50% 与 95% 可信区间，并分为经空间与经时间两部分。 |
| **结果可以带走** | 一键保存全部图与表，附说明文件写明每一列的含义，以及如何从表中复算系数和预测。 |
| **普通电脑就能跑** | Windows 安装包，不需另装软件。内置案例的快速体验在 8 个逻辑处理器、16 GB 内存的电脑上约两分钟完成。中英文界面。 |

## 从论文到你的电脑

| | 2008 年汶川地震滑坡 | 长江流域夏季热浪 |
|---|---|---|
| 模型 | GeoSVC（空间） | GeoSTVC（时空） |
| 记录 | 1,807 个坡单元上的 55,613 处滑坡 | 471 个半度格、44 个夏季的 21,200 次热浪过程 |
| 响应 | 发生、数量、覆盖比例 | 发生、数量、每轮热浪的热量 |
| 精细栅格 | 274,992 个 109 m × 132 m 栅格 | 0.05°，逐个夏季 |
| 一项发现 | 距断层距离对滑坡覆盖面积的贡献为 16.5%，对是否发生只有 4.8% | 土壤水分与降水合计对每轮热浪热量的贡献为 26.4%，海拔为 16.7% |

“打开已算好的结果”显示的就是论文印出的结果；“运行”在你的电脑上重新拟合同一个模型。

## 安装与上手

1. 从[最新发布](https://github.com/bayesianstvc/FRESH/releases/latest)下载安装包（Windows 10 或 11，64 位）。
2. 运行安装包；工作文件夹的路径只用英文字母和数字、不含空格、不超过 60 个字符。
3. 从开始菜单或桌面打开 **FRESH**，选一个案例，点“打开已算好的结果”。

详细步骤见[快速上手](docs/quick-start.zh-CN.md)。

## 让 AI 助手替你做

<p align="center"><a href="docs/ai-assistant.zh-CN.md"><img src="images/ai-flow.zh-CN.png" alt="原始文件；助手清理、匹配、检查；FRESH 在你的电脑上计算；得到带地图和表格的报告" width="96%"></a></p>

对一个能在你 Windows 电脑上执行命令的 AI 助手说：“帮我安装这个技能包：https://github.com/bayesianstvc/FRESH/tree/main/skills/fresh-hazard”，再说：“用 FRESH 分析 D:\洪涝数据 里的数据”。你确认一次计划，就能拿到完整报告。计算由 FRESH 在你的电脑上完成，报告里的每个数都与它保存的文件核对。[各种助手的用法](docs/ai-assistant.zh-CN.md) · [完整手册](docs/ai-manual.zh-CN.md)。

## 你自己的数据

一张 CSV 表，每行一个观测（点或单元）：两列坐标、最多三个响应（是否：0 或 1；多少：计数；多大：0 到 1 的比例或正值）、影响因子、单元大小不同时的面积（km<sup>2</sup>），观测跨年份时再加一列年份。要在自己的栅格上预测，再给一张栅格因子表。

**[教程：用自己的数据，从公开数据到地图](docs/tutorial-own-data.zh-CN.md)。** 十步自己搭一个真实研究并运行：广西 111 个县 2000–2022 年的城市洪涝，用公开的洪涝记录、降水和土壤水分，最后得到每个 0.05° 格子每一年的洪涝概率。做好的表可在程序首页下载，也和三张展示格式的虚构示例表一起放在 [examples/](examples/)；表的全部规则见[用户手册第 5 节](docs/user-manual.zh-CN.md#s5)。

## 引用

使用本程序或用它得到的结果时，请引用：

> Tang Z, Wang Z, Xie X, Tang X, Zhu Y, Huang X, Song Y, Wang N, Xu C, Wang C, Wang Z, Song C. FRESH: Fine-resolution evaluation of spatial hazards, from factor effects to occurrence, number, and size, in space and time. Manuscript, 2026.

## 许可

FRESH 对学术研究与教学免费，条款见 [LICENSE](LICENSE)。FRESH 是 BSTVC（贝叶斯时空变系数）家族的一员：[bayesianstvc.github.io](https://bayesianstvc.github.io/)。
