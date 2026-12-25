#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""两期影像对齐检查图：棋盘格 / 半透明叠加 / 左右分割（ArcGIS 里叠 50% 的脚本版）。

用途：2014 投影图（基准）vs 配准后的 2015 栅格 → 一眼看出道路/操场/老楼是否连续。
（新住宅楼区两期本来不同 → 那里“不连续”是真实变化，不是配准错。）

用法（ArcGIS python；GDAL + numpy + PIL 即可）：
  & 'D:\\GIS\\bin\\Python\\envs\\arcgispro-py3\\python.exe' -X utf8 scripts\\overlay_check.py ^
      --ref "<2014_Projected_CGCS2000_Zone37.tif>" --mov "<2015_Rectified_CGCS2000_Zone37.tif>" ^
      --out-prefix shots\\align --tile 70 --max-width 1600

输出（默认三种都出）：
  <prefix>_checker.jpg  棋盘格交替（边界处地物连续 = 对齐）
  <prefix>_blend.jpg    50% 半透明叠加（重影越少越准）
  <prefix>_split.jpg    左 2014 / 右 2015（中间一条分割线）
  --mode checker|blend|split 只出一种

原理：用 GDAL 把 mov 重采样到 ref 的网格/范围/CRS（不同范围也能比）；各自按有效像元 1–99% 拉伸成 8bit；
        在预览尺度上做棋盘格/叠加/分割，写 JPG。
注意：mov 必须已有正确 CRS（4525 或与 ref 相同）；未配准的 2015 原图不要拿来直接比。
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image

try:
    from osgeo import gdal, osr  # type: ignore

    gdal.UseExceptions()
except Exception as exc:  # noqa: BLE001
    print("ERROR: 需要 GDAL/osgeo；请用 ArcGIS Pro 的 python 运行。", exc)
    raise SystemExit(2)


def _to_uint8(ds: gdal.Dataset) -> tuple[np.ndarray, np.ndarray]:
    """GDAL 数据集 → RGB uint8 (H,W,3), valid mask；nodata-aware 全局 1–99% 拉伸。"""
    arr = ds.ReadAsArray()
    if arr.ndim == 2:
        arr = arr[None, :, :]
    nb = min(3, arr.shape[0])
    h, w = arr.shape[1], arr.shape[2]
    valid = np.ones((h, w), dtype=bool)
    raws = []
    for bi in range(arr.shape[0]):
        a = arr[bi].astype(np.float32)
        v = np.isfinite(a)
        nd = ds.GetRasterBand(bi + 1).GetNoDataValue()
        if nd is not None:
            v &= a != float(nd)
        if arr.dtype.kind == "f" and float(np.nanmin(a)) < -1000:
            v &= a > -1000
        valid &= v
        if bi < 3:
            raws.append(a)
    while len(raws) < 3:  # 单波段/双波段 → 复制
        raws.append(raws[-1])
    # 没有 nodata 元数据的 uint8 rectified 栅格常用 0 填边：全 0 像元视为无效（仅当占比不小且不是整图黑）
    allzero = np.ones((h, w), dtype=bool)
    for a in raws[:3]:
        allzero &= (a == 0)
    if valid.mean() > 0.99 and 0.02 < allzero.mean() < 0.98:
        valid &= ~allzero
    if not valid.any():
        raise SystemExit("栅格没有有效像元")
    vals = np.concatenate([raws[b][valid] for b in range(3)])
    lo, hi = [float(x) for x in np.percentile(vals, [1, 99])]
    if hi <= lo:
        hi = float(vals.max()) or 1.0
        lo = 0.0
    out = np.zeros((h, w, 3), dtype=np.uint8)
    for b in range(3):
        v = np.where(valid, (raws[b] - lo) / (hi - lo) * 255.0, 0.0)
        out[:, :, b] = np.clip(v, 0, 255).astype(np.uint8)
    return out, valid


