# GIS 实践考试 Skill（ArcGIS Pro 作战手册）

> 给 [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) 用的一个 **skill**：把 ArcGIS Pro 实践考核里的坑、流程、核对脚本和真题实测值打包成一份能直接上手的手册。
>
> 复盘自 2026-12-25 湖南科技大学《GIS软件与地图制图》实践考核（两期航拍影像 → 投影/配准 → landuse.gdb → 时间成本网络 → PDF 报告），但排错表和脚本对同类型 ArcGIS Pro 上机/课程作业同样适用。

## 这是什么

一整套「**GIS 尿性**」的实战应对：

- **地理配准最大的坑**：新地图默认 Web Mercator(3857) → 控制点残差 **3848 万**；改完地图坐标系，旧配准会话不刷新；控制点左下/右下对调 → 蝴蝶结；2015 是 Unknown / 假定义 4525……全都有「现象 → 原因 → 修法」。
- **逐题操作剧本**：题 1 空间参考+投影；题 2 control 生成 X/Y+仿射配准；题 3 landuse.gdb 建库+数字化（图层/字段/数量/ID/Type/Type 口径）；题 4 时间成本网络+路径；题 5 报告 PDF+提交。
- **可运行脚本**：环境侦察、数据快查、仿射配准兜底+配对诊断、gdb 成果核对、docx→PDF。
- **真题实测值**：2026-12-25 的 CRS、四点坐标、粗点/精化点残差与仿射方程、图斑面积、中心线长度、路径 1692.64 m / 7.0526 min、报告页数等，方便以后同类题对表。
- **长期积累（不只考试）**：从多轮作业整理出的 ArcGIS Pro / arcpy 干活手册（CIM 符号、arcpy 静默失败清单、工程断链/保存/相机坑、PIL 叠图版式、DEM 专题、网络数据集程序化）+《ArcGIS Pro 初级入门教程》速查笔记 + 桌面 GIS 资产索引（湘潭 DEM 工程、海上丝路、中欧班列、素材库、考试脚本）。

> 不是 ESRI / 学校 / 课程官方资料；不含考试原始数据（影像/矢量需自己获取）。考试请遵守课程纪律，本 skill 用作学习与排错参考。

## 安装（DSH 用户级 skill）

DSH 会自动扫描 `<用户目录>\.dsh\skills\<name>\SKILL.md`（Windows 即 `%USERPROFILE%\.dsh\skills\`），**新增/改完无需重启**，下一个模型步骤就会出现在 skill 目录里。

**方式 A：git clone（推荐，方便更新）**

```powershell
# 先确认目标目录不存在；已存在就先备份/移走
git clone https://github.com/Arecanronglin/gis-practice-exam.git "$env:USERPROFILE\.dsh\skills\gis-practice-exam"
```

**方式 B：手动**

1. 下载本仓库（Code → Download ZIP）并解压；
2. 把整个文件夹（里面直接有 `SKILL.md`）放到 `%USERPROFILE%\.dsh\skills\gis-practice-exam\`；
3. 新开一个 DSH 会话，问它“**用 GIS 实践考试 skill**”或提到 ArcGIS Pro / 地理配准 / landuse.gdb，即可触发；也可以直接说 `skill gis-practice-exam`。

确认是否装好：让 DSH 列出可用 skills，能看到 `gis-practice-exam` 即可。

## 里面有什么

```
gis-practice-exam/
├─ SKILL.md                     主手册（6 条血泪教训 + 全流程 + 脚本用法）
├─ README.md                    本文件
├─ LICENSE                      MIT
├─ references/
│  ├─ pitfalls.md               ★ GIS 尿性排错表（现象→原因→修法，A 配准/B 环境/C 建库/D 网络/E 报告）
│  ├─ exam-playbook.md          逐题中文 UI 操作剧本、时间表、给用户的话术、报告模板、交卷清单
│  ├─ verified-numbers.md       2026-12-25 真题实测值（CRS/控制点/仿射/属性/路径/报告）
│  ├─ arcgis-pro-arcpy-handbook.md  ★ 长期 ArcGIS Pro/arcpy 干活手册（11-27~12-25 多轮作业沉淀）
│  ├─ arcgis-pro-primer-notes.md 《ArcGIS Pro 初级入门教程》452 页菜单路径速查（作者整理）
│  └─ desktop-gis-assets.md     作者桌面 GIS 资产索引：DEM/海上丝路/陆上班列/教程/素材/考试脚本
├─ scripts/
│  ├─ probe_env.py              找 ArcGIS Pro / arcpy python / 最近工程（任意 Python）
│  ├─ inspect_data.py           arcpy+GDAL 只读快查数据/工程；导出 JPG 预览；警告“假投影”
│  ├─ gcp_rectify.py            四控制点仿射配准兜底（GDAL+SciPy）+ 配对交叉自动诊断
│  ├─ sift_refine_gcp.py        ★ SIFT+RANSAC 同名点精化 GCP（粗点 15m → cm 级；需 cv2）
│  ├─ overlay_check.py          两期影像对齐检查图（棋盘格 / 半透明 / 左右分割）
│  ├─ check_results.py          核对 landuse.gdb：字段/数量/Type/ID/面积/长度/端点连通/网络/路径/Dijkstra
│  └─ docx_to_pdf.ps1           Word COM 把 docx 转 PDF
└─ assets/
   ├─ example_gcp_coarse.csv    目视粗点 4 对（源X/Y + 地图X/Y）
   └─ example_gcp_refined.csv   精化同名点 4 对
