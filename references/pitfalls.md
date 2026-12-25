# GIS 尿性排错表（ArcGIS Pro 3.x 中文版）

> 用法：按「现象」查 → 看「真正原因」→ 照「修法」做。带 ★ 的是 2026-12-25 实战真踩过的。
> 先跑 `scripts/inspect_data.py --data <Data> --project <aprx>`，很多问题它会直接报（例如 `!! 范围仍是像元坐标`、`!! CRS = Unknown`）。

## A. 坐标 / 投影 / 地理配准（最容易崩的一类）

| # | 现象 | 真正原因 | 修法 |
|---|---|---|---|
| A1 ★ | 控制点表残差 **38,482,289.984 m**（≈3848 万），控制点/图层跑到奇怪位置；状态栏坐标只有 `3,774.20, -1,398.63 m` | **地图坐标系是 Web Mercator（3857）**——新地图被 World Topographic Map 底图带成 3857；control.shp 是 GK37 的 38,278,xxx 米 | 右键内容里的 `地图` → **属性 → 坐标系** → 搜 `CGCS2000 3 Degree GK Zone 37`（EPSG:4525）→ 确定。状态栏应显示约 `38,278,xxx / 3,958,xxx m` |
| A2 ★ | 地图 CRS 已改对（状态栏 38,278,178 m），残差却还是 3848 万；或改完数字不变 | **地理配准会话是改 CRS 前开的**，内部缓存还是旧坐标系；`自动应用` 不刷新它 | 点右上 **关闭地理配准** → 内容里选中 `20150622.tif` → `影像 → 地理配准` 重开；还不行：改好→`保存`→保存工程→**关 ArcGIS Pro 重开**。必要时删掉 4 个点、在正确 CRS 下重加 |
| A3 ★ | 残差不是 3848 万，而是 **几百米**（如 RMSE 319 m）；仿射方程符号诡异（列→X 为负、行→Y 为正） | **控制点“源→地图”配对交叉**（蝴蝶结）：左下给了 id2（右下）、右下给了 id3（左下）；或第 4 行地图 X 填成了 id2 的 38,278,838.448 | 正确配对：TL→id0、TR→id1、**BL→id3**、**BR→id2**；逐行核对 `地图 X / 地图 Y`，不要有重复坐标。用 `gcp_rectify.py --diagnose` 或 numpy 拟合看残差 |
| A4 ★ | 源 X/Y 是 `386.70, -271.00` 这种数，Y 为负，怀疑填错 | 2015 未配准：源坐标 = **像元坐标**，X=列号、Y=−行号（左上角 0，向右/向下；所以向下是负）；2015 的 `.tfw` 是 `1,0,0,-1,0,0` 恒等 | 不用改；正常。**源 X=386.70** 就点在第 386 列附近（不是 38 万）。地图 X/Y 才是米制坐标（38,278,xxx / 3,958,xxx） |
| A5 ★ | 两幅影像叠不上；2014 是经纬度、2015 没有 CRS | 题眼：`20141201.tif` = `GCS_Xian_1980`（EPSG:4610，5e-6° 像元）；`20150622.tif` = **Unknown**（1957×1336，像元 -0.5..1956.5 / -1335.5..0.5，内容还带旋转/裁边） | 2014：`分析→工具→投影栅格` 到 **EPSG:4525**（0.5 m、双线性）；2015：**不要 Define Projection**，用 `影像→地理配准`；2014 投影图作基准，另存新栅格 |
| A6 ★ | 2015 图层属性显示 CRS 已经是 `CGCS2000_3_Degree_GK_Zone_37`，但范围还是 `-0.5..1956.5`；直接叠 2014 叠不上 | **假定义**：只给栅格贴了坐标系标签（或 `.aux.xml` 被写了 CRS），像元坐标并没有变成米 | 看范围：仍是 0..宽/−高..0 就是没配准；`inspect_data.py` 会报 `!! 范围仍是像元坐标`。用干净副本（或移走 `20150622.tif.aux.xml` 后重开）恢复 Unknown 再配准；已经配准的成果应是范围 38,278,xxx 且像元 0.5 m |
| A7 ★ | 投影栅格目标选成别的带/别的 CRS，结果 X 不是 38,278,xxx | ArcGIS 里相似名字一堆：`CGCS2000 3 Degree GK Zone 37`（EPSG:4525，带 37 前缀）≠ `CGCS2000 3 Degree GK CM 111E` ≠ `Zone 37N` | 搜 `4525` 或 `CGCS2000 3 Degree GK Zone 37`；假东距 37,500,000；投影后 X≈38,278,000–38,279,500、Y≈3,957,000–3,958,500 为对。2014 投影结果是后续一切的基准 |
| A8 ★ | 地理配准工具条左上有个 `设置 SRS`，点了以后 2015 有了坐标系但位置不对 | `设置 SRS` 是给栅格“定义”坐标系（等于 Define Projection），不是投影，也不是地理配准 | 不要点。2015 保持 Unknown（或先纠正回干净状态），配准目标由**地图 CRS + 控制点**决定 |
| A9 ★ | 控制点残差 14–16 m，感觉不够“准”；报告里别人是 0.0105 m | 目视粗点误差 + 2015 影像与 2014 有旋转/透视，4 点仿射拟合本就有 10 m 级残差；本次数据其实是仿射合成，精化同名点后可达 cm 级 | 目视粗点 15 m 如实写；把 2014 投影图放大，在道路交叉口/楼角重新点精确同名点（本次精确像素见 `verified-numbers.md`）可到 cm 级。**注意**：用 4 个控制点自拟合到 0.01 m 只说明四点与仿射自洽，不是独立检查点精度，报告里别把它吹成“绝对精度 1 cm” |
| A10 ★ | 两图对齐后新住宅楼一带“错位/不同” | 那是**真实变化**（2014 空地 → 2015 新楼），不是配准错 | 看 2014 已存在的地物：学校跑道、道路边线、老住宅楼轮廓；用 50% 透明或棋盘格/卷帘，这些连续就对了 |
| A11 ★ | `control.shp` 的 `Id` 字段 4 行都是 0，以为数据坏了 | 原数据就如此：`Id` 不是唯一编号 | 用 OID/行顺序或坐标区分；报告里自己按位置编号 P0–P3（左上/右上/右下/左下）。先 `Add XY Coordinates` 生成 `POINT_X/POINT_Y`（或计算几何） |
| A12 ★ | 改控制点表后没变化；点「保存」把原始 2015 覆盖了 / 忘了另存 | ArcGIS 的 `保存` 只把控制点写回源（.aux.xml）；`另存为新` 才产出新栅格 | 配准完先 `保存` 控制点，再 `另存为新` → `处理数据\20150622_GK37.tif`；原始文件保留。报告用新栅格，不用原 2015 |
| A13 | ArcGIS 说 2015 是 4525，GDAL/Python 说是 Unknown | ArcGIS 把空间参考写进了 `20150622.tif.aux.xml`，TIFF 本体没有 | 以 ArcGIS 为准可以，但**必须看范围**（A6）。`inspect_data.py` 会提示两者不一致 |
| A14 | 用 PIL 打不开 2014 TIFF（UnidentifiedImageError） | 该 TIFF 压缩/数据类型（UInt16）PIL 不支持 | 用 GDAL：`gdal.Translate(out, ds, format='JPEG', width=1200, scaleParams=[[]], outputType=gdal.GDT_Byte)`；本 skill 的 `inspect_data.py --preview-dir` 已封装 |

