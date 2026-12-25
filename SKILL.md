---
name: gis-practice-exam
description: ArcGIS Pro 实践考试/上机交卷作战手册：影像投影与地理配准、土地利用建库、时间成本网络分析、答题报告 PDF 与提交；含 GIS 常见坑排错表、2026-12-25 真题实测数值和可运行脚本（环境侦察 / 数据快查 / 仿射配准兜底 / 成果核对 / Word 转 PDF）。当用户提到 ArcGIS Pro、GIS 实践考核/上机考试、地图制图、地理配准、影像投影、landuse.gdb、网络数据集、路径分析、土地利用建库或答题报告时使用。
---

# GIS 实践考试作战手册（ArcGIS Pro 3.x 中文版）

> 复盘自 2026-12-25《GIS软件与地图制图》实践考核：100 分钟，两期航拍影像 + `control.shp` + `起止点.shp` → 投影、配准、数字化建库、时间成本路径、PDF 报告。下次同类型上机，按这条线走；卡住先翻 `references/pitfalls.md`。

## 0. 先记住 6 条血泪教训

1. **新地图默认坐标系是 Web Mercator（3857）**（被 World Topographic Map 底图带偏）。地理配准前先把 **地图属性 → 坐标系** 改成目标坐标系（本课是 `CGCS2000_3_Degree_GK_Zone_37` / EPSG:4525）。否则残差会显示 **38,481,821 m** 这种荒唐值，控制点也飞到天边。
2. **改完地图坐标系，旧的地理配准会话不会自动刷新**：关闭地理配准 → 重选影像 → 重开；或保存工程 → 关掉重开。不要点「设置 SRS」去给 2015 定义坐标系。
3. **控制点「源→地图」不能交叉成蝴蝶结**：左上→id0、右上→id1、左下→id3、右下→id2。配错会百 m 级残差；改完残差应回到 **~15 m**（目视点选）或更小。改完若数值不变，见第 2 条。
4. **2015 原图 Unknown 是题眼，不是 bug**：不要 Define Projection；用 2014 投影图作基准 + 4 个 GCP 配准 → 另存新栅格。
5. **时间成本 = 长度 ÷ 4 m/s ÷ 60 = 长度 ÷ 240（分钟）**。不是 ÷4，也不是 ÷60；网络属性要新增 Minutes 成本，Travel Mode 的阻抗选 Minutes；中心线必须在路口端点共点。
6. **只交 PDF**：文件名 `学号后三位+姓名.pdf`；11:40–12:00 交到指定邮箱；12:00 截止。报告 = 按题序写「思路 + 步骤 + 截图 + 结果 + 数值表」。

## 1. 首 5 分钟：侦察（别先动手画）

- 读题 PDF（用 `pypdf` 抽文字，不要只看截图）：圈出目标 CRS、图层/字段/数量、速度、提交要求、每题分值、时间窗口。
- 环境侦察（任意 Python）：
  ```powershell
  python scripts/probe_env.py
  ```
  本机：ArcGIS Pro 在 `D:\GIS\bin\ArcGISPro.exe`（**不是** Program Files）；arcpy 在 `D:\GIS\bin\Python\envs\arcgispro-py3\python.exe`（arcpy 3.7，含 osgeo/numpy/scipy/PIL/matplotlib/pypdf；**没有 python-docx**）。DSH 自带 python 有 python-docx/PIL，没有 arcpy——按任务分开用。
- 数据快查（CRS / 范围 / 像元 / 字段 / 计数 / 预览图）：
  ```powershell
  & 'D:\GIS\bin\Python\envs\arcgispro-py3\python.exe' -X utf8 scripts\inspect_data.py --data "<Data>" --preview-dir shots\preview
  ```
- 只读查看用户正在开的工程（不抢 UI）：`... inspect_data.py --project "<...\MyProject13.aprx>"` → 地图 CRS 是不是 3857、图层 CRS、数据源。**用户说“还这样”时先这样查，再开口。**
- 看数据预览认地物：PIL 可能打不开某些 GeoTIFF，本 skill 的脚本已改用 GDAL 转 JPG。
- **给用户的时间表**（以 10:00–11:40 为例）：10:00 读题/侦察 → 10:10 题1 → 10:22 题2 → 10:42 题3 → 11:05 题4 → 11:20 报告 → 11:35 PDF 完成 → 11:40 交。卡住超过 3 分钟就切兜底方案或先做后面的。