```

## 怎么用（给 DSH 的提示）

- “**帮我准备/复盘 GIS 实践考试**，先读 `gis-practice-exam` skill，按里面的时间表来”
- “ArcGIS Pro 里 2015 影像配准残差 3848 万，卡住了”——skill 会自动命中并查 `pitfalls.md` A1/A2
- “帮我核对 landuse.gdb 有没有漏”——跑 `scripts/check_results.py`
- “地理配准 UI 老是不对，给我生成配准结果”——跑 `scripts/gcp_rectify.py`

脚本需要用 **ArcGIS Pro 自带的 Python（有 arcpy）**；换机器先跑 `probe_env.py` 找路径。本机参考 `D:\GIS\bin\Python\envs\arcgispro-py3\python.exe`。

```powershell
# 1) 找 ArcGIS / arcpy
python scripts\probe_env.py

# 2) 数据 & 工程快查（会导预览图到 shots\preview）
& 'D:\GIS\bin\Python\envs\arcgispro-py3\python.exe' -X utf8 scripts\inspect_data.py --data "<Data目录>" --preview-dir shots\preview
& 'D:\GIS\bin\Python\envs\arcgispro-py3\python.exe' -X utf8 scripts\inspect_data.py --project "%USERPROFILE%\Documents\ArcGIS\Projects\MyProject13\MyProject13.aprx"

# 3) 配准兜底（gcp.csv 列：src_x,src_y,map_x,map_y；ArcGIS 控制点表 源X/源Y/地图X/地图Y 原样）
& 'D:\GIS\bin\Python\envs\arcgispro-py3\python.exe' -X utf8 scripts\gcp_rectify.py --src "<20150622.tif>" --gcp gcp.csv --out "<20150622_GK37.tif>" --res 0.5 --epsg 4525 --margin 60 --diagnose

# 4) 核对 landuse.gdb
& 'D:\GIS\bin\Python\envs\arcgispro-py3\python.exe' -X utf8 scripts\check_results.py --gdb "<...\landuse.gdb>"

# 5) docx → pdf
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\docx_to_pdf.ps1 -Docx "报告.docx"
```

## 实测过什么（2026-12-25）

- `probe_env.py`：找到 `D:\GIS`、arcpy python 3.13.13 + arcpy 3.7、MyProject13。
- `inspect_data.py`：正确读出 2014 `GCS_Xian_1980(4610)`、2015 `Unknown`；正确识别“2015 被写成 4525 但范围仍是 -0.5..1956.5（假定义）”。
- `gcp_rectify.py`：粗点 4 对 → RMSE **15.38 m**、0.4 s 出图；精化 4 对 → RMSE **0.0102 m**；故意把左下/右下对调 → RMSE 319 m 并提示最佳配对 `[0,1,3,2]`；`--like` 对齐 2014 投影网格 3132×2707。
- `sift_refine_gcp.py`：自动读 2014 投影图 + 2015 原图（正确处理 2015 Float32 的 −32767 nodata 拉伸）；SIFT 17,120/17,276 内点、重投影均值 0.39 px；精化 4 个控制点源像素 373.76/−280.58、1632.11/−459.28、291.87/−1230.79、1612.49/−1243.87 → 仿射 RMSE **0.0019 m**（与报告精化值差 <0.1 px）；喂给 `gcp_rectify.py` 直接出图。跑通后记得做 50%/棋盘格对齐复核，再开始数字化。
- `overlay_check.py`：把 2014 投影图与 2015 校正图对齐到同一网格，出棋盘格/半透明/分割三张检查图；自动处理 2014 投影旋转黑角与 2015 零填充边（有效覆盖 31.8%），棋盘格下道路/老楼连续，新住宅楼区交替显示两期真实变化。
- 长期手册 & 桌面资产：`arcgis-pro-arcpy-handbook.md`（静默失败清单/断链/保存/版式/DEM/网络/影像匹配）、`arcgis-pro-primer-notes.md`、`desktop-gis-assets.md`；含 11 月海上丝路、12 月湘潭 DEM 与今天考试那套脚本的索引。
- `check_results.py`：在本次参考 `landuse.gdb` 上 **45 PASS / 0 WARN / 0 FAIL**（5 层、18 要素、5 中心线、1 个连通分量、Minutes 成本、路径 1692.64 m / 7.0526 min；并新增独立 Dijkstra 按 Minutes 核对 `经过路段ID = 0,1,4` 一致）。
- `docx_to_pdf.ps1`：Word COM 10.1 s 把 12 MB 的 docx 转出 PDF。
- 本次踩坑实录：地图默认 3857 → 残差 38,481,821 m；改完 CRS 旧会话仍 3848 万；第 4 行地图 X 填串 + 左下/右下对调；2015 后来被写成“假 4525”——排错表 A1–A8 就是这么来的。

## 免责 & 许可

- 本项目是个人学习/实践整理，**非 ESRI、非湖南科技大学官方**；ArcGIS Pro 是 Esri 的商业软件，请使用合法授权。
- 排错数值来自一次课程考核，考试数据版权归原课程/学校；本仓库**不包含**原始影像、shp、gdb、报告原文或任何登录态。
- 题目与评分口径可能随学期变化；报告中的数字/结论请以你自己实际数据与老师要求为准。
- MIT License（见 [LICENSE](LICENSE)）。欢迎 Issue / PR 补充新坑。

---

**如果这个 skill 帮你少踩了一个坑，欢迎点个 Star ⭐** —— 也欢迎把你遇到的 GIS 新“尿性”开 Issue 丢过来。
