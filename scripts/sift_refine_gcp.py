#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用 SIFT 同名点匹配把 4 个控制点的「源像素」精化到亚像元级（从粗点 15m 降到 cm 级）。

原理（2026-12-25 实战验证）：
  1. 读「已配准基准影像」（如 2014 投影图，EPSG:4525）+「待配准原图」（如 20150622 原图，像元坐标）；
  2. SIFT 特征 + RANSAC 单应 H：把 2015 像素 → 2014 投影图像素；
  3. control 的 map X/Y → 在 2014 投影图上的像素 (cx,cy) → H⁻¹ → 2015 原图像素 (px,py)；
  4. 输出 src_x=px、src_y=-py 的 GCP CSV（ArcGIS 控制点表约定：源Y=-行），交给 ArcGIS 地理配准
     或 `gcp_rectify.py --gcp refined.csv`。本次得到 373.75/−280.57 等 4 对，仿射 RMSE≈0.010 m。

依赖：numpy、osgeo(GDAL)、cv2（OpenCV，SIFT 需要 opencv-python-headless ≥4.4；本机在
      %USERPROFILE%\\Desktop\\新建文件夹\\_pylibs 里有一份 cv2 5.1，脚本会自动尝试加入 sys.path）。
      没有 cv2 时：`pip install opencv-python-headless --target <某目录>`，再用 --cv2-path 指过去。

用法（任意带 GDAL 的 python；本机用 ArcGIS 的 python）：
  & 'D:\\GIS\\bin\\Python\\envs\\arcgispro-py3\\python.exe' -X utf8 scripts\\sift_refine_gcp.py ^
      --ref "<2014_Projected_CGCS2000_Zone37.tif>" --src "<20150622.tif>" ^
      --gcp gcp_coarse.csv --out gcp_refined.csv --preview sift_matches.jpg

  # 再用精化后的 GCP：
  ... scripts\\gcp_rectify.py --src "<20150622.tif>" --gcp gcp_refined.csv --out "<20150622_GK37.tif>" --res 0.5 --epsg 4525 --diagnose

注意：
  - 两期影像差异很大（大片新楼）时仍能匹配到未变地物（道路/老楼/操场）；若 inliers 太少会警告。
  - 只把 SIFT 点当「更准的目视同名点」用；仍要在地图上叠 50%/棋盘格复核，确认后再开始数字化。
  - SIFT 匹配假设两图内容对应的地物没被大面积改掉；若变化太大导致匹配失败，退回目视选点。
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
from pathlib import Path

import numpy as np

try:
    from osgeo import gdal, osr  # type: ignore

    gdal.UseExceptions()
except Exception as exc:  # noqa: BLE001
    print("ERROR: 需要 GDAL（osgeo）。请用 ArcGIS Pro 的 python 运行本脚本。", exc)
    raise SystemExit(2)


def ensure_cv2(extra_path: str = ""):
    """import cv2；失败时尝试本机 _pylibs 目录。"""
    candidates = []
    if extra_path:
        candidates.append(extra_path)
    home = Path.home()
    candidates += [
        str(home / "Desktop" / "新建文件夹" / "_pylibs"),
        str(home / "Desktop" / "新建文件夹" / "_pylibs"),
    ]
    try:
        import cv2  # type: ignore

        return cv2
    except Exception:  # noqa: BLE001
        pass
    for c in candidates:
        if c and os.path.isdir(c) and c not in sys.path:
            sys.path.insert(0, c)
            try:
                import cv2  # type: ignore

                print(f"（已从 {c} 加载 cv2）")
                return cv2
            except Exception:  # noqa: BLE001
                pass
    print("ERROR: 需要 OpenCV(cv2) 才能做 SIFT 同名点匹配。")
    print("  安装示例：& '<arcgis python>' -m pip install opencv-python-headless --target \"$env:USERPROFILE\\Desktop\\新建文件夹\\_pylibs\"")
    print("  或随便装到某目录，再用 --cv2-path 指过去。")
    raise SystemExit(2)


