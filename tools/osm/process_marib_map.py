#!/usr/bin/env python3
"""
Convert Marib OSM raw JSON into Godot 4 local metric coordinates (UTM Zone 38N),
clip roads to 200m x 200m chunks, classify buildings/landmarks, and generate an
honest data completeness audit.

Godot 4 Right-Handed Coordinate Convention:
  +X = East  (meters from origin)
  +Y = Up    (elevation)
  -Z = North (meters from origin)
"""
import json
import math
import os
import sys
from collections import defaultdict

ORIGIN_LAT = 15.45788
ORIGIN_LON = 45.32302
CHUNK_SIZE = 200.0
GRID_MIN = -8  # -1600m
GRID_MAX = 8   # +1600m (16x16 = 256 chunks -> 3.2 km x 3.2 km)

ROAD_WIDTHS = {
    "motorway": 12.0,
    "trunk": 11.0,
    "primary": 10.0,
    "secondary": 8.5,
    "tertiary": 7.5,
    "residential": 6.0,
    "unclassified": 5.5,
    "service": 4.0,
    "track": 3.5,
    "path": 2.0,
    "footway": 2.0,
    "pedestrian": 4.0,
}

# WGS84 constants for UTM Zone 38N (Central Meridian 45E)
WGS84_A = 6378137.0
WGS84_F = 1.0 / 298.257223563
WGS84_E2 = WGS84_F * (2.0 - WGS84_F)
WGS84_EP2 = WGS84_E2 / (1.0 - WGS84_E2)
UTM_K0 = 0.9996
UTM_LON0_RAD = math.radians(45.0)

def latlon_to_utm38n(lat: float, lon: float) -> tuple[float, float]:
    phi = math.radians(lat)
    lam = math.radians(lon)
    sin_p = math.sin(phi)
    cos_p = math.cos(phi)
    tan_p = math.tan(phi)

    n = WGS84_A / math.sqrt(1.0 - WGS84_E2 * sin_p * sin_p)
    t = tan_p * tan_p
    c = WGS84_EP2 * cos_p * cos_p
    a_val = cos_p * (lam - UTM_LON0_RAD)

    m = WGS84_A * (
        (1.0 - WGS84_E2 / 4.0 - 3.0 * WGS84_E2**2 / 64.0 - 5.0 * WGS84_E2**3 / 256.0) * phi
        - (3.0 * WGS84_E2 / 8.0 + 3.0 * WGS84_E2**2 / 32.0 + 45.0 * WGS84_E2**3 / 1024.0) * math.sin(2.0 * phi)
        + (15.0 * WGS84_E2**2 / 256.0 + 45.0 * WGS84_E2**3 / 1024.0) * math.sin(4.0 * phi)
        - (35.0 * WGS84_E2**3 / 3072.0) * math.sin(6.0 * phi)
    )

    easting = 500000.0 + UTM_K0 * n * (
        a_val
        + (1.0 - t + c) * (a_val**3) / 6.0
        + (5.0 - 18.0 * t + t * t + 72.0 * c - 58.0 * WGS84_EP2) * (a_val**5) / 120.0
    )
    northing = UTM_K0 * (
        m + n * tan_p * (
            (a_val**2) / 2.0
            + (5.0 - t + 9.0 * c + 4.0 * c * c) * (a_val**4) / 24.0
            + (61.0 - 58.0 * t + t * t + 600.0 * c - 330.0 * WGS84_EP2) * (a_val**6) / 720.0
        )
    )
    return easting, northing

ORIGIN_E, ORIGIN_N = latlon_to_utm38n(ORIGIN_LAT, ORIGIN_LON)

def latlon_to_godot_xz(lat: float, lon: float) -> tuple[float, float]:
    e, n = latlon_to_utm38n(lat, lon)
    godot_x = round(e - ORIGIN_E, 3)
    godot_z = round(-(n - ORIGIN_N), 3)  # -Z is North in Godot 4
    return godot_x, godot_z

