#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GIS 数据 / 工程快查（用 ArcGIS 的 python 运行，需要 arcpy；预览图用 GDAL）。

用法（本机）：
  & 'D:\\GIS\\bin\\Python\\envs\\arcgispro-py3\\python.exe' -X utf8 scripts\\inspect_data.py --data "<Data目录>"
  & 'D:\\GIS\\bin\\Python\\envs\\arcgispro-py3\\python.exe' -X utf8 scripts\\inspect_data.py --project "<...\\MyProject13.aprx>"
  & 'D:\\GIS\\bin\\Python\\envs\\arcgispro-py3\\python.exe' -X utf8 scripts\\inspect_data.py --data "<Data>" --preview-dir shots\\preview

能查：
  - 栅格：波段/尺寸/CRS/范围/像元/仿射参数（GDAL + arcpy 交叉验证），可导出 JPG 预览；
  - 矢量：几何类型/CRS/范围/字段/数量/前 N 条记录（点给 XY，线面给长度/面积）；
  - gdb：要素数据集、要素类、网络数据集、字段、计数；
  - 工程（--project）：每个地图的坐标系（常见坑：默认 3857）、图层与数据源（只读，ArcGIS Pro 开着也能查）。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path

try:
    import arcpy  # type: ignore
except Exception as exc:  # noqa: BLE001
    print("ERROR: 这个脚本要用 ArcGIS Pro 的 python 运行（需要 arcpy）。")
    print("  本机: D:\\GIS\\bin\\Python\\envs\\arcgispro-py3\\python.exe -X utf8 inspect_data.py ...")
    print("  先跑 probe_env.py 找路径。原始错误:", exc)
    raise SystemExit(2)

RESULT: dict = {"rasters": [], "vectors": [], "gdb": [], "project": []}
PREVIEW_DIR: Path | None = None


def fmt(v, nd: int = 4) -> str:
    if isinstance(v, float):
        if abs(v) >= 1e7:
            return f"{v:,.3f}"
        if v != 0 and abs(v) < 10 ** (-nd):
            return f"{v:.6g}"
        return f"{v:.{nd}f}"
    return str(v)


def _gdal_raster(path: str):
    """返回 (info dict 或 None, gdal dataset 或 None)。"""
    try:
        from osgeo import gdal, osr  # type: ignore

        gdal.UseExceptions()
        ds = gdal.Open(path)
        if ds is None:
            return None, None
        gt = ds.GetGeoTransform()
        w, h = ds.RasterXSize, ds.RasterYSize
        wkt = ds.GetProjection() or ""
        name, code = "Unknown", None
        if wkt:
            try:
                s = osr.SpatialReference()
                s.ImportFromWkt(wkt)
                name = s.GetName() or "Unknown"
                try:
                    code = s.GetAuthorityCode(None)
                except Exception:  # noqa: BLE001
                    code = None
            except Exception:  # noqa: BLE001
                pass
        xmin, xmax = gt[0], gt[0] + gt[1] * w
        ymax, ymin = gt[3], gt[3] + gt[5] * h
        return {
            "gdal_crs_name": name,
            "gdal_crs_code": code,
            "geotransform": [round(float(v), 12) for v in gt],
            "extent": [xmin, ymin, xmax, ymax],
            "width": w,
            "height": h,
            "bands": ds.RasterCount,
            "dtype": gdal.GetDataTypeName(ds.GetRasterBand(1).DataType),
        }, ds
    except Exception as exc:  # noqa: BLE001
        return {"gdal_error": f"{type(exc).__name__}: {exc}"}, None


