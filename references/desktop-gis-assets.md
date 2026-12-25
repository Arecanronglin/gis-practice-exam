# 桌面 GIS 资产索引（作者本机 · 2026-12-25 盘点）

> **这份索引只有作者本机才有对应文件**；GitHub 上公开的只是「有什么、在哪、怎么用」的说明，不包含课程原始数据、老师任务书、工程 gdb、个人报告等。
> 路径里的 `%USERPROFILE%` = 你的 Windows 用户目录。**桌面在 2026-12-04 大整理过，很多东西已挪进 `Desktop\杂物\`**；拿旧路径先 `Test-Path`，找不到优先去 `杂物\` 同名处找。

## 0. 先看这个：长期交接文档（不要公开）

| 项 | 值 |
|---|---|
| 权威版 | `%USERPROFILE%\Desktop\杂物\给下一个你.md`（约 136 KB，1983 行；最后更新 2026-12-20） |
| 旧版 | `%USERPROFILE%\Desktop\给下一个你.md`（约 39 KB，更早的副本，**不要读/不要用**）；`杂物\给下一个你.md.bak_*` 是历史备份 |
| 怎么用 | 大任务前先读它：用户是谁、怎么说话（短/直接/表格）、五条硬规矩、环境速查、网络限制、各项目现状、踩坑、待办。**GIS 相关**已在 `references/arcgis-pro-arcpy-handbook.md` 里再提炼了一份。 |
| ⚠ 隐私 | 里面有真实姓名、账号、QQ/群号、token 路径等 → **只在本地，永远不要 commit/上传/贴出去**。本仓库已脱敏。 |

**从交接里提炼的长期工作习惯**（不只是 GIS）：
- 用户要**短、直接、能用**；先结论，表格/清单；错了直接认；别长篇。
- **不要往上下文打大输出**：写文件 + 只回报几行结论（上下文压缩很贵）。本索引就是一个例子。
- 他经常人在教室、用手机/远程；一次只给一个动作，几十秒能扫完。
- **别覆盖他自己改过的工程/数据**（海上丝路 24 条航线、86 条班列、DEM 配色与标注，都是他改的）。
- 结束前更新 `给下一个你.md`；`.bat` 内容只用 ASCII（中文文件名可以）。
- 网络：HuggingFace 不通；GitHub 时通时断（`api.github.com` 通常通）；清华 PyPI、ModelScope 快；系统没装代理。
- 桌面 2026-12-04 后大部分文件在 `Desktop\杂物\`；`Desktop\海上丝路\` 只剩孤儿 `MyProject.atbx`，真项目在 `杂物\海上丝路\` / `海上丝绸之路_工程\`。

## 1. 软件 / 教程 / 插件

| 资产 | 路径 | 说明 |
|---|---|---|
| GIS思维Pro 插件 | `%USERPROFILE%\Desktop\GIS思维Pro_ArcGISPro.esriAddinX`（1.3 MB） | ArcGIS Pro 加载项；内置高德/腾讯/星图/天地图等地图源（URL 内嵌在 DLL）；DEM 作业里用它的地图。非官方插件，Pro 升级后兼容性需自测 |
| ArcGIS Pro 初级入门教程 · 笔记 | `%USERPROFILE%\Desktop\杂物\ArcGIS Pro初级入门教程_笔记.md`（36 KB） | 452 页教程的菜单路径速查（投影/制图/图例/标注/等高线/Excel 连接等）。**已复制进本 skill：`references/arcgis-pro-primer-notes.md`** |
| 原教程 PDF | `%USERPROFILE%\Downloads\ArcGIS Pro 初级入门教程.pdf`（87 MB，452 页） | 步骤大多在截图里；笔记只保留了文字可读部分 |
| 视频学习笔记 | `%USERPROFILE%\Desktop\新建文件夹\arcgis_vid\`（`transcript.txt` 11 KB + `frames\` + `audio.wav`） | ArcGIS 教学视频转写/抽帧；需要回顾操作视频时看 |
| ArcGIS Pro / arcpy | `D:\GIS\bin\ArcGISPro.exe`；`D:\GIS\bin\Python\envs\arcgispro-py3\python.exe` | 详见 `arcgis-pro-arcpy-handbook.md` §1 |

## 2. 往年/平时 GIS 工程（可当模板）

### 2.1 湘潭市 DEM 地形分析（最完整、最值得复用）
`%USERPROFILE%\Desktop\湘潭市DEM_工程\`（16 项）
- `湘潭市DEM地形分析.aprx` + `湘潭市DEM.gdb`（约 395 MB）+ `.atbx`：**12 个地图 / 10 个版式**；`成图\`（3308×2338、200dpi、A3 横版，PNG+JPG+PDF+总览）；`_raw\`（未叠字的 ArcGIS 导出底图）；`数据\`（本地高德 z=9 拼图）；`处理脚本\`（24 个脚本 + `脚本顺序.txt`）；`使用说明.md`（22 KB，含结果/坑/复跑顺序/后续改版）；`进度.txt`。
- 可复用脚本：`dem_decorate.py`（PIL 叠标题/图例/比例尺/指北针/图注 → PNG+JPG+PDF+总览）、`make_specs.py`（拼版规格）、`make_amap_basemap.py`（下高德 z=9 瓦片拼湖南底图）、`patch_view.py`（改 aprx zip 修相机）、`label_contours.py`、`make_contours.py`、`recolor_final.py`、`stage2_project.py` / `stage2_layouts.py`（新地图+版式分两步避免相机坏）。
- 经验已提炼进 `arcgis-pro-arcpy-handbook.md` §3③、§9–11。

### 2.2 海上丝绸之路（制图/样式模板）
- 最终自包含工程：`%USERPROFILE%\Desktop\海上丝绸之路_工程\`（`海上丝绸之路.aprx`、`.gdb` 9 层、`使用说明.txt`、`成图参考.png/jpg/pdf`、`预览.png`）——**上课带这个**。
- 制作工作目录：`%USERPROFILE%\Desktop\杂物\海上丝路\`（`样式文件\` 11 个 `.lyrx` + `World_Robinson_CM105.prj`、`route_pts.csv`、`海上丝路_出图.png/pdf`、gdb）。
- 分步教程：`%USERPROFILE%\Desktop\海上丝路_跟着做_分步教程.md`（13 KB）；另有 `海上丝路_航线连线_手把手.md` 等（在 `杂物\`）。
- 四条航线（X1 主航线 深藏蓝 / X2 波斯湾支线 赭黄 / X3 东非—好望角 青绿 / X4 北方航线 紫）；**离岸 0.35°（≈39 km）贴轮廓**；Robinson 投影 CM105。
- 关键坑：跨 180° 拆段；**定义查询会让新画航线消失→改唯一值渲染器+defaultSymbol**；颜色给「名字+RGB」别给编码；用户会自己加线（后来海运加到 24 条），别覆盖。
- 颜色/图例规范见 `杂物\20261127上课数据\` 的 `20261127-vector-data`、`harbors-nodes`、任务书 `海上丝绸之路地图制作思路与步骤.docx`；`符号化要求.xlsx` 是老师定稿（优先于任务书里的颜色）。

### 2.3 陆上丝绸之路 / 中欧班列
`%USERPROFILE%\Desktop\陆上丝绸之路_工程\`（26 项）
- `中欧班列.aprx`（16 图层）、`中欧班列_工程包.ppkx`（31.5 MB，**数据封里面，换电脑不掉链，上课带这个**）、`海陆通道_成图.png/jpg/pdf`（A3 横版海陆合并）、`中欧班列_全线/境外段_成图`、`使用说明.txt`、`怎么加铁路线.md`、`怎么换投影.md`、`_tmp\data.gdb`。
- 线不是连直线：**铁路栅格化（国内 0.02° / 境外 0.05°）→ 代价场（铁路格=1，非铁路 60–80）→ 膨胀 3–4 格桥接断口 → A\* 逐条寻路**（国内 37 条 + 境外 25 条，0 失败）；后来用户自己加到 86 条班列 + 24 条海运 + 地形底图——**别覆盖**。
- 城市经纬度表（54 城）在其来源 xlsx；`十月城`是哈萨克斯坦 Kandyagash（49.46N, 57.42E），别按印象当俄罗斯。

### 2.4 其他
| 资产 | 路径 | 说明 |
|---|---|---|
| 毕业生数地图 | `%USERPROFILE%\Desktop\毕业生数地图_工程\`（7 项：`分省毕业生数.aprx`、`毕业生数.gdb`、`Blank.gdb`…） | 分省专题图小工程；数据 `Desktop\分省普通高校毕业生数(2005-2025).csv`、`分省普通高校毕业生数_预处理.xlsx` |
| 数据素材库 | `%USERPROFILE%\Desktop\杂物\arcgis\`（21 项） | `the belt and road.gdb`、`BeltRailways.lyrx`、`ChinaPorts_R.lyrx`、`SilkRoad_Ports_R.lyrx`、`分省数据图层`、`制作标准中国地图`、`带审图号中国地图-2026`、`Class-Data`、`各省年末常住人口及出生率统计表.xlsx` 等 |
| 标准地图/审图号 | `%USERPROFILE%\Desktop\杂物\带审图号中国地图-2026\`、`杂物\arcgis\带审图号中国地图-2026\` | 中国 42 省级面（带审图号）等；标注/投稿要用合规底图 |
| 上课数据 | `%USERPROFILE%\Desktop\杂物\20261127上课数据\` | 海上丝路任务书 + vector-data + harbors-nodes |
| 结课作业参考 | `%USERPROFILE%\Desktop\杂物\GIS结课作业_达茂旗草原退化_*.docx/.md`、`GIS报告_第四部分_草稿.md` | 8 页/2863 字、9 条查实文献；写 GIS 报告可参考结构与引用风格 |
| 其他地理数据 | `%USERPROFILE%\Desktop\杂物\` 里的 `带审图号…`、`分省…` 等；`D:\cropchg\`（耕地变化检测样本/模型，长期项目） | 后者是本机另一个长期项目，别混进 GIS 作业 |

## 3. 2026-12-25 实践考试全套产物（今天）

**交付区** `%USERPROFILE%\Desktop\20261225实践考试\答题成果\`
- `landuse.gdb`（5 必须层 + `交通网络\道路_ND` 网络数据集 + 最短路径_NA/路径站点 + 辅助层）
- `处理数据\`：`2014_Projected_CGCS2000_Zone37.tif`、`2015_Rectified_CGCS2000_Zone37.tif`、`control_XY.shp`、`控制点坐标表.csv`、`时间成本出行模式.json`、`道路中心线属性表.csv` 等
- `报告插图\`：8 张图（`fig00_workflow`、`fig01_spatial_references`、`fig02_projection_process`、`fig03_gcp_correspondence`、`fig_task1_development_change`、`fig_task2_overlay_check`、`fig_task3_landuse_map`、`fig_task4_route_map`）
- `报告.docx` / `学号后三位+姓名.pdf`（17 页 / 8 图 / 14 表）；`20150622_GK37_fallback.tif`（本 skill 的 gcp_rectify 粗点兜底版）
- 原始数据：`%USERPROFILE%\Desktop\20261225实践考试\20261225实践考试数据与题目\Data\`（考试原始 4 件套；考后 control.shp 被加过 POINT_X/POINT_Y、2015 `.aux.xml` 被写成假 4525——详见 `verified-numbers.md` 末尾）

**制作脚本** `%USERPROFILE%\Desktop\新建文件夹\_*.py`（2026-12-25 10:08–11:02；**含真实姓名/学号，公开前必须脱敏**）
| 脚本 | 作用 |
|---|---|
| `_read_exam.py` / `_inspect_exam.py` / `_preview_exam.py` | 抽题、arcpy 体检、栅格→PNG 预览（全局 1–99% 拉伸 + nodata→0） |
| `_match_images.py` | **SIFT + RANSAC 单应（2015→2014）**；把 control 地图坐标反算 2015 源像素（得到 373.75/280.57 等精化点）→ 本 skill 已泛化为 `scripts/sift_refine_gcp.py` |
| `_fit_transform.py` / `_warp_cv.py` / `_locate_control.py` / `_locate_endpoints.py` | 精化点仿射/重采样/控制点与起止点在预览图上定位 |
| `_step1_rasters.py` | `ProjectRaster` 2014 + `Warp` 2015（早期版） |
| `_segment_water.py` / `_build_gdb.py` / `_fix_idle.py` | 用颜色分割提取 4 个水体；程序化建 5 层/字段/几何；荒地 Erase 水体孔洞 |
| `_solve_route.py` | networkx 建图：枚举 2 条简单路径、最短路、按方向拼路径几何、写 `最短路径` + `路网节点` |
| `_test_nd.py` / `_test_native_route.py` / `_make_minutes_template.py` / `_finalize_nd.py` | 网络数据集模板 + lxml 克隆加 Minutes 属性 + `arcpy.nax` 建/构 + `arcpy.na.MakeRouteAnalysisLayer` 求解 + 复制 NA 子层 |
| `_fix_warp.py` / `_rewrite_rect.py` | 发现预配准偏差后：`T = M_correct @ inv(M_old)` 纠正已有矢量 + 按正确仿射重采样 2015 + 重写 TFW/PRJ；**救急参考** |
| `_figs1.py` / `_figs2.py` / `_figs3.py` | PIL 画 8 张报告插图（技术路线、CRS 对照、投影过程、GCP 对应、两期对比、棋盘格、土地利用图、路径图） |
| `_build_report.py` / `_build_short_report.py` | python-docx 生成报告（封面/摘要/表/图 12MB→PDF） |

**中间产物** `%USERPROFILE%\Desktop\新建文件夹\_exam_work\`（119 项）：`full_20141201.png`/`full_20150622.png`（SIFT 用）、`H_2015_to_2014.npy`、`rect2015_full.png`、`proj2014_full.png`、`landuse_before_warpfix.gdb`、`nd_template.xml`、`nd_template_minutes.xml`、`native_route_results.gdb`、`route_result.json` 等；**`_pylibs\`**：`cv2` 5.1（opencv-python-headless） + numpy 2.5.5（给 ArcGIS python 用 `sys.path.insert(0, .../_pylibs)`）。
> 这些是**一次考试的临时工作目录**；复用时别直接跑硬编码路径，先看参数/路径改成自己的。

## 4. 快速找东西的 PowerShell

```powershell
# 确认路径是否还在（桌面 12-04 后大量文件在 杂物\）
Test-Path "$env:USERPROFILE\Desktop\湘潭市DEM_工程\使用说明.md"
Test-Path "$env:USERPROFILE\Desktop\杂物\给下一个你.md"