## 2. 题 1：空间参考检查 + 投影 + 找地块

**查 CRS（要截图）**：内容里右键栅格 → 属性 → 源 → 空间参考；或脚本。本题实测：
- `20141201.tif`：`GCS_Xian_1980`（EPSG:4610，经纬度），3201×2202，3 波段，像元 5e-6°（≈0.45 m），范围 119.559–119.575°E / 35.439–35.450°N。
- `20150622.tif`：`Unknown`（无坐标系），1957×1336，3 波段，像元坐标 -0.5..1956.5 / -1335.5..0.5，图幅有旋转/裁切边。它虽然带 `.tfw`，但内容是恒等 `1,0,0,-1,0,0`（纯像元坐标），不代表有地理参考。

**投影 2014**：`分析 → 工具 → 投影栅格（Project Raster）`
- 输入 `20141201.tif` → 输出（如 `处理数据\2014_Projected_CGCS2000_Zone37.tif`）；输出坐标系 `CGCS2000 3 Degree GK Zone 37`（**EPSG:4525**）；重采样 `双线性`；像元 `0.5` m。输出约 3132×2707，X 38,277,982–38,279,548、Y 3,957,143–3,958,497。
- 注意搜 **"3 Degree GK Zone 37"**（带 37 前缀假东距 37,500,000），不是 Zone 37N/CM 111E；投影后 X 是 38 开头才对。2014 投影结果 = 后续配准的**基准影像**。

**找开发地块**：2014 大片空地/裸地 → 2015 变成整齐新住宅楼的那片。control 四点外包可作范围参考：X 38278180.5–38278838.4，Y 3957677.9–3958224.3（约 658×547 m）。本次“在建住宅楼”整区面 63,849.62 m²，外包约 301×227 m。截图：两期对照 + 红框 + 2014 基准上的控制点。

## 3. 题 2：control.shp → X/Y；以 2014 为基准配准 2015

**生成 X/Y**：`Add XY Coordinates`（或属性表 → 计算几何 → X/Y，坐标系 4525）→ control 属性表出 `POINT_X / POINT_Y`，要截图 + 抄表。四点值见 `references/verified-numbers.md`。
注意：`control.shp` 的 `Id` 字段 4 行**全是 0**，不是唯一编号——按行序/位置编号 P0–P3；原始 control 没有 X/Y 字段，`Add XY Coordinates` 会写回 shp，建议先导出副本 `control_XY.shp` 再加字段（本次直接改了原始 control，也可以）。

**顺序很重要：粗配准 → 精化同名点 → 正式配准 → 对齐复核 → 才开始数字化。** 本次先用目视粗点（残差 15 m）出图并开画，后来用 SIFT 精化同名点（残差 0.01 m）才发现预配准有偏差，整套矢量又用 `T = M_new·M_old⁻¹` 修正。精化脚本：`scripts/sift_refine_gcp.py`（SIFT+RANSAC 单应，本次 17120/17276 内点）；详见 `references/arcgis-pro-arcpy-handbook.md` §9。

**地理配准（按这个顺序）**：
1. 地图 CRS 先设为 EPSG:4525：右键 `地图` → 属性 → 坐标系 → 搜 `CGCS2000 3 Degree GK Zone 37`。状态栏应显示约 `38,278,xxx / 3,958,xxx m`，不是 `3,774 / -1,398`。
2. 2014 投影图、control、2015 原图都在；选中 `20150622.tif` → `影像 → 地理配准`，勾「自动应用」。
3. 在 2015 图上点同名地物 → 右键 → `输入 X 和 Y` → 填 control 坐标（或直接点 2014 基准上的同名点，但目标坐标必须是 control 的四点）。本次四对（源点是 ArcGIS 控制点表的 源X / 源Y）：

   | 2015 源点（X, Y） | 对应控制点 | 地图 X | 地图 Y |
   |---|---|---|---|
   | (386.70, -271.00) | id0 左上 | 38278180.508 | 3958224.271 |
   | (1710.65, -511.58) | id1 右上 | 38278808.933 | 3958176.445 |
   | (326.47, -1114.13) | id3 左下 | 38278187.640 | 3957677.897 |
   | (1618.73, -1262.15) | id2 右下 | 38278838.448 | 3957727.380 |

   **左下对 id3、右下对 id2**，不是 id2/id3！填错就交叉。
