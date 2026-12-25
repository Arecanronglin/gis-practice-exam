#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GIS 实践考试环境侦察（可用任意 Python 3.8+ 运行，不需要 arcpy）。

做什么：
  1. 找正在运行的 ArcGIS Pro 安装路径（不要假设 C:\\Program Files\\ArcGIS\\Pro，本机装在 D:\\GIS）；
  2. 找 arcpy 所在的 Python（<安装根>\\bin\\Python\\envs\\arcgispro-py3\\python.exe）；
  3. 对比当前 Python 与 arcpy Python 各自能 import 什么（文档用 DSH python，GIS 用 arcpy python）；
  4. 列出最近打开过的 .aprx 工程（可加 --inspect-latest 直接只读查看地图 CRS / 图层）。

用法：
  python scripts/probe_env.py
  python scripts/probe_env.py --inspect-latest
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

MODULES = ["arcpy", "osgeo", "numpy", "scipy", "PIL", "matplotlib", "pypdf", "docx", "fitz", "reportlab", "qrcode"]
COMMON_ROOTS = [
    r"C:\Program Files\ArcGIS\Pro",
    r"C:\Program Files (x86)\ArcGIS\Pro",
    r"D:\Program Files\ArcGIS\Pro",
    r"D:\ArcGIS\Pro",
    r"D:\GIS",
    r"E:\ArcGIS\Pro",
    r"E:\GIS",
]


def run(cmd: list[str], timeout: int = 90) -> tuple[int, str, str]:
    try:
        cp = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        return cp.returncode, (cp.stdout or "").strip(), (cp.stderr or "").strip()
    except Exception as exc:  # noqa: BLE001
        return -1, "", f"{type(exc).__name__}: {exc}"


def running_arcgis() -> list[dict]:
    """通过 PowerShell 读 ArcGISPro 进程的路径/PID。"""
    ps = shutil.which("powershell") or shutil.which("pwsh")
    if not ps:
        return []
    code = (
        "Get-Process ArcGISPro -ErrorAction SilentlyContinue | "
        "ForEach-Object { \"$($_.Id)|$($_.Path)\" }"
    )
    rc, out, _ = run([ps, "-NoProfile", "-Command", code], timeout=30)
    items = []
    if rc == 0:
        for line in out.splitlines():
            if "|" in line:
                pid, _, path = line.partition("|")
                if path.strip():
                    items.append({"pid": pid.strip(), "path": path.strip()})
    return items


def py_probe(py: str, timeout: int = 120) -> dict | None:
    code = (
        "import importlib.util as u, json, sys\n"
        f"mods = {{m: bool(u.find_spec(m)) for m in {MODULES!r}}}\n"
        "ver = ''\n"
        "try:\n"
        "    import arcpy\n"
        "    ver = getattr(arcpy, '__version__', '')\n"
        "except Exception:\n"
        "    pass\n"
        "print(json.dumps({'python': sys.version.split()[0], 'exe': sys.executable, 'mods': mods, 'arcpy': ver}, ensure_ascii=False))\n"
    )
    rc, out, err = run([py, "-X", "utf8", "-c", code], timeout=timeout)
    if rc != 0 or not out:
        return {"error": (err or out or f"exit {rc}")[-300:]}
    try:
        return json.loads(out.splitlines()[-1])
    except Exception as exc:  # noqa: BLE001
        return {"error": f"{type(exc).__name__}: {out[-200:]}"}


def find_install(proc_paths: list[str]) -> dict:
    """返回 {root, exe, arcgis_python, candidates}。"""
    roots: list[Path] = []
    exe = ""
    for p in proc_paths:
        ep = Path(p)
        if ep.exists():
            roots.append(ep.parent.parent)
            exe = exe or str(ep)
    for r in COMMON_ROOTS:
        if Path(r).exists():
            roots.append(Path(r))
    seen: set[str] = set()
    cands: list[str] = []
    found_root = ""
    found_py = ""
    for root in roots:
        key = str(root).lower()
        if key in seen:
            continue
        seen.add(key)
        cands.append(str(root))
        root_exe = root / "bin" / "ArcGISPro.exe"
        if not exe and root_exe.exists():
            exe = str(root_exe)
        for rel in [
            "bin/Python/envs/arcgispro-py3/python.exe",
            "Pro/bin/Python/envs/arcgispro-py3/python.exe",
            "Python/envs/arcgispro-py3/python.exe",
        ]:
            p = root / rel
            if p.exists():
                found_root = str(root)
                found_py = str(p)
                break
        if found_py:
            break
    return {"root": found_root, "exe": exe, "arcgis_python": found_py, "candidates": cands}


