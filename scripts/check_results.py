#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""核对 GIS 实践考试 landuse.gdb 成果（arcpy；只读，不修改任何数据）。

用法：
  & 'D:\\GIS\\bin\\Python\\envs\\arcgispro-py3\\python.exe' -X utf8 scripts\\check_results.py --gdb "<...\\landuse.gdb>" [--json out.json]

检查内容（对应 2026-12-25 真题）：
  - 5 个必采图层是否存在、CRS 是否 EPSG:4525、几何类型、字段 ID/Type、ID 是否 0..n-1、数量与 Type 分类；
  - 面积/长度汇总；道路中心线 SPEED/LENGTH_M/MINUTES 与 t=L/240 是否一致；
  - 道路中心线端点是否共点（连通分量）——网络分析能否跑通的关键；
  - 网络数据集属性（是否 Minutes 成本、边源）、Travel Mode 证据；
  - 路径结果：最短路径长度/时间、经过路段、NA 结果、站点捕捉状态；
输出 PASS / WARN / FAIL 汇总；有 FAIL 时退出码 1。
"""

from __future__ import annotations

import argparse
import heapq
import json
import os
import re
import sys
from collections import Counter

try:
    import arcpy  # type: ignore
except Exception as exc:  # noqa: BLE001
    print("ERROR: 需要用 ArcGIS Pro 的 python 运行（需要 arcpy）。")
    print("  本机: D:\\GIS\\bin\\Python\\envs\\arcgispro-py3\\python.exe -X utf8 check_results.py --gdb ...")
    print("  原始错误:", exc)
    raise SystemExit(2)

RESULTS: list[dict] = []
FAILS: list[str] = []
WARNS: list[str] = []


def ok(msg: str) -> None:
    RESULTS.append({"level": "PASS", "msg": msg})
    print(f"  [PASS] {msg}")


def warn(msg: str) -> None:
    WARNS.append(msg)
    RESULTS.append({"level": "WARN", "msg": msg})
    print(f"  [WARN] {msg}")


def fail(msg: str) -> None:
    FAILS.append(msg)
    RESULTS.append({"level": "FAIL", "msg": msg})
    print(f"  [FAIL] {msg}")


def norm_name(n: str) -> str:
    """去掉表 1 名称后的用时数字/撇号/下划线：建筑物5' → 建筑物。"""
    return re.sub(r"[0-9′'’_\s]+$", "", str(n)).strip()


def get_fc_fields(path: str) -> list[str]:
    return [f.name for f in arcpy.ListFields(path)]


def find_field(fields: list[str], *cands: str) -> str | None:
    low = {f.lower(): f for f in fields}
    for c in cands:
        if c.lower() in low:
            return low[c.lower()]
    return None


class DSU:
    def __init__(self) -> None:
        self.p: dict = {}

    def find(self, x):
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[ra] = rb


SPEC = {
    "建筑物": {
        "geom": "Polygon",
        "count": 3,
        "required": ["ID", "Type"],
        "types": {"现有住宅楼": 2, "在建住宅楼": 1},
    },
    "闲置荒地": {"geom": "Polygon", "count": 2, "required": ["ID"]},
    "自然水体": {"geom": "Polygon", "count": 4, "required": ["ID", "Type"], "types": {"河道": 2, "水塘": 2}},
    "道路双边线": {"geom": "Polyline", "count": 4, "required": ["ID", "Type"]},
    "道路中心线": {"geom": "Polyline", "count": None, "required": ["ID"]},
}


def collect(gdb: str):
    old = arcpy.env.workspace
    arcpy.env.workspace = gdb
    layers: dict[str, str] = {}
    networks: dict[str, str] = {}
    try:
        for fc in list(arcpy.ListFeatureClasses() or []):
            layers[fc] = os.path.join(gdb, fc)
        for ds in list(arcpy.ListDatasets("*", "") or []):
            dsp = os.path.join(gdb, ds)
            dd = arcpy.Describe(dsp)
            for ch in getattr(dd, "children", []) or []:
                dt = getattr(ch, "dataType", "")
                nm = getattr(ch, "name", "?")
                if dt in ("FeatureClass", "Shapefile"):
                    layers.setdefault(nm, os.path.join(dsp, nm))
                elif dt == "NetworkDataset":
                    networks[nm] = os.path.join(dsp, nm)
    finally:
        arcpy.env.workspace = old
    return layers, networks


