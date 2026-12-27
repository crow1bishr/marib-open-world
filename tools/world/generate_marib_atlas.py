#!/usr/bin/env python3
"""
Generate an authentic Yemeni/Marib 4x4 Texture Atlas (2048x2048) with wider,
crisp lane markings, detailed Yemeni shopfronts/stonework, curbed sidewalks,
and matching nighttime Emission Mask (2048x2048).
"""
import os
import random
from PIL import Image, ImageDraw

ATLAS_SIZE = 2048
CELL = 512

def cell_origin(col: int, row: int) -> tuple[int, int]:
    return col * CELL, row * CELL

def add_grain(draw: ImageDraw.ImageDraw, x0: int, y0: int, base_col: tuple[int, int, int], rng: random.Random, count: int = 1800, var: int = 16) -> None:
    for _ in range(count):
        px = x0 + rng.randint(0, CELL - 1)
        py = y0 + rng.randint(0, CELL - 1)
        w = rng.randint(2, 9)
        h = rng.randint(1, 5)
        d = rng.randint(-var, var)
        c = tuple(max(0, min(255, base_col[i] + d)) for i in range(3))
        draw.rectangle([px, py, min(x0 + CELL - 1, px + w), min(y0 + CELL - 1, py + h)], fill=c)

def draw_window(draw: ImageDraw.ImageDraw, em_draw: ImageDraw.ImageDraw, cx: int, cy: int, w: int, h: int, arched: bool, rng: random.Random) -> None:
    trim = (234, 226, 212)
    frame = (84, 62, 46)
    glass = (30, 42, 54)
    lit = rng.random() < 0.60
    em_col = (240, 192, 108) if lit else (0, 0, 0)

    draw.rectangle([cx - w // 2 - 8, cy - h // 2 - 8, cx + w // 2 + 8, cy + h // 2 + 8], fill=trim)
    if arched:
        arch_r = w // 2 + 8
        draw.pieslice([cx - arch_r, cy - h // 2 - arch_r, cx + arch_r, cy - h // 2 + arch_r], 180, 360, fill=trim)
        draw.pieslice([cx - w // 2, cy - h // 2 - w // 2, cx + w // 2, cy - h // 2 + w // 2], 180, 360, fill=(215, 200, 175))

    draw.rectangle([cx - w // 2, cy - h // 2, cx + w // 2, cy + h // 2], fill=frame)
    draw.rectangle([cx - w // 2 + 6, cy - h // 2 + 6, cx + w // 2 - 6, cy + h // 2 - 6], fill=glass)
    draw.line([(cx, cy - h // 2 + 4), (cx, cy + h // 2 - 4)], fill=frame, width=5)
    draw.line([(cx - w // 2 + 4, cy), (cx + w // 2 - 4, cy)], fill=frame, width=4)

    if lit:
        em_draw.rectangle([cx - w // 2 + 8, cy - h // 2 + 8, cx + w // 2 - 8, cy + h // 2 - 8], fill=em_col)

def main() -> None:
    rng = random.Random(4532302)
    img = Image.new("RGB", (ATLAS_SIZE, ATLAS_SIZE), (185, 160, 128))
    em = Image.new("RGB", (ATLAS_SIZE, ATLAS_SIZE), (0, 0, 0))
    draw = ImageDraw.Draw(img)
    em_draw = ImageDraw.Draw(em)

    # Row 0: Ground-floor Shopfronts & Stone Plinths
    x0, y0 = cell_origin(0, 0)
    draw.rectangle([x0, y0, x0 + CELL, y0 + CELL], fill=(198, 174, 142))
    add_grain(draw, x0, y0, (198, 174, 142), rng)
    draw.rectangle([x0, y0, x0 + CELL, y0 + 82], fill=(165, 138, 105))
    draw.rectangle([x0 + 48, y0 + 70, x0 + CELL - 48, y0 + 128], fill=(30, 78, 108))
    em_draw.rectangle([x0 + 54, y0 + 76, x0 + CELL - 54, y0 + 122], fill=(160, 190, 210))
    draw.rectangle([x0 + 56, y0 + 140, x0 + CELL - 56, y0 + CELL], fill=(54, 96, 122))
    for sy in range(y0 + 152, y0 + CELL, 22):
        draw.line([(x0 + 58, sy), (x0 + CELL - 58, sy)], fill=(36, 66, 86), width=4)

    x0, y0 = cell_origin(1, 0)
    draw.rectangle([x0, y0, x0 + CELL, y0 + CELL], fill=(186, 150, 108))
    add_grain(draw, x0, y0, (186, 150, 108), rng)
    draw.rectangle([x0 + 42, y0 + 62, x0 + CELL - 42, y0 + 122], fill=(115, 48, 32))
    em_draw.rectangle([x0 + 48, y0 + 68, x0 + CELL - 48, y0 + 116], fill=(235, 175, 95))
    draw.rectangle([x0 + 64, y0 + 144, x0 + CELL - 64, y0 + CELL], fill=(42, 34, 28))
    em_draw.rectangle([x0 + 78, y0 + 158, x0 + CELL - 78, y0 + CELL - 24], fill=(225, 180, 105))
    draw.rectangle([x0 + 64, y0 + 144, x0 + CELL - 64, y0 + 178], fill=(160, 125, 80))

    x0, y0 = cell_origin(2, 0)
    draw.rectangle([x0, y0, x0 + CELL, y0 + CELL], fill=(192, 168, 134))
    add_grain(draw, x0, y0, (192, 168, 134), rng)
    for sy in range(y0 + 260, y0 + CELL, 48):
        draw.line([(x0, sy), (x0 + CELL, sy)], fill=(138, 116, 90), width=4)
        offset = 64 if ((sy // 48) % 2 == 0) else 0
        for sx in range(x0 + offset, x0 + CELL, 128):
            draw.line([(sx, sy), (sx, min(y0 + CELL, sy + 48))], fill=(138, 116, 90), width=4)
    draw.rectangle([x0 + 185, y0 + 195, x0 + 325, y0 + CELL], fill=(92, 62, 42))
    draw_window(draw, em_draw, x0 + 100, y0 + 165, 76, 96, False, rng)
    draw_window(draw, em_draw, x0 + 412, y0 + 165, 76, 96, False, rng)

    x0, y0 = cell_origin(3, 0)
    draw.rectangle([x0, y0, x0 + CELL, y0 + CELL], fill=(218, 206, 184))
    add_grain(draw, x0, y0, (218, 206, 184), rng, var=10)
    draw.rectangle([x0, y0 + 26, x0 + CELL, y0 + 54], fill=(172, 146, 108))
    draw_window(draw, em_draw, x0 + 150, y0 + 240, 104, 170, True, rng)
    draw_window(draw, em_draw, x0 + 362, y0 + 240, 104, 170, True, rng)

    # Row 1: Upper Floors
    x0, y0 = cell_origin(0, 1)
    draw.rectangle([x0, y0, x0 + CELL, y0 + CELL], fill=(206, 182, 148))
    add_grain(draw, x0, y0, (206, 182, 148), rng)
    draw.rectangle([x0, y0, x0 + CELL, y0 + 24], fill=(178, 154, 120))
    draw_window(draw, em_draw, x0 + 145, y0 + 250, 110, 145, False, rng)
    draw_window(draw, em_draw, x0 + 367, y0 + 250, 110, 145, False, rng)

    x0, y0 = cell_origin(1, 1)
    draw.rectangle([x0, y0, x0 + CELL, y0 + CELL], fill=(190, 154, 114))
    add_grain(draw, x0, y0, (190, 154, 114), rng)
    for sy in range(y0, y0 + CELL, 64):
        draw.line([(x0, sy), (x0 + CELL, sy)], fill=(158, 124, 88), width=3)
    draw_window(draw, em_draw, x0 + 145, y0 + 275, 108, 140, True, rng)
    draw_window(draw, em_draw, x0 + 367, y0 + 275, 108, 140, True, rng)

    x0, y0 = cell_origin(2, 1)
    draw.rectangle([x0, y0, x0 + CELL, y0 + CELL], fill=(214, 202, 184))
    add_grain(draw, x0, y0, (214, 202, 184), rng, var=12)
    draw.rectangle([x0, y0 + 440, x0 + CELL, y0 + CELL], fill=(178, 164, 146))
    draw_window(draw, em_draw, x0 + 145, y0 + 235, 125, 155, False, rng)
    draw_window(draw, em_draw, x0 + 367, y0 + 235, 125, 155, False, rng)

    x0, y0 = cell_origin(3, 1)
    draw.rectangle([x0, y0, x0 + CELL, y0 + CELL], fill=(198, 174, 140))
    add_grain(draw, x0, y0, (198, 174, 140), rng, count=2400, var=18)
    draw.rectangle([x0, y0, x0 + CELL, y0 + 34], fill=(168, 144, 112))

    # Row 2: Roofs, Awnings, Utilities, Interlocking Sidewalk Tiles
    x0, y0 = cell_origin(0, 2)
    draw.rectangle([x0, y0, x0 + CELL, y0 + CELL], fill=(182, 168, 146))
    add_grain(draw, x0, y0, (182, 168, 146), rng, count=3000, var=18)

    x0, y0 = cell_origin(1, 2)
    for idx, sx in enumerate(range(x0, x0 + CELL, 64)):
        col = (44, 92, 118) if idx % 2 == 0 else (216, 196, 164)
        draw.rectangle([sx, y0, min(x0 + CELL, sx + 64), y0 + CELL], fill=col)

    x0, y0 = cell_origin(2, 2)
    draw.rectangle([x0, y0, x0 + CELL, y0 + CELL], fill=(215, 218, 222))
    add_grain(draw, x0, y0, (215, 218, 222), rng, count=1000, var=10)
    draw.rectangle([x0 + 40, y0 + 40, x0 + CELL - 40, y0 + 120], fill=(175, 185, 195))

    # (3,2) Sidewalk interlocking paving blocks
    x0, y0 = cell_origin(3, 2)
    draw.rectangle([x0, y0, x0 + CELL, y0 + CELL], fill=(196, 182, 160))
    add_grain(draw, x0, y0, (196, 182, 160), rng, count=2200, var=14)
    for gy in range(y0, y0 + CELL, 64):
        draw.line([(x0, gy), (x0 + CELL, gy)], fill=(150, 136, 118), width=4)
    for gx in range(x0, x0 + CELL, 64):
        draw.line([(gx, y0), (gx, y0 + CELL)], fill=(150, 136, 118), width=4)

    # Row 3: Wider, Crisp Lane-Marked Roads & Desert Ground
    # (0,3) Main Highway / Primary Asphalt (Bold double-yellow center divider + bold white shoulder lines!)
    x0, y0 = cell_origin(0, 3)
    draw.rectangle([x0, y0, x0 + CELL, y0 + CELL], fill=(58, 60, 64))
    add_grain(draw, x0, y0, (58, 60, 64), rng, count=3400, var=12)
    # Sandy shoulder edges
    draw.rectangle([x0, y0, x0 + 24, y0 + CELL], fill=(154, 134, 108))
    draw.rectangle([x0 + CELL - 24, y0, x0 + CELL, y0 + CELL], fill=(154, 134, 108))
    # Bold white edge lane lines
    draw.rectangle([x0 + 34, y0, x0 + 50, y0 + CELL], fill=(238, 236, 230))
    draw.rectangle([x0 + CELL - 50, y0, x0 + CELL - 34, y0 + CELL], fill=(238, 236, 230))
    # Wide dashed double-yellow center line
    for dy in range(y0 + 18, y0 + CELL, 128):
        draw.rectangle([x0 + CELL // 2 - 20, dy, x0 + CELL // 2 - 5, min(y0 + CELL, dy + 78)], fill=(238, 194, 52))
        draw.rectangle([x0 + CELL // 2 + 5, dy, x0 + CELL // 2 + 20, min(y0 + CELL, dy + 78)], fill=(238, 194, 52))

    # (1,3) Secondary / Residential Asphalt (Crisp white dashed center + shoulder lines!)
    x0, y0 = cell_origin(1, 3)
    draw.rectangle([x0, y0, x0 + CELL, y0 + CELL], fill=(72, 72, 76))
    add_grain(draw, x0, y0, (72, 72, 76), rng, count=3000, var=14)
    draw.rectangle([x0, y0, x0 + 20, y0 + CELL], fill=(164, 142, 114))
    draw.rectangle([x0 + CELL - 20, y0, x0 + CELL, y0 + CELL], fill=(164, 142, 114))
    draw.rectangle([x0 + 28, y0, x0 + 38, y0 + CELL], fill=(224, 222, 214))
    draw.rectangle([x0 + CELL - 38, y0, x0 + CELL - 28, y0 + CELL], fill=(224, 222, 214))
    for dy in range(y0 + 20, y0 + CELL, 128):
        draw.rectangle([x0 + CELL // 2 - 10, dy, x0 + CELL // 2 + 10, min(y0 + CELL, dy + 72)], fill=(236, 232, 220))

    # (2,3) Unpaved Track / Dirt Street
    x0, y0 = cell_origin(2, 3)
    draw.rectangle([x0, y0, x0 + CELL, y0 + CELL], fill=(176, 148, 112))
    add_grain(draw, x0, y0, (176, 148, 112), rng, count=3200, var=18)
    draw.rectangle([x0 + 110, y0, x0 + 175, y0 + CELL], fill=(154, 126, 92))
    draw.rectangle([x0 + CELL - 175, y0, x0 + CELL - 110, y0 + CELL], fill=(154, 126, 92))

    # (3,3) Desert Sand Ground
    x0, y0 = cell_origin(3, 3)
    draw.rectangle([x0, y0, x0 + CELL, y0 + CELL], fill=(208, 180, 138))
    add_grain(draw, x0, y0, (208, 180, 138), rng, count=4200, var=16)

    os.makedirs("assets/textures", exist_ok=True)
    img.save("assets/textures/marib_city_atlas.png", "PNG")
    em.save("assets/textures/marib_city_emission.png", "PNG")
    print("Generated upgraded assets/textures/marib_city_atlas.png and marib_city_emission.png")

if __name__ == "__main__":
    main()
