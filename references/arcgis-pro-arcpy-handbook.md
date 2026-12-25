# ArcGIS Pro / arcpy 长期干活手册

> 2026-11-27 ~ 12-25 多轮 GIS 课程作业/结课/制图/DEM/实践考核踩出来的；**不只是考试**。
> 来源：本机长期交接文档 `%USERPROFILE%\Desktop\杂物\给下一个你.md` 的 GIS 相关章节（§6「ArcGIS Pro / arcpy 干活手册」、§9.6、§9.13–9.16、§15–16）+ 本次考试工作脚本（`Desktop\新建文件夹\_*.py`）复盘。
> 环境：Windows + ArcGIS Pro 3.7 装在 `D:\GIS`；arcpy python = `D:\GIS\bin\Python\envs\arcgispro-py3\python.exe`。
> **个人隐私/账号/群号等只在本地交接文档里，绝不进本仓库。**

## 0. 先记 5 条（省几小时）

1. **ArcGIS 只负责「图层 + 符号 + 导出底图」；标题 / 图例 / 比例尺 / 图注 / 外框用 PIL 后期叠在导出的 PNG 上。** 不是偷懒——比例尺数字、版式文本等 arcpy 根本没有可用接口（见 §2）。统一左边距、图例与比例尺底边对齐同一条基线，图才「齐」。
2. **写工程 / 写 gdb 前先关 ArcGIS Pro**（`Stop-Process -Name ArcGISPro`）；跑完看有没有僵尸 `python` 进程；`.lock` 残留清掉。否则会 `ERROR 000464`、写不进去或保存 `OSError`。
3. **地图 CRS ≠ 图层 CRS**；要算面积/距离**必须真投影**（`投影`工具生成新数据），改地图坐标系只是改显示。地理坐标系下算面积 = 平方度。
4. **编辑前开捕捉**；点位/线端点要对齐；**定义查询会让新画的要素「消失」**——用唯一值渲染器 + 默认符号。
5. **别覆盖用户自己改过的工程/数据**；改动前先备份；工程自包含（数据都放进 `工程\*.gdb`），不要引用桌面外部文件（一挪就断链）。

## 1. 环境与开跑前

| 项 | 说明 |
|---|---|
| ArcGIS Pro | `D:\GIS\bin\ArcGISPro.exe`（不是 Program Files） |
| arcpy python | `D:\GIS\bin\Python\envs\arcgispro-py3\python.exe`（Python 3.13、arcpy 3.7；有 osgeo/numpy/scipy/PIL/matplotlib/pypdf；**无** python-docx） |
| 报告 python | DSH 自带 python（有 python-docx/PIL/numpy；无 arcpy）——分工使用 |
| 跑脚本前 | 关 Pro；`Get-Process python` 看僵尸；必要时清 `*.lock` |
| 写 aprx 的另一种办法 | 先 `shutil.copy2(aprx, tmp)`，改 tmp、存 tmp，退出后用 PowerShell `Copy-Item tmp orig -Force` 覆盖（**不在同一进程里 `os.replace`**，会 `PermissionError [WinError 32]`） |
| 工程别引用外部数据 | 数据复制进工程自己的 `.gdb`；换电脑/挪文件夹就断链（2026-12-04 就断过一次） |
| 备份 | 大改前 `shutil.copytree(gdb, bak)`；aprx 改名备份 |
| 耗时 | `aprx.createMap()` 每个约 **100 秒**；改已有地图几秒。建 7 个地图 ~10 分钟，排时间 |

## 2. arcpy 静默失败 / 没有接口清单（赋值不报错但无效）