def recent_projects(limit: int = 8) -> list[dict]:
    bases = [
        Path.home() / "Documents" / "ArcGIS" / "Projects",
        Path.home() / "OneDrive" / "Documents" / "ArcGIS" / "Projects",
        Path.home() / "OneDrive" / "文档" / "ArcGIS" / "Projects",
    ]
    out: list[dict] = []
    for base in bases:
        if not base.exists():
            continue
        for aprx in base.glob("*/*.aprx"):
            try:
                st = aprx.stat()
                out.append({"path": str(aprx), "mtime": st.st_mtime, "size": st.st_size})
            except OSError:
                continue
    out.sort(key=lambda d: d["mtime"], reverse=True)
    return out[:limit]


def main() -> int:
    ap = argparse.ArgumentParser(description="ArcGIS Pro / arcpy / 工程环境侦察")
    ap.add_argument("--inspect-latest", action="store_true", help="用 arcpy 只读查看最近的 .aprx（地图 CRS / 图层）")
    args = ap.parse_args()

    print("== 当前解释器")
    print(f"  {sys.executable}  Python {sys.version.split()[0]}")
    cur = py_probe(sys.executable, timeout=60)
    if cur and "mods" in cur:
        have = [m for m, ok in cur["mods"].items() if ok]
        print("  可 import: " + (", ".join(have) or "（无）"))
    else:
        print("  探测失败: " + str((cur or {}).get("error", ""))[:160])

    procs = running_arcgis()
    print("\n== 运行中的 ArcGIS Pro")
    if procs:
        for it in procs:
            print(f"  PID {it['pid']}  {it['path']}")
    else:
        print("  （没有运行中的 ArcGISPro 进程）")

    install = find_install([p["path"] for p in procs])
    print("\n== ArcGIS Pro 安装")
    print("  根目录: " + (install["root"] or "未找到（看下面候选目录）"))
    print("  exe   : " + (install["exe"] or "未找到"))
    print("  arcpy python: " + (install["arcgis_python"] or "未找到"))
    if not install["root"]:
        print("  候选目录: " + (", ".join(install["candidates"]) or "（无）"))
        print("  → 请手动确认 ArcGIS Pro 安装位置，可设环境变量 ARCGISPRO_HOME 后重跑")

    arc_py = install["arcgis_python"]
    if arc_py:
        print("\n== arcpy Python 能力")
        info = py_probe(arc_py)
        if info and "mods" in info:
            print(f"  {arc_py}  Python {info['python']}  arcpy {info.get('arcpy') or '?'}")
            have = [m for m, ok in info["mods"].items() if ok]
            miss = [m for m, ok in info["mods"].items() if not ok]
            print("  可 import: " + ", ".join(have))
            print("  没有    : " + (", ".join(miss) or "（无）"))
        else:
            print("  探测失败: " + str((info or {}).get("error", ""))[:240])

    projs = recent_projects()
    print("\n== 最近的 ArcGIS Pro 工程（*.aprx）")
    if projs:
        import datetime

        for it in projs:
            t = datetime.datetime.fromtimestamp(it["mtime"]).strftime("%Y-%m-%d %H:%M")
            print(f"  {t}  {it['size']/1024:7.0f} KB  {it['path']}")
    else:
        print("  没找到（可能在别的目录）")

    print("\n== 下一步")
    if arc_py:
        me = Path(__file__).resolve().parent
        print(f'  & "{arc_py}" -X utf8 "{me / "inspect_data.py"}" --data "<Data目录>" --preview-dir shots\\preview')
        if projs:
            print(f'  & "{arc_py}" -X utf8 "{me / "inspect_data.py"}" --project "{projs[0]["path"]}"')
        print(f'  & "{arc_py}" -X utf8 "{me / "check_results.py"}" --gdb "<...\\landuse.gdb>"')
    print("  提示：arcpy / GDAL 用 ArcGIS 的 python；python-docx / 报告用 DSH 自带 python。")

    if args.inspect_latest and arc_py and projs:
        me = Path(__file__).resolve().parent
        print("\n== 只读查看最近工程")
        rc, out, err = run([arc_py, "-X", "utf8", str(me / "inspect_data.py"), "--project", projs[0]["path"]], timeout=180)
        print(out or err)
        return 0 if rc == 0 else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