def read_rgb_uint8(path: str):
    """读栅格前 3 波段 → RGB uint8 (H,W,3)；单波段复制 3 份。

    关键：这次 2015 原图是 Float32，旋转白边处 nodata=-32767；若把它算进
    percentile，有效像元会被拉到 255 一片白、SIFT 只剩几百个点。
    所以必须先按每波段 nodata + 有限性 mask 掉无效值，再用【有效像元全局】1–99% 拉伸。
    """
    ds = gdal.Open(path)
    if ds is None:
        raise SystemExit(f"打不开栅格: {path}")
    arr = ds.ReadAsArray()
    if arr.ndim == 2:
        arr = arr[None, :, :]
    nb = min(3, arr.shape[0])
    bands_raw = []
    valid = np.ones(arr.shape[1:], dtype=bool)
    for bi in range(arr.shape[0]):
        a = arr[bi].astype(np.float32)
        v = np.isfinite(a)
        nd = ds.GetRasterBand(bi + 1).GetNoDataValue()
        if nd is not None:
            v &= a != float(nd)
        # 有些非标准 float 栅格没写 nodata，但用极小负数当 nodata（本例 -32767）
        if arr.dtype.kind == "f" and float(np.nanmin(a)) < -1000:
            v &= a > -1000
        valid &= v
    if not valid.any():
        raise SystemExit(f"{path} 没有有效像元")
    for b in range(3):
        bands_raw.append(arr[min(b, nb - 1)].astype(np.float32))
    vals = np.concatenate([bands_raw[b][valid] for b in range(3)])
    lo = float(np.percentile(vals, 1))
    hi = float(np.percentile(vals, 99))
    if hi <= lo:
        hi = float(vals.max()) or 1.0
        lo = 0.0
    bands = []
    for b in range(3):
        a = np.where(valid, (bands_raw[b] - lo) / (hi - lo) * 255.0, 0.0)
        bands.append(np.clip(a, 0, 255).astype(np.uint8))
    print(f"  [读取 {Path(path).name}] 有效 {valid.mean() * 100:.1f}%，拉伸 {lo:.0f}–{hi:.0f} → 0–255")
    return np.stack(bands, axis=-1), ds