| 想做的事 | 现象 | 正确做法 |
|---|---|---|
| `sr.centralMeridian = 105` | 赋值成功，读回还是 0.0 | 改 WKT 再 `loadFromString`：`wkt.replace('PARAMETER["Central_Meridian",0.0]', 'PARAMETER["Central_Meridian",105.0]')` |
| `symbol.width = 2.6` | 不报错，渲染完全不变（Symbol 没 width 属性） | 走 CIM：`cim = lyr.getDefinition("V3")` → `cim.renderer.symbol.symbol.symbolLayers[0].width = 2.6` → `lyr.setDefinition(cim)` |
| 给线加白色光晕 | — | `h = copy.deepcopy(stroke); h.width = w + 1.2; h.color.values = [255,255,255,110]; symbolLayers.append(h)`；**append**（prepend 会盖成纯白） |
| 比例尺元素 | 能画线、能写 km，**数字永远不出来** | units / division / labelFrequency / labelSymbol 全试过无解 → **PIL 画** |
| `Layout.createTextElement` | **没这个方法**；`arcpy.cim.CIMTextElement` 也不存在（只有 CIMTextGraphic / CIMParagraphTextGraphic） | 版式文本在 Pro 里 `插入 → 文本`，或 PIL 叠 |
| 跨 180° 的线 | ArcGIS 不处理，从图最右画到最左，横贯全图假线 | 在 ±180° 手工拆段；插值前负经度先 +360 展开 |
| `PolygonToRaster` | shapefile 报 `ERROR 000728: 表不包含字段 OBJECTID` | 字段写 `"FID"`（shapefile 没有 OBJECTID） |
| `arcpy.management.CreateToolbox` | AttributeError（只有 Analyze / Consolidate / SaveToVersion） | 从别的工程 `shutil.copy2` 一个空 `.atbx` 过来 |
| `aprx.createMap(name, sr)` | `TypeError: unhashable type: 'SpatialReference'` | 先 `createMap(name)`，再 `m.spatialReference = sr` |
| `lyt.createMapSurroundElement(...)` | 参数错位 | 签名 `(geometry, type, mapframe, style_item, name)` —— 第 4 个是 style，第 5 个才是名字 |
| 几何参数 | 传 dict 报错 | 必须 `arcpy.Polygon(arcpy.Array([arcpy.Point(...), ...]))`；页面单位 `"INCH"`（不是 `"INCHES"`） |
| 图例/指北针怎么找 | — | 图例 = `LEGEND_ELEMENT`；指北针和比例尺都叫 `MAPSURROUND_ELEMENT`，按 name 过滤 |
| `arcpy.Describe(raster).meanCellWidth` | AttributeError 方法不存在 | 用 `arcpy.Raster(path).meanCellWidth`，或 GDAL `GetGeoTransform()` |
| `gdal.TranslateOptions(quality=88)` | unexpected keyword | 用 `format='JPEG', width=…, scaleParams=[[]], outputType=gdal.GDT_Byte`，不要 quality |
| `arcpy.ListDatasets('*','Network')` 根上返回 `[]` | 以为没有网络数据集 | 它在要素数据集里：`arcpy.Describe(os.path.join(gdb, ds)).children` 找 `dataType == 'NetworkDataset'`；或 `arcpy.Exists(gdb + '\\交通网络\\道路_ND')` |
| `arcpy.management.BuildNetwork` 找不到 | 模块找错 | 现代 API 在 `arcpy.nax`（`BuildNetwork`、`NetworkDataset`、`CreateNetworkDatasetFromTemplate`）；分析层在 `arcpy.na`（`MakeRouteAnalysisLayer`、`AddLocations`、`Solve`） |
| `RasterToNumPyArray` 读 gdb 栅格 | `Raster.noDataValue` 返回 None，NoData 读出来是 **0** → 统计把 0 当真值（坡向 N 被算成 44%） | 用有效掩膜（如 `DEM_XT > 0`）再统计；先打印 min/max/NoData 核对 |
| 2015 原图 Float32 的 nodata | 旋转白边是 **−32767**；直接 percentile stretch 会把有效像元拉白（SIFT 只剩 186 个点） | 先按 nodata + 有限性 mask 掉无效像元，再对**有效像元全局** 1–99% 拉伸（见 `scripts/sift_refine_gcp.py`） |
| 曲率栅格值 | 看着很小 | ArcGIS Curvature 输出已 ×100（同时有 Profile / Plan） |
| `arcpy.Raster` 打不开某些 TIFF？ | PIL `UnidentifiedImageError`（UInt16 压缩 TIFF） | 用 GDAL 转 JPG / 读数组（`inspect_data.py` 已封装） |

## 3. 工程打不开 / 空白 / 修复框（两个固定原因）

**① 内容窗格空白**：arcpy 保存的 `.aprx` 不记录「哪个视图是打开的」。
→ 让用户「右侧目录 → 地图 → 双击地图名」，然后按一次 **Ctrl+S**，以后就记住了。

