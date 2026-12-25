#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""四控制点仿射配准兜底：GDAL + NumPy/SciPy 重采样，输出带坐标的 GeoTIFF。

用途：ArcGIS Pro 的地理配准会话抽风 / 时间不够时，用已采集的 4 对控制点直接算
一阶多项式（仿射）最小二乘并重采样。**输出结果与 ArcGIS 的「一阶多项式(仿射)」等价**，
报告里照实写方法与 RMSE 即可。

输入 GCP CSV（列名不区分大小写，支持中英文别名）：
  src_x,src_y,map_x,map_y[,label]
  - src_x / src_y：ArcGIS 地理配准「控制点表」里的 源 X / 源 Y（2015 未配准影像，
    原点左上角，X 向右、Y 向下为负；像素中心坐标）
  - map_x / map_y：地图 X / 地图 Y（目标坐标系，如 CGCS2000 GK37 的米）
  - label：可选（P0、TL…）

用法（本机，ArcGIS python 自带 osgeo/scipy）：
  & 'D:\\GIS\\bin\\Python\\envs\\arcgispro-py3\\python.exe' -X utf8 scripts\\gcp_rectify.py ^
      --src "<20150622.tif>" --gcp gcp.csv --out "<20150622_GK37.tif>" ^
      --res 0.5 --epsg 4525 --margin 60 --diagnose --preview out.jpg

常用参数：
  --like ref.tif   输出网格/范围/CRS 完全对齐参考栅格（如 2014 投影图）；此时忽略 --res/--margin/--epsg
  --margin 60      GCP 外包矩形外扩米数（--like 时忽略）
  --epsg 4525      输出 EPSG（--like 时用参考栅格 CRS）
  --diagnose       自动尝试控制点配对排列，找出是否「配对交叉/错位」
  --preview PATH   同时导出 JPG 预览