def describe_raster(path: str) -> dict:
    p = Path(path)
    info: dict = {"kind": "raster", "name": p.name, "path": str(p), "size_mb": round(p.stat().st_size / 1048576, 2)}
    ginfo, ds = _gdal_raster(str(p))
    if ginfo:
        info.update({k: v for k, v in ginfo.items() if k != "geotransform"})
    # arcpy 规范名 / 范围 / 像元
    try:
        d = arcpy.Describe(str(p))
        sr = d.spatialReference
        info["arcgis_crs_name"] = sr.name
        info["arcgis_crs_code"] = sr.factoryCode
        info["arcgis_extent"] = [round(d.extent.XMin, 6), round(d.extent.YMin, 6), round(d.extent.XMax, 6), round(d.extent.YMax, 6)]
        try:
            r = arcpy.Raster(str(p))
            info["arcpy_cell"] = [float(r.meanCellWidth), float(r.meanCellHeight)]
        except Exception:  # noqa: BLE001
            pass
    except Exception as exc:  # noqa: BLE001
        info["arcpy_error"] = f"{type(exc).__name__}: {exc}"
    print(f"\n[栅格] {p.name}")
    print(f"  size: {info.get('width')} x {info.get('height')}, bands {info.get('bands')}, dtype {info.get('dtype')}, {info['size_mb']} MB")
    print(f"  CRS (ArcGIS): {info.get('arcgis_crs_name', '?')} | factoryCode {info.get('arcgis_crs_code', '?')} ; CRS (GDAL): {info.get('gdal_crs_name', '?')} {info.get('gdal_crs_code') or ''}")
    ae = info.get("arcgis_extent")
    ge = info.get("extent")
    if ae:
        print(f"  extent (ArcGIS): X {fmt(ae[0])} .. {fmt(ae[2])} ; Y {fmt(ae[1])} .. {fmt(ae[3])}")
    elif ge:
        print(f"  extent (GDAL):   X {fmt(ge[0])} .. {fmt(ge[2])} ; Y {fmt(ge[1])} .. {fmt(ge[3])}")
    if info.get("geotransform"):
        gt = info["geotransform"]
        print(f"  geotransform: origin=({fmt(gt[0])}, {fmt(gt[3])}), pixel=({fmt(gt[1], 8)}, {fmt(gt[5], 8)})")
    if info.get("arcpy_cell"):
        c = info["arcpy_cell"]
        print(f"  cell: {fmt(c[0], 8)} x {fmt(c[1], 8)} (arcpy)")
    crs_guess = str(info.get("arcgis_crs_name") or info.get("gdal_crs_name") or "Unknown").strip()
    if crs_guess.lower() in ("unknown", "unknown", ""):
        print("  !! CRS = Unknown：像元坐标不是地图坐标，别直接叠加；先地理配准/定义投影。")
    a_name = str(info.get("arcgis_crs_name") or "").strip()
    g_name = str(info.get("gdal_crs_name") or "").strip()

    def _norm_crs(n: str) -> str:
        n = n.strip().lower().replace(" ", "_").replace("-", "_")
        for pre in ("gcs_", "pcs_", "wgs_1984_"):
            if n.startswith(pre):
                n = n[len(pre):]
        return n

    if a_name and g_name and a_name.lower() != "unknown" and g_name.lower() != "unknown" and _norm_crs(a_name) != _norm_crs(g_name):
        print("  !! ArcGIS 与 GDAL 读到的 CRS 不一致（常见：后加的 .aux.xml 定义了投影，但 TIFF 本体没有）。以 ArcGIS 为准，但注意核对坐标范围是否真的是米。")
    # 伪投影识别：声称是投影坐标系，但范围仍像 0..宽 / -高..0 的像元坐标
    try:
        ext = info.get("arcgis_extent") or info.get("extent")
        code = info.get("arcgis_crs_code") or 0
        code = int(code or 0)
        w, h = int(info.get("width") or 0), int(info.get("height") or 0)
        if ext and w and h and code not in (0, 4326, 4490, 4610) and code != 0:
            xmin, ymin, xmax, ymax = ext
            if xmin >= -1.5 and ymin >= -(h + 1.5) and xmax <= w + 1.5 and ymax <= 1.5:
                print("  !! 范围仍是像元坐标（0..宽 / -高..0）：只是‘定义了投影’或带了旧 aux.xml，并没有真正配准/投影；必须 Georeference/Project Raster 产出新栅格。")
    except Exception:  # noqa: BLE001
        pass
    # 预览
    if PREVIEW_DIR is not None and ds is not None:
        try:
            PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
            out = PREVIEW_DIR / (p.stem + ".jpg")
            from osgeo import gdal  # type: ignore

            gdal.Translate(str(out), ds, format="JPEG", width=min(1400, info.get("width") or 1200), scaleParams=[[]], outputType=gdal.GDT_Byte)
            info["preview"] = str(out)
            print(f"  预览: {out}")
        except Exception as exc:  # noqa: BLE001
            print(f"  预览失败: {type(exc).__name__}: {exc}")
    RESULT["rasters"].append(info)
    return info