**② 弹「工程项目修复：默认工具箱无法访问」**：复制别人的 aprx 会带旧 `defaultToolbox` 路径。
```python
aprx.defaultToolbox = os.path.join(工程目录, "xxx.atbx")
aprx.defaultGeodatabase = os.path.join(工程目录, "xxx.gdb")
aprx.save()
```

**③ 新地图/新版式相机坏（重要，2026-12-16 踩过）**
新建 map 后立刻 `createMapFrame` 并 `camera.setExtent(ext_f)`，相机可能被写成「中心经纬度 + 米制宽高」的坏 extent（`-49987…`），导出主图为空白；map 自己的 `defaultCamera` 也坏（但 `defaultExtent` 对）。
→ **分成两个脚本**：A 建地图并保存 → 复制覆盖 → B 重新打开工程建版式/导出；如仍坏，删掉版式重建。最后用 `patch_view.py` 直接改 `.aprx` zip 里的 `GISProject.json`（`views[0].camera` → Albers 相机）、`map/map.json`、对应 `*.json` 的 `defaultCamera/defaultExtent`。**改完 zip 后不要再让 arcpy `save()`**，否则可能覆盖视图。
→ 参考实现：`%USERPROFILE%\Desktop\湘潭市DEM_工程\处理脚本\patch_view.py`、`stage2_project.py` / `stage2_layouts.py`。

## 4. 数据源断链怎么修（2026-12-04 修过一次）

症状：内容窗格里图层还在，但数据不在；`arcpy.Describe(l).catalogPath` 返回**空字符串**（不是报错）。

```python
# 1) 按图层名配好新路径
SRC = {"海岸线": r"...\ne_50m_coastline.shp", "航线": r"...\海上丝路.gdb\航线", ...}
# 2) 断链层：删掉，从新路径重加，还原名字/可见性
m.removeLayer(l)
nl = m.addDataFromPath(SRC[l.name]); nl.name = l.name; nl.visible = vis
# 3) 保存（注意锁，见 §5）
# 4) 复查
cp = arcpy.Describe(l).catalogPath or ''
ok = cp.startswith('http') or (cp and arcpy.Exists(cp))
```
**三个副作用（都踩过）**：
1. 重加图层 = **符号、标注、透明度全丢** → 重新跑样式函数（否则出图满图黑点）；
2. **在线底图图层会在保存时被悄悄丢掉** → 保存后 `print([l.name for l in m.listLayers()])` 数一遍；
3. 地图可能挂着早没用的「表」→ `for t in m.listTables(): m.removeTable(t)` 清掉（否则 `PackageProject` 失败）。

## 5. 保存报 `OSError: <aprx 路径>` 怎么办

| 真凶 | 判断 | 解法 |
|---|---|---|
| 残留 python 进程 | `Get-Process python` 有好几个 | `Stop-Process -Id … -Force`，清 `*.lock` |
| 本进程自己占着文件 | 刚 `addDataFromPath` 完就存 | 先 `shutil.copy2(aprx, tmp)`，**改 tmp、存 tmp**，退出后用**另一条命令** `Copy-Item tmp orig -Force` 覆盖 |

**别在同一进程里 `os.replace(tmp, orig)`** → `PermissionError [WinError 32]`（arcpy 句柄没释放）。

## 6. 版面怎么排才不丑（用户提过「放整齐一点」「对齐一下」）

**三段式**，所有元素共用一条左边距：

```
┌──────────────────────────────────────────────┐
│ 标题带（左对齐，下方一条 1px 分隔线）            │
├──────────────────────────────────────────────┤
│ 地图带  宽高比贴合投影本身（Robinson 世界 ≈1.97）  │
├──────────────────────────────────────────────┤
│ 信息带：图例（左）……比例尺（右）                 │
│         图例、比例尺底边对齐同一基线              │
└──────────────────────────────────────────────┘
```

具体踩坑：
- 图例 12 行竖排太高 → 改 **2–3 列横排**；
- 比例尺最后的数字与「千米」挤在一起 → 给单位留 `0.056×宽`，刻度标签居中、不越界；
- 地图框宽高比与投影不匹配 → 上下留巨大海色带，像「图没铺满」；
- 补海色 `d.rectangle([0,0,W,H], fill=...)` 会把整张图刷掉（出来纯蓝）→ 只按行找椭圆左右边界，**只填外面**；
- 代码里统一 `M = int(W*0.0195)` 左边距，图例、比例尺、标题、图注都引用它；
- `图例/标题/比例尺/指北针/图注全用 PIL 叠`（见 §2）；导出底图 `lyt.exportToPNG(raw, 200)` 只导地图；三格式落盘 `.png`（高清）+ `.jpg`（直发）+ `.pdf`（打印）；
- 别只信「导出成功」：一定要打开成图看空白/裁切/文字压盖；`_raw` 与最终图分开存。