4. 看控制点表**残差**：约 14–16 m（RMS≈15.4 m）为正常目视粗点；若 **3848 万** → 地图 CRS 没生效/会话旧；若 **100–300 m** → 配对交叉或点错。改完点 `应用`；没变就 `关闭地理配准` → 重选图层 → 重开；还不行保存 → 关工程 → 重开（不要“定义投影”）。
5. 满意 → `保存` → `另存为新`（或纠正）→ `20150622_GK37.tif`（0.5 m、双线性；保留原图）。两图叠 50%/棋盘格，确认道路、操场、老楼对齐（脚本版：`scripts/overlay_check.py --ref 2014投影.tif --mov 2015校正.tif --out-prefix shots\align` 出棋盘格/半透明/分割图）。
6. 报告写：四点 X/Y 表、配准方法（一阶多项式/仿射）、残差或 RMSE、配准后图 + 对齐检查图。

**3 分钟兜底**：UI 配不好时，用已采 4 对点自己解仿射并重采样：
```powershell
& 'D:\GIS\bin\Python\envs\arcgispro-py3\python.exe' -X utf8 scripts\gcp_rectify.py --src "<20150622.tif>" --gcp gcp.csv --out "<20150622_GK37.tif>" --res 0.5 --epsg 4525 --margin 60 --diagnose
```
CSV 列 `src_x,src_y,map_x,map_y`（ArcGIS 控制点表四列原样；src 为 源X=列、源Y=-行）。脚本打印残差/RMSE 并自动做配对诊断；RMSE 大说明点配错。报告里照实写“四控制点一次多项式（仿射）最小二乘，RMSE=X”。（本次粗点 15.4 m；精化同名点 0.0105 m。）

## 4. 题 3：landuse.gdb 建库 + 数字化

**先建结构**：目录/目录窗格 → 右键文件夹 → 新建 → 文件地理数据库 `landuse.gdb`；坐标系 4525。**表 1 里名称后的 5′ / 10′ 是建议用时（分钟），不是图层名的一部分**：建 `建筑物`、`闲置荒地`、`自然水体`、`道路双边线`、`道路中心线`。

| 图层（几何） | 字段 | 本次数量 / 类型 |
|---|---|---|
| 建筑物（面） | ID Integer、Type Text | 3：现有住宅楼×2（ID 0,1）+ 在建住宅楼×1（ID 2） |
| 闲置荒地（面） | ID Integer | 2：ID 0,1（成片裸土/待建；不含绿地） |
| 自然水体（面） | ID Integer、Type Text | 4：河道×2（ID 0,1）+ 水塘×2（ID 2,3） |
| 道路双边线（线） | ID Integer、Type Text | 4：2 条主干道 × 每路 2 条边线；Type=`主要公路` |
| 道路中心线（线） | ID Integer（另加 SPEED、LENGTH_M、MINUTES 供题 4） | 起止点间全部连通道路；本次 5 段 |

- 先建 `交通网络` 要素数据集（4525），把 `道路中心线` 建在里面（网络数据集必须在要素数据集内）；其余 4 层可放 gdb 根。
- 字段名就写 `ID`、`Type`（别拿 OBJECTID/FID 当编号）；`ID` 从 0 连续；`Type` 用表 1 原词。
- 数字化：底图 2015 校正图 + 2014 投影图 50% 叠加判读；选图层 → 创建要素 → 画；`Shift` 加折点、双击结束；**开捕捉**，中心线端点必须在路口共点。
- 闲置荒地内的水面要 **Erase** 挖掉（或画孔洞），不与水体重复；类别别造词（`在建住宅楼`，不是 `在建建筑`）。
- 完成后 Check Geometry，保存编辑；用 `check_results.py` 自动核对字段/数量/类型/ID/面积/长度/端点连通/网络/路径/时间成本，并用独立 Dijkstra 复核 `经过路段ID`：