# 在交接里搜 GIS 旧账（只输出命中行，别整文件打印）
Select-String "$env:USERPROFILE\Desktop\杂物\给下一个你.md" -Pattern 'ArcGIS|arcpy|GIS|DEM|海上丝路|中欧班列' | Select-Object -First 40

# 找今天考试脚本 / 预览图
Get-ChildItem "$env:USERPROFILE\Desktop\新建文件夹" -Filter '_*.py' | Sort-Object LastWriteTime | Select-Object Name,Length,LastWriteTime
Get-ChildItem "$env:USERPROFILE\Desktop\新建文件夹\_exam_work" | Select-Object -First 20 Name,Length

# 看某个 DEM 脚本的用法（先看头部注释，不要整文件 dump）
Get-Content "$env:USERPROFILE\Desktop\湘潭市DEM_工程\处理脚本\脚本顺序.txt" -Encoding UTF8
```

## 5. 复用时的纪律

- 课程原始数据（`20261127上课数据`、`20261225实践考试数据与题目`、`带审图号…`）版权归学校/老师/原数据方；**不要上传公开仓库**，只在本机用。
- 老师给的任务书/符号化要求优先于网上的通识；有冲突以老师最后定稿为准（如 `符号化要求.xlsx`）。
- 用户自己改过的工程/数据**不覆盖**；改前备份；改完把新产物另存或用说明写清。
- 复用报告/脚本时：先搜并替换真实姓名、学号、邮箱、本机路径；`_build_report.py` 这类脚本直接含个人信息。
- 本索引里的路径/数字会随整理变化；以现场 `Test-Path`、交接文档最新版为准。