## 7. 交互式编辑（他在 Pro 里自己改时要给的步骤）

**加线/加面**：
```
编辑 → 捕捉（勾「捕捉到要素」+ 折点/边）   ← 不开捕捉画出来就是直线/接不上
内容窗格 → 右键对应图层 → 编辑要素 → 开始编辑
编辑 → 创建 → 选模板 → 沿线单击打点 → 双击/F2 结束
编辑 → 保存 → 停止编辑
```
**加城市点**：右键点图层 → 开始编辑 → 创建 → 打点 → 属性填 `name` / `kind` / `lab=1`；`kind` 决定颜色，`lab` 决定标不标注。

**⚠ 定义查询的坑**：把一条航线拆成 4 个带 `route_id='X1'` 定义查询的图层 → 他一画新线，新要素 `route_id` 空，四层都不认，**画完就「消失」**，还弹「新要素可能不可见 / 失败的定义查询」。
→ 正确做法：**一个图层 + 唯一值渲染器**（按 `route_id` 上色），把 `defaultSymbol`（`<其他所有值>`）设成醒目颜色。

**换投影**（他问过）：
- **只改显示**：内容窗格 → 右键 **地图名**（不是图层名！）→ 属性 → 坐标系 → 搜名字 → 确定；
- **真投影**：`分析 → 搜「投影」→ 输入要素 / 输出坐标系 → 运行`（生成新要素类，原数据不动）；
- **算面积量距离必须先真投影**；地理坐标系下是平方度；
- 曾把地图误设成 `Pulkovo_1942_Caspian_Sea_Mercator`（搜 mercator 挑错）→ 世界图欧洲全歪；「形状不对」先查这个。

**Excel 连接**：字段类型不一致 / 中英名不匹配 / 空列截断 / **工程缓存旧表结构必须移除重加**；连接字段别选错；`fid` 不能当连接键（会变）；输出放 `.gdb` 不放文件夹（shp 字段名截断 10 字符）；分割/修整灰掉 → 先在编辑会话里选中一个要素。

## 8. 在线底图 / GIS思维Pro / 本地垫底

- `World_Shaded_Relief` 这类 Esri 服务**必须联网**，而且实测 `/tile/z/y/x` 会超时 → 底图一片空白（服务列表 URL 200 不代表瓦片通）。
- 对策：**本地矢量面永远留一层低透明度垫底**（海洋 76% / 陆地 86% 透明）；在线底图成功时几乎看不出、失败时不会白纸。
- 桌面 `GIS思维Pro_ArcGISPro.esriAddinX`（Pro 加载项）内置高德/腾讯/星图/天地图 URL（DLL 里）；DEM 作业里用过它。
- `m.addDataFromPath("https://...amap...?x={x}&y={y}&z={z}")` 能建图层但**不渲染**（导出还是 Topographic）→ 改成本地拼好的高德 z=9 瓦片（110 张 PNG，EPSG:3857，有 `.pgw/.prj`）才正常；脚本见 DEM `处理脚本\make_amap_basemap.py`。
- `createMap` 会自动塞底层 `Topographic` → 因子图里要移除（`dem_postfix.py`）。

## 9. 影像配准「先验证再数字化」与救急

**2026-12-25 的教训**：先用目视粗点配准+出图并开始数字化，后来用 SIFT 精化同名点（残差 15 m → 0.01 m）才发现预配准有偏差，整套矢量要跟着修。**正确顺序：粗配准 → 精化 GCP → 再配准 → 50%/棋盘格验证 → 确认后才开始画。**