```powershell
& 'D:\GIS\bin\Python\envs\arcgispro-py3\python.exe' -X utf8 scripts\check_results.py --gdb "<...\landuse.gdb>"
```

## 5. 题 4：时间成本网络数据集 + 路径

1. `道路中心线` 加字段：`SPEED`=4（m/s）、`LENGTH_M`=Shape_Length、`MINUTES`=`LENGTH_M / 240`。核对：5 段总长 3161.13 m、总时间 13.1714 min。
2. 目录右键 `交通网络` 要素数据集 → 新建 → 网络数据集 `道路_ND`：边源 `道路中心线`、NO_ELEVATION、端点连通；构建后 5 节点 / 10 有向边。
3. 网络属性 `Minutes`（Double，单位 **Minutes**，Usage **Cost**，值来自 `MINUTES` 字段）；Travel Mode `4m/s时间成本`：阻抗 Minutes、时间 Minutes、距离 Length；允许掉头、无层次、无单行/转弯限制。保存并构建。
4. `分析 → 网络分析 → 路径`；把 `起止点.shp` 加载到 Stops（起点、终点）；捕捉容差 50 m；求解。
5. 本次结果：路径 `0→1→4`（北环线→中央南北线→南线东段）；**1692.64 m / 7.0526 min**；备选 `2→3→4` = 1805.02 m / 7.5209 min（多 112.38 m / 0.4683 min ≈ 28.1 s）。`最短路径` 属性 `经过路段ID=0,1,4`；`最短路径_NA` Total_Length=1680.07、Total_Minutes=7.05；停靠点 Status=0、捕捉距离≈0。
6. 路径跑不出：先看 `道路中心线` 端点是否共点（脚本会打印连通分量）；再查起止点是否落在路上（50 m 捕捉）；连通性改 Any Vertex；检查阻抗是不是 Minutes。

## 6. 题 5：报告与提交

- **结构**（本次 17 页 / 8 图 / 14 表）：封面（学号后三位 / 姓名 / 班级 / 时间）→ 摘要与关键指标 → 技术路线图 → 任务 1–4 各：思路、步骤、参数/公式、表、截图、结果 → 结论与自检 → 成果清单 → 环境说明。
- 截图：地图全屏（CRS、控制点表残差、投影参数、gdb 结构、属性表、土地利用图、网络/路径结果、两期对比）。每张图 `图n 标题`，每张表 `表n 标题`。
- Word：DSH 的 python-docx 拼报告（标题 + 段落 + 表格 + 图片）；转 PDF 用 DSH `document_convert` 或 `scripts\docx_to_pdf.ps1`（Word COM）。**转完逐页 render 检查**（`document_render`，或 pypdf 查页数/文字/图片），别交空白页/缺图。
- 命名 `学号后三位+姓名.pdf`；发到试卷指定的提交邮箱，11:40–12:00，12:00 截止；邮件只附 PDF，主题建议 `2026地信1-2班GIS实践考核 学号后三位+姓名`。
- 自检：报告里的面积/长度/时间必须与 gdb 一致（`check_results.py --json` 可导出后引用）。

## 7. 和用户配合（实战最有效的方式）

- 用户自己在 ArcGIS Pro 里操作时：**一次只讲一个动作**（中文 UI 路径 + 点哪里 + 应该看到什么数字），等他截图/回话再下一步；不要一口气甩十步。
- 用户发截图：先核对**关键数字**（地图 CRS / 状态栏坐标 / 残差 / 当前 tab），再给下一步；不要假设他照做了。
- 卡住时给 **症状 → 原因 → 修法** 和 **3 分钟兜底**（脚本/换方案），别让他死磕 UI。
- 你能只读查工程/数据（arcpy、APRX、gdb）时先自己查再下结论（例如地图 CRS 是 3857、gdb 里已有 18 个要素），比空猜快。
- 时间紧时先保“能交的完整版”：先做能拿分的部分，报告后补；每题都留截图。
- **长期偏好（来自交接文档）**：他经常人在教室/用手机远程，要**短、直接、能用**的东西；先结论、表格/清单优先；错了直接认；不要往上下文打大输出（写文件 + 回报几行）；他改过的工程/数据不要覆盖；结束前更新交接文档。`.bat` 内容只用 ASCII。