**快速判断残差量级**：
- 3.8×10⁷ m → 地图 CRS 错（3857）或配准会话旧；
- 10² m（100–300）→ 配对被交叉/点错/CRS 非米制；
- 10–20 m → 正常目视粗点；
- cm 级 → 精化同名点 + 数据本身仿射自洽。

**兜底**：UI 超过 3 分钟搞不定就用 `scripts/gcp_rectify.py`（GDAL+scipy 仿射最小二乘）。本次实测 0.4 s 出 1556×1333 栅格；`--like` 可对齐 2014 投影网格（3132×2707，同 GeoTransform，1 s）。它只是“生成结果”的捷径，**报告里的 ArcGIS 过程截图还是要补**（控制点表、残差、对齐检查）。

## B. 环境 / 工具链

| # | 现象 | 原因 | 修法 |
|---|---|---|---|
| B1 ★ | 以为 ArcGIS 在 `C:\Program Files\ArcGIS\Pro`，找不到 | 本机装在 **`D:\GIS`**（`D:\GIS\bin\ArcGISPro.exe`） | 跑 `scripts/probe_env.py`（查运行进程路径/常见目录）；arcpy 的 python 是 `D:\GIS\bin\Python\envs\arcgispro-py3\python.exe` |
| B2 ★ | 系统 python `import arcpy` 失败；ArcGIS python `import docx` 失败 | 两套解释器：**arcpy/GDAL 用 ArcGIS python**（3.13.13、arcpy 3.7、有 osgeo/numpy/scipy/PIL/matplotlib/pypdf，无 python-docx）；**python-docx 用 DSH python**（3.12，有 docx/PIL/numpy，无 arcpy） | 分任务调用；别 `pip install arcpy`（装不了）。本机命令：`& 'D:\GIS\bin\Python\envs\arcgispro-py3\python.exe' -X utf8 ...` |
| B3 | `arcpy.Describe(raster).meanCellWidth` → `AttributeError: 方法 meanCellWidth 不存在` | DescribeData 栅格对象没有该属性 | 用 `arcpy.Raster(path).meanCellWidth`，或 GDAL `GetGeoTransform()`；脚本已做 |
| B4 | `gdal.TranslateOptions(quality=88)` 报 unexpected keyword | TranslateOptions 没有 quality | 用 `format='JPEG', width=..., scaleParams=[[]], outputType=gdal.GDT_Byte`，不要传 quality |
| B5 | 用户 ArcGIS Pro 开着，用 arcpy 读工程/gdb 担心冲突 | 只读查没问题；不要写/保存 | `arcpy.mp.ArcGISProject(path).listMaps()`、`arcpy.Describe`、SearchCursor 都是只读；本 skill 的 inspect/check 不写数据（只有 gcp_rectify 写新文件） |
| B6 | `.gdb` 文件夹里一堆 `a000000xx.gdb*` 看不懂 | File GDB 是 Esri 内部格式 | 用 arcpy/Catalog 看；`arcpy.ListDatasets('*','Network')` 在根上可能返回 `[]`——网络数据集在要素数据集里，要 `arcpy.Describe(os.path.join(gdb,ds)).children` 或 `arcpy.Exists(gdb+'\\交通网络\\道路_ND')` |
| B7 | 中文路径、中文输出乱码 / ps1 跑不动 | PowerShell 5.1 把无 BOM 的 UTF-8 当 ANSI；控制台编码 | Python 加 `-X utf8`；PowerShell 读文件 `-Encoding UTF8`；本 skill 的 `.ps1` 带 UTF-8 BOM；批处理里只用 ASCII，中文放 ps1 |
| B8 | `.lock` 文件、删不掉文件夹 | ArcGIS Pro 正在用；或资源管理器/预览占用 | 关掉对应图层/工程再删；不要删除原始 Data；输出另放 `答题成果` |