def describe_network(nd_path: str) -> dict:
    out: dict = {"kind": "network_dataset", "name": os.path.basename(nd_path), "path": nd_path}
    print(f"    [网络数据集] {out['name']}")
    try:
        d = arcpy.Describe(nd_path)
        for a in getattr(d, "attributes", []) or []:
            nm = getattr(a, "name", "?")
            info = {"name": nm, "usage": getattr(a, "usageType", ""), "units": getattr(a, "units", ""), "dataType": getattr(a, "dataType", "")}
            out.setdefault("attributes", []).append(info)
            print(f"      属性 {nm}: usage={info['usage']}, units={info['units']}, type={info['dataType']}")
        for e in getattr(d, "edgeSources", []) or []:
            out.setdefault("edge_sources", []).append(getattr(e, "name", "?"))
            print(f"      边源: {getattr(e, 'name', '?')}")
        for j in getattr(d, "junctionSources", []) or []:
            out.setdefault("junction_sources", []).append(getattr(j, "name", "?"))
    except Exception as exc:  # noqa: BLE001
        out["error"] = f"{type(exc).__name__}: {exc}"
        print(f"      描述失败: {exc}")
    return out


def describe_vector(fc: str, label: str | None = None) -> dict:
    name = os.path.basename(fc)
    print(f"\n[图层] {label or name}")
    info: dict = {"kind": "vector", "name": name, "path": fc}
    try:
        d = arcpy.Describe(fc)
        sr = d.spatialReference
        info.update(
            {
                "geometry": d.shapeType,
                "crs": sr.name,
                "crs_code": sr.factoryCode,
                "extent": [round(d.extent.XMin, 3), round(d.extent.YMin, 3), round(d.extent.XMax, 3), round(d.extent.YMax, 3)],
            }
        )
        print(f"  几何: {d.shapeType} | CRS: {sr.name} ({sr.factoryCode}) | extent: X {fmt(d.extent.XMin)} .. {fmt(d.extent.XMax)} ; Y {fmt(d.extent.YMin)} .. {fmt(d.extent.YMax)}")
        fields = [(f.name, f.type, f.length) for f in arcpy.ListFields(fc) if f.type not in ("OID", "Geometry", "GlobalID")]
        info["fields"] = [{"name": n, "type": t, "length": l} for n, t, l in fields]
        print("  字段: " + ", ".join(f"{n}({t}{'' if t not in ('String',) else str(l)})" for n, t, l in fields))
        count = int(arcpy.GetCount_management(fc).getOutput(0))
        info["count"] = count
        print(f"  要素数: {count}")
        attr_names = [n for n, t, _ in fields if n.lower() not in ("shape_length", "shape_area", "shape_leng", "shape_area")]
        sample_attr = attr_names[:8]
        rows = []
        if d.shapeType == "Point":
            with arcpy.da.SearchCursor(fc, ["OID@", "SHAPE@XY"] + sample_attr) as cur:
                for i, row in enumerate(cur):
                    if i >= 12:
                        break
                    x, y = row[1]
                    item = {"oid": row[0], "x": round(x, 4), "y": round(y, 4), **{n: row[2 + j] for j, n in enumerate(sample_attr)}}
                    rows.append(item)
                    print(f"    OID {row[0]}: X={fmt(x)} Y={fmt(y)} " + " ".join(f"{n}={row[2 + j]!r}" for j, n in enumerate(sample_attr)))
        else:
            tot_len, tot_area = 0.0, 0.0
            with arcpy.da.SearchCursor(fc, ["OID@", "SHAPE@"] + sample_attr) as cur:
                for i, row in enumerate(cur):
                    geom = row[1]
                    ln = float(getattr(geom, "length", 0) or 0) if geom else 0.0
                    ar = float(getattr(geom, "area", 0) or 0) if geom else 0.0
                    tot_len += ln
                    tot_area += ar
                    if i < 10:
                        item = {"oid": row[0], "length": round(ln, 3), "area": round(ar, 3), **{n: row[2 + j] for j, n in enumerate(sample_attr)}}
                        rows.append(item)
                        print(f"    OID {row[0]}: len={fmt(ln)} area={fmt(ar)} " + " ".join(f"{n}={row[2 + j]!r}" for j, n in enumerate(sample_attr)))
                if count > 10:
                    print(f"    …（其余 {count - 10} 条略）")
            info["total_length"] = round(tot_len, 3)
            info["total_area"] = round(tot_area, 3)
            if d.shapeType == "Polygon":
                print(f"  总面积: {fmt(tot_area)} (m² 若 CRS 为米制)")
            else:
                print(f"  总长度: {fmt(tot_len)} (m 若 CRS 为米制)")
            # 类别计数
            for f in fields:
                if f[0].lower() in ("type", "类别"):
                    with arcpy.da.SearchCursor(fc, [f[0]]) as cur:
                        c = Counter(str(r[0]) for r in cur)
                    info["types"] = dict(c)
                    print(f"  {f[0]} 计数: " + ", ".join(f"{k}×{v}" for k, v in c.items()))
        info["sample"] = rows
    except Exception as exc:  # noqa: BLE001
        info["error"] = f"{type(exc).__name__}: {exc}"
        print(f"  读取失败: {exc}")
    RESULT["vectors"].append(info)
    return info


