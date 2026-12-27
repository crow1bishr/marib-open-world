#!/usr/bin/env python3
"""
Build 256 Binary glTF 2.0 (.glb) chunks and maps/processed/marib_props.json:
  - Wider lane-marked roads + true 3D raised/beveled sidewalks with painted curb blocks
  - Streetlights along primary/secondary/tertiary roads avoiding cross-street intersections
  - Multi-story Yemeni buildings + verified Mosque domes/minarets + shop canopies
  - Seamless edge-tapered sand dunes in NO_DATA_EMPTY chunks
  - Procedural street palms, planters, bollards, and market canopies exported into marib_props.json
"""
import hashlib
import json
import math
import os
import struct
import sys

CELL = 0.25
PAD = 0.012

def tile_uv_box(col: int, row: int) -> tuple[float, float, float, float]:
    return col * CELL + PAD, row * CELL + PAD, (col + 1) * CELL - PAD, (row + 1) * CELL - PAD

def deterministic_rng_seed(val: int) -> int:
    h = hashlib.md5(str(val).encode("utf-8")).hexdigest()
    return int(h[:8], 16)

def compute_tri_normal(p0, p1, p2) -> tuple[float, float, float]:
    ax, ay, az = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    bx, by, bz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
    nx = ay * bz - az * by
    ny = az * bx - ax * bz
    nz = ax * by - ay * bx
    ln = math.sqrt(nx * nx + ny * ny + nz * nz)
    if ln < 1e-8:
        return (0.0, 1.0, 0.0)
    return (nx / ln, ny / ln, nz / ln)

def effective_road_width(hw: str, raw_w: float) -> float:
    if hw in ("motorway", "trunk", "primary"):
        return max(raw_w, 13.0)
    if hw in ("trunk_link", "primary_link", "secondary"):
        return max(raw_w, 10.5)
    if hw in ("tertiary", "tertiary_link"):
        return max(raw_w, 9.0)
    if hw in ("residential", "unclassified"):
        return max(raw_w, 7.2)
    return max(raw_w, 4.5)

class MeshBuilder:
    def __init__(self) -> None:
        self.positions: list[tuple[float, float, float]] = []
        self.normals: list[tuple[float, float, float]] = []
        self.uvs: list[tuple[float, float]] = []
        self.colors: list[tuple[float, float, float, float]] = []
        self.indices: list[int] = []

    def add_tri(self, p0, p1, p2, n, uv0, uv1, uv2, c0, c1, c2) -> None:
        base = len(self.positions)
        self.positions.extend([p0, p1, p2])
        self.normals.extend([n, n, n])
        self.uvs.extend([uv0, uv1, uv2])
        self.colors.extend([c0, c1, c2])
        self.indices.extend([base, base + 1, base + 2])

    def add_quad(self, p0, p1, p2, p3, n, u0, v0, u1, v1, c_bot=(1, 1, 1, 1), c_top=(1, 1, 1, 1)) -> None:
        base = len(self.positions)
        self.positions.extend([p0, p1, p2, p3])
        self.normals.extend([n, n, n, n])
        self.uvs.extend([(u0, v1), (u1, v1), (u1, v0), (u0, v0)])
        self.colors.extend([c_bot, c_bot, c_top, c_top])
        self.indices.extend([base, base + 1, base + 2, base, base + 2, base + 3])

    def add_quad_uv_exact(self, p0, p1, p2, p3, n, uv0, uv1, uv2, uv3, c=(1, 1, 1, 1)) -> None:
        base = len(self.positions)
        self.positions.extend([p0, p1, p2, p3])
        self.normals.extend([n, n, n, n])
        self.uvs.extend([uv0, uv1, uv2, uv3])
        self.colors.extend([c, c, c, c])
        self.indices.extend([base, base + 1, base + 2, base, base + 2, base + 3])

    def add_box(self, cx: float, y_bot: float, cz: float, sx: float, sy: float, sz: float, tile_col: int, tile_row: int, tint=(1.0, 1.0, 1.0, 1.0)) -> None:
        hx, hz = sx * 0.5, sz * 0.5
        y_top = y_bot + sy
        u0, v0, u1, v1 = tile_uv_box(tile_col, tile_row)
        self.add_quad((cx + hx, y_bot, cz - hz), (cx - hx, y_bot, cz - hz), (cx - hx, y_top, cz - hz), (cx + hx, y_top, cz - hz), (0, 0, -1), u0, v0, u1, v1, tint, tint)
        self.add_quad((cx - hx, y_bot, cz + hz), (cx + hx, y_bot, cz + hz), (cx + hx, y_top, cz + hz), (cx - hx, y_top, cz + hz), (0, 0, 1), u0, v0, u1, v1, tint, tint)
        self.add_quad((cx + hx, y_bot, cz + hz), (cx + hx, y_bot, cz - hz), (cx + hx, y_top, cz - hz), (cx + hx, y_top, cz + hz), (1, 0, 0), u0, v0, u1, v1, tint, tint)
        self.add_quad((cx - hx, y_bot, cz - hz), (cx - hx, y_bot, cz + hz), (cx - hx, y_top, cz + hz), (cx - hx, y_top, cz - hz), (-1, 0, 0), u0, v0, u1, v1, tint, tint)
        self.add_quad((cx - hx, y_top, cz + hz), (cx + hx, y_top, cz + hz), (cx + hx, y_top, cz - hz), (cx - hx, y_top, cz - hz), (0, 1, 0), u0, v0, u1, v1, tint, tint)

    def add_dome(self, cx: float, y_base: float, cz: float, radius: float, height: float, tile_col: int, tile_row: int, tint=(1.0, 0.98, 0.94, 1.0)) -> None:
        u0, v0, u1, v1 = tile_uv_box(tile_col, tile_row)
        um, vm = (u0 + u1) * 0.5, (v0 + v1) * 0.5
        segs = 8
        rings = 3
        for r in range(rings):
            t0 = (r / rings) * (math.pi * 0.5)
            t1 = ((r + 1) / rings) * (math.pi * 0.5)
            rad0, y0 = math.cos(t0) * radius, y_base + math.sin(t0) * height
            rad1, y1 = math.cos(t1) * radius, y_base + math.sin(t1) * height
            for s in range(segs):
                a0 = (s / segs) * math.tau
                a1 = ((s + 1) / segs) * math.tau
                p0 = (cx + math.cos(a0) * rad0, y0, cz + math.sin(a0) * rad0)
                p1 = (cx + math.cos(a1) * rad0, y0, cz + math.sin(a1) * rad0)
                p2 = (cx + math.cos(a1) * rad1, y1, cz + math.sin(a1) * rad1)
                p3 = (cx + math.cos(a0) * rad1, y1, cz + math.sin(a0) * rad1)
                if r == rings - 1:
                    peak = (cx, y_base + height, cz)
                    n = compute_tri_normal(p1, p0, peak)
                    self.add_tri(p1, p0, peak, n, (u0, v1), (u1, v1), (um, v0), tint, tint, tint)
                else:
                    n = compute_tri_normal(p1, p0, p3)
                    self.add_quad(p1, p0, p3, p2, n, u0, v0, u1, v1, tint, tint)