def main() -> int:
    ap = argparse.ArgumentParser(description="核对 landuse.gdb 成果（只读）")
    ap.add_argument("--gdb", required=True)
    ap.add_argument("--json", default="")
    args = ap.parse_args()
    gdb = args.gdb
    if not os.path.exists(gdb):
        print(f"找不到 gdb: {gdb}")
        return 2
    print(f"== 核对 {gdb}")
    layers, networks = collect(gdb)
    print("图层: " + ", ".join(sorted(layers)))
    print("网络数据集: " + (", ".join(sorted(networks)) or "（无）"))

    found: dict[str, tuple[str, str]] = {}
    for prefix in SPEC:
        hit = None
        for name, path in layers.items():
            if norm_name(name) == prefix:
                hit = (name, path)
                break
        if not hit:
            for name, path in layers.items():
                if norm_name(name).startswith(prefix):
                    hit = (name, path)
                    break
        if hit:
            found[prefix] = hit
        else:
            fail(f"缺少必采图层：{prefix}（现有：{', '.join(sorted(layers))}）")

    center_rows: list[dict] = []

    for prefix, spec in SPEC.items():
        if prefix not in found:
            continue
        name, path = found[prefix]
        print(f"\n-- {prefix} → 图层 “{name}”")
        d = arcpy.Describe(path)
        if d.shapeType != spec["geom"]:
            fail(f"{prefix}: 几何类型 {d.shapeType}，应为 {spec['geom']}")
        else:
            ok(f"{prefix}: 几何类型 {d.shapeType}")
        sr = d.spatialReference
        if sr.factoryCode == 4525 or ("CGCS2000" in sr.name and "37" in sr.name):
            ok(f"{prefix}: CRS {sr.name} ({sr.factoryCode})")
        else:
            fail(f"{prefix}: CRS 为 {sr.name} ({sr.factoryCode})，应为 CGCS2000_3_Degree_GK_Zone_37 / EPSG:4525")

        flds = get_fc_fields(path)
        missing = [f for f in spec["required"] if f not in flds]
        if missing:
            fail(f"{prefix}: 缺字段 {missing}（现有 {flds}）")
        else:
            ok(f"{prefix}: 字段齐全（{', '.join(f for f in flds if f not in ('Shape_Length', 'Shape_Area'))}）")
        for req in spec["required"]:
            if req not in flds:
                continue
            ftype = next((f.type for f in arcpy.ListFields(path) if f.name == req), "")
            if req == "ID" and ftype not in ("Integer", "SmallInteger", "BigInteger"):
                fail(f"{prefix}: ID 类型是 {ftype}，应为 Integer")
            if req == "Type" and ftype != "String":
                fail(f"{prefix}: Type 类型是 {ftype}，应为 Text")

        count = int(arcpy.GetCount_management(path).getOutput(0))
        if spec["count"] is not None:
            if count == spec["count"]:
                ok(f"{prefix}: 要素数 {count}")
            else:
                fail(f"{prefix}: 要素数 {count}，应为 {spec['count']}")
        else:
            if count > 0:
                ok(f"{prefix}: 要素数 {count}")
            else:
                fail(f"{prefix}: 没有要素")
            if count != 5:
                warn(f"{prefix}: 要素数 {count}（本次参考解为 5 段；只要起止点间连通完整即可）")

        # 属性读取
        attrs = [f for f in spec["required"] if f in flds]
        ids = []
        types = []
        stats_rows = []
        with arcpy.da.SearchCursor(path, ["OID@", "SHAPE@"] + attrs) as cur:
            for row in cur:
                oid, shp = row[0], row[1]
                rec = dict(zip(attrs, row[2:]))
                ln = float(getattr(shp, "length", 0) or 0) if shp else 0.0
                ar = float(getattr(shp, "area", 0) or 0) if shp else 0.0
                stats_rows.append({"oid": oid, "len": ln, "area": ar, **rec})
                if "ID" in rec:
                    ids.append(rec["ID"])
                if "Type" in rec:
                    types.append(str(rec["Type"]))
        if "ID" in attrs:
            if sorted(ids) == list(range(count)) and len(set(ids)) == count:
                ok(f"{prefix}: ID 连续 0..{count - 1}")
            else:
                fail(f"{prefix}: ID 应为 0..{count - 1} 连续，实际 {ids}")
        if "Type" in attrs:
            tc = Counter(types)
            if "types" in spec:
                if dict(tc) == spec["types"]:
                    ok(f"{prefix}: Type 分类正确（" + "，".join(f"{k}×{v}" for k, v in tc.items()) + "）")
                else:
                    fail(f"{prefix}: Type 分类 {dict(tc)}，应为 {spec['types']}")
            else:
                allowed = {"主要公路", "主干道"}
                if all(t in allowed for t in types):
                    ok(f"{prefix}: Type 取值 " + "，".join(f"{k}×{v}" for k, v in tc.items()))
                    if any(t != "主要公路" for t in types):
                        warn(f"{prefix}: Type 用了 “主干道”，表 1 的类别名为 “主要公路”（两者都常见，按老师口径）")
                else:
                    fail(f"{prefix}: Type 取值 {dict(tc)}，应为 “主要公路”（或 “主干道”）")
        if spec["geom"] == "Polygon":
            tot = sum(r["area"] for r in stats_rows)
            if tot > 0 and all(r["area"] > 0 for r in stats_rows):
                ok(f"{prefix}: 总面积 {tot:,.2f} m²（" + ", ".join(f"{r.get('Type', r['oid'])} {r['area']:.2f}" for r in stats_rows[:6]) + "）")
            else:
                fail(f"{prefix}: 存在零面积或空几何要素")
        else:
            tot = sum(r["len"] for r in stats_rows)
            if tot > 0 and all(r["len"] > 0 for r in stats_rows):
                ok(f"{prefix}: 总长度 {tot:,.2f} m")
            else:
                fail(f"{prefix}: 存在零长度或空几何要素")

    # ---------- 道路中心线：时间成本 + 连通性 ----------
    expected_ids = None
    if "道路中心线" in found:
        name, path = found["道路中心线"]
        print("\n-- 道路中心线：时间成本字段 & 端点连通性")
        flds = get_fc_fields(path)
        id_f = find_field(flds, "ID")
        sp_f = find_field(flds, "SPEED", "速度")
        lm_f = find_field(flds, "LENGTH_M", "LENGTH", "长度_m", "长度")
        mi_f = find_field(flds, "MINUTES", "MINUTE", "Time", "时间_分钟", "时间")
        need = {"SPEED": sp_f, "LENGTH_M": lm_f, "MINUTES": mi_f}
        missing = [k for k, v in need.items() if not v]
        if missing:
            fail(f"道路中心线缺时间成本字段 {missing}（题4需要 SPEED / LENGTH_M / MINUTES）")
        else:
            ok(f"道路中心线字段: SPEED→{sp_f}, LENGTH_M→{lm_f}, MINUTES→{mi_f}")
        # 重新按完整字段读取
        read_fields = ["OID@", "SHAPE@"] + [f for f in [id_f, sp_f, lm_f, mi_f] if f]
        rows = []
        with arcpy.da.SearchCursor(path, read_fields) as cur:
            for row in cur:
                shp = row[1]
                p1, p2 = shp.firstPoint, shp.lastPoint
                rec = {"oid": row[0], "len": float(shp.length), "p1": (p1.X, p1.Y), "p2": (p2.X, p2.Y)}
                for i, f in enumerate(read_fields[2:]):
                    rec[f] = row[2 + i]
                rows.append(rec)
        if not missing:
            bad_time, bad_len = [], []
            for r in rows:
                lm = float(r[lm_f] or 0)
                mi = float(r[mi_f] or 0)
                sp = float(r[sp_f] or 0)
                if abs(lm - r["len"]) > 0.05:
                    bad_len.append((r.get(id_f), lm, r["len"]))
                if abs(mi - lm / 240.0) > 0.01:
                    bad_time.append((r.get(id_f), mi, lm / 240.0))
                if sp and abs(sp - 4.0) > 1e-6:
                    warn(f"SPEED 不是 4 m/s：{r.get(id_f)} → {sp}")
            if bad_len:
                fail(f"LENGTH_M 与 Shape_Length 不一致：{bad_len[:4]}")
            else:
                ok("LENGTH_M ≈ Shape_Length（全部路段）")
            if bad_time:
                fail(f"MINUTES 不等于 LENGTH_M/240：{bad_time[:4]}")
            else:
                ok(f"MINUTES = LENGTH_M/240（总长 {sum(r['len'] for r in rows):,.2f} m，总时间 {sum(float(r[mi_f] or 0) for r in rows):,.4f} min）")

        # 端点连通分量
        dsu = DSU()
        nodes = []
        for r in rows:
            a = (round(r["p1"][0], 2), round(r["p1"][1], 2))
            b = (round(r["p2"][0], 2), round(r["p2"][1], 2))
            dsu.union(a, b)
            nodes.extend([a, b])
        uniq = sorted(set(nodes))
        comps = len({dsu.find(n) for n in uniq})
        if comps == 1 and len(uniq) >= 2:
            ok(f"端点连通：{len(uniq)} 个节点、1 个连通分量（{len(rows)} 段）")
        else:
            fail(f"端点不连通：{len(uniq)} 个节点、{comps} 个连通分量 → 网络会断开/绕路，请用捕捉把路口端点对齐")
        for r in rows:
            print(f"    ID {r.get(id_f)}: {r['len']:8.2f} m | t={float(r[mi_f]) if not missing and mi_f else float('nan'):.4f} min | ({r['p1'][0]:.1f},{r['p1'][1]:.1f}) → ({r['p2'][0]:.1f},{r['p2'][1]:.1f})")

        # 独立 Dijkstra 校验（按 Minutes 权重；不依赖 ArcGIS 网络）
        try:
            if not missing and mi_f and id_f and len(rows) >= 2:
                adj: dict = {}
                for r in rows:
                    a = (round(r["p1"][0], 2), round(r["p1"][1], 2))
                    b = (round(r["p2"][0], 2), round(r["p2"][1], 2))
                    w = float(r[mi_f] or 0)
                    eid = r.get(id_f)
                    adj.setdefault(a, []).append((b, w, eid))
                    adj.setdefault(b, []).append((a, w, eid))
                stop_fc = None
                for nm2, path2 in layers.items():
                    if "站点" in nm2 or nm2.lower() in ("stops", "路径站点"):
                        stop_fc = path2
                        break
                if stop_fc:
                    sflds = get_fc_fields(stop_fc)
                    nf = find_field(sflds, "Name", "name")
                    qf = find_field(sflds, "Sequence")
                    cols = ["SHAPE@XY"] + ([nf] if nf else []) + ([qf] if qf else [])
                    stop_pts = []
                    with arcpy.da.SearchCursor(stop_fc, cols) as cur:
                        for row in cur:
                            xy = row[0]
                            idx = 1
                            nmv = str(row[idx]) if nf else ""
                            if nf:
                                idx += 1
                            seq = row[idx] if qf else None
                            stop_pts.append((seq, nmv, (xy[0], xy[1])))
                    stop_pts.sort(key=lambda t: (t[0] is None, t[0] if t[0] is not None else 0))
                    if len(stop_pts) >= 2:
                        def _near(p):
                            return min(adj.keys(), key=lambda n: (n[0] - p[0]) ** 2 + (n[1] - p[1]) ** 2)
                        s_node = _near(stop_pts[0][2])
                        t_node = _near(stop_pts[-1][2])
                        dist = {s_node: 0.0}
                        prev = {}
                        pq = [(0.0, s_node)]
                        while pq:
                            d, u = heapq.heappop(pq)
                            if d != dist.get(u):
                                continue
                            if u == t_node:
                                break
                            for v, w, eid in adj.get(u, []):
                                nd = d + w
                                if nd < dist.get(v, float("inf")) - 1e-12:
                                    dist[v] = nd
                                    prev[v] = (u, eid)
                                    heapq.heappush(pq, (nd, v))
                        if t_node in dist:
                            path_ids = []
                            cur_n = t_node
                            while cur_n != s_node:
                                pu, pe = prev[cur_n]
                                path_ids.append(pe)
                                cur_n = pu
                            path_ids.reverse()
                            expected_ids = path_ids
                            ok(f"独立 Dijkstra（按 Minutes）: 最短路 {path_ids} = {dist[t_node]:.4f} min（起 {stop_pts[0][1] or '?'} → 终 {stop_pts[-1][1] or '?'}）")
                        else:
                            warn("独立 Dijkstra：起终点在中心线图中不连通（网络可能断开）")
        except Exception as exc:  # noqa: BLE001
            warn(f"独立 Dijkstra 校验跳过：{type(exc).__name__}: {exc}")

    # ---------- 网络数据集 ----------
    if networks:
        print("\n-- 网络数据集")
        for nm, path in networks.items():
            d = arcpy.Describe(path)
            attrs = []
            for a in getattr(d, "attributes", []) or []:
                attrs.append((getattr(a, "name", "?"), getattr(a, "usageType", ""), getattr(a, "units", "")))
            srcs = [getattr(e, "name", "?") for e in (getattr(d, "edgeSources", []) or [])]
            has_min = any((u or "").lower().startswith("minute") and (usage or "").lower().startswith("cost") for _, usage, u in attrs)
            print(f"  {nm}: 属性 {attrs} | 边源 {srcs}")
            if has_min:
                ok(f"网络数据集 {nm}: 有分钟成本属性（Minutes, Cost）")
            else:
                fail(f"网络数据集 {nm}: 没找到单位 Minutes / Usage Cost 的成本属性（现有 {attrs}）")
            if any("道路中心线" in s or norm_name(s) == "道路中心线" for s in srcs):
                ok(f"网络数据集 {nm}: 边源含道路中心线")
            else:
                warn(f"网络数据集 {nm}: 边源为 {srcs}，确认是否使用道路中心线")
    else:
        warn("未发现网络数据集（题4）——确认是否在要素数据集里创建了 道路_ND 并构建")

    # ---------- 路径结果 ----------
    print("\n-- 路径结果")
    route_main, route_na, stops = None, None, None
    for nm, path in layers.items():
        flds = get_fc_fields(path)
        if "最短路径" in nm and not nm.endswith("_NA") and "站点" not in nm:
            route_main = (nm, path, flds)
        elif "最短路径" in nm and nm.endswith("_NA"):
            route_na = (nm, path, flds)
        elif "站点" in nm or nm in ("Stops",) or "路径站点" in nm:
            stops = (nm, path, flds)
    id_len = {}
    if "道路中心线" in found:
        try:
            flds_c = get_fc_fields(found["道路中心线"][1])
            idf = find_field(flds_c, "ID")
            if idf:
                with arcpy.da.SearchCursor(found["道路中心线"][1], [idf, "SHAPE@"]) as cur:
                    id_len = {r[0]: float(r[1].length) for r in cur}
        except Exception:  # noqa: BLE001
            pass
    if route_main:
        nm, path, flds = route_main
        print(f"  路径图层: {nm}  字段: {[f for f in flds if f not in ('Shape_Length',)]}")
        with arcpy.da.SearchCursor(path, flds) as cur:
            for row in cur:
                rec = dict(zip(flds, row))
                lm_f2 = find_field(flds, "长度_m", "LENGTH_M", "长度")
                mi_f2 = find_field(flds, "时间_分钟", "MINUTES", "TIME", "时间")
                ids_f = find_field(flds, "经过路段ID", "路段ID", "ROUTE_IDS")
                if lm_f2 and mi_f2:
                    lm2, mi2 = float(rec[lm_f2]), float(rec[mi_f2])
                    if abs(mi2 - lm2 / 240.0) <= 0.02:
                        ok(f"最短路径: {lm2:,.2f} m，{mi2:.4f} min（= 长度/240）")
                    else:
                        fail(f"最短路径时间 {mi2} 与 长度/240={lm2/240:.4f} 不一致")
                    route_len = lm2
                else:
                    print("    （该结果层没有 长度_m / 时间_分钟 字段）")
                if ids_f:
                    ids = [int(x) for x in re.split(r"[,，;；\s]+", str(rec[ids_f]).strip()) if x.strip().isdigit()]
                    print(f"    经过路段ID: {ids}")
                    if expected_ids is not None:
                        if ids == expected_ids:
                            ok(f"路径与独立 Dijkstra 最短路一致：{ids}")
                        else:
                            warn(f"路径 {ids} ≠ 独立 Dijkstra 最短路 {expected_ids}（按 Minutes；可能阻抗/连通性/单行限制不同，或报告走错路）")
                    if id_len and ids:
                        s = sum(id_len.get(i, 0) for i in ids)
                        if lm_f2 and abs(s - route_len) <= 0.5:
                            ok(f"经过路段长度和 {s:.2f} m ≈ 路径长度 {route_len:.2f} m → 路段序列自洽")
                        elif lm_f2:
                            warn(f"经过路段长度和 {s:.2f} m 与路径长度 {route_len:.2f} m 不一致（可能漏/多了路段，或含连接段）")
                print("    " + " | ".join(f"{k}={rec[k]}" for k in ("路线", "路线名称", "Name") if k in rec))
    else:
        warn("没找到“最短路径”结果图层（题4）")
    if route_na:
        nm, path, flds = route_na
        tf = find_field(flds, "Total_Minutes", "总时间")
        lf = find_field(flds, "Total_Length", "总长度")
        with arcpy.da.SearchCursor(path, [f for f in [tf, lf] if f]) as cur:
            for row in cur:
                rec = dict(zip([f for f in [tf, lf] if f], row))
                print(f"  {nm}: " + ", ".join(f"{k}={rec[k]}" for k in rec))
                if tf and lf:
                    ok(f"NA 路径结果: Total_Minutes={rec[tf]}, Total_Length={rec[lf]}")
    if stops:
        nm, path, flds = stops
        sf = find_field(flds, "Status")
        df = find_field(flds, "DistanceToNetworkInMeters")
        nf = find_field(flds, "Name")
        cf = find_field(flds, "Cumul_Minutes")
        read = [f for f in [nf, sf, df, cf] if f]
        print(f"  {nm}:")
        with arcpy.da.SearchCursor(path, read) as cur:
            for row in cur:
                rec = dict(zip(read, row))
                print("    " + ", ".join(f"{k}={rec[k]}" for k in read))
                if sf and int(rec[sf]) != 0:
                    fail(f"站点 {rec.get(nf, '?')} Status={rec[sf]}（未成功定位到路网）")
                if df and float(rec[df]) > 1.0:
                    warn(f"站点 {rec.get(nf, '?')} 捕捉距离 {float(rec[df]):.2f} m（>1m，检查起止点是否压在路上）")
    if route_main or route_na:
        ok("路径结果存在（题4 已求解）")

    # ---------- 汇总 ----------
    print("\n================ 汇总 ================")
    print(f"PASS {sum(1 for r in RESULTS if r['level'] == 'PASS')}  WARN {len(WARNS)}  FAIL {len(FAILS)}")
    for w in WARNS:
        print(f"  WARN  {w}")
    for f in FAILS:
        print(f"  FAIL  {f}")
    if not FAILS:
        print("→ 结构与数值核对通过。再人工确认：图面质量、Type 取值口径、报告数值一致。")
    else:
        print("→ 先修 FAIL 项；改完保存编辑后再跑一次。")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump({"gdb": gdb, "results": RESULTS, "warns": WARNS, "fails": FAILS}, fh, ensure_ascii=False, indent=1)
        print(f"（JSON 已写 {args.json}）")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    raise SystemExit(main())