def self_test_projection() -> None:
    ox, oz = latlon_to_godot_xz(ORIGIN_LAT, ORIGIN_LON)
    assert abs(ox) < 1e-6 and abs(oz) < 1e-6, "Origin must map to (0, 0)"
    nx, nz = latlon_to_godot_xz(ORIGIN_LAT + 0.009, ORIGIN_LON)
    assert abs(nx) < 5.0 and -1010.0 < nz < -985.0, f"North check failed: {(nx, nz)}"
    ex, ez = latlon_to_godot_xz(ORIGIN_LAT, ORIGIN_LON + 0.009)
    assert 955.0 < ex < 980.0 and abs(ez) < 5.0, f"East check failed: {(ex, ez)}"

def clip_segment_to_rect(x0: float, z0: float, x1: float, z1: float, xmin: float, zmin: float, xmax: float, zmax: float):
    dx = x1 - x0
    dz = z1 - z0
    t0, t1 = 0.0, 1.0
    for p, q in [(-dx, x0 - xmin), (dx, xmax - x0), (-dz, z0 - zmin), (dz, zmax - z0)]:
        if abs(p) < 1e-12:
            if q < 0:
                return None
        else:
            r = q / p
            if p < 0:
                if r > t1:
                    return None
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return None
                if r < t1:
                    t1 = r
    return (
        round(x0 + t0 * dx, 3),
        round(z0 + t0 * dz, 3),
        round(x0 + t1 * dx, 3),
        round(z0 + t1 * dz, 3),
    )

def polygon_centroid(pts: list[list[float]]) -> tuple[float, float]:
    if not pts:
        return 0.0, 0.0
    return (
        sum(p[0] for p in pts) / len(pts),
        sum(p[1] for p in pts) / len(pts),
    )

def parse_height(tags: dict) -> tuple[float, str]:
    h_raw = tags.get("height", "")
    if h_raw:
        try:
            val = float(str(h_raw).lower().replace("m", "").strip().split()[0])
            if 2.0 <= val <= 120.0:
                return round(val, 2), "osm_height_tag"
        except Exception:
            pass
    lvl_raw = tags.get("building:levels", "")
    if lvl_raw:
        try:
            lvls = float(str(lvl_raw).strip())
            if 1.0 <= lvls <= 30.0:
                return round(lvls * 3.2, 2), "osm_levels_tag"
        except Exception:
            pass
    return 6.4, "estimated_default_2floors"

def chunk_id_for(x: float, z: float) -> tuple[int, int]:
    return int(math.floor(x / CHUNK_SIZE)), int(math.floor(z / CHUNK_SIZE))

def in_grid(cx: int, cz: int) -> bool:
    return GRID_MIN <= cx < GRID_MAX and GRID_MIN <= cz < GRID_MAX