- **SIFT 精化**：`scripts/sift_refine_gcp.py --ref <2014投影.tif> --src <20150622原图.tif> --gcp gcp_coarse.csv --out gcp_refined.csv`
  - 原理：SIFT + ratio test + RANSAC 单应 H（2015 像素 → 2014 投影图像素），再把 control 的 map X/Y 反算到 2015 像素；本次 17,120/17,276 内点、重投影均值 0.39 px，得 373.76/−280.58、1632.11/−459.28、291.87/−1230.79、1612.49/−1243.87（与报告里的精化值差 <0.1 px），仿射 RMSE ≈ 0.002–0.01 m。
  - 依赖 OpenCV；本机在 `%USERPROFILE%\Desktop\新建文件夹\_pylibs`（cv2 5.1），脚本会自动加入 `sys.path`；换机 `pip install opencv-python-headless --target <dir>`。
  - 前提：两期影像有足够未变地物（道路、老楼、操场、树）；变化太大匹配会失败 → 退回目视。
- **已画完才发现用了错误的配准网格**：设旧仿射 M_old（源像素→地图）、新仿射 M_new，则统一纠正矩阵 `T = M_new @ inv(M_old)`（3×3 齐次）。把 4 层矢量每个折点 (X,Y) 用 T 变换，再按 M_new 重新重采样 2015 栅格，面积/位置就能对齐。参考实现 `_fix_warp.py`（在 `Desktop\新建文件夹`）。
  - **注意**：这是救急；报告里若写「四控制点校正」，最终结果应以最终仿射为准；重采样后要重新跑 `check_results.py`，确认面积/长度没有因变换漂移。
- **棋盘格/半透明对不齐时先分清「真变化」**：2014 空地→2015 新楼那一片本来就不一样；看没变的地物（跑道、路缘、老楼）。脚本：`scripts/overlay_check.py --ref 2014投影.tif --mov 2015校正.tif --out-prefix shots\align` 一次出棋盘格/半透明/左右分割（GDAL 重采样到同一网格，自动处理 nodata/零填充）。
- 影像读取：2014 是 UInt16 带 nodata=256；2015 是 Float32、nodata=−32767；PIL 打不开→GDAL；用 nodata mask 做显示拉伸；不要拿 nodata 算统计。

## 10. 网络数据集（程序化 / 校验）

- 建网络最简单还是 UI 向导（要素数据集 → 新建 → 网络数据集）；本次最终 `道路_ND` 是用「**模板法**」落地的：先在 UI 建好一个模板，导出/保存为 XML，再用 lxml 克隆属性、加 `Minutes`（Units=Minutes、Usage=Cost、表达式 `!MINUTES!`），最后：
  ```python
  arcpy.CheckOutExtension("network")
  arcpy.nax.CreateNetworkDatasetFromTemplate(template_xml, feature_dataset)
  arcpy.nax.BuildNetwork(nd_path)
  nd = arcpy.nax.NetworkDataset(nd_path); nd.isBuilt, nd.edgeCount, nd.junctionCount
  ```
  参考：`_make_minutes_template.py`、`_finalize_nd.py`。
- 路径求解（现代 API）：
  ```python
  mode = {"name":"4m/s时间成本","type":"DRIVING","impedanceAttributeName":"Minutes","timeAttributeName":"Minutes",
          "distanceAttributeName":"Length","uturnAtJunctions":"esriNFSBAllowBacktrack","useHierarchy":False, ...}
  res = arcpy.na.MakeRouteAnalysisLayer(nd_path, "时间成本路径", travel_mode=json.dumps(mode), line_shape="ALONG_NETWORK")
  layer = res.getOutput(0)
  arcpy.na.AddLocations(layer, "停靠点", stops_shp, search_tolerance="50 Meters")
  arcpy.na.Solve(layer)
  # 复制子图层：路径→最短路径_NA；停靠点→路径站点
  ```
  本次 `路径站点` Status=0、捕捉 3e-5 m；`最短路径_NA` Total_Minutes=7.0526、Total_Length=1680.07（与自定义几何长度 1692.64 差 ~12.6 m，口径不同，时间一致）。
- **独立校验/兜底**：用 `networkx`（或自己写 Dijkstra）从 `道路中心线` 端点建图，权重 `MINUTES`，求最短路并枚举所有简单路径 → 本次 2 条：0-1-4（1692.64 m / 7.0526 min）、2-3-4（1805.02 m / 7.5209 min）；再用 `arcpy.Polyline` 把沿途边几何按方向拼起来写入 `最短路径`。参考 `_solve_route.py`。`check_results.py` 现在也会自动算最短路核对报告结果。
- 中心线端点必须共点；`check_results.py` 会打印节点数/连通分量（本次 5 节点、1 分量）。