def describe_gdb(gdb: str) -> None:
    gdb = str(gdb)
    print(f"\n===== 地理数据库: {gdb} =====")
    entry: dict = {"path": gdb, "name": os.path.basename(gdb), "feature_classes": [], "datasets": []}
    old = arcpy.env.workspace
    arcpy.env.workspace = gdb
    try:
        root_fcs = list(arcpy.ListFeatureClasses() or [])
        print(f"根目录要素类: {root_fcs}")
        for fc in root_fcs:
            describe_vector(os.path.join(gdb, fc), f"{fc}  (gdb 根)")
            entry["feature_classes"].append(fc)
        for ds in list(arcpy.ListDatasets("*", "") or []):
            ds_path = os.path.join(gdb, ds)
            dd = arcpy.Describe(ds_path)
            try:
                ds_sr = dd.spatialReference.name
                ds_code = dd.spatialReference.factoryCode
            except Exception:  # noqa: BLE001
                ds_sr, ds_code = "?", "?"
            print(f"\n-- 要素数据集 {ds} | CRS: {ds_sr} ({ds_code})")
            ds_entry = {"name": ds, "crs": ds_sr, "crs_code": ds_code, "children": []}
            for child in getattr(dd, "children", []) or []:
                ctype = getattr(child, "dataType", "")
                cname = getattr(child, "name", "?")
                ds_entry["children"].append({"name": cname, "dataType": ctype})
                cpath = os.path.join(ds_path, cname)
                if ctype in ("FeatureClass", "Shapefile"):
                    describe_vector(cpath, f"{ds}/{cname}")
                elif ctype == "NetworkDataset":
                    nd = describe_network(cpath)
                    ds_entry.setdefault("networks", []).append(nd)
                    RESULT.setdefault("networks", []).append(nd)
                else:
                    print(f"    [{ctype}] {cname}")
            entry["datasets"].append(ds_entry)
    finally:
        arcpy.env.workspace = old
    RESULT["gdb"].append(entry)


