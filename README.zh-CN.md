<p align="center">
  <a href="README.md"><b>English</b></a> ·
  <a href="https://github.com/bayesianstvc/FRESH/releases/latest"><b>下载 Windows 版</b></a> ·
  <a href="docs/quick-start.zh-CN.md">图文上手</a> ·
  <a href="#你自己的数据">导入数据</a> ·
  <a href="#让-ai-助手替你做">AI 助手</a> ·
  <a href="docs/for-reviewers.zh-CN.md">审稿指南</a>
</p>

<p align="center">
  <img src="images/banner.png" alt="FRESH 空间灾害精细尺度评价。长江流域热浪案例从 471 个观测单元预测到 47,100 个栅格。" width="100%">
</p>

**FRESH** 是一款面向学术研究和教学的免费 Windows 软件。输入灾害记录，就能分析灾害**是否发生、发生多少次、规模多大**，还可以在地图上查看降水、地形等因子与灾害的关系如何随地点和年份变化。

**第一次用，先打开汶川滑坡案例。** 软件自带数据和论文结果，无需编程。想让助手整理原始文件，可直接看[技能包用法](#让-ai-助手替你做)。

## 安装与上手

1. **下载安装包。** 在 [最新发布](https://github.com/bayesianstvc/FRESH/releases/latest) 的 **Assets** 下选择 [FRESH-Setup-26.12.6.exe](https://github.com/bayesianstvc/FRESH/releases/download/v26.12.6/FRESH-Setup-26.12.6.exe)（约 792 MiB，64 位 Windows 10 或 11）。使用默认文件夹安装，打开 **FRESH**。右上角可切换中文。
2. **打开第一张地图。** 在“数据”页选 **2008 年汶川地震滑坡**，点 **打开已算好的结果**，再选 **覆盖比例**。这一步直接读取已保存的结果，无需等待拟合。
3. **自己算一次（可选）。** 进入 **模型**，保留 **快速体验：三个主要因子**，点 **运行**。算完后点 **保存全部结果**，解压 ZIP 就能看到图、表和列说明 `README.txt`。

[看 40 秒演示](images/demo.gif) · [跟着截图操作](docs/quick-start.zh-CN.md) · [安装与启动](docs/user-manual.zh-CN.md#s2) · [安装包校验值](https://github.com/bayesianstvc/FRESH/releases/download/v26.12.6/SHA256SUMS.txt)

## 用三张图读懂汶川滑坡

汶川案例记录了 1,807 个坡单元上的 55,613 处滑坡。打开已算好的结果，选“覆盖比例”，比较下面三张图。点击图片可放大。

| 观测 | 精细一 · 因子作用 | 精细二 · 灾害预测 |
|:---:|:---:|:---:|
| [![各坡单元实测滑坡覆盖比例](images/07b-observed-wenchuan.png)](images/07b-observed-wenchuan.png) | [![距断层距离的局部系数，蓝色为负，红色为正](images/05-fine1-wenchuan.png)](images/05-fine1-wenchuan.png) | [![每个栅格预测的滑坡覆盖比例](images/06-fine2-wenchuan.png)](images/06-fine2-wenchuan.png) |
| 每个坡单元有多大比例被滑坡覆盖？ | 在哪些地方，离断层越远，覆盖比例越低？ | 每个栅格预计有多大比例被滑坡覆盖？ |

**同样是蓝色，含义不同。** 左图按坡单元记录，右图按 109 m × 132 m 的栅格预测，蓝色越深都表示覆盖比例越高。中图的蓝色表示负相关，即其他因子相同时，离断层越远，模型估计的覆盖比例越低。左右两图的色标范围也不同。

再打开 **各因子的贡献与模型摘要**。在论文的完整模型中，距断层距离对覆盖比例的贡献为 **16.5%**，对是否发生的贡献为 **4.8%**。切换响应，就能比较同一因子对不同问题的贡献。[读图和可信区间](docs/user-manual.zh-CN.md#s6)

## 你自己的数据

**先用现成的表练习。** 在 FRESH 首页的“自己的数据”中下载广西城市洪涝的两张练习表，或从 [examples](examples/) 获取。按[快速上手第 5 步](docs/quick-start.zh-CN.md#5--五分钟试自己的数据)选列，即可从 111 个县的记录预测 2000 至 2022 年各年的洪涝概率。

| 你想做什么 | 需要准备什么 |
|---|---|
| 绘制因子作用图 | 一张 [CSV 观测表](examples/guangxi-urban-flood-2000-2022.csv)。每行一个地点或单元，包含两列坐标、一个至三个响应和至少一个数值因子。单元大小不同时加面积列（km<sup>2</sup>）。 |
| 逐格预测 | 再加一张 [CSV 栅格因子表](examples/guangxi-urban-flood-grid-2000-2022.csv)。每格一行，坐标和因子的列名与观测表相同。 |
| 比较不同年份 | 在观测表中每个地点每年一行。要逐年预测，栅格表也要每格每年一行，两张表用同名的年份列。 |

**只在确认没有发生时填 0。** 未调查或记录不全的地点和年份应保留为缺失。用随机抽取的背景点作对照时，地图表示相对易发性，不能直接读作年发生概率。

[从公开数据到地图的十步教程](docs/tutorial-own-data.zh-CN.md) · [CSV 格式与检查规则](docs/user-manual.zh-CN.md#s5) · [广西数据来源](examples/guangxi-urban-flood-2000-2022.txt)

## 让 AI 助手替你做

如果手里有 Excel 表格、县界或降水栅格，可以用 [`fresh-hazard` 技能包](https://github.com/bayesianstvc/FRESH/tree/main/skills/fresh-hazard)整理文件、操作 FRESH 并生成报告。助手需要能在这台 Windows 电脑上读写文件、执行命令。

<p align="center"><a href="docs/ai-assistant.zh-CN.md"><img src="images/ai-flow.zh-CN.png" alt="原始文件经助手整理、匹配和检查后，在本机由 FRESH 计算，生成带地图和表格的报告" width="100%"></a></p>

1. 将 [FRESH 安装包](https://github.com/bayesianstvc/FRESH/releases/latest)保存到“下载”文件夹。已安装 FRESH 可跳过这一步。
2. 下载 [fresh-hazard-setup.zip](https://github.com/bayesianstvc/FRESH/raw/main/skills/fresh-hazard-setup.zip)，解压后双击 `Install.cmd`，重新打开助手。也可直接请助手安装。

> 请帮我安装这个技能包。<br>
> <https://github.com/bayesianstvc/FRESH/tree/main/skills/fresh-hazard>

3. 把示例路径换成你的数据文件夹，发给助手。先核对它列出的[五项计划内容](docs/ai-manual.zh-CN.md#4-怎么说会发生什么)，确认后再计算。

```text
用 FRESH 分析 D:\洪涝数据 中的文件。
哪些地方更容易发生洪涝？
降水与洪涝的关系在哪里更强？
请先说明如何处理没有记录的年份。
```

计算时请保持 FRESH 窗口打开。完成后打开 `report.html`，查看地图、因子贡献和留出检验结果。需要 Word 版时可一并提出。

**数据隐私。** FRESH 在本机计算。进入助手对话的内容可能传给其服务商。处理敏感数据时，请先确认哪些信息可以共享，也可以直接用桌面程序。

[技能包一页说明](docs/ai-assistant.zh-CN.md) · [技能包完整手册](docs/ai-manual.zh-CN.md) · [查看示例报告截图](images/ai-report.zh-CN.png) · [常见问题](docs/ai-manual.zh-CN.md#7-出了问题)

## 复现论文结果

在“数据”页选择案例，点 **打开已算好的结果** 可查看论文数值。要在本机重新拟合，请在“模型”页选择 **与论文一致：全部因子**。重新抽样后，贡献百分比可能略有变化。

| 内置案例 | 观测与预测 | 可以查看的结果 |
|---|---|---|
| 汶川地震滑坡 · GeoSVC | 从 1,807 个坡单元到 274,992 个栅格 | 滑坡是否发生、数量和覆盖比例，以及各因子的[空间贡献](images/07-contribution-wenchuan.png) |
| 长江流域夏季热浪 · GeoSTVC | 471 个观测格，44 个夏季，每年预测到 47,100 个栅格 | 逐年切换[热浪发生概率图](images/09-fine2-yangtze.png)，比较因子的[空间与时间贡献](images/11-contribution-yangtze.png) |

版本 26.12.6 的内置结果与论文结果表核对了 63 项，均在舍入精度内一致。[编辑与审稿指南](docs/for-reviewers.zh-CN.md) · [桌面程序用户手册](docs/user-manual.zh-CN.md)

## 引用

使用 FRESH 发表研究结果时，请引用配套论文，并注明所用数据的来源。

> Tang Z, Wang Z, Xie X, Tang X, Zhu Y, Huang X, Song Y, Wang N, Xu C, Wang C, Wang Z, Song C. FRESH: Fine-resolution evaluation of spatial hazards, from factor effects to occurrence, number, and size, in space and time. Manuscript, 2026.

## 许可

FRESH 对学术研究、教学及同行评审免费。商业使用和再分发须事先取得书面许可。详见[使用许可](LICENSE)。

[桌面程序常见问题](docs/user-manual.zh-CN.md#s9) · [提问或报告问题](https://github.com/bayesianstvc/FRESH/issues/new/choose) · [BSTVC 官网](https://bayesianstvc.github.io/)