## C. 土地利用建库 / 数字化

| # | 现象 | 原因 | 修法 |
|---|---|---|---|
| C1 ★ | 图层名不知道要不要带 `5′`、`10′` | **表 1 名称后的 5′/10′ 是建议用时（分钟），不是名字** | 建 `建筑物`、`闲置荒地`、`自然水体`、`道路双边线`、`道路中心线`；报告表格里可注明对应分值/用时 |
| C2 ★ | 要素数对不上/Type 乱 | 表 1/表 2 的硬要求：建筑物 现有住宅楼×2 + 在建住宅楼×1；闲置荒地 2；自然水体 河道×2 + 水塘×2；道路双边线 4 条（2 条主干道×双线）；道路中心线全部连通 | 用 `check_results.py` 核对；`Type` 用原词：`现有住宅楼`、`在建住宅楼`、`河道`、`水塘`、`主要公路`（或老师口径的 `主干道`） |
| C3 ★ | ID 从 1 开始 / 有重复 / 不连续 | 拿 OBJECTID 当编号；或复制要素后没改 | 建独立 `ID`（Integer）字段；从 0 起连续 0..n−1（字段计算器 `!OBJECTID!-1` 或手填）；`check_results` 会校验 |
| C4 ★ | 荒地和水塘重叠、绿地也画进荒地 | 判读/操作顺序问题 | 荒地只画成片裸土/拆迁地、不含绿化；内部水面先画水体面，再用 `Erase` 把水体从荒地挖掉（或画内环孔洞）。本次闲置荒地有水面内洞 |
| C5 ★ | 道路双边线画成 2 条/8 条；和中心线搞混 | “双边线”指道路两侧边线；两条主干道 ≈ 4 条线 | 每条主干道画左右边线（含机动车+非机动车范围），共 4 条、Type=`主要公路`；中心线另建、沿路面中间走 |
| C6 ★ | 网络分析失败/绕远路 | 中心线在路口**端点没接上**（差一点/交叉但不相连） | 开捕捉（端点/顶点），路口端点对齐到同一节点；中心线画齐“起止点间所有连通道路”（本次环线 5 段）。`check_results` 会打印节点数/连通分量（应为 1）+ 端点坐标 |
| C7 ★ | 网络数据集建不了 / 下拉找不到图层 | 网络数据集**必须放在要素数据集里** | 新建 `交通网络` 要素数据集（4525），把 `道路中心线` 建在里面；右键它 → 新建 → 网络数据集 |
| C8 | 面积/长度数值离谱 | 图层 CRS 不是米制（4525）；或还没存盘/读到旧数据 | 每层 CRS 检查 4525；编辑完了 `保存`；面积单位 m²、长度 m 在 4525 下直接可用 |
| C9 | 自己算 `ID` 字段名冲突 / 字段名无效 | GDB 字段名限制、保留字段 | 字段名短：`ID`（Integer）、`Type`（Text 10–20）、`SPEED`、`LENGTH_M`、`MINUTES`；不要用 `Shape_Length` 当自定义名 |