def clean_polygon(pts: list[list[float]]) -> list[tuple[float, float]]:
    if len(pts) < 3:
        return []
    cleaned = []
    for p in pts:
        x, z = float(p[0]), float(p[1])
        if not cleaned or math.hypot(x - cleaned[-1][0], z - cleaned[-1][1]) > 0.25:
            cleaned.append((x, z))
    if len(cleaned) >= 2 and math.hypot(cleaned[0][0] - cleaned[-1][0], cleaned[0][1] - cleaned[-1][1]) < 0.25:
        cleaned.pop()
    if len(cleaned) < 3:
        return []

    simplified = []
    n = len(cleaned)
    for i in range(n):
        a = cleaned[(i - 1) % n]
        b = cleaned[i]
        c = cleaned[(i + 1) % n]
        cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        if abs(cross) > 1e-3:
            simplified.append(b)
    if len(simplified) >= 3:
        cleaned = simplified

    area2 = 0.0
    for i in range(len(cleaned)):
        x0, z0 = cleaned[i]
        x1, z1 = cleaned[(i + 1) % len(cleaned)]
        area2 += x0 * z1 - x1 * z0
    if abs(area2) < 4.0:
        return []
    if area2 > 0:
        cleaned.reverse()
    return cleaned

def point_in_tri_xz(p, a, b, c) -> bool:
    def sign(p1, p2, p3):
        return (p1[0] - p3[0]) * (p2[1] - p3[1]) - (p2[0] - p3[0]) * (p1[1] - p3[1])
    d1 = sign(p, a, b)
    d2 = sign(p, b, c)
    d3 = sign(p, c, a)
    has_neg = (d1 < -1e-7) or (d2 < -1e-7) or (d3 < -1e-7)
    has_pos = (d1 > 1e-7) or (d2 > 1e-7) or (d3 > 1e-7)
    return not (has_neg and has_pos)

def ear_clip_triangulate(poly: list[tuple[float, float]]) -> list[tuple[tuple[float, float], tuple[float, float], tuple[float, float]]]:
    if len(poly) < 3:
        return []
    verts = list(poly)
    tris = []
    guard = 0
    max_iter = len(verts) * len(verts) + 20
    while len(verts) > 3 and guard < max_iter:
        guard += 1
        ear_found = False
        n = len(verts)
        for i in range(n):
            a = verts[(i - 1) % n]
            b = verts[i]
            c = verts[(i + 1) % n]
            cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
            if cross >= -1e-7:
                continue
            contains = False
            for j in range(n):
                if j in ((i - 1) % n, i, (i + 1) % n):
                    continue
                if point_in_tri_xz(verts[j], a, b, c):
                    contains = True
                    break
            if not contains:
                tris.append((a, b, c))
                verts.pop(i)
                ear_found = True
                break
        if not ear_found:
            break

    if len(verts) == 3:
        tris.append((verts[0], verts[1], verts[2]))
        return tris

    xs = [p[0] for p in poly]
    zs = [p[1] for p in poly]
    x0, x1 = min(xs), max(xs)
    z0, z1 = min(zs), max(zs)
    return [((x0, z0), (x0, z1), (x1, z1)), ((x0, z0), (x1, z1), (x1, z0))]

def point_to_seg_dist(px: float, pz: float, ax: float, az: float, bx: float, bz: float) -> float:
    vx, vz = bx - ax, bz - az
    len2 = vx * vx + vz * vz
    if len2 < 1e-8:
        return math.hypot(px - ax, pz - az)
    t = max(0.0, min(1.0, ((px - ax) * vx + (pz - az) * vz) / len2))
    return math.hypot(px - (ax + t * vx), pz - (az + t * vz))