def describe_project(aprx_path: str) -> None:
    print(f"\n===== ArcGIS Pro 工程（只读）: {aprx_path} =====")
    try:
        ap = arcpy.mp.ArcGISProject(aprx_path)
    except Exception as exc:  # noqa: BLE001
        print(f"打开工程失败: {type(exc).__name__}: {exc}")
        return
    entry: dict = {"path": aprx_path, "maps": []}
    for m in ap.listMaps():
        sr = m.spatialReference
        print(f"\n[地图] {m.name} | CRS: {sr.name} ({sr.factoryCode})")
        if sr.factoryCode == 3857 or "Web_Mercator" in sr.name:
            print("  !! 这是 Web Mercator（3857）。做地理配准/量算前先改成目标坐标系（如 CGCS2000 3° GK Zone 37 / 4525）！")
        m_entry = {"name": m.name, "crs": sr.name, "crs_code": sr.factoryCode, "layers": []}
        for l in m.listLayers():
            kind = "raster" if l.isRasterLayer else ("group" if l.isGroupLayer else ("feature" if l.isFeatureLayer else "other"))
            try:
                ds = l.dataSource or ""
            except Exception:  # noqa: BLE001
                ds = ""
            vis = ""
            try:
                vis = "visible" if l.visible else "hidden"
            except Exception:  # noqa: BLE001
                pass
            print(f"  - [{kind}] {l.name}  ({vis})")
            if ds:
                print(f"      {ds}")
            m_entry["layers"].append({"name": l.name, "kind": kind, "visible": vis, "dataSource": ds})
            if kind == "raster" and ds and not ds.startswith("http") and os.path.exists(ds):
                try:
                    rd = arcpy.Describe(ds)
                    rname, rcode = rd.spatialReference.name, rd.spatialReference.factoryCode
                    print(f"      CRS: {rname} ({rcode})")
                    m_entry["layers"][-1]["crs"] = f"{rname} ({rcode})"
                except Exception:  # noqa: BLE001
                    pass
        entry["maps"].append(m_entry)
    RESULT["project"].append(entry)


def main() -> int:
    global PREVIEW_DIR
    ap = argparse.ArgumentParser(description="GIS 数据 / 工程只读快查（arcpy + GDAL）")
    ap.add_argument("paths", nargs="*", help="栅格/矢量/gdb 文件或目录")
    ap.add_argument("--data", action="append", default=[], help="数据目录（可多次）；自动扫描其中 .tif/.shp/.gdb")
    ap.add_argument("--project", action="append", default=[], help=".aprx 工程路径（只读）")
    ap.add_argument("--preview-dir", default="", help="为栅格导出 JPG 预览到该目录")
    ap.add_argument("--json", default="", help="把结果写到 JSON 文件")
    args = ap.parse_args()
    if args.preview_dir:
        PREVIEW_DIR = Path(args.preview_dir)

    targets: list[Path] = [Path(p) for p in args.paths]
    for d in args.data:
        dd = Path(d)
        if dd.is_dir():
            if dd.name.lower().endswith(".gdb"):
                targets.append(dd)
                continue
            for e in sorted(dd.iterdir()):
                low = e.name.lower()
                if e.is_dir() and low.endswith(".gdb"):
                    targets.append(e)
                elif e.is_file() and low.endswith((".tif", ".tiff", ".img", ".shp")):
                    targets.append(e)

    if not targets and not args.project:
        ap.print_help()
        return 0

    seen: set[str] = set()
    for t in targets:
        key = str(t.resolve()).lower()
        if key in seen:
            continue
        seen.add(key)
        print(f"\n===== {t} =====")
        low = t.name.lower()
        if t.is_dir() and low.endswith(".gdb"):
            describe_gdb(str(t))
        elif t.is_file() and low.endswith((".tif", ".tiff", ".img")):
            describe_raster(str(t))
        elif t.is_file() and low.endswith(".shp"):
            describe_vector(str(t), t.name)
        else:
            print("  （跳过：不认识的类型）")
    for p in args.project:
        describe_project(p)

    if args.json:
        Path(args.json).write_text(json.dumps(RESULT, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        print(f"\n（JSON 已写 {args.json}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
