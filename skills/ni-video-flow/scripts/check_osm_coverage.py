#!/usr/bin/env python3
"""Check OSM building/height coverage for a bbox before Blender work."""
from __future__ import annotations

import argparse
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

OVERPASS = "https://overpass-api.de/api/interpreter"


def build_query(bbox: str, timeout: int) -> str:
    s, w, n, e = (float(x) for x in bbox.split(","))
    box = f"{s},{w},{n},{e}"
    return f"""[out:json][timeout:{timeout}];
way["building"]({box})->.b;
way["building"]["height"]({box})->.h;
way["building"]["building:levels"]({box})->.l;
way["highway"]({box})->.r;
way["waterway"]({box})->.w;
.b out count;
.h out count;
.l out count;
.r out count;
.w out count;
"""


def fetch(query: str, timeout: int) -> dict:
    data = urllib.parse.urlencode({"data": query}).encode("utf-8")
    req = urllib.request.Request(
        OVERPASS, data=data, headers={"User-Agent": "ni-video-flow/1.0 (OSM coverage check)"}
    )
    with urllib.request.urlopen(req, timeout=timeout + 30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def parse_counts(payload: dict) -> list[int]:
    counts: list[int] = []
    for element in payload.get("elements", []):
        if element.get("type") != "count":
            continue
        tags = element.get("tags", {})
        counts.append(int(tags.get("ways") or tags.get("total") or 0))
    while len(counts) < 5:
        counts.append(0)
    return counts[:5]


def recommend(buildings: int, height_cov: float, levels_cov: float) -> str:
    if buildings == 0:
        return "change_area"
    if height_cov >= 0.4 or levels_cov >= 0.4:
        return "ok"
    if buildings < 50:
        return "illustrative"
    return "infer_heights"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--bbox", required=True, help="south,west,north,east (WGS-84)")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--timeout", type=int, default=60)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    parts = args.bbox.split(",")
    if len(parts) != 4:
        raise SystemExit("bbox 必须是 south,west,north,east")
    s, w, n, e = (float(x) for x in parts)
    if not (s < n and w < e):
        raise SystemExit("bbox 顺序错误：south<west<north<east")

    query = build_query(args.bbox, args.timeout)
    if args.dry_run:
        print(query)
        return 0

    try:
        payload = fetch(query, args.timeout)
    except Exception as exc:  # noqa: BLE001
        print(f"FAIL Overpass 请求失败: {exc}", file=sys.stderr)
        return 2

    buildings, heights, levels, roads, waters = parse_counts(payload)
    height_cov = heights / buildings if buildings else 0.0
    levels_cov = levels / buildings if buildings else 0.0
    report = {
        "bbox": [s, w, n, e],
        "building_count": buildings,
        "height_count": heights,
        "levels_count": levels,
        "height_coverage": round(height_cov, 4),
        "levels_coverage": round(levels_cov, 4),
        "road_count": roads,
        "water_count": waters,
        "recommendation": recommend(buildings, height_cov, levels_cov),
    }
    text = json.dumps(report, ensure_ascii=False, indent=2)
    print(text)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
        print(f"OUTPUT {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