def point_in_any_tri(pt, tris) -> bool:
    for a, b, c in tris:
        if point_in_tri_xz(pt, a, b, c):
            return True
    return False

def point_clear_of_roads(px: float, pz: float, all_roads_info: list[tuple[float, float, float, float, float]], extra_margin: float) -> bool:
    for ax, az, bx, bz, hw in all_roads_info:
        if point_to_seg_dist(px, pz, ax, az, bx, bz) < (hw + extra_margin):
            return False
    return True

def infer_building_style_and_floors(bld: dict, poly: list[tuple[float, float]], road_segs: list[tuple[float, float, float, float, float]], mosque_pts: list[tuple[float, float]]) -> tuple[int, int, int, tuple[float, float, float, float], bool]:
    xs = [p[0] for p in poly]
    zs = [p[1] for p in poly]
    area = abs(sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))) * 0.5
    cx, cz = sum(xs) / len(xs), sum(zs) / len(zs)

    min_rd_dist = 999.0
    for ax, az, bx, bz, _ in road_segs:
        d = point_to_seg_dist(cx, cz, ax, az, bx, bz)
        if d < min_rd_dist:
            min_rd_dist = d

    b_type = bld.get("building", "yes")
    is_mosque = (b_type == "mosque")
    if not is_mosque:
        for mx, mz in mosque_pts:
            if math.hypot(cx - mx, cz - mz) < 18.0:
                is_mosque = True
                break

    seed = deterministic_rng_seed(int(bld.get("osm_id", 1)))
    h_src = bld.get("height_source", "estimated_default_2floors")
    if h_src in ("osm_height_tag", "osm_levels_tag"):
        floors = max(1, min(6, int(round(bld["height_m"] / 3.2))))
    elif is_mosque:
        floors = 2
    else:
        if area < 45.0:
            floors = 1
        elif area < 140.0:
            floors = 1 + (seed % 2)
        elif area < 380.0:
            floors = 2 + (seed % 2)
        else:
            floors = 2 + (seed % 3)
        if min_rd_dist < 18.0 and floors < 3 and area >= 80.0:
            floors += 1

    is_commercial = (min_rd_dist < 24.0) or b_type in ("commercial", "retail", "shop", "hotel", "office")
    if is_mosque:
        ground_tile = (3, 0)
        upper_tile = (3, 0)
    elif is_commercial:
        ground_tile = (seed % 2, 0)
        upper_tile = (seed % 3, 1)
    else:
        ground_tile = (2, 0)
        upper_tile = (seed % 3, 1)

    tints = [
        (1.00, 0.98, 0.94, 1.0),
        (0.94, 0.89, 0.82, 1.0),
        (1.00, 0.93, 0.85, 1.0),
        (0.90, 0.86, 0.80, 1.0),
    ]
    tint = (1.0, 0.99, 0.95, 1.0) if is_mosque else tints[(seed >> 4) % len(tints)]
    return floors, ground_tile[0], upper_tile[0], tint, is_mosque