## D. 网络分析 / 时间成本

| # | 现象 | 原因 | 修法 |
|---|---|---|---|
| D1 ★ | 时间成本算成 1692.64/4=423.16（当分钟），或 1692.64/240=7.05 但填错字段 | 公式/单位错：4 m/s = 240 m/min；**t(min)=L/240** | 加 `SPEED=4`、`LENGTH_M=Shape_Length`、`MINUTES = LENGTH_M/240`；网络属性 `Minutes`：Double、单位 Minutes、Usage Cost；Travel Mode 阻抗选 Minutes |
| D2 ★ | 网络属性里只有 Length，没有 Minutes；求解按距离不是时间 | 网络属性没加/构建没重建 | 网络数据集属性里 New：`Minutes`；值取字段 `MINUTES`；Travel Mode `4m/s时间成本` 阻抗 Minutes；如有修改，`Build Network` 重建 |
| D3 ★ | 路径求解失败、或停靠点被吸到奇怪的边 | 起止点没压在路上 / 中心线不连通 / 搜索容差 | 停靠点捕捉容差 50 m；看 `路径站点` 的 `Status=0`、`DistanceToNetworkInMeters≈0`；`道路_ND_Junctions`/`路网节点` 看节点数；连通性可改 Any Vertex |
| D4 ★ | `最短路径_NA` 的 `Total_Length=1680.07` 与 `最短路径` 的 `长度_m=1692.64` 不一致，以为算错 | 两份结果的量算口径不同（NA 内部长度 vs 几何长度）；**时间都是 7.0526 min，一致** | 报告主结果用“最短路径”几何长度 1692.64 m + 时间 7.0526 min；NA 的 Total_Minutes 做佐证。不要混用两个长度数值去对不上 |
| D5 | `arcpy.na` 里没有 `BuildNetwork` 在 management 下，找错模块 | 网络分析工具在 `arcpy.na`（`arcpy.na.BuildNetwork`、`MakeRouteLayer`、`MakeNetworkDatasetLayer`、`Solve`、`CreateNetworkDataset`） | UI 也行；用 `dir(arcpy.na)` 查。`arcpy.ListDatasets('*','Network')` 根上为空 → 进要素数据集查 |

## E. 报告 / 提交

| # | 现象 | 原因 | 修法 |
|---|---|---|---|
| E1 ★ | 交了 docx 或文件名不对 | 要求只交 **PDF**，文件名 **学号后三位+姓名**（如 `102张三.pdf`） | Word 另存 PDF / `docx_to_pdf.ps1` / DSH `document_convert`；确认文件名；邮箱 + 时间窗口（11:40–12:00，12:00 截止） |
| E2 ★ | 转完 PDF 后发现页数少了/图挤没了/空白页 | Word 分页或图片锚定；字体缺失；图太大出界 | 转完用 `document_render` 逐页看/`pypdf` 查页数文字；用 Word 的“另存为 PDF/导出”最稳；表格设合适列宽；截图宽度 ≤ 页面可印刷宽度 |
| E3 | 报告数字与 gdb 对不上（面积/时间/数量） | 手抄错 / 数据处理后没更新 | `check_results.py --json` 导出实际值再填报告；报告里所有数字以 gdb/shapefile 实际为准 |
| E4 ★ | 用户催、时间不够 | — | 先交“完整可读版”：每一问都有过程+截图+结果；报告页数不必多，题序清、图清、数字对；最后留 5–10 分钟提交 |

## F. 来自长期 ArcGIS 作业的坑（详情/代码见 `arcgis-pro-arcpy-handbook.md`）