## 8. 脚本与参考（按需读）

| 文件 | 用途 |
|---|---|
| `references/pitfalls.md` | **GIS 尿性排错表**（症状 → 原因 → 修法），卡住先查 |
| `references/exam-playbook.md` | 逐题 UI 操作、时间表、给用户的话术、报告模板、提交清单 |
| `references/verified-numbers.md` | 2026-12-25 真题实测值：CRS、控制点、仿射方程、图层/属性、路径、报告页数 |
| `references/arcgis-pro-arcpy-handbook.md` | **长期 ArcGIS Pro / arcpy 干活手册**（2026-11-27~12-25 多轮作业沉淀：CIM/静默失败/断链/保存/版面/DEM/网络/影像匹配），不只考试 |
| `references/arcgis-pro-primer-notes.md` | 《ArcGIS Pro 初级入门教程》452 页的菜单路径速查笔记（作者 2026-12-15 整理） |
| `references/desktop-gis-assets.md` | 作者桌面 GIS 资产索引：DEM 工程 / 海上丝路 / 陆上班列 / 教程 / 素材库 / 考试脚本与中间产物 |
| `scripts/probe_env.py` | 找 ArcGIS Pro / arcpy python / 最近工程（任意 Python） |
| `scripts/inspect_data.py` | arcpy/GDAL 快查栅格/矢量/gdb/工程 + 导出预览图 |
| `scripts/gcp_rectify.py` | 四控制点仿射配准兜底（GDAL+scipy）+ 配对诊断 |
| `scripts/sift_refine_gcp.py` | **SIFT+RANSAC 同名点精化 GCP**（粗点 15m → cm 级；自动 nodata-aware 拉伸；依赖 cv2） |
| `scripts/overlay_check.py` | 两期影像对齐检查图：棋盘格 / 半透明 / 左右分割（GDAL 重采样到同一网格；自动处理 nodata/零填充） |
| `scripts/check_results.py` | 核对 landuse.gdb 字段/数量/类型/ID/面积/长度/端点连通/网络/路径与时间成本 |
| `scripts/docx_to_pdf.ps1` | Word COM 把 docx 转 PDF（另可用 DSH `document_convert`） |

> 脚本里 ArcGIS python 路径默认 `D:\GIS\bin\Python\envs\arcgispro-py3\python.exe`（本机）；换机器先跑 `probe_env.py`。所有脚本用 `-X utf8` 运行；GPU 不需要。

## 9. 长期记忆 / 交接 / 桌面资产（别忘）

- **权威交接文档**：`%USERPROFILE%\Desktop\杂物\给下一个你.md`（约 136 KB，最后更新 2026-12-20；**桌面根目录那份约 39 KB 是旧副本，别读**）。里面有用户、说话方式、环境、网络限制、项目现状、踩坑、待办；**个人隐私只在本地，不要公开/不要 commit**。
- 其中 **GIS 相关**已提炼到 `references/arcgis-pro-arcpy-handbook.md`；旧工程/教程/插件/脚本/素材索引见 `references/desktop-gis-assets.md`。
- 桌面 2026-12-04 大整理后，大量文件在 `Desktop\杂物\`；找不到先去 `杂物\` 同名处找；`Desktop\海上丝路\` 只剩孤儿 `atbx`，真项目在 `杂物\海上丝路\` / `海上丝绸之路_工程\`。
- 用户桌面还有一整套往年 GIS 作品可当模板：湘潭市 DEM（12 图/10 版式/PIL 叠图脚本）、海上丝绸之路（样式 11 个 lyrx + 自包含工程）、中欧班列（16 层 + ppkx 工程包）、GIS 结课报告；以及 `GIS思维Pro` 插件、`杂物\arcgis\` 数据素材。
- 每次做完较大的 GIS 事：把新踩的坑补进 `pitfalls.md` / `handbook`，并**更新 `给下一个你.md`**（那是下一个你唯一的记忆）。