def add_building_geometry(mb: MeshBuilder, poly: list[tuple[float, float]], floors: int, ground_col: int, upper_col: int, tint: tuple[float, float, float, float], has_awning: bool, is_mosque: bool, seed: int) -> None:
    floor_h = 3.2
    parapet_h = 0.65
    total_h = floors * floor_h

    n = len(poly)
    for f in range(floors):
        yb = f * floor_h
        yt = (f + 1) * floor_h
        t_col, t_row = (ground_col, 0) if f == 0 else (upper_col, 1)
        ao_bot = (0.76 * tint[0], 0.76 * tint[1], 0.76 * tint[2], 1.0) if f == 0 else tint
        c_top = tint

        for i in range(n):
            x0, z0 = poly[i]
            x1, z1 = poly[(i + 1) % n]
            seg_len = math.hypot(x1 - x0, z1 - z0)
            if seg_len < 0.2:
                continue
            nx = -(z1 - z0) / seg_len
            nz = (x1 - x0) / seg_len

            if seg_len < 2.2:
                u0, v0, u1, v1 = tile_uv_box(3, 1)
                mb.add_quad((x0, yb, z0), (x1, yb, z1), (x1, yt, z1), (x0, yt, z0), (nx, 0.0, nz), u0, v0, u1, v1, ao_bot, c_top)
            else:
                bays = max(1, min(8, int(round(seg_len / 4.2))))
                u0, v0, u1, v1 = tile_uv_box(t_col, t_row)
                for b_idx in range(bays):
                    t_a = b_idx / bays
                    t_b = (b_idx + 1) / bays
                    bx0, bz0 = x0 + (x1 - x0) * t_a, z0 + (z1 - z0) * t_a
                    bx1, bz1 = x0 + (x1 - x0) * t_b, z0 + (z1 - z0) * t_b
                    mb.add_quad((bx0, yb, bz0), (bx1, yb, bz1), (bx1, yt, bz1), (bx0, yt, bz0), (nx, 0.0, nz), u0, v0, u1, v1, ao_bot, c_top)

            if f == 0 and has_awning and not is_mosque and i == 0 and seg_len >= 4.0:
                aw_d = 0.95
                aw_y0 = 2.95
                aw_y1 = 2.60
                au0, av0, au1, av1 = tile_uv_box(1, 2)
                p0 = (x0, aw_y0, z0)
                p1 = (x1, aw_y0, z1)
                p2 = (x1 + nx * aw_d, aw_y1, z1 + nz * aw_d)
                p3 = (x0 + nx * aw_d, aw_y1, z0 + nz * aw_d)
                mb.add_quad(p3, p2, p1, p0, (nx * 0.35, 0.94, nz * 0.35), au0, av0, au1, av1, tint, tint)

    pu0, pv0, pu1, pv1 = tile_uv_box(3, 1)
    for i in range(n):
        x0, z0 = poly[i]
        x1, z1 = poly[(i + 1) % n]
        seg_len = math.hypot(x1 - x0, z1 - z0)
        if seg_len < 0.2:
            continue
        nx = -(z1 - z0) / seg_len
        nz = (x1 - x0) / seg_len
        mb.add_quad((x0, total_h, z0), (x1, total_h, z1), (x1, total_h + parapet_h, z1), (x0, total_h + parapet_h, z0), (nx, 0.0, nz), pu0, pv0, pu1, pv1, tint, tint)
        mb.add_quad((x1, total_h + 0.1, z1), (x0, total_h + 0.1, z0), (x0, total_h + parapet_h, z0), (x1, total_h + parapet_h, z1), (-nx, 0.0, -nz), pu0, pv0, pu1, pv1, tint, tint)

    ru0, rv0, ru1, rv1 = tile_uv_box(0, 2)
    xs = [p[0] for p in poly]
    zs = [p[1] for p in poly]
    min_x, max_x = min(xs), max(xs)
    min_z, max_z = min(zs), max(zs)
    span_x = max(1.0, max_x - min_x)
    span_z = max(1.0, max_z - min_z)
    roof_y = total_h + 0.05
    tris = ear_clip_triangulate(poly)
    for a, b, c in tris:
        uva = (ru0 + ((a[0] - min_x) / span_x) * (ru1 - ru0), rv0 + ((a[1] - min_z) / span_z) * (rv1 - rv0))
        uvb = (ru0 + ((b[0] - min_x) / span_x) * (ru1 - ru0), rv0 + ((b[1] - min_z) / span_z) * (rv1 - rv0))
        uvc = (ru0 + ((c[0] - min_x) / span_x) * (ru1 - ru0), rv0 + ((c[1] - min_z) / span_z) * (rv1 - rv0))
        mb.add_tri((a[0], roof_y, a[1]), (b[0], roof_y, b[1]), (c[0], roof_y, c[1]), (0.0, 1.0, 0.0), uva, uvb, uvc, tint, tint, tint)

    rcx = sum(xs) / len(xs)
    rcz = sum(zs) / len(zs)
    if is_mosque and point_in_any_tri((rcx, rcz), tris):
        dome_r = max(1.8, min(4.2, min(span_x, span_z) * 0.28))
        mb.add_dome(rcx, roof_y, rcz, dome_r, dome_r * 0.95, 3, 0, (0.98, 0.95, 0.85, 1.0))
        mx, mz = poly[0][0], poly[0][1]
        mb.add_box(mx, 0.0, mz, 2.0, total_h + 8.5, 2.0, 3, 0, tint)
        mb.add_dome(mx, total_h + 8.5, mz, 1.05, 1.8, 3, 0, (0.98, 0.95, 0.85, 1.0))
    elif span_x > 6.0 and span_z > 6.0 and point_in_any_tri((rcx, rcz), tris):
        if floors >= 2:
            mb.add_box(rcx, roof_y, rcz, min(3.2, span_x * 0.25), 2.1, min(3.2, span_z * 0.25), 3, 1, tint)
        tank_dx = 1.6 if (seed % 2 == 0) else -1.6
        if point_in_any_tri((rcx + tank_dx, rcz), tris):
            mb.add_box(rcx + tank_dx, roof_y, rcz, 1.1, 1.35, 1.1, 2, 2, (0.95, 0.97, 1.0, 1.0))

def add_streetlight(mb: MeshBuilder, px: float, pz: float, dir_to_road_x: float, dir_to_road_z: float) -> None:
    pole_tint = (0.42, 0.45, 0.50, 1.0)
    # Base collar sitting on sidewalk (y=0.20)
    mb.add_box(px, 0.16, pz, 0.34, 0.45, 0.34, 2, 2, (0.30, 0.32, 0.36, 1.0))
    mb.add_box(px, 0.20, pz, 0.16, 6.3, 0.16, 2, 2, pole_tint)
    arm_cx = px + dir_to_road_x * 0.72
    arm_cz = pz + dir_to_road_z * 0.72
    arm_sx = 1.45 if abs(dir_to_road_x) > abs(dir_to_road_z) else 0.14
    arm_sz = 1.45 if abs(dir_to_road_z) >= abs(dir_to_road_x) else 0.14
    mb.add_box(arm_cx, 6.38, arm_cz, arm_sx, 0.12, arm_sz, 2, 2, pole_tint)

    lx = px + dir_to_road_x * 1.25
    lz = pz + dir_to_road_z * 1.25
    mb.add_box(lx, 6.24, lz, 0.52, 0.16, 0.38, 2, 2, (0.28, 0.30, 0.34, 1.0))
    uv_lit = [(0.29, 0.04), (0.45, 0.04), (0.45, 0.05), (0.29, 0.05)]
    hy = 6.22
    mb.add_quad_uv_exact(
        (lx - 0.20, hy, lz - 0.16),
        (lx + 0.20, hy, lz - 0.16),
        (lx + 0.20, hy, lz + 0.16),
        (lx - 0.20, hy, lz + 0.16),
        (0.0, -1.0, 0.0),
        uv_lit[0], uv_lit[1], uv_lit[2], uv_lit[3],
        (1.0, 0.95, 0.82, 1.0)
    )