## 11. DEM / 地形分析专题（湘潭市 DEM 工程，2026-12-15 ~ 22）

工程：`%USERPROFILE%\Desktop\湘潭市DEM_工程\`（aprx + 395 MB gdb + 12 地图 / 10 版式 + `成图\` + `处理脚本\` 24 个脚本 + `使用说明.md`；脚本顺序见 `处理脚本\脚本顺序.txt`）。另 `%USERPROFILE%\Desktop\杂物\ArcGIS Pro初级入门教程_笔记.md`、`Downloads\ArcGIS Pro 初级入门教程.pdf`。

要点/坑：
- **SRTM 数据**：原 zip 的 `SRTMv3_1_N27E112.tif` 已预镶嵌了 N28E112（extent 27–29°N，`.tif.xml` 有 Mosaic 记录）；再镶嵌一次结果一样。DEM 只到 113°E，湘潭东缘缺 ~167 km²；统计按有效覆盖区。
- 投影/量算在 **Albers 30 m**（`DEM_Albers`）或市界掩膜版 `DEM_XT` 上做；`ExtractByMask` 的 gdb 栅格 `noDataValue` 拿不到、`RasterToNumPyArray` 读出 0 → **按 `DEM_XT > 0` 掩膜**（`fix_stats.py`）。
- 因子：坡度/坡向/曲率（Curvature ×100，Profile/Plan 都有）；水文：填洼→流向→流量→阈值 1000 格河网（3889.7 km）/5000 格主要河网（1747.5 km）→ StreamToFeature。
- 山脊线：**反 DEM（1000−DEM）填洼→流向→流量累积→阈值**（5000 格 568 段 1595.4 km；20000 格 136 段 678.3 km），是启发式；山谷线直接用主要河网。
- 起伏度/粗糙度：ArcGIS Pro 3.7 **没有 Roughness 工具** → `FocalStatistics` RANGE / STD（11×11、3×3）；统计 mean/median/p95。
- 等高线：`arcpy.sa.Contour(DEM_XT, 10 m)` → 37,839 条；`MOD(Contour,50)=0` → 7,754 条 50 m 计曲线；`MOD 250=0` → 367 条 250 m；标注表达式 `$feature.Contour + " m"`；10 m 层在 07 图隐藏。
- 配色：07 等高线图用明亮色带（低地浅绿→浅黄→赭黄→棕，8 级）+ 隐藏山体阴影；50 m 线 (112,83,52)/0.42pt、250 m 计曲线 (66,45,26)/1.15pt；其他图恢复绿棕 DEM + 山体阴影 42%。
- 地图/版式：文字/图例/比例尺/指北针/图注都由 `dem_decorate.py` 用 PIL 叠；`.aprx` 版式里只有地图框 + 区位图框。总览 2×5 等。
- `createMap` 慢 + 相机坏 → 见 §3③；`patch_view.py` 直接改 zip，改完不再 save。
- 输出：3308×2338、200dpi、A3 横版；成图 PNG+JPG+PDF+总览。

## 12. 本期其他 GIS 资产（详见 `references/desktop-gis-assets.md`）

- 海上丝绸之路（4 条航线 X1–X4、离岸 0.35° 贴轮廓、Robinson CM105、11 个 .lyrx、自包含工程）与陆上中欧班列（16 层、ppkx 31.5 MB、A* 沿铁路线 86 条）——制图/样式/网络线参考。
- 2026-12-25 实践考试全套脚本：`Desktop\新建文件夹\_*.py` + `_exam_work\`（SIFT、GDB、路径、图、报告生成）。
- `GIS思维Pro` 插件、`杂物\arcgis\` 底图/铁路/国界数据、`带审图号中国地图-2026` 等。

## 13. 工作习惯（长期交接里最重要的）

- 用户要**短、直接、能用的东西**；先结论，表格/清单优先；错了直接认。
- 不要往上下文打大输出：写文件 + 只回报几行结论（省钱）。
- 一次只给一个动作；他在手机/教室时也能几十秒扫完。
- **别覆盖他自己改过的工程/数据**；改前备份。
- 结束前更新交接文档 `%USERPROFILE%\Desktop\杂物\给下一个你.md`；`.bat` 内容只用 ASCII（中文文件名可以）。
- 本仓库是公开的：**个人隐私/账号/群号/真实姓名/本机完整路径里的用户名 → 不进仓库**；只在本地交接文档里。