| # | 现象 | 原因 | 修法 |
|---|---|---|---|
| F1 ★ | 算出来面积是「平方度」/数量级不对；或地图显示对了但面积还是旧值 | 只改了地图显示 CRS，或数据还是地理坐标系 | **算面积/距离必须先「真投影」**（分析→投影，生成新要素类）；只改地图坐标系 = 仅显示，不改数据坐标 |
| F2 ★ | 新画的航线/要素保存后「消失」，弹「新要素可能不可见 / 失败的定义查询」 | 图层带 `route_id='X1'` 之类的**定义查询**，新要素字段为空，被过滤掉 | 改「一个图层 + 唯一值渲染器」，把 `defaultSymbol`（`<其他所有值>`）设醒目颜色；别再拆 4 个定义查询层 |
| F3 ★ | 工程打开内容窗格空白 / 弹「默认工具箱无法访问」 | arcpy 保存的 aprx 不记录打开视图；复制别人的 aprx 带了旧 `defaultToolbox` 路径 | 双击地图名后 Ctrl+S；`aprx.defaultToolbox=…; aprx.defaultGeodatabase=…; aprx.save()` |
| F4 ★ | `aprx.save()` 只抛 `OSError: <路径>`；或 `PermissionError [WinError 32]` | 残留 python 进程占锁 / 本进程句柄没释放 | 关 Pro、杀僵尸 python、清 `*.lock`；先 `copy2` 到 tmp，改 tmp、存 tmp，**另一条命令**复制覆盖（不要同进程 `os.replace`） |
| F5 ★ | 图层在但数据不显示；`arcpy.Describe(l).catalogPath` 返回空串 | 用户挪了文件夹 → 数据源断链 | 删断链层→`addDataFromPath(新路径)`→还原名字/可见性→**重跑样式**（否则符号全丢）、复查在线底图是否被丢、清无用表；保存后复查 `arcpy.Exists(cp)` |
| F6 ★ | 版式图例/比例尺不齐；比例尺数字怎么都不出来；`createTextElement` 不存在 | arcpy 没这些接口 | ArcGIS 只出「图层+符号+导出的底图 PNG」；**标题/图例/比例尺/指北针/图注用 PIL 叠**；统一左边距、图例与比例尺底边同一基线；图例 12 行改 2–3 列；比例尺单位留 0.056×宽；别整图 `rectangle` 补色（会刷掉整张） |
| F7 ★ | 新建地图/版式导出主图空白；相机 extent 变成 `-49987…`；`createMap` 很慢 | 新 map 立刻 createMapFrame+setExtent 的相机 bug；createMap ~100s/个 | 分两脚本：先建 map 保存→复制覆盖→重开建版式导出；坏了删版式/改 aprx zip 的 `GISProject.json`/`map.json`；**改 zip 后不要再 arcpy save**；`createMap` 自动塞 Topographic 要删 |
| F8 ★ | 在线底图一片空白；`addDataFromPath(高德URL)` 有层但导出不渲染 | Esri 瓦片超时；在线 URL 图层不参与渲染 | 本地矢量面垫底（海洋 76% / 陆地 86% 透明）；用 `GIS思维Pro` 插件或本地拼好的高德 z=9 瓦片（`.pgw/.prj`）；`Topographic` 要移除 |
| F9 ★ | 2015 原图显示一片白 / SIFT 只有百来个关键点 | Float32 白边 nodata=**−32767** 被算进 percentile 拉伸 | 读栅格先按每波段 nodata + 有限性 mask，再对有效像元全局 1–99% 拉伸（`sift_refine_gcp.py` 已处理） |
| F10 ★ | 先粗配准+数字化完，再精化 GCP 发现整套矢量偏了 | 顺序反了 | 粗配准 → SIFT 精化（`sift_refine_gcp.py`）→ 正式配准 → 棋盘格/50% 复核 → **才开始数字化**；已画完可 `T=M_new·inv(M_old)` 纠正（handbook §9） |
| F11 | 网络数据集 `ListDatasets('*','Network')` 返回空；`arcpy.management.BuildNetwork` 找不到 | 网络数据集在要素数据集里；现代 API 在 `arcpy.nax` | 从 `Describe(feature_dataset).children` 找 `NetworkDataset`；`arcpy.nax.BuildNetwork/NetworkDataset`；`arcpy.na.MakeRouteAnalysisLayer/AddLocations/Solve`；或 UI 向导 + `_make_minutes_template.py` 模板法 |
| F12 | DEM 统计异常（坡向 N 占 44%）；gdb 栅格 `noDataValue` 拿不到 | `RasterToNumPyArray` 把 NoData 读成 0 | 用有效掩膜（`DEM_XT>0`）再统计；先打印 min/max/NoData 核对；DEM 专题见 handbook §11 |