def add_road_and_curbed_sidewalk(mb: MeshBuilder, x0: float, z0: float, x1: float, z1: float, width: float, highway: str, all_road_segs: list[tuple[float, float, float, float, float]], props_collector: dict) -> None:
    dx, dz = x1 - x0, z1 - z0
    seg_len = math.hypot(dx, dz)
    if seg_len < 0.25:
        return
    rx = -dz / seg_len
    rz = dx / seg_len
    ext = min(0.70, width * 0.15)
    ux, uz = dx / seg_len, dz / seg_len
    sx0, sz0 = x0 - ux * ext, z0 - uz * ext
    sx1, sz1 = x1 + ux * ext, z1 + uz * ext
    hw = width * 0.5

    if highway in ("motorway", "trunk", "primary", "trunk_link", "primary_link"):
        t_col, t_row = 0, 3
        y = 0.05
        has_sidewalk = True
        sw_w = 2.1
        has_lamps = True
        has_palms = True
    elif highway in ("secondary", "tertiary", "tertiary_link", "residential", "unclassified"):
        t_col, t_row = 1, 3
        y = 0.04
        has_sidewalk = True
        sw_w = 1.65
        has_lamps = highway in ("secondary", "tertiary", "tertiary_link")
        has_palms = False
    else:
        t_col, t_row = 2, 3
        y = 0.03
        has_sidewalk = False
        sw_w = 0.0
        has_lamps = False
        has_palms = False

    u0, v0, u1, v1 = tile_uv_box(t_col, t_row)
    steps = max(1, int(math.ceil(seg_len / 6.0)))
    for s in range(steps):
        ta = s / steps
        tb = (s + 1) / steps
        ax, az = sx0 + (sx1 - sx0) * ta, sz0 + (sz1 - sz0) * ta
        bx, bz = sx0 + (sx1 - sx0) * tb, sz0 + (sz1 - sz0) * tb
        p0 = (ax - rx * hw, y, az - rz * hw)
        p1 = (ax + rx * hw, y, az + rz * hw)
        p2 = (bx + rx * hw, y, bz + rz * hw)
        p3 = (bx - rx * hw, y, bz - rz * hw)
        mb.add_quad(p0, p1, p2, p3, (0.0, 1.0, 0.0), u0, v0, u1, v1)

    if has_sidewalk:
        sw_y = 0.20
        bevel_w = 0.22
        su0, sv0, su1, sv1 = tile_uv_box(3, 2)
        cu0, cv0, cu1, cv1 = tile_uv_box(3, 1)
        curb_steps = max(1, int(math.ceil(seg_len / 3.2)))

        for side in (-1.0, 1.0):
            inner_edge = side * hw
            top_inner = side * (hw + bevel_w)
            top_outer = side * (hw + sw_w)

            # Top walking surface of sidewalk
            for s in range(steps):
                ta = s / steps
                tb = (s + 1) / steps
                ax, az = sx0 + (sx1 - sx0) * ta, sz0 + (sz1 - sz0) * ta
                bx, bz = sx0 + (sx1 - sx0) * tb, sz0 + (sz1 - sz0) * tb
                if side > 0:
                    q0 = (ax + rx * top_inner, sw_y, az + rz * top_inner)
                    q1 = (ax + rx * top_outer, sw_y, az + rz * top_outer)
                    q2 = (bx + rx * top_outer, sw_y, bz + rz * top_outer)
                    q3 = (bx + rx * top_inner, sw_y, bz + rz * top_inner)
                else:
                    q0 = (ax + rx * top_outer, sw_y, az + rz * top_outer)
                    q1 = (ax + rx * top_inner, sw_y, az + rz * top_inner)
                    q2 = (bx + rx * top_inner, sw_y, bz + rz * top_inner)
                    q3 = (bx + rx * top_outer, sw_y, bz + rz * top_outer)
                mb.add_quad(q0, q1, q2, q3, (0.0, 1.0, 0.0), su0, sv0, su1, sv1)

            # Painted alternating beveled curb face (walkable!) + outer edge drop
            for cs in range(curb_steps):
                ta = cs / curb_steps
                tb = (cs + 1) / curb_steps
                ax, az = sx0 + (sx1 - sx0) * ta, sz0 + (sz1 - sz0) * ta
                bx, bz = sx0 + (sx1 - sx0) * tb, sz0 + (sz1 - sz0) * tb
                curb_col = (0.94, 0.90, 0.80, 1.0) if (cs % 2 == 0) else (0.24, 0.24, 0.26, 1.0)
                if side > 0:
                    b0 = (ax + rx * inner_edge, y, az + rz * inner_edge)
                    b1 = (bx + rx * inner_edge, y, bz + rz * inner_edge)
                    t1 = (bx + rx * top_inner, sw_y, bz + rz * top_inner)
                    t0 = (ax + rx * top_inner, sw_y, az + rz * top_inner)
                    n_curb = compute_tri_normal(b0, b1, t1)
                    mb.add_quad(b0, b1, t1, t0, n_curb, cu0, cv0, cu1, cv1, curb_col, curb_col)

                    # Outer edge drop to ground
                    o0 = (bx + rx * top_outer, 0.0, bz + rz * top_outer)
                    o1 = (ax + rx * top_outer, 0.0, az + rz * top_outer)
                    ot1 = (ax + rx * top_outer, sw_y, az + rz * top_outer)
                    ot0 = (bx + rx * top_outer, sw_y, bz + rz * top_outer)
                    mb.add_quad(o0, o1, ot1, ot0, (rx, 0.0, rz), cu0, cv0, cu1, cv1, (0.85, 0.82, 0.78, 1.0), (0.85, 0.82, 0.78, 1.0))
                else:
                    b0 = (bx + rx * inner_edge, y, bz + rz * inner_edge)
                    b1 = (ax + rx * inner_edge, y, az + rz * inner_edge)
                    t1 = (ax + rx * top_inner, sw_y, az + rz * top_inner)
                    t0 = (bx + rx * top_inner, sw_y, bz + rz * top_inner)
                    n_curb = compute_tri_normal(b0, b1, t1)
                    mb.add_quad(b0, b1, t1, t0, n_curb, cu0, cv0, cu1, cv1, curb_col, curb_col)

                    o0 = (ax + rx * top_outer, 0.0, az + rz * top_outer)
                    o1 = (bx + rx * top_outer, 0.0, bz + rz * top_outer)
                    ot1 = (bx + rx * top_outer, sw_y, bz + rz * top_outer)
                    ot0 = (ax + rx * top_outer, sw_y, az + rz * top_outer)
                    mb.add_quad(o0, o1, ot1, ot0, (-rx, 0.0, -rz), cu0, cv0, cu1, cv1, (0.85, 0.82, 0.78, 1.0), (0.85, 0.82, 0.78, 1.0))

    # Streetlights (clear of intersecting roads)
    if has_lamps and seg_len >= 20.0:
        lamp_count = max(1, int(seg_len // 44.0))
        for li in range(lamp_count):
            t_pos = (li + 0.5) / lamp_count
            side = 1.0 if (li % 2 == 0) else -1.0
            lx = x0 + dx * t_pos + rx * side * (hw + 0.65)
            lz = z0 + dz * t_pos + rz * side * (hw + 0.65)
            if point_clear_of_roads(lx, lz, all_road_segs, 0.35):
                add_streetlight(mb, lx, lz, -rx * side, -rz * side)
                if has_palms and li % 2 == 0:
                    px = x0 + dx * t_pos + rx * (-side) * (hw + sw_w - 0.6)
                    pz = z0 + dz * t_pos + rz * (-side) * (hw + sw_w - 0.6)
                    if point_clear_of_roads(px, pz, all_road_segs, 0.8):
                        props_collector["palms"].append([round(px, 2), 0.20, round(pz, 2), 0.95])
                        props_collector["planters"].append([round(px, 2), 0.20, round(pz, 2)])

    # Sidewalk bollards near major streets for urban realism
    if has_palms and seg_len >= 32.0:
        bx = x0 + dx * 0.25 + rx * (hw + 0.45)
        bz = z0 + dz * 0.25 + rz * (hw + 0.45)
        if point_clear_of_roads(bx, bz, all_road_segs, 0.25):
            props_collector["bollards"].append([round(bx, 2), 0.20, round(bz, 2)])

def generate_procedural_fill_buildings(ch: dict, road_segs: list[tuple[float, float, float, float, float]], existing_polys: list[list[tuple[float, float]]]) -> list[dict]:
    if ch["data_status"] != "ROADS_ONLY_SPARSE":
        return []
    b = ch["bounds"]
    cx, cz = ch["chunk_x"], ch["chunk_z"]
    seed = deterministic_rng_seed(cx * 73856093 ^ cz * 19349663)
    fill_list = []
    for gx in range(4):
        for gz in range(4):
            sub_seed = (seed + gx * 31 + gz * 97) & 0xFFFFFFFF
            if (sub_seed % 10) < 4:
                continue
            px = b["min_x"] + 25.0 + gx * 45.0 + ((sub_seed % 9) - 4)
            pz = b["min_z"] + 25.0 + gz * 45.0 + (((sub_seed >> 4) % 9) - 4)
            w = 9.0 + (sub_seed % 7)
            d = 8.0 + ((sub_seed >> 3) % 6)

            near_road = False
            too_far = True
            for ax, az, bx, bz, hw in road_segs:
                dist = point_to_seg_dist(px, pz, ax, az, bx, bz)
                if dist < (hw + 6.5):
                    near_road = True
                    break
                if dist < 42.0:
                    too_far = False
            if near_road or too_far:
                continue

            overlap = False
            for ep in existing_polys:
                exs = [p[0] for p in ep]
                ezs = [p[1] for p in ep]
                if min(exs) - 6.0 < px < max(exs) + 6.0 and min(ezs) - 6.0 < pz < max(ezs) + 6.0:
                    overlap = True
                    break
            if overlap:
                continue

            hx, hz = w * 0.5, d * 0.5
            poly = [
                [px - hx, pz - hz],
                [px - hx, pz + hz],
                [px + hx, pz + hz],
                [px + hx, pz - hz],
            ]
            fill_list.append({
                "osm_id": 900000000 + abs(cx) * 10000 + abs(cz) * 100 + gx * 4 + gz,
                "classification": "Procedural_Yemeni_Fill",
                "building": "residential",
                "height_m": 3.2 * (1 + (sub_seed % 2)),
                "height_source": "procedural_fill",
                "polygon": poly,
            })
    return fill_list

def export_glb(meshes_dict: dict[str, MeshBuilder], out_path: str) -> None:
    bin_buf = bytearray()
    buffer_views = []
    accessors = []
    gltf_meshes = []
    gltf_nodes = []

    def append_bytes(raw_bytes: bytes, target: int | None = None) -> int:
        offset = len(bin_buf)
        bin_buf.extend(raw_bytes)
        while len(bin_buf) % 4 != 0:
            bin_buf.append(0)
        bv_idx = len(buffer_views)
        bv = {"buffer": 0, "byteOffset": offset, "byteLength": len(raw_bytes)}
        if target is not None:
            bv["target"] = target
        buffer_views.append(bv)
        return bv_idx

    for node_name, mb in meshes_dict.items():
        if not mb.indices:
            continue
        pos_bytes = b"".join(struct.pack("<fff", *p) for p in mb.positions)
        nrm_bytes = b"".join(struct.pack("<fff", *n) for n in mb.normals)
        uv_bytes = b"".join(struct.pack("<ff", *u) for u in mb.uvs)
        col_bytes = b"".join(struct.pack("<ffff", *c) for c in mb.colors)
        idx_bytes = b"".join(struct.pack("<I", i) for i in mb.indices)

        min_p = [min(p[k] for p in mb.positions) for k in range(3)]
        max_p = [max(p[k] for p in mb.positions) for k in range(3)]

        bv_pos = append_bytes(pos_bytes, 34962)
        bv_nrm = append_bytes(nrm_bytes, 34962)
        bv_uv = append_bytes(uv_bytes, 34962)
        bv_col = append_bytes(col_bytes, 34962)
        bv_idx = append_bytes(idx_bytes, 34963)

        count_v = len(mb.positions)
        count_i = len(mb.indices)

        acc_pos = len(accessors)
        accessors.append({"bufferView": bv_pos, "componentType": 5126, "count": count_v, "type": "VEC3", "min": min_p, "max": max_p})
        acc_nrm = len(accessors)
        accessors.append({"bufferView": bv_nrm, "componentType": 5126, "count": count_v, "type": "VEC3"})
        acc_uv = len(accessors)
        accessors.append({"bufferView": bv_uv, "componentType": 5126, "count": count_v, "type": "VEC2"})
        acc_col = len(accessors)
        accessors.append({"bufferView": bv_col, "componentType": 5126, "count": count_v, "type": "VEC4"})
        acc_idx = len(accessors)
        accessors.append({"bufferView": bv_idx, "componentType": 5125, "count": count_i, "type": "SCALAR"})

        m_idx = len(gltf_meshes)
        gltf_meshes.append({
            "name": node_name,
            "primitives": [{
                "attributes": {
                    "POSITION": acc_pos,
                    "NORMAL": acc_nrm,
                    "TEXCOORD_0": acc_uv,
                    "COLOR_0": acc_col,
                },
                "indices": acc_idx,
                "material": 0,
            }],
        })
        gltf_nodes.append({"name": node_name, "mesh": m_idx})

    gltf = {
        "asset": {"version": "2.0", "generator": "MaribOpenWorld-GLB-Builder"},
        "scene": 0,
        "scenes": [{"nodes": list(range(len(gltf_nodes)))}],
        "nodes": gltf_nodes,
        "meshes": gltf_meshes,
        "materials": [{"name": "MaribAtlasMat", "pbrMetallicRoughness": {"metallicFactor": 0.0, "roughnessFactor": 0.9}}],
        "buffers": [{"byteLength": len(bin_buf)}],
        "bufferViews": buffer_views,
        "accessors": accessors,
    }
    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_buf)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total_len))
        f.write(struct.pack("<II", len(json_bytes), 0x4E4F534A))
        f.write(json_bytes)
        f.write(struct.pack("<II", len(bin_buf), 0x004E4942))
        f.write(bin_buf)

