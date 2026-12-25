# Operating FRESH by hand

For the user, or for an assistant with a tool that sees and controls the screen, when the driver cannot be used. Replace the words in angle brackets with the values of the job file **before** you hand this over, and leave out lines that do not apply. Button names are given in English / 中文; the two buttons at the top right switch the language.

Install, once: run `FRESH-Setup-26.12.6.exe`, accept the license, keep the proposed folders, start **FRESH** from the Start menu.

1. **1 Data / 1 数据**, panel **Your own data / 自己的数据**: under **Observations (CSV) / 观测表（CSV）** click **Choose file / 选择文件** and take `<observations.csv>`. The page says how many observations it read: `<n>`.
2. Under **Grid of factors (CSV, optional) / 栅格因子表（CSV，可选）** take `<grid.csv>`. It says `<m>` grid cells.
3. Click **Use these data / 使用这份数据**. The Model page opens.
4. **Coordinate 1 / 坐标 1**: `<x>`. **Coordinate 2 / 坐标 2**: `<y>`. **The coordinates are / 坐标的单位**: `<degrees of longitude and latitude / 经纬度（度）>`.
5. **Column of years / 年份所在的列**: `<year>`, or the dash.
6. **Response 1 / 响应 1**: `<column>`, and under it `<whether / 是否发生>`, `<how many / 发生多少>` or `<how large / 规模多大>`. The same for responses 2 and 3.
7. **Exposure: area of the unit in km² / 暴露量：单元面积**: `<area column>`, or the dash. **Area for the probability of occurrence / 发生概率所指的面积**: `<occurrence_area>`.
8. **Influencing factors / 影响因子**: tick `<factors>` and nothing else. **Factors with year deviations / 带逐年偏差的因子**: tick `<deviation>`.
9. Compare **This analysis / 本次分析** at the right with the plan. Click **Run / 运行**.
10. Wait. The program shows its stages and opens the results by itself. It can stay in the background, but must not be closed.
11. On the Results page choose the **year** if there is one, then **Save all results / 保存全部结果**, and save the ZIP file in the work folder.

Then the assistant goes on: unpack the ZIP into a folder `run/FRESH-results` and write `run/result.json`

```json
{ "ok": true, "job": "<full path of job.json>", "version": "26.12.6", "run": null, "analysis_seconds": null, "threads": null,
  "results": [ { "year": "<year or empty>", "zip": "<path>", "folder": "<path of the unpacked folder>" } ] }
```

after which `report.py build run` works as usual.

**If a click seems to do nothing**: the reason stands in one line under the Run button. `freshkit.py check` finds nearly all of them beforehand.

**An assistant with screen control** works best by the names above, reads the page after every step, and compares **This analysis** with the job file before it clicks Run. File dialogs accept a full path typed into the box for the file name.