def main() -> int:
    self_test_projection()
    raw_path = "maps/raw/marib_osm_raw.json"
    if not os.path.exists(raw_path):
        print(f"[ERROR] Missing {raw_path}", file=sys.stderr)
        return 1

    with open(raw_path, "r", encoding="utf-8") as f:
        raw = json.load(f)

    nodes = {}
    ways = {}
    relations = []
    for el in raw.get("elements", []):
        etype = el.get("type")
        if etype == "node":
            gx, gz = latlon_to_godot_xz(el["lat"], el["lon"])
            nodes[el["id"]] = {
                "lat": el["lat"],
                "lon": el["lon"],
                "x": gx,
                "z": gz,
                "tags": el.get("tags", {}),
            }
        elif etype == "way":
            ways[el["id"]] = el
        elif etype == "relation":
            relations.append(el)

    chunks = {}
    for cx in range(GRID_MIN, GRID_MAX):
        for cz in range(GRID_MIN, GRID_MAX):
            chunks[(cx, cz)] = {
                "chunk_x": cx,
                "chunk_z": cz,
                "bounds": {
                    "min_x": cx * CHUNK_SIZE,
                    "max_x": (cx + 1) * CHUNK_SIZE,
                    "min_z": cz * CHUNK_SIZE,
                    "max_z": (cz + 1) * CHUNK_SIZE,
                },
                "roads": [],
                "buildings": [],
                "areas": [],
                "landmarks": [],
            }

    stats = {
        "raw_nodes": len(nodes),
        "raw_ways": len(ways),
        "raw_relations": len(relations),
        "roads_total": 0,
        "roads_named": 0,
        "roads_by_type": defaultdict(int),
        "buildings_total": 0,
        "buildings_with_height_or_levels": 0,
        "areas_total": 0,
        "landmarks_total": 0,
    }
    landmarks_list = []

    def add_landmark(osm_type: str, osm_id: int, lat: float, lon: float, x: float, z: float, tags: dict):
        name = tags.get("name:ar") or tags.get("name") or ""
        category = tags.get("amenity") or tags.get("historic") or tags.get("tourism") or tags.get("shop") or tags.get("place")
        if not name and not category:
            return
        cx, cz = chunk_id_for(x, z)
        if not in_grid(cx, cz):
            return
        item = {
            "osm_type": osm_type,
            "osm_id": osm_id,
            "name": name or f"Unnamed ({category})",
            "category": category or "named_poi",
            "lat": lat,
            "lon": lon,
            "x": x,
            "z": z,
            "chunk": [cx, cz],
        }
        landmarks_list.append(item)
        chunks[(cx, cz)]["landmarks"].append(item)
        stats["landmarks_total"] += 1

    # Extract node landmarks
    for nid, nd in nodes.items():
        if nd["tags"]:
            add_landmark("node", nid, nd["lat"], nd["lon"], nd["x"], nd["z"], nd["tags"])

    # Process ways (roads, buildings, areas, way-landmarks)
    for wid, w in ways.items():
        tags = w.get("tags", {})
        nds = w.get("nodes", [])
        pts = [[nodes[nid]["x"], nodes[nid]["z"]] for nid in nds if nid in nodes]
        if len(pts) < 2:
            continue

        if "highway" in tags:
            hw = tags["highway"]
            stats["roads_total"] += 1
            stats["roads_by_type"][hw] += 1
            road_name = tags.get("name:ar") or tags.get("name") or ""
            if road_name:
                stats["roads_named"] += 1
            width = ROAD_WIDTHS.get(hw, 5.0)
            surface = tags.get("surface", "unknown")
            oneway = tags.get("oneway", "no")

            # Clip each segment into intersecting 200m chunks
            seg_chunks = defaultdict(list)
            for i in range(len(pts) - 1):
                x0, z0 = pts[i]
                x1, z1 = pts[i + 1]
                cmin_x, cmin_z = chunk_id_for(min(x0, x1), min(z0, z1))
                cmax_x, cmax_z = chunk_id_for(max(x0, x1), max(z0, z1))
                for cx in range(cmin_x, cmax_x + 1):
                    for cz in range(cmin_z, cmax_z + 1):
                        if not in_grid(cx, cz):
                            continue
                        b = chunks[(cx, cz)]["bounds"]
                        clipped = clip_segment_to_rect(x0, z0, x1, z1, b["min_x"], b["min_z"], b["max_x"], b["max_z"])
                        if clipped is not None:
                            seg_chunks[(cx, cz)].append([[clipped[0], clipped[1]], [clipped[2], clipped[3]]])

            for (cx, cz), segs in seg_chunks.items():
                chunks[(cx, cz)]["roads"].append({
                    "osm_id": wid,
                    "highway": hw,
                    "name": road_name,
                    "width_m": width,
                    "surface": surface,
                    "oneway": oneway,
                    "segments": segs,
                })

        elif "building" in tags and len(pts) >= 3:
            cx_pt, cz_pt = polygon_centroid(pts)
            cx, cz = chunk_id_for(cx_pt, cz_pt)
            if in_grid(cx, cz):
                h_m, h_src = parse_height(tags)
                stats["buildings_total"] += 1
                if h_src != "estimated_default_2floors":
                    stats["buildings_with_height_or_levels"] += 1
                chunks[(cx, cz)]["buildings"].append({
                    "osm_id": wid,
                    "classification": "Verified_OSM",
                    "building": tags.get("building", "yes"),
                    "name": tags.get("name:ar") or tags.get("name") or "",
                    "height_m": h_m,
                    "height_source": h_src,
                    "centroid": [round(cx_pt, 3), round(cz_pt, 3)],
                    "polygon": pts,
                })
                if tags.get("name") or tags.get("amenity") or tags.get("historic") or tags.get("tourism"):
                    first_nd = nodes[nds[0]]
                    add_landmark("way", wid, first_nd["lat"], first_nd["lon"], round(cx_pt, 3), round(cz_pt, 3), tags)

        elif ("landuse" in tags or "leisure" in tags) and len(pts) >= 3:
            cx_pt, cz_pt = polygon_centroid(pts)
            cx, cz = chunk_id_for(cx_pt, cz_pt)
            if in_grid(cx, cz):
                stats["areas_total"] += 1
                chunks[(cx, cz)]["areas"].append({
                    "osm_id": wid,
                    "kind": tags.get("landuse") or tags.get("leisure"),
                    "name": tags.get("name:ar") or tags.get("name") or "",
                    "polygon": pts,
                })
        elif tags.get("name") or tags.get("amenity") or tags.get("historic") or tags.get("tourism"):
            cx_pt, cz_pt = polygon_centroid(pts)
            first_nd = nodes[nds[0]]
            add_landmark("way", wid, first_nd["lat"], first_nd["lon"], round(cx_pt, 3), round(cz_pt, 3), tags)

    # Handle building multipolygon relations (outer rings)
    for rel in relations:
        rtags = rel.get("tags", {})
        if "building" not in rtags:
            continue
        for mem in rel.get("members", []):
            if mem.get("type") == "way" and mem.get("role") == "outer" and mem.get("ref") in ways:
                w = ways[mem["ref"]]
                pts = [[nodes[nid]["x"], nodes[nid]["z"]] for nid in w.get("nodes", []) if nid in nodes]
                if len(pts) >= 3:
                    cx_pt, cz_pt = polygon_centroid(pts)
                    cx, cz = chunk_id_for(cx_pt, cz_pt)
                    if in_grid(cx, cz):
                        h_m, h_src = parse_height(rtags)
                        stats["buildings_total"] += 1
                        if h_src != "estimated_default_2floors":
                            stats["buildings_with_height_or_levels"] += 1
                        chunks[(cx, cz)]["buildings"].append({
                            "osm_id": rel["id"],
                            "classification": "Verified_OSM",
                            "building": rtags.get("building", "yes"),
                            "name": rtags.get("name:ar") or rtags.get("name") or "",
                            "height_m": h_m,
                            "height_source": h_src,
                            "centroid": [round(cx_pt, 3), round(cz_pt, 3)],
                            "polygon": pts,
                        })

    # Write chunks & compute coverage audit
    os.makedirs("maps/processed", exist_ok=True)
    os.makedirs("maps/chunks", exist_ok=True)

    status_counts = defaultdict(int)
    chunk_summaries = []
    for (cx, cz), ch in sorted(chunks.items()):
        rc = len(ch["roads"])
        bc = len(ch["buildings"])
        lc = len(ch["landmarks"])
        if rc > 0 and bc >= 5:
            status = "WELL_MAPPED"
        elif rc > 0:
            status = "ROADS_ONLY_SPARSE"
        elif bc > 0:
            status = "BUILDINGS_NO_ROADS"
        else:
            status = "NO_DATA_EMPTY"
        ch["data_status"] = status
        status_counts[status] += 1

        chunk_file = f"maps/chunks/chunk_{cx}_{cz}.json"
        with open(chunk_file, "w", encoding="utf-8") as cf:
            json.dump(ch, cf, ensure_ascii=False)
        chunk_summaries.append({
            "chunk": [cx, cz],
            "file": chunk_file,
            "status": status,
            "roads": rc,
            "buildings": bc,
            "landmarks": lc,
        })

    total_chunks = len(chunks)
    manifest = {
        "origin": {"lat": ORIGIN_LAT, "lon": ORIGIN_LON, "utm_zone": "38N", "epsg": "EPSG:32638"},
        "godot_axis_convention": "+X=East, +Y=Up, -Z=North",
        "chunk_size_m": CHUNK_SIZE,
        "grid_range": [GRID_MIN, GRID_MAX],
        "total_chunks": total_chunks,
        "coverage_status_counts": dict(status_counts),
        "stats": {
            **{k: v for k, v in stats.items() if k != "roads_by_type"},
            "roads_by_type": dict(stats["roads_by_type"]),
        },
        "chunks": chunk_summaries,
    }
    with open("maps/processed/marib_manifest.json", "w", encoding="utf-8") as mf:
        json.dump(manifest, mf, ensure_ascii=False, indent=2)
    with open("maps/processed/marib_landmarks.json", "w", encoding="utf-8") as lf:
        json.dump(landmarks_list, lf, ensure_ascii=False, indent=2)

    pct_named_roads = (100.0 * stats["roads_named"] / stats["roads_total"]) if stats["roads_total"] else 0.0
    pct_height_bld = (100.0 * stats["buildings_with_height_or_levels"] / stats["buildings_total"]) if stats["buildings_total"] else 0.0

    audit_lines = [
        "============================================================",
        "  MARIB OPEN WORLD — PHASE 3 OSM DATA COMPLETENESS AUDIT",
        "============================================================",
        f"Origin Anchor: Lat {ORIGIN_LAT}, Lon {ORIGIN_LON} -> Godot (0, 0, 0)",
        f"Projection: UTM Zone 38N (EPSG:32638) | Axis: +X East, -Z North",
        f"Covered Area: 3.2 km x 3.2 km ({total_chunks} chunks of {int(CHUNK_SIZE)}m x {int(CHUNK_SIZE)}m)",
        "",
        "--- 1. EXTRACTED OSM TOTALS ---",
        f"- Total Road Ways: {stats['roads_total']} (Named: {stats['roads_named']} / {pct_named_roads:.1f}%)",
        f"- Road Types: {dict(stats['roads_by_type'])}",
        f"- Verified OSM Building Footprints: {stats['buildings_total']}",
        f"- Buildings with Real Height/Levels Tags: {stats['buildings_with_height_or_levels']} ({pct_height_bld:.1f}%)",
        f"- Buildings Missing Height (Will use 2-floor default unless updated): {stats['buildings_total'] - stats['buildings_with_height_or_levels']}",
        f"- Verified Named POIs / Landmarks in Grid: {stats['landmarks_total']}",
        f"- Landuse / Leisure Areas: {stats['areas_total']}",
        "",
        "--- 2. CHUNK COVERAGE BREAKDOWN (256 CHUNKS) ---",
        f"- WELL_MAPPED (Roads + >=5 Buildings): {status_counts['WELL_MAPPED']} chunks ({100.0*status_counts['WELL_MAPPED']/total_chunks:.1f}%)",
        f"- ROADS_ONLY_SPARSE (Roads present, <5 Buildings): {status_counts['ROADS_ONLY_SPARSE']} chunks ({100.0*status_counts['ROADS_ONLY_SPARSE']/total_chunks:.1f}%)",
        f"- BUILDINGS_NO_ROADS: {status_counts['BUILDINGS_NO_ROADS']} chunks ({100.0*status_counts['BUILDINGS_NO_ROADS']/total_chunks:.1f}%)",
        f"- NO_DATA_EMPTY (Unmapped / Desert outskirts): {status_counts['NO_DATA_EMPTY']} chunks ({100.0*status_counts['NO_DATA_EMPTY']/total_chunks:.1f}%)",
        "",
        "--- 3. TOP VERIFIED OSM LANDMARKS / POIS (UP TO 20) ---",
    ]
    for lm in landmarks_list[:20]:
        audit_lines.append(f"  - [{lm['category']}] {lm['name']} @ ({lm['x']}m, {lm['z']}m) Chunk {lm['chunk']}")
    if not landmarks_list:
        audit_lines.append("  - None returned in OSM tags for this bounding box.")
    audit_lines.append("============================================================")

    audit_text = "\n".join(audit_lines) + "\n"
    with open("maps/processed/marib_coverage_audit.txt", "w", encoding="utf-8") as af:
        af.write(audit_text)
    print(audit_text)
    return 0

if __name__ == "__main__":
    sys.exit(main())