def build_chunk(ch: dict, out_dir: str, props_collector: dict) -> tuple[int, int]:
    cx, cz = ch["chunk_x"], ch["chunk_z"]
    b = ch["bounds"]

    ground_mb = MeshBuilder()
    city_mb = MeshBuilder()

    du0, dv0, du1, dv1 = tile_uv_box(3, 3)
    is_empty = (ch["data_status"] == "NO_DATA_EMPTY")
    grid_n = 8 if is_empty else 4
    step = 200.0 / grid_n
    seed = deterministic_rng_seed(cx * 31337 ^ cz * 9191)
    amp = 1.8 + (seed % 18) * 0.1 if is_empty else 0.0

    def dune_y(ix: int, iz: int) -> float:
        if not is_empty:
            return 0.0
        u = ix / grid_n
        v = iz / grid_n
        taper = math.sin(math.pi * u) * math.sin(math.pi * v)
        wave = 0.6 + 0.4 * math.sin(u * math.pi * 2.0 + (seed % 7)) * math.cos(v * math.pi * 2.0)
        return round(amp * taper * wave, 3)

    for ix in range(grid_n):
        for iz in range(grid_n):
            x0, x1 = b["min_x"] + ix * step, b["min_x"] + (ix + 1) * step
            z0, z1 = b["min_z"] + iz * step, b["min_z"] + (iz + 1) * step
            p00 = (x0, dune_y(ix, iz), z0)
            p01 = (x0, dune_y(ix, iz + 1), z1)
            p11 = (x1, dune_y(ix + 1, iz + 1), z1)
            p10 = (x1, dune_y(ix + 1, iz), z0)
            n1 = compute_tri_normal(p00, p01, p11)
            n2 = compute_tri_normal(p00, p11, p10)
            c_sand = (1.0, 0.98, 0.95, 1.0) if not is_empty else (0.96, 0.92, 0.86, 1.0)
            ground_mb.add_tri(p00, p01, p11, n1, (du0, dv0), (du0, dv1), (du1, dv1), c_sand, c_sand, c_sand)
            ground_mb.add_tri(p00, p11, p10, n2, (du0, dv0), (du1, dv1), (du1, dv0), c_sand, c_sand, c_sand)

    # Collect all road segments in this chunk first for intersection safety
    road_entries = []
    all_road_segs: list[tuple[float, float, float, float, float]] = []
    for rd in ch["roads"]:
        hw = rd.get("highway", "residential")
        w = effective_road_width(hw, float(rd.get("width_m", 6.0)))
        for seg in rd.get("segments", []):
            x0, z0 = float(seg[0][0]), float(seg[0][1])
            x1, z1 = float(seg[1][0]), float(seg[1][1])
            road_entries.append((x0, z0, x1, z1, w, hw))
            all_road_segs.append((x0, z0, x1, z1, w * 0.5))

    for x0, z0, x1, z1, w, hw in road_entries:
        add_road_and_curbed_sidewalk(city_mb, x0, z0, x1, z1, w, hw, all_road_segs, props_collector)

    mosque_pts: list[tuple[float, float]] = []
    for lm in ch.get("landmarks", []):
        if lm.get("category") == "place_of_worship":
            mosque_pts.append((float(lm.get("x", 0.0)), float(lm.get("z", 0.0))))

    clean_polys = []
    osm_count = 0
    for bld in ch["buildings"]:
        poly = clean_polygon(bld.get("polygon", []))
        if not poly:
            continue
        clean_polys.append(poly)
        osm_count += 1
        floors, g_col, u_col, tint, is_mosque = infer_building_style_and_floors(bld, poly, all_road_segs, mosque_pts)
        b_seed = deterministic_rng_seed(int(bld.get("osm_id", 1)))
        add_building_geometry(city_mb, poly, floors, g_col, u_col, tint, has_awning=(g_col in (0, 1)), is_mosque=is_mosque, seed=b_seed)

    fill_blds = generate_procedural_fill_buildings(ch, all_road_segs, clean_polys)
    fill_count = 0
    for fb in fill_blds:
        poly = clean_polygon(fb["polygon"])
        if not poly:
            continue
        fill_count += 1
        floors, g_col, u_col, tint, _ = infer_building_style_and_floors(fb, poly, all_road_segs, [])
        add_building_geometry(city_mb, poly, floors, g_col, u_col, tint, has_awning=False, is_mosque=False, seed=int(fb["osm_id"]))

    meshes = {
        "DesertGround-col": ground_mb,
        "CityArchitecture-col": city_mb,
    }
    out_path = os.path.join(out_dir, f"chunk_{cx}_{cz}.glb")
    export_glb(meshes, out_path)
    return osm_count, fill_count