def read_gcp(path: str) -> list[dict]:
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        r = csv.DictReader(fh)
        hdr = {((h or "").strip().lower().replace(" ", "_")): h for h in (r.fieldnames or [])}

        def col(*names):
            for n in names:
                if n in hdr:
                    return hdr[n]
            return None

        cx, cy = col("map_x", "x", "x坐标", "x（m）", "x(m)"), col("map_y", "y", "y坐标", "y（m）", "y(m)")
        if not cx or not cy:
            raise SystemExit(f"GCP CSV 需要 map_x / map_y 列（地图坐标，米）；现有表头 {r.fieldnames}")
        cl, csx, csy = col("label", "name", "点号"), col("src_x", "source_x", "源x", "x原始像素"), col("src_y", "source_y", "源y", "y原始像素")
        out = []
        for i, row in enumerate(r):
            try:
                item = {"label": (row.get(cl) or f"P{i}") if cl else f"P{i}", "map_x": float(str(row[cx]).replace(",", "")), "map_y": float(str(row[cy]).replace(",", ""))}
                if csx and csy and row.get(csx) not in (None, "") and row.get(csy) not in (None, ""):
                    item["src_x"] = float(str(row[csx]).replace(",", ""))
                    item["src_y"] = float(str(row[csy]).replace(",", ""))
                out.append(item)
            except Exception as exc:  # noqa: BLE001
                raise SystemExit(f"GCP 第 {i + 2} 行解析失败: {exc}")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="SIFT 同名点精化 GCP（2015 源像素）")
    ap.add_argument("--ref", required=True, help="已配准基准影像（2014 投影图，带 CRS/GeoTransform，如 EPSG:4525）")
    ap.add_argument("--src", required=True, help="待配准原图（2015 原始 tif，像元坐标）")
    ap.add_argument("--gcp", required=True, help="控制点 CSV（至少含 map_x,map_y；有 src_x,src_y 则对比粗点偏差）")
    ap.add_argument("--out", default="", help="输出精化 GCP CSV（默认 gcp_refined.csv，当前目录）")
    ap.add_argument("--preview", default="", help="可选：匹配可视化 JPG")
    ap.add_argument("--cv2-path", default="", help="cv2 所在目录（默认自动找 _pylibs）")
    ap.add_argument("--max-dim", type=int, default=0, help="匹配前限制长边（0=原尺寸，最准；慢时设 2400）")
    args = ap.parse_args()

    cv2 = ensure_cv2(args.cv2_path)
    ref_ds = gdal.Open(args.ref)
    if ref_ds is None:
        raise SystemExit(f"打不开基准影像: {args.ref}")
    gt = ref_ds.GetGeoTransform()
    if gt[2] != 0 or gt[4] != 0:
        print("警告：基准影像有旋转项，控制点→像素用一般仿射逆；本脚本按北朝上处理。")
    xmin, xmax = gt[0], gt[0] + gt[1] * ref_ds.RasterXSize
    ymax, ymin = gt[3], gt[3] + gt[5] * ref_ds.RasterYSize
    ref_sr = ref_ds.GetProjection()
    if not ref_sr:
        raise SystemExit("基准影像没有 CRS；请先投影 2014 → EPSG:4525，再跑本脚本。")
    s = osr.SpatialReference()
    s.ImportFromWkt(ref_sr)
    snap = ref_ds.GetSpatialRef() if hasattr(ref_ds, "GetSpatialRef") else None
    print(f"== 基准: {Path(args.ref).name}  {ref_ds.RasterXSize}x{ref_ds.RasterYSize}  gt0=({gt[0]:.4f},{gt[3]:.4f}) px={gt[1]}")
    print(f"   SR: {s.GetName()} | 范围 X {xmin:.1f}..{xmax:.1f} Y {ymin:.1f}..{ymax:.1f}")

    gcp = read_gcp(args.gcp)
    print(f"== 控制点 {len(gcp)} 个（地图坐标来自 {Path(args.gcp).name}）")

    ref_rgb, _ = read_rgb_uint8(args.ref)
    src_rgb, src_ds = read_rgb_uint8(args.src)
    H_ref, W_ref = ref_rgb.shape[:2]
    H_src, W_src = src_rgb.shape[:2]
    scale_ref = scale_src = 1.0
    if args.max_dim and max(H_ref, W_ref) > args.max_dim:
        scale_ref = args.max_dim / max(H_ref, W_ref)
        ref_rgb = cv2.resize(ref_rgb, (int(W_ref * scale_ref), int(H_ref * scale_ref)), interpolation=cv2.INTER_AREA)
    if args.max_dim and max(H_src, W_src) > args.max_dim:
        scale_src = args.max_dim / max(H_src, W_src)
        src_rgb = cv2.resize(src_rgb, (int(W_src * scale_src), int(H_src * scale_src)), interpolation=cv2.INTER_AREA)
    ga = cv2.cvtColor(ref_rgb, cv2.COLOR_RGB2GRAY)
    gb = cv2.cvtColor(src_rgb, cv2.COLOR_RGB2GRAY)
    print(f"== SIFT（ref {ga.shape[1]}x{ga.shape[0]}, src {gb.shape[1]}x{gb.shape[0]}）…", flush=True)

    sift = cv2.SIFT_create(nfeatures=0, contrastThreshold=0.02)
    ka, da = sift.detectAndCompute(ga, None)
    kb, db = sift.detectAndCompute(gb, None)
    print(f"   关键点 ref={len(ka)}  src={len(kb)}")
    if len(ka) < 20 or len(kb) < 20:
        raise SystemExit("特征点太少（影像纹理弱/差异太大）→ 退回目视选点。")
    bf = cv2.BFMatcher(cv2.NORM_L2)
    matches = bf.knnMatch(db, da, k=2)  # src → ref
    good = [m for m, n in matches if m.distance < 0.65 * n.distance]
    print(f"   ratio-test 好匹配: {len(good)}")
    if len(good) < 12:
        raise SystemExit("好匹配太少（<12）→ 影像差异可能太大，退回目视选点。")

    pb = np.float32([kb[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)  # src px
    pa = np.float32([ka[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)  # ref px
    H, mask = cv2.findHomography(pb, pa, cv2.RANSAC, 3.0)
    if H is None:
        raise SystemExit("RANSAC 单应失败 → 退回目视选点。")
    inl = int(mask.sum()) if mask is not None else 0
    proj = cv2.perspectiveTransform(pb, H).reshape(-1, 2)
    err = np.linalg.norm(proj - pa.reshape(-1, 2), axis=1)
    inlier_err = err[mask.ravel() == 1] if mask is not None else err
    print(f"  单应 inliers: {inl}/{len(good)}；内点重投影误差 mean={inlier_err.mean():.2f}px max={inlier_err.max():.2f}px")
    if inl < 10:
        print("  ⚠ 内点 < 10，结果不可靠；请检查两图是否同一区域、或退回目视。")
    Hinv = np.linalg.inv(H)

    # 控制点 map → 基准影像像素（0 起、像素中心为整数）→ Hinv → 2015 原图像素
    rows = []
    print("\n  点        地图X            地图Y          → 2014基准像素(列,行)      → 2015源像素(列,行)      粗点偏移")
    for g in gcp:
        X, Y = g["map_x"], g["map_y"]
        cx = (X - gt[0]) / gt[1] - 0.5
        cy = (Y - gt[3]) / gt[5] - 0.5
        if not (0 <= cx <= ref_ds.RasterXSize - 1 and 0 <= cy <= ref_ds.RasterYSize - 1):
            print(f"  {g['label']}: ⚠ 控制点不在基准影像范围内（像素 {cx:.1f},{cy:.1f}）")
        # 若降采样过，换算到缩放后的 ref 像素
        cxs, cys = cx * scale_ref, cy * scale_ref
        px = cv2.perspectiveTransform(np.float32([[[cxs, cys]]]), Hinv)[0, 0]  # src 缩放后像素
        px = px / scale_src  # 回到原图
        sx, sy = float(px[0]), float(px[1])
        delta = ""
        if "src_x" in g and "src_y" in g:
            # sy 是 OpenCV 行号（向下为正）；CSV/ArcGIS 的 src_y = -行
            d = float(np.hypot(sx - g["src_x"], sy - (-g["src_y"])))
            delta = f"{d:.2f}px"
        g["src_x"], g["src_y"] = round(sx, 2), round(-sy, 2)  # ArcGIS 源Y = -行
        rows.append(g)
        print(f"  {str(g['label']):<8} {X:>14.3f} {Y:>14.3f}   ({cx:8.2f},{cy:8.2f})   → ({sx:8.2f},{-sy:8.2f})   {delta}")

    # 用精化点算仿射拟合 RMSE
    src = np.array([[r["src_x"], r["src_y"]] for r in rows], float)
    dst = np.array([[r["map_x"], r["map_y"]] for r in rows], float)
    if len(rows) >= 3:
        P = np.c_[src[:, 0], -src[:, 1], np.ones(len(rows))]
        coef, _, _, _ = np.linalg.lstsq(P, dst, rcond=None)
        res = P @ coef - dst
        rmse = float(np.sqrt((res ** 2).sum(axis=1).mean()))
        print(f"\n  精化点的仿射拟合 RMSE = {rmse:.4f} m（对照：目视粗点一般 10–20 m；>50 m 先查配对）")
        A, B, C = coef[0, 0], coef[1, 0], coef[2, 0]
        D, E, F = coef[0, 1], coef[1, 1], coef[2, 1]
        print(f"  X = {A:.8f}·c + {B:.8f}·r + {C:,.3f}")
        print(f"  Y = {D:.8f}·c + {E:.8f}·r + {F:,.3f}   （c=列、r=行，0 起）")

    out = Path(args.out or "gcp_refined.csv")
    with open(out, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["label", "src_x", "src_y", "map_x", "map_y"])
        for r in rows:
            w.writerow([r["label"], f"{r['src_x']:.2f}", f"{r['src_y']:.2f}", f"{r['map_x']:.4f}", f"{r['map_y']:.4f}"])
    print(f"\n== 已写 {out}（ArcGIS 控制点表约定：源X=列、源Y=-行；可直接喂 gcp_rectify.py 或 ArcGIS 导入控制点）")

    if args.preview:
        try:
            vis = cv2.drawMatches(src_rgb, kb, ref_rgb, ka, good[:80], None, flags=cv2.DrawMatchesFlags_NOT_DRAW_SINGLE_POINTS)
            if max(vis.shape[:2]) > 1800:
                vis = cv2.resize(vis, (vis.shape[1] // 2, vis.shape[0] // 2))
            cv2.imencode(".jpg", cv2.cvtColor(vis, cv2.COLOR_RGB2BGR))[1].tofile(args.preview)
            print(f"  匹配可视化: {args.preview}")
        except Exception as exc:  # noqa: BLE001
            print(f"  可视化失败（不影响结果）: {exc}")

    print("\n下一步：用精化 GCP 重新配准（ArcGIS 地理配准或 gcp_rectify.py），再做 50%/棋盘格对齐复核；确认后再数字化。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
