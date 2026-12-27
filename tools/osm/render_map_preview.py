#!/usr/bin/env python3
"""
Render 3 verification PNG maps for browser review in GitHub:
  1. maps/preview/marib_osm_overview.png (3.2km x 3.2km full grid)
  2. maps/preview/marib_data_gaps.png    (Chunk completeness heatmap)
  3. maps/preview/marib_center_zoom.png  (1km x 1km center close-up)
"""
import json
import os
import sys
from PIL import Image, ImageDraw

IMG_SIZE = 1600

def world_to_px(x: float, z: float, half_span: float) -> tuple[float, float]:
    # +X East -> right; -Z North -> up (y=0 at top of PNG, so +Z goes down!)
    px = ((x + half_span) / (2.0 * half_span)) * IMG_SIZE
    pz = ((z + half_span) / (2.0 * half_span)) * IMG_SIZE
    return px, pz

def road_color_width(hw: str) -> tuple[tuple[int, int, int], int]:
    if hw in ("motorway", "trunk", "primary"):
        return (230, 130, 40), 5
    if hw in ("secondary", "tertiary"):
        return (205, 170, 90), 3
    if hw in ("residential", "unclassified", "service"):
        return (120, 125, 135), 2
    return (160, 140, 110), 1

def draw_map(manifest: dict, chunks_data: list[dict], out_path: str, half_span: float, show_heatmap: bool) -> None:
    img = Image.new("RGBA", (IMG_SIZE, IMG_SIZE), (242, 232, 212, 255))
    draw = ImageDraw.Draw(img, "RGBA")

    chunk_size = manifest["chunk_size_m"]
    status_fills = {
        "WELL_MAPPED": (80, 185, 110, 80),
        "ROADS_ONLY_SPARSE": (235, 190, 60, 80),
        "BUILDINGS_NO_ROADS": (120, 160, 220, 80),
        "NO_DATA_EMPTY": (215, 85, 85, 55),
    }

    # Chunk grid & optional gap heatmap
    for ch in chunks_data:
        b = ch["bounds"]
        x0, y0 = world_to_px(b["min_x"], b["min_z"], half_span)
        x1, y1 = world_to_px(b["max_x"], b["max_z"], half_span)
        if x1 < 0 or x0 > IMG_SIZE or y1 < 0 or y0 > IMG_SIZE:
            continue
        if show_heatmap:
            fill = status_fills.get(ch["data_status"], (200, 200, 200, 40))
            draw.rectangle([x0, y0, x1, y1], fill=fill)
        draw.rectangle([x0, y0, x1, y1], outline=(195, 180, 155, 140), width=1)

    # Buildings
    for ch in chunks_data:
        for bld in ch["buildings"]:
            poly = [world_to_px(p[0], p[1], half_span) for p in bld["polygon"]]
            if len(poly) >= 3:
                draw.polygon(poly, fill=(135, 96, 62, 230), outline=(85, 58, 35, 255))

    # Roads
    for ch in chunks_data:
        for rd in ch["roads"]:
            col, w = road_color_width(rd["highway"])
            for seg in rd["segments"]:
                p0 = world_to_px(seg[0][0], seg[0][1], half_span)
                p1 = world_to_px(seg[1][0], seg[1][1], half_span)
                draw.line([p0, p1], fill=col + (255,), width=w)

    # Landmarks
    for ch in chunks_data:
        for lm in ch["landmarks"]:
            lx, ly = world_to_px(lm["x"], lm["z"], half_span)
            if 0 <= lx <= IMG_SIZE and 0 <= ly <= IMG_SIZE:
                draw.ellipse([lx - 4, ly - 4, lx + 4, ly + 4], fill=(25, 145, 70, 255), outline=(255, 255, 255, 255))

    # Origin crosshair (15.45788, 45.32302) -> (0, 0)
    ox, oy = world_to_px(0.0, 0.0, half_span)
    draw.line([(ox - 16, oy), (ox + 16, oy)], fill=(220, 30, 30, 255), width=3)
    draw.line([(ox, oy - 16), (ox, oy + 16)], fill=(220, 30, 30, 255), width=3)

    img.convert("RGB").save(out_path, "PNG")
    print(f"Generated preview image: {out_path}")

def main() -> int:
    with open("maps/processed/marib_manifest.json", "r", encoding="utf-8") as mf:
        manifest = json.load(mf)
    chunks_data = []
    for cs in manifest["chunks"]:
        with open(cs["file"], "r", encoding="utf-8") as cf:
            chunks_data.append(json.load(cf))

    os.makedirs("maps/preview", exist_ok=True)
    draw_map(manifest, chunks_data, "maps/preview/marib_osm_overview.png", half_span=1600.0, show_heatmap=False)
    draw_map(manifest, chunks_data, "maps/preview/marib_data_gaps.png", half_span=1600.0, show_heatmap=True)
    draw_map(manifest, chunks_data, "maps/preview/marib_center_zoom.png", half_span=500.0, show_heatmap=False)
    return 0

if __name__ == "__main__":
    sys.exit(main())