def find_safe_spawn(manifest: dict) -> list[float]:
    best_dist = 1e9
    best_pt = [0.0, 0.25, 0.0]
    for cs in manifest["chunks"]:
        cx, cz = cs["chunk"]
        if abs(cx) > 1 or abs(cz) > 1:
            continue
        with open(cs["file"], "r", encoding="utf-8") as cf:
            ch = json.load(cf)
        for rd in ch["roads"]:
            for seg in rd["segments"]:
                mx = 0.5 * (float(seg[0][0]) + float(seg[1][0]))
                mz = 0.5 * (float(seg[0][1]) + float(seg[1][1]))
                d = math.hypot(mx, mz)
                if d < best_dist:
                    best_dist = d
                    best_pt = [round(mx, 2), 0.35, round(mz, 2)]
    return best_pt

def main() -> int:
    with open("maps/processed/marib_manifest.json", "r", encoding="utf-8") as mf:
        manifest = json.load(mf)
    out_dir = "maps/chunks_glb"
    os.makedirs(out_dir, exist_ok=True)
    props_collector = {"safe_spawn": find_safe_spawn(manifest), "palms": [], "planters": [], "bollards": []}

    total_osm = 0
    total_fill = 0
    for cs in manifest["chunks"]:
        with open(cs["file"], "r", encoding="utf-8") as cf:
            ch = json.load(cf)
        o_cnt, f_cnt = build_chunk(ch, out_dir, props_collector)
        total_osm += o_cnt
        total_fill += f_cnt

    with open("maps/processed/marib_props.json", "w", encoding="utf-8") as pf:
        json.dump(props_collector, pf)
    print(f"Built {len(manifest['chunks'])} .glb chunks | OSM: {total_osm} | Fill: {total_fill} | Palms: {len(props_collector['palms'])} | Spawn: {props_collector['safe_spawn']}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