def main() -> int:
    ap = argparse.ArgumentParser(description="两期影像对齐检查图（棋盘格/半透明/分割）")
    ap.add_argument("--ref", required=True, help="基准栅格（2014 投影图）")
    ap.add_argument("--mov", required=True, help="待比较栅格（配准后的 2015，需有 CRS）")
    ap.add_argument("--out-prefix", required=True, help="输出前缀（如 shots\\align）")
    ap.add_argument("--mode", choices=["all", "checker", "blend", "split"], default="all")
    ap.add_argument("--tile", type=int, default=70, help="棋盘格边长（预览像素），默认 70")
    ap.add_argument("--max-width", type=int, default=1600, help="预览图最大宽度，默认 1600")
    ap.add_argument("--blend", type=float, default=0.5, help="blend 模式：mov 权重（0–1），默认 0.5")
    args = ap.parse_args()

    ref = gdal.Open(args.ref)
    mov = gdal.Open(args.mov)
    if ref is None or mov is None:
        raise SystemExit("打不开 ref 或 mov 栅格")
    if not ref.GetProjection() or not mov.GetProjection():
        print("⚠ ref/mov 有缺 CRS 的（未投影/未配准？）；输出仅按像素对齐，不作数。")
    W, H = ref.RasterXSize, ref.RasterYSize
    gt = ref.GetGeoTransform()
    bounds = [gt[0], gt[3] + gt[5] * H, gt[0] + gt[1] * W, gt[3]]

    # 把 mov 重采样到 ref 网格（GDAL MEM）
    if mov.RasterXSize == W and mov.RasterYSize == H and all(abs(mov.GetGeoTransform()[i] - gt[i]) < 1e-9 for i in range(6)):
        mds = mov
    else:
        print(f"mov 与 ref 网格不同（{mov.RasterXSize}x{mov.RasterYSize} vs {W}x{H}）→ 用 GDAL 重采样到 ref 网格…")
        try:
            mds = gdal.Warp("", mov, format="MEM", outputBounds=bounds, width=W, height=H, dstSRS=ref.GetProjection() or None, resampleAlg="bilinear")
        except Exception as exc:  # noqa: BLE001
            raise SystemExit(f"重采样失败（mov 的 CRS 可能不对）: {exc}")

    A, va = _to_uint8(ref)
    B, vb = _to_uint8(mds)
    print(f"ref: {W}x{H} | mov: {mov.RasterXSize}x{mov.RasterYSize} | 重采样后 mov 有效 {vb.mean() * 100:.1f}%")
    print(f"预览: ref 有效 {va.mean() * 100:.1f}%")

    # 预览缩放
    scale = min(1.0, args.max_width / W)
    pw, ph = int(round(W * scale)), int(round(H * scale))
    if scale < 1.0:
        A = np.array(Image.fromarray(A).resize((pw, ph), Image.LANCZOS))
        B = np.array(Image.fromarray(B).resize((pw, ph), Image.LANCZOS))
        va = np.array(Image.fromarray((va.astype(np.uint8) * 255)).resize((pw, ph), Image.NEAREST)) > 127
        vb = np.array(Image.fromarray((vb.astype(np.uint8) * 255)).resize((pw, ph), Image.NEAREST)) > 127
    else:
        pw, ph = W, H

    prefix = Path(args.out_prefix)
    prefix.parent.mkdir(parents=True, exist_ok=True)
    wrote = []

    def save(arr, suffix):
        out = Path(str(prefix) + suffix)
        Image.fromarray(arr).save(out, quality=90)
        wrote.append(str(out))

    if args.mode in ("all", "checker"):
        yy, xx = np.mgrid[0:ph, 0:pw]
        tile = max(4, int(args.tile))
        mask = ((yy // tile + xx // tile) % 2 == 0)
        out = np.where(mask[..., None], A, B)
        # 某一边无数据（如 2014 投影后的旋转黑角）就显示另一边，避免黑块干扰判断
        use_b = (~va & vb)
        use_a = (~vb & va)
        out[use_b] = B[use_b]
        out[use_a] = A[use_a]
        save(out, "_checker.jpg")

    if args.mode in ("all", "blend"):
        w = min(1.0, max(0.0, args.blend))
        both = va & vb
        out = (A.astype(np.float32) * (1 - w) + B.astype(np.float32) * w).clip(0, 255).astype(np.uint8)
        out[~va & vb] = B[~va & vb]
        out[~vb & va] = A[~vb & va]
        save(out, "_blend.jpg")

    if args.mode in ("all", "split"):
        out = A.copy()
        mid = pw // 2
        out[:, mid:] = B[:, mid:]
        # 分割线
        out[:, max(0, mid - 1):mid + 1] = [255, 230, 120]
        save(out, "_split.jpg")

    print("已写: " + " ; ".join(wrote))
    print("\n怎么看：看 2014 已存在的道路边线、学校跑道、老楼轮廓 —— 在棋盘格边界/分割线/半透明叠加下连续 = 对齐；新住宅楼区不同是真实变化。")
    print("若整体错开：回到地理配准（控制点配对/CRS/会话）或精化 GCP（sift_refine_gcp.py）后重新配准；别在没对齐的图上数字化。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