"""

from __future__ import annotations

import argparse
import csv
import itertools
import os
import sys
import time
from pathlib import Path

import numpy as np

try:
    from osgeo import gdal, osr  # type: ignore

    gdal.UseExceptions()
except Exception as exc:  # noqa: BLE001
    print("ERROR: 需要 GDAL（osgeo）。请用 ArcGIS Pro 的 python 运行本脚本。")
    print("  ", exc)
    raise SystemExit(2)

try:
    from scipy.ndimage import map_coordinates  # type: ignore
except Exception as exc:  # noqa: BLE001
    print("ERROR: 需要 scipy（ArcGIS Pro 的 python 自带）。", exc)
    raise SystemExit(2)


def fmt(v: float, nd: int = 3) -> str:
    return f"{v:,.{nd}f}" if abs(v) >= 1e5 else f"{v:.{nd}f}"


def _norm_header(h: str) -> str:
    return (h or "").strip().lower().replace(" ", "_").replace("-", "_")


SRC_X_ALIASES = ["src_x", "source_x", "x_source", "源x", "源_x", "原始x", "像素x"]
SRC_Y_ALIASES = ["src_y", "source_y", "y_source", "源y", "源_y", "原始y", "像素y"]
MAP_X_ALIASES = ["map_x", "dest_x", "target_x", "dst_x", "x_map", "地图x", "地图_x", "目标x", "x坐标"]
MAP_Y_ALIASES = ["map_y", "dest_y", "target_y", "dst_y", "y_map", "地图y", "地图_y", "目标y", "y坐标"]


def read_gcp(path: str) -> list[dict]:
    rows_in: list[dict] = []
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        headers = reader.fieldnames or []
        hn = {_norm_header(h): h for h in headers}

        def col(aliases):
            for a in aliases:
                if a in hn:
                    return hn[a]
            return None

        c_sx, c_sy = col(SRC_X_ALIASES), col(SRC_Y_ALIASES)
        c_mx, c_my = col(MAP_X_ALIASES), col(MAP_Y_ALIASES)
        missing = [n for n, c in [("src_x", c_sx), ("src_y", c_sy), ("map_x", c_mx), ("map_y", c_my)] if not c]
        if missing:
            raise SystemExit(
                f"GCP CSV 缺少列 {missing}；实际表头 = {headers}\n"
                "需要列：src_x,src_y,map_x,map_y（ArcGIS 控制点表 源X/源Y/地图X/地图Y 原样；src Y 为负）"
            )
        c_lab = col(["label", "name", "id", "点名", "点号", "名称"])
        for i, r in enumerate(reader):
            try:
                item = {
                    "label": (r.get(c_lab, "") if c_lab else "") or f"P{i}",
                    "src_x": float(str(r[c_sx]).replace(",", "")),
                    "src_y": float(str(r[c_sy]).replace(",", "")),
                    "map_x": float(str(r[c_mx]).replace(",", "")),
                    "map_y": float(str(r[c_my]).replace(",", "")),
                }
            except Exception as exc:  # noqa: BLE001
                raise SystemExit(f"GCP 第 {i + 2} 行解析失败：{exc}") from exc
            rows_in.append(item)
    if len(rows_in) < 3:
        raise SystemExit(f"至少需要 3 个控制点（建议 4 个，仿射有 6 个参数）；当前 {len(rows_in)} 个")
    return rows_in


def fit_affine(P: np.ndarray, dst: np.ndarray):
    coef, _, _, _ = np.linalg.lstsq(P, dst, rcond=None)
    pred = P @ coef
    res = pred - dst
    norms = np.linalg.norm(res, axis=1)
    rmse = float(np.sqrt((norms ** 2).mean()))
    return coef, res, norms, rmse


def main() -> int:
    ap = argparse.ArgumentParser(description="四控制点仿射配准兜底（GDAL+SciPy）")
    ap.add_argument("--src", required=True, help="待配准的原始栅格（如 20150622.tif）")
    ap.add_argument("--gcp", required=True, help="控制点 CSV：src_x,src_y,map_x,map_y")
    ap.add_argument("--out", required=True, help="输出 GeoTIFF")
    ap.add_argument("--res", type=float, default=0.5, help="输出像元大小（map 单位），默认 0.5")
    ap.add_argument("--margin", type=float, default=60.0, help="GCP 外包外扩（map 单位），默认 60")
    ap.add_argument("--epsg", type=int, default=4525, help="输出 EPSG（--like 时用参考 CRS），默认 4525")
    ap.add_argument("--like", default="", help="对齐参考栅格（如同网格同范围的 2014 投影图）")
    ap.add_argument("--diagnose", action="store_true", help="排列诊断：检查控制点配对是否交叉/错位")
    ap.add_argument("--preview", default="", help="同时导出 JPG 预览")
    args = ap.parse_args()

    t0 = time.time()
    gcp = read_gcp(args.gcp)
    n = len(gcp)
    src = np.array([[g["src_x"], g["src_y"]] for g in gcp], dtype=float)
    dst = np.array([[g["map_x"], g["map_y"]] for g in gcp], dtype=float)

    # 数组坐标：列 = src_x，行 = -src_y（ArcGIS 像素坐标：像素中心为整数，Y 向下为负）
    P = np.c_[src[:, 0], -src[:, 1], np.ones(n)]

    print(f"== GCP 拟合（{n} 对，一次多项式 / 仿射）")
    print(f"  src: {args.src}")
    coef, res, norms, rmse = fit_affine(P, dst)
    print("  点  源X(列)     源Y(-行)    地图X            地图Y            残差(dx,dy) m          残差模")
    for i, g in enumerate(gcp):
        print(
            f"  {g['label']:<4} {g['src_x']:>10.3f} {g['src_y']:>10.3f}  "
            f"{g['map_x']:>16.3f} {g['map_y']:>16.3f}  ({res[i, 0]:>8.3f},{res[i, 1]:>8.3f})  {norms[i]:>8.3f}"
        )
    print(f"  RMSE = {rmse:.4f} m（map 单位）  max = {norms.max():.4f}")

    # 方程（c=列号，r=行号，r=-源Y；都用 0 起；P=[c,r,1]）
    A, B, C = coef[0, 0], coef[1, 0], coef[2, 0]   # X = A*c + B*r + C
    D, E, F = coef[0, 1], coef[1, 1], coef[2, 1]   # Y = D*c + E*r + F
    print("  仿射方程（c=列号、r=行号，从 0 起；源X=c，源Y=-r）：")
    print(f"    X = {A:.8f}·c + {B:.8f}·r + {C:,.3f}")
    print(f"    Y = {D:.8f}·c + {E:.8f}·r + {F:,.3f}")

    # 配对诊断
    if args.diagnose:
        if n <= 7:
            idx = list(range(n))
            identity = tuple(idx)

            def _plausible(coef):
                # 正射影像正常配准：列→X 为主且为正、行→Y 为主且为负，剪切远小于主尺度
                a, b = coef[0, 0], coef[1, 0]
                d, e = coef[0, 1], coef[1, 1]
                return a > 0 and e < 0 and a > abs(b) and -e > abs(d)

            cur_ok = _plausible(coef)
            best_perm, best_rmse, best_coef = None, float("inf"), None
            for perm in itertools.permutations(idx):
                cp = np.linalg.lstsq(P, dst[list(perm)], rcond=None)[0]
                if not _plausible(cp):
                    continue
                pp = P @ cp
                rr = float(np.sqrt(((pp - dst[list(perm)]) ** 2).sum(axis=1).mean()))
                if rr < best_rmse:
                    best_perm, best_rmse, best_coef = perm, rr, cp
            if not cur_ok:
                print("\n  ⚠ 当前配对的仿射方向异常（像被翻转/交叉）：正常正射影像应‘列→X 为正、行→Y 为负’。")
                if best_perm is not None:
                    print(f"    符合正常朝向的最佳配对（源点 i → CSV 第 perm[i]+1 行的地图坐标）：{list(best_perm)}，RMSE={best_rmse:.3f} m")
                    print("    最常见原因：左下/右下对调（id3↔id2）或左上/右上对调；按此顺序修正 CSV 后重跑。")
                print("    另一种可能：地图 CRS 不是投影米制（比如用了 3857 的坐标），先核对地图坐标系。")
            elif best_perm is not None and best_perm != identity and best_rmse < rmse * 0.8 - 1e-9:
                print("\n  ⚠ 配对诊断：当前配对残差偏大，换一种配对会好很多！")
                print(f"    最佳映射（源点 i → CSV 第 perm[i]+1 行的地图坐标）：{list(best_perm)}")
                print(f"    当前 RMSE={rmse:.3f} → 最佳 RMSE={best_rmse:.3f}")
                print("    请检查是否把左下/右下或左上/右上对调了；修正 CSV 的 map_x/map_y 顺序后重跑。")
            elif rmse > 50:
                print("\n  ⚠ RMSE > 50 m：不是普通目视误差，常见原因——① 控制点配对交叉；② 地图坐标与源图不是同一区域；③ 地图 CRS 不对（如用了 3857 的坐标）；④ 源 Y 符号/行列写反。")
            else:
                print(f"\n  配对诊断：未发现更优排列（当前配对即最佳；RMSE {rmse:.3f} m）")
        else:
            print("  配对诊断：控制点 > 7 个，跳过全排列（可直接看残差定位离群点）")

    # 读源栅格
    ds = gdal.Open(args.src)
    if ds is None:
        print("ERROR: 打不开源栅格:", args.src)
        return 2
    W, H = ds.RasterXSize, ds.RasterYSize
    bands = ds.RasterCount
    arr = ds.ReadAsArray()
    if arr.ndim == 2:
        arr = arr[None, :, :]
    out_nb = 1 if bands == 1 else 3
    work = arr[:out_nb].astype(np.float32)
    vmax = float(np.nanmax(work)) if np.isfinite(work).any() else 0.0
    if vmax <= 1.5:  # 0..1 归一化浮点影像
        work = work * 255.0
    print(f"\n== 源栅格: {W} x {H}, {bands} 波段, dtype {gdal.GetDataTypeName(ds.GetRasterBand(1).DataType)}, max={vmax:.3g}")

    # 逆变换：map (X,Y) → 源 (col,row)
    # [X, Y, 1]^T = M3 @ [col, row, 1]^T
    M3 = np.array(
        [
            [coef[0, 0], coef[1, 0], coef[2, 0]],
            [coef[0, 1], coef[1, 1], coef[2, 1]],
            [0.0, 0.0, 1.0],
        ]
    )
    Minv = np.linalg.inv(M3)

    # 输出网格
    if args.like:
        ref = gdal.Open(args.like)
        if ref is None:
            print("ERROR: 打不开参考栅格:", args.like)
            return 2
        rgt = ref.GetGeoTransform()
        nx, ny = ref.RasterXSize, ref.RasterYSize
        gt_out = tuple(rgt)
        wkt = ref.GetProjection()
        ref_name = args.like
        xs = rgt[0] + (np.arange(nx) + 0.5) * rgt[1] + 0.5 * rgt[2]
        ys = rgt[3] + (np.arange(ny) + 0.5) * rgt[5] + 0.5 * rgt[4]
        print(f"== 输出网格对齐参考: {ref_name} ({nx} x {ny})")
    else:
        res_m = float(args.res)
        xmin = float(dst[:, 0].min() - args.margin)
        xmax = float(dst[:, 0].max() + args.margin)
        ymin = float(dst[:, 1].min() - args.margin)
        ymax = float(dst[:, 1].max() + args.margin)
        nx = max(2, int(round((xmax - xmin) / res_m)))
        ny = max(2, int(round((ymax - ymin) / res_m)))
        gt_out = (xmin, res_m, 0.0, ymax, 0.0, -res_m)
        xs = xmin + (np.arange(nx) + 0.5) * res_m
        ys = ymax - (np.arange(ny) + 0.5) * res_m
        s = osr.SpatialReference()
        s.ImportFromEPSG(int(args.epsg))
        try:
            s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
        except Exception:  # noqa: BLE001
            pass
        wkt = s.ExportToWkt()
        print(f"== 输出网格: {nx} x {ny}, {res_m} m, EPSG:{args.epsg}, 范围 X {fmt(xmin)}..{fmt(xmax)} Y {fmt(ymin)}..{fmt(ymax)}")

    print("  重采样中（双线性）…", flush=True)
    XX, YY = np.meshgrid(xs, ys)
    CR = (np.c_[XX.ravel(), YY.ravel(), np.ones(nx * ny)] @ Minv.T)[:, :2].reshape(ny, nx, 2)
    cols = CR[:, :, 0].astype(np.float32)
    rows = CR[:, :, 1].astype(np.float32)
    inside = (cols >= 0) & (cols <= W - 1) & (rows >= 0) & (rows <= H - 1)
    print(f"  覆盖：源图内像元 {inside.mean() * 100:.1f}%，其余填 0（黑/NoData）")

    out = np.zeros((ny, nx, out_nb), dtype=np.float32)
    for b in range(out_nb):
        out[:, :, b] = map_coordinates(work[b], [rows, cols], order=1, mode="constant", cval=0.0)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    drv = gdal.GetDriverByName("GTiff")
    od = drv.Create(str(out_path), nx, ny, out_nb, gdal.GDT_Byte, options=["COMPRESS=LZW", "TILED=YES", "BIGTIFF=IF_SAFER"])
    od.SetGeoTransform(gt_out)
    od.SetProjection(wkt)
    for b in range(out_nb):
        band = od.GetRasterBand(b + 1)
        band.WriteArray(np.clip(out[:, :, b], 0, 255).astype(np.uint8))
        try:
            band.SetColorInterpretation(gdal.GCI_GrayIndex if out_nb == 1 else [gdal.GCI_RedBand, gdal.GCI_GreenBand, gdal.GCI_BlueBand][b])
        except Exception:  # noqa: BLE001
            pass
        band.SetNoDataValue(0)
    od.FlushCache()
    od = None
    print(f"\n== 已写出: {out_path}  ({out_path.stat().st_size / 1048576:.1f} MB, {nx} x {ny})")
    print(f"  用时 {time.time() - t0:.1f}s；残差 RMSE={rmse:.3f} m")

    if args.preview:
        try:
            pds = gdal.Open(str(out_path))
            gdal.Translate(args.preview, pds, format="JPEG", width=min(1400, nx), scaleParams=[[]], outputType=gdal.GDT_Byte)
            print(f"  预览: {args.preview}")
        except Exception as exc:  # noqa: BLE001
            print(f"  预览失败: {exc}")

    if rmse > 50:
        print("\n提示：RMSE 偏大时不要直接交——先看 --diagnose 的配对结论。")
        return 3
    print("\n下一步：把输出栅格拖进地图（地图 CRS 要 = 目标 4525），与 2014 投影图叠 50%/棋盘格检查对齐；报告写清‘四控制点一次多项式（仿射）最小二乘，RMSE=…’。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
