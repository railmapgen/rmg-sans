#!/usr/bin/env python3
"""Build and verify RMG Sans (TTF and WOFF2) from upstream Inter TTF sources."""

from __future__ import annotations

import argparse
import copy
from io import BytesIO
import json
import math
from pathlib import Path
import sys

from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont


ROOT = Path(__file__).resolve().parents[1]
SOURCE_FONT_DIR = ROOT / "sources"
DIST_TTF_DIR = ROOT / "dist" / "ttf"
DIST_WOFF2_DIR = ROOT / "dist" / "woff2"
CONFIG_PATH = Path(__file__).resolve().with_name("config.json")


def variation_sequences(font: TTFont) -> dict[tuple[int, int], str | bool | None]:
    # TrueType fonts with post format 3.0 omit glyph names, so compare presence instead of names.
    has_glyph_names = "CFF " in font or "CFF2" in font or font["post"].formatType != 3.0
    return {
        (base, selector): (glyph if has_glyph_names else glyph is not None)
        for table in font["cmap"].tables
        if table.format == 14
        for selector, pairs in table.uvsDict.items()
        for base, glyph in pairs
    }


# Standard neo-grotesque advance-width tables in em units (99 characters:
# printable ASCII 0x20-0x7E plus common transit punctuation · • – —).
GROTESQUE_ADV_400: dict[str, float] = {
    " ": 0.278, "!": 0.278, '"': 0.355, "#": 0.556, "$": 0.556, "%": 0.889, "&": 0.667, "'": 0.191,
    "(": 0.333, ")": 0.333, "*": 0.389, "+": 0.584, ",": 0.278, "-": 0.333, ".": 0.278, "/": 0.278,
    "0": 0.556, "1": 0.556, "2": 0.556, "3": 0.556, "4": 0.556,
    "5": 0.556, "6": 0.556, "7": 0.556, "8": 0.556, "9": 0.556,
    ":": 0.278, ";": 0.278, "<": 0.584, "=": 0.584, ">": 0.584, "?": 0.556, "@": 1.015,
    "A": 0.667, "B": 0.667, "C": 0.722, "D": 0.722, "E": 0.667, "F": 0.611, "G": 0.778,
    "H": 0.722, "I": 0.278, "J": 0.500, "K": 0.667, "L": 0.556, "M": 0.833, "N": 0.722,
    "O": 0.778, "P": 0.667, "Q": 0.778, "R": 0.722, "S": 0.667, "T": 0.611, "U": 0.722,
    "V": 0.667, "W": 0.944, "X": 0.667, "Y": 0.667, "Z": 0.611,
    "[": 0.278, "\\": 0.278, "]": 0.278, "^": 0.469, "_": 0.556, "`": 0.333,
    "a": 0.556, "b": 0.556, "c": 0.500, "d": 0.556, "e": 0.556, "f": 0.278, "g": 0.556,
    "h": 0.556, "i": 0.222, "j": 0.222, "k": 0.500, "l": 0.222, "m": 0.833, "n": 0.556,
    "o": 0.556, "p": 0.556, "q": 0.556, "r": 0.333, "s": 0.500, "t": 0.278, "u": 0.556,
    "v": 0.500, "w": 0.722, "x": 0.500, "y": 0.500, "z": 0.500,
    "{": 0.334, "|": 0.260, "}": 0.334, "~": 0.584,
    "·": 0.333, "•": 0.350, "–": 0.556, "—": 1.000,
}

GROTESQUE_ADV_700: dict[str, float] = {
    " ": 0.278, "!": 0.333, '"': 0.474, "#": 0.556, "$": 0.556, "%": 0.889, "&": 0.722, "'": 0.238,
    "(": 0.333, ")": 0.333, "*": 0.389, "+": 0.584, ",": 0.278, "-": 0.333, ".": 0.278, "/": 0.278,
    "0": 0.556, "1": 0.556, "2": 0.556, "3": 0.556, "4": 0.556,
    "5": 0.556, "6": 0.556, "7": 0.556, "8": 0.556, "9": 0.556,
    ":": 0.333, ";": 0.333, "<": 0.584, "=": 0.584, ">": 0.584, "?": 0.611, "@": 0.975,
    "A": 0.722, "B": 0.722, "C": 0.722, "D": 0.722, "E": 0.667, "F": 0.611, "G": 0.778,
    "H": 0.722, "I": 0.278, "J": 0.556, "K": 0.722, "L": 0.611, "M": 0.833, "N": 0.722,
    "O": 0.778, "P": 0.667, "Q": 0.778, "R": 0.722, "S": 0.667, "T": 0.611, "U": 0.722,
    "V": 0.667, "W": 0.944, "X": 0.667, "Y": 0.667, "Z": 0.611,
    "[": 0.333, "\\": 0.278, "]": 0.333, "^": 0.584, "_": 0.556, "`": 0.333,
    "a": 0.556, "b": 0.611, "c": 0.556, "d": 0.611, "e": 0.556, "f": 0.333, "g": 0.611,
    "h": 0.611, "i": 0.278, "j": 0.278, "k": 0.556, "l": 0.278, "m": 0.889, "n": 0.611,
    "o": 0.611, "p": 0.611, "q": 0.611, "r": 0.389, "s": 0.556, "t": 0.333, "u": 0.611,
    "v": 0.556, "w": 0.778, "x": 0.556, "y": 0.556, "z": 0.500,
    "{": 0.389, "|": 0.280, "}": 0.389, "~": 0.584,
    "·": 0.333, "•": 0.350, "–": 0.556, "—": 1.000,
}

WIDTH_PROFILES: dict[str, dict[str, float]] = {
    "regular": GROTESQUE_ADV_400,
    "bold": GROTESQUE_ADV_700,
}

TABULAR_DIGIT_GLYPHS: dict[str, str] = {
    "0": "zero.tf",
    "1": "one.tf",
    "2": "two.tf",
    "3": "three.tf",
    "4": "four.tf",
    "5": "five.tf",
    "6": "six.tf",
    "7": "seven.tf",
    "8": "eight.tf",
    "9": "nine.tf",
}

RMG_SANS_VENDOR_ID = "RMG "
RMG_SANS_COPYRIGHT = (
    "Copyright (c) 2016 The Inter Project Authors (https://github.com/rsms/inter); "
    "Copyright (c) 2026 Rail Map Toolkit."
)
RMG_SANS_VERSION = "Version 4.001;RMG-1.0"
RMG_SANS_TRADEMARK = "RMG Sans is derived from Inter. Inter is a trademark of rsms."
RMG_SANS_MANUFACTURER = "Rail Map Toolkit"
RMG_SANS_DESIGNER = "Rasmus Andersson (original Inter design); modified by Rail Map Toolkit"
RMG_SANS_DESCRIPTION = (
    "Derived from Inter v4.001 (SIL OFL 1.1) with global UPM scaling, calibrated advance "
    "widths across printable ASCII and transit punctuation, uniform tabular digits "
    "(0-9 and *.tf) with redesigned 1 and 7 outlines, and adjusted GPOS kerning. "
    "Upstream authors are credited for attribution only and do not endorse this modified version."
)
RMG_SANS_URL = "https://railmapgen.org"
RMG_SANS_LICENSE = (
    "This Font Software is licensed under the SIL Open Font License, Version 1.1. "
    "This license is available with a FAQ at: https://openfontlicense.org"
)
RMG_SANS_LICENSE_URL = "https://openfontlicense.org"


def subfamily_from_descriptors(descriptors: dict[str, str]) -> str:
    is_bold = str(descriptors.get("weight", "400")) == "700"
    is_italic = descriptors.get("style", "normal") == "italic"
    if is_bold and is_italic:
        return "Bold Italic"
    if is_bold:
        return "Bold"
    if is_italic:
        return "Italic"
    return "Regular"


def sculpt_one_locked(
    orig_glyph,
    glyf_table,
    new_upm: int,
    is_bold: bool,
    shear: float,
    tabular_adv_em: float = 0.5562,
    target_top_em: float = 0.728,
    stem_scale: float | None = None,
    tip_h_ratio: float | None = None,
    center_factor: float | None = None,
):
    """Derive a clean grotesque digit '1' from Inter's native 8-vertex 'one' outline.

    Keeps equal upper and lower vertical shaft width (no top bulge), no bottom serif,
    a lifted single-quadratic concave beak, and a slightly taller 0.728em cap height.
    """
    coords, _, _ = orig_glyph.getCoordinates(glyf_table)
    pts = [(x - shear * y, float(y)) for x, y in coords]
    stem_w_orig = pts[1][0] - pts[2][0]
    y_top_orig = pts[0][1]

    target_h = target_top_em * new_upm
    scale_y = target_h / y_top_orig
    effective_stem_scale = stem_scale if stem_scale is not None else (0.84 if is_bold else 0.93)
    effective_tip_h_ratio = tip_h_ratio if tip_h_ratio is not None else (0.155 if is_bold else 0.109)
    stem_w = stem_w_orig * scale_y * effective_stem_scale
    beak_reach = (0.194 if is_bold else 0.200) * new_upm

    x_tip, xl = 0.0, beak_reach
    xr, y_top = xl + stem_w, target_h
    x_top_l = xl

    y_tip_bot = target_h * (0.560 if is_bold else 0.600)
    tip_h = target_h * effective_tip_h_ratio
    y_tip_top = y_tip_bot + tip_h
    y_neck = target_h * (0.740 if is_bold else 0.765)

    ctrl_bot = (
        x_tip + (xl - x_tip) * (0.56 if is_bold else 0.58),
        y_tip_bot + (y_neck - y_tip_bot) * (0.22 if is_bold else 0.24),
    )
    ctrl_top = (
        x_tip + (x_top_l - x_tip) * (0.72 if is_bold else 0.74),
        y_tip_top + (y_top - y_tip_top) * (0.20 if is_bold else 0.22),
    )

    raw_pts = [
        (xr, y_top),
        (xr, 0),
        (xl, 0),
        (xl, y_neck),
        ctrl_bot,
        (x_tip, y_tip_bot),
        (x_tip, y_tip_top),
        ctrl_top,
        (x_top_l, y_top),
    ]
    slanted_xs = [x + shear * y for x, y in raw_pts]
    s_min, s_max = min(slanted_xs), max(slanted_xs)
    adv_px = tabular_adv_em * new_upm
    effective_center = center_factor if center_factor is not None else (0.43 if is_bold else 0.42)
    dx = (adv_px - (s_max - s_min)) * effective_center - s_min

    def place(pt: tuple[float, float]) -> tuple[int, int]:
        return (round(pt[0] + shear * pt[1] + dx), round(pt[1]))

    pen = TTGlyphPen(None)
    pen.moveTo(place((xr, y_top)))
    pen.lineTo(place((xr, 0)))
    pen.lineTo(place((xl, 0)))
    pen.lineTo(place((xl, y_neck)))
    pen.qCurveTo(place(ctrl_bot), place((x_tip, y_tip_bot)))
    pen.lineTo(place((x_tip, y_tip_top)))
    pen.qCurveTo(place(ctrl_top), place((x_top_l, y_top)))
    pen.closePath()
    return pen.glyph()


def sculpt_four_locked(
    fitted_glyph,
    glyf_table,
    new_upm: int,
    shear: float,
    target_stem_w: float,
    left_extend_em: float,
    bar_lift_em: float = 0.0,
    top_width_ratio: float = 0.96,
):
    """Refine fitted Inter digit '4': extend left overhang, lift crossbar, and match stem width to '1'.

    Preserves the tabular advance width, right sidebearing, crossbar thickness, cap height,
    and perpendicular diagonal thickness in upright glyph space.
    """
    coords, _, _ = fitted_glyph.getCoordinates(glyf_table)
    u = [(x - shear * y, float(y)) for x, y in coords]

    dy_bar = bar_lift_em * new_upm
    x_left_orig, y_bar_bot_orig = u[0]
    y_bar_bot = y_bar_bot_orig + dy_bar
    y_bar_top_left = u[1][1] + dy_bar
    x_apex_orig, y_top = u[2]
    x_stem_r = u[3][0]
    y_bar_top = u[4][1] + dy_bar
    x_right = u[5][0]
    y_in_top = u[12][1]
    x_in_bl_orig, y_in_bl_orig = u[14]
    y_in_bl = y_in_bl_orig + dy_bar

    dx_o, dy_o = x_apex_orig - x_left_orig, y_top - u[1][1]
    len_o = math.hypot(dx_o, dy_o)
    diag_w = abs(dy_o * (x_in_bl_orig - x_left_orig) - dx_o * (y_in_bl_orig - u[1][1])) / len_o

    x_left = x_left_orig - left_extend_em * new_upm
    x_stem_l = x_stem_r - target_stem_w
    x_apex = x_stem_r - target_stem_w * top_width_ratio

    dx, dy = x_apex - x_left, y_top - y_bar_top_left
    diag_len = math.hypot(dx, dy)
    x_off = diag_w * diag_len / dy

    def inner_x(y: float) -> float:
        return x_left + (y - y_bar_top_left) * (dx / dy) + x_off

    x_in_top_r = x_stem_l
    x_in_top_l = min(inner_x(y_in_top), x_in_top_r - 6.0)
    x_in_bot = inner_x(y_in_bl)

    def place(x: float, y: float) -> tuple[int, int]:
        return (round(x + shear * y), round(y))

    pen = TTGlyphPen(None)
    # Outer contour
    pen.moveTo(place(x_left, y_bar_bot))
    pen.lineTo(place(x_left, y_bar_top_left))
    pen.lineTo(place(x_apex, y_top))
    pen.lineTo(place(x_stem_r, y_top))
    pen.lineTo(place(x_stem_r, y_bar_top))
    pen.lineTo(place(x_right, y_bar_top))
    pen.lineTo(place(x_right, y_bar_bot))
    pen.lineTo(place(x_stem_r, y_bar_bot))
    pen.lineTo(place(x_stem_r, 0))
    pen.lineTo(place(x_stem_l, 0))
    pen.lineTo(place(x_stem_l, y_bar_bot))
    pen.closePath()
    # Inner counter contour
    pen.moveTo(place(x_stem_l, y_bar_top))
    pen.lineTo(place(x_in_top_r, y_in_top))
    pen.lineTo(place(x_in_top_l, y_in_top))
    pen.lineTo(place(x_in_bot, y_in_bl))
    pen.lineTo(place(x_in_bot, y_bar_top))
    pen.closePath()
    return pen.glyph()


def sculpt_seven_locked(
    orig_glyph,
    glyf_table,
    new_upm: int,
    is_bold: bool,
    shear: float,
    max_ink_w_em: float,
    tabular_adv_em: float = 0.5562,
    target_top_em: float = 0.716,
    bend_strength: float = 0.70,
):
    """Derive a softly curved digit '7' from Inter's native 'seven' outline."""
    coords, _, _ = orig_glyph.getCoordinates(glyf_table)
    pts = [(x - shear * y, float(y)) for x, y in coords]
    orig_w, orig_h = pts[5][0] - pts[4][0], pts[4][1]
    bar_h_orig, foot_w_orig = pts[4][1] - pts[3][1], pts[7][0] - pts[0][0]

    target_w, target_h = max_ink_w_em * new_upm, target_top_em * new_upm
    sx, sy = target_w / orig_w, target_h / orig_h
    x_left, x_right = 0.0, target_w
    bar_h, y_top = bar_h_orig * sy, target_h
    y_bar_bot = y_top - bar_h

    tx = -pts[4][0] * sx
    x_neck = pts[1][0] * sx + tx
    foot_shift = target_w * 0.056 * bend_strength
    foot_w = foot_w_orig * sy * (0.92 if is_bold else 0.95)
    x_foot_l = pts[0][0] * sx + tx + foot_shift
    x_foot_r = x_foot_l + foot_w
    y_right_join = y_bar_bot * 0.990

    dx_l, dx_r = x_neck - x_foot_l, x_right - x_foot_r
    ctrl_l = (
        x_foot_l + dx_l * (0.50 - 0.26 * bend_strength),
        y_bar_bot * (0.50 + 0.16 * bend_strength),
    )
    ctrl_r = (
        x_foot_r + dx_r * (0.50 - 0.24 * bend_strength),
        y_right_join * (0.50 + 0.13 * bend_strength),
    )

    raw_pts = [
        (x_foot_l, 0),
        ctrl_l,
        (x_neck, y_bar_bot),
        (x_left, y_bar_bot),
        (x_left, y_top),
        (x_right, y_top),
        (x_right, y_right_join),
        ctrl_r,
        (x_foot_r, 0),
    ]
    slanted_xs = [x + shear * y for x, y in raw_pts]
    s_min, s_max = min(slanted_xs), max(slanted_xs)
    adv_px = tabular_adv_em * new_upm
    dx = (adv_px - (s_max - s_min)) * 0.50 - s_min

    def place(pt: tuple[float, float]) -> tuple[int, int]:
        return (round(pt[0] + shear * pt[1] + dx), round(pt[1]))

    pen = TTGlyphPen(None)
    pen.moveTo(place((x_foot_l, 0)))
    pen.qCurveTo(place(ctrl_l), place((x_neck, y_bar_bot)))
    pen.lineTo(place((x_left, y_bar_bot)))
    pen.lineTo(place((x_left, y_top)))
    pen.lineTo(place((x_right, y_top)))
    pen.lineTo(place((x_right, y_right_join)))
    pen.qCurveTo(place(ctrl_r), place((x_foot_r, 0)))
    pen.closePath()
    return pen.glyph()


def fit_inter_digit_clean(
    glyph_set,
    gn: str,
    orig_glyph,
    glyf_table,
    new_upm: int,
    shear: float,
    max_ink_w_em: float,
    target_cap_em: float,
    tabular_adv_em: float = 0.5562,
):
    """Preserve native Inter outline for digits 0,2-6,8-9 and center inside tabular width."""
    coords, _, _ = orig_glyph.getCoordinates(glyf_table)
    uxs = [x - shear * y for x, y in coords]
    uw = max(uxs) - min(uxs)
    sy = (target_cap_em * new_upm) / 1490.0
    target_max_w = max_ink_w_em * new_upm
    sx = sy if uw * sy <= target_max_w else (target_max_w / uw)
    xy = shear * (sy - sx)
    proj_xs = [sx * x + xy * y for x, y in coords]
    s_min, s_max = min(proj_xs), max(proj_xs)
    tx = (tabular_adv_em * new_upm - (s_max - s_min)) * 0.50 - s_min
    pen = TTGlyphPen(glyph_set)
    glyph_set[gn].draw(TransformPen(pen, (sx, 0, xy, sy, tx, 0)))
    return pen.glyph()


def adjust_char_width(
    glyph_set,
    gn: str,
    ch: str,
    glyf_table,
    hmtx,
    new_upm: int,
    target_adv_em: float,
    shear: float,
    min_letter_scale: float = 0.84,
    min_letter_total_sb: float = 0.018,
) -> float:
    """Tune character advance width via proportional sidebearings first, then gentle horizontal scaling."""
    g = glyf_table[gn]
    target_adv = round(target_adv_em * new_upm)
    if g.numberOfContours == 0:
        hmtx[gn] = (target_adv, hmtx[gn][1])
        return 1.0
    g.recalcBounds(glyf_table)
    cur_adv, cur_lsb = hmtx[gn]
    if abs(target_adv - cur_adv) <= 2:
        return 1.0

    coords, _, _ = g.getCoordinates(glyf_table)
    uxs = [x - shear * y for x, y in coords]
    u_min, u_max = min(uxs), max(uxs)
    u_ink_w = u_max - u_min
    cur_u_lsb, cur_u_rsb = u_min, cur_adv - u_max

    if ch in ("/", "\\"):
        min_side, min_total_sb, floor_total_sb, min_sx = (
            0.003 * new_upm,
            0.006 * new_upm,
            0.006 * new_upm,
            0.78,
        )
    elif ch in ("_", "—", "–"):
        min_side, min_total_sb, floor_total_sb, min_sx = 0.0, 0.0, 0.0, 0.70
    elif ch == "f":
        min_side = (min_letter_total_sb / 2.0) * new_upm
        min_total_sb = min_letter_total_sb * new_upm
        floor_total_sb = min_letter_total_sb * new_upm
        min_sx = min_letter_scale
    else:
        min_side = (0.012 if target_adv_em < 0.36 else 0.015) * new_upm
        min_total_sb = (0.024 if target_adv_em < 0.36 else 0.046) * new_upm
        floor_total_sb = 0.022 * new_upm
        min_sx = max(0.85, min_letter_scale)

    if u_ink_w + min_total_sb <= target_adv:
        new_total_sb = target_adv - u_ink_w
        if ch == "j":
            desired_u_lsb = cur_u_lsb
        else:
            pos_l, pos_r = max(cur_u_lsb, 1.0), max(cur_u_rsb, 1.0)
            desired_u_lsb = new_total_sb * (pos_l / (pos_l + pos_r))
            floor_s = min(min_side, new_total_sb * 0.45)
            desired_u_lsb = max(floor_s, min(new_total_sb - floor_s, desired_u_lsb))
        shift_x = round(desired_u_lsb - cur_u_lsb)
        if shift_x != 0:
            pen = TTGlyphPen(glyph_set)
            glyph_set[gn].draw(TransformPen(pen, (1, 0, 0, 1, shift_x, 0)))
            ng = pen.glyph()
            ng.recalcBounds(glyf_table)
            glyf_table[gn] = ng
            hmtx[gn] = (target_adv, ng.xMin)
        else:
            hmtx[gn] = (target_adv, cur_lsb)
        return 1.0

    sx = max(min_sx, (target_adv - min_total_sb) / u_ink_w)
    scaled_u_ink = u_ink_w * sx
    final_adv = max(target_adv, round(scaled_u_ink + floor_total_sb))
    new_total_sb = final_adv - scaled_u_ink
    if ch == "j":
        desired_u_lsb = cur_u_lsb
    else:
        pos_l, pos_r = max(cur_u_lsb, 1.0), max(cur_u_rsb, 1.0)
        desired_u_lsb = new_total_sb * (pos_l / (pos_l + pos_r))
        floor_s = min(min_side, new_total_sb * 0.45)
        desired_u_lsb = max(floor_s, min(new_total_sb - floor_s, desired_u_lsb))
    xy = shear * (1.0 - sx)
    tx = round(desired_u_lsb - u_min * sx)
    pen = TTGlyphPen(glyph_set)
    glyph_set[gn].draw(TransformPen(pen, (sx, 0, xy, 1.0, tx, 0)))
    ng = pen.glyph()
    ng.recalcBounds(glyf_table)
    glyf_table[gn] = ng
    hmtx[gn] = (final_adv, ng.xMin)
    return round(sx, 3)


def refine_gpos_kerning(tt: TTFont, digit_set: set[str], non_digit_damp: float = 0.35) -> None:
    """Zero out all GPOS kerning pairs involving digits and dampen residual non-digit micro-kerning."""
    if "GPOS" not in tt:
        return
    gpos = tt["GPOS"].table
    if not gpos.LookupList:
        return
    for lookup in gpos.LookupList.Lookup:
        if lookup.LookupType != 2:
            continue
        for st in lookup.SubTable:
            if st.Format == 1:
                for idx, g1 in enumerate(st.Coverage.glyphs):
                    new_pvrs = []
                    for pvr in st.PairSet[idx].PairValueRecord:
                        if g1 in digit_set or pvr.SecondGlyph in digit_set:
                            continue
                        if pvr.Value1 and getattr(pvr.Value1, "XAdvance", 0):
                            pvr.Value1.XAdvance = round(pvr.Value1.XAdvance * non_digit_damp)
                        if pvr.Value1 and getattr(pvr.Value1, "XAdvance", 0) != 0:
                            new_pvrs.append(pvr)
                    st.PairSet[idx].PairValueRecord = new_pvrs
            elif st.Format == 2:
                c1, c2 = st.ClassDef1.classDefs, st.ClassDef2.classDefs
                # Isolate digits into dedicated zero-kern classes for both ClassDef1 and ClassDef2.
                new_c1: dict[int, int] = {}
                new_c2: dict[int, int] = {}
                for gn in sorted(digit_set):
                    oc = c1.get(gn, 0)
                    if oc not in new_c1:
                        new_c1[oc] = len(st.Class1Record)
                        st.Class1Record.append(copy.deepcopy(st.Class1Record[oc]))
                    c1[gn] = new_c1[oc]
                st.Class1Count = len(st.Class1Record)
                for gn in sorted(digit_set):
                    oc = c2.get(gn, 0)
                    if oc not in new_c2:
                        new_c2[oc] = st.Class2Count
                        for r1 in st.Class1Record:
                            r1.Class2Record.append(copy.deepcopy(r1.Class2Record[oc]))
                        st.Class2Count += 1
                    c2[gn] = new_c2[oc]

                d1_classes, d2_classes = set(new_c1.values()), set(new_c2.values())
                for cl1, r1 in enumerate(st.Class1Record):
                    for cl2, r2 in enumerate(r1.Class2Record):
                        v1 = r2.Value1
                        if not v1 or not hasattr(v1, "XAdvance") or not v1.XAdvance:
                            continue
                        if cl1 in d1_classes or cl2 in d2_classes:
                            v1.XAdvance = 0
                        else:
                            v1.XAdvance = round(v1.XAdvance * non_digit_damp)


def rename_font_family(tt: TTFont, new_family: str, subfamily: str) -> None:
    """Write RMG Sans OpenType name and OS/2 metadata complying with SIL OFL 1.1.

    Design rationale:
    - Replace upstream OS/2.achVendID ('RSMS') with 'RMG ' and remove stale upstream
      nameID=12 (Designer URL pointing to rsms.me) so attribution never implies upstream
      endorsement under SIL OFL 1.1 section 4.
    - Drop legacy Mac platformID=1 name records instead of maintaining asymmetric dual-platform
      duplicates; Windows Unicode (3, 1, 0x409) is universally read by modern browsers, OSes,
      and fontdb/resvg.
    """
    ps_sub = subfamily.replace(" ", "")
    ps_name = f"{new_family.replace(' ', '')}-{ps_sub}"
    full_name = f"{new_family} {subfamily}" if subfamily != "Regular" else new_family

    tt["OS/2"].achVendID = RMG_SANS_VENDOR_ID

    name_table = tt["name"]
    name_table.names = [
        record
        for record in name_table.names
        if record.platformID != 1 and record.nameID != 12
    ]

    updates = {
        0: RMG_SANS_COPYRIGHT,
        1: new_family,
        2: subfamily,
        3: f"4.001;RMG;{ps_name}",
        4: full_name,
        5: RMG_SANS_VERSION,
        6: ps_name,
        7: RMG_SANS_TRADEMARK,
        8: RMG_SANS_MANUFACTURER,
        9: RMG_SANS_DESIGNER,
        10: RMG_SANS_DESCRIPTION,
        11: RMG_SANS_URL,
        13: RMG_SANS_LICENSE,
        14: RMG_SANS_LICENSE_URL,
        16: new_family,
        17: subfamily,
    }
    for nid, val in updates.items():
        name_table.setName(val, nid, 3, 1, 0x409)


def build_rmg_sans_face(
    font: TTFont,
    family: str,
    calibration: dict[str, float],
    face_spec: dict[str, object],
) -> None:
    """Apply clean-room RMG Sans calibration and OFL renaming to a loaded Inter TTFont."""
    descriptors = face_spec.get("descriptors") or {}
    subfamily = subfamily_from_descriptors(descriptors)
    is_bold = str(descriptors.get("weight", "400")) == "700"
    letter_scale = float(face_spec["letterScale"])
    max_ink_w = float(face_spec["maxDigitInkWidth"])
    adv_table = WIDTH_PROFILES[str(face_spec["widthProfile"])]

    tabular_adv = float(calibration.get("tabularDigitAdvance", 0.5562))
    space_adv = float(calibration.get("spaceAdvance", 0.2778))
    one_top_h = float(calibration.get("oneTopHeight", 0.728))
    one_stem_scale = float(
        calibration.get("oneStemScaleBold", 0.84) if is_bold else calibration.get("oneStemScaleRegular", 0.93)
    )
    one_tip_h_ratio = float(
        calibration.get("oneTipHeightRatioBold", 0.155) if is_bold else calibration.get("oneTipHeightRatioRegular", 0.109)
    )
    one_center_factor = float(
        calibration.get("oneCenterFactorBold", 0.43) if is_bold else calibration.get("oneCenterFactorRegular", 0.42)
    )
    four_left_ext = float(
        calibration.get("fourLeftExtendBold", 0.028) if is_bold else calibration.get("fourLeftExtendRegular", 0.024)
    )
    four_bar_lift = float(
        calibration.get("fourBarLiftBold", 0.015) if is_bold else calibration.get("fourBarLiftRegular", 0.018)
    )
    four_top_w_ratio = float(
        calibration.get("fourTopWidthRatioBold", 0.98) if is_bold else calibration.get("fourTopWidthRatioRegular", 0.96)
    )
    seven_top_h = float(calibration.get("sevenTopHeight", 0.716))
    seven_bend = float(calibration.get("sevenBendStrength", 0.70))
    digit_cap_h = float(calibration.get("digitCapHeight", 0.718))
    kerning_damp = float(calibration.get("nonDigitKerningDamp", 0.35))
    min_letter_scale = float(calibration.get("minLetterScale", 0.84))
    min_letter_sb = float(calibration.get("minLetterTotalSidebearing", 0.018))

    new_upm = round(font["head"].unitsPerEm / letter_scale)
    font["head"].unitsPerEm = new_upm

    cmap = font.getBestCmap() or {}
    hmtx = font["hmtx"]
    glyf = font["glyf"]
    glyph_set = font.getGlyphSet()
    italic_deg = font["post"].italicAngle
    shear = math.tan(math.radians(-italic_deg)) if abs(italic_deg) > 0.1 else 0.0

    # 1. Calibrate all non-digit characters in the 99-char table (space, letters, ASCII & transit punctuation).
    for ch, target_em in adv_table.items():
        if ch in "0123456789":
            continue
        cp = ord(ch)
        if cp not in cmap:
            continue
        effective_adv = space_adv if ch == " " else target_em
        adjust_char_width(
            glyph_set,
            cmap[cp],
            ch,
            glyf,
            hmtx,
            new_upm,
            effective_adv,
            shear,
            min_letter_scale=min_letter_scale,
            min_letter_total_sb=min_letter_sb,
        )

    # 2. Build tabular 0-9 (sculpted 1, 4 & 7, pure Inter outlines for 0,2-3,5-6,8-9) and mirror to *.tf.
    target_adv = round(tabular_adv * new_upm)
    digit_gns: dict[str, str] = {}
    one_stem_w = 0.0
    # Compute '1' first so '4' can match its adjusted vertical stem width exactly.
    one_gn = cmap[ord("1")]
    one_orig = glyf[one_gn]
    one_orig.recalcBounds(glyf)
    one_sculpted = sculpt_one_locked(
        one_orig,
        glyf,
        new_upm,
        is_bold,
        shear,
        tabular_adv_em=tabular_adv,
        target_top_em=one_top_h,
        stem_scale=one_stem_scale,
        tip_h_ratio=one_tip_h_ratio,
        center_factor=one_center_factor,
    )
    one_coords, _, _ = one_sculpted.getCoordinates(glyf)
    one_bottom_xs = sorted(x - shear * y for x, y in one_coords if abs(y) <= 2.0)
    one_stem_w = one_bottom_xs[1] - one_bottom_xs[0]

    for d in "0123456789":
        gn = cmap[ord(d)]
        digit_gns[d] = gn
        g = glyf[gn]
        g.recalcBounds(glyf)
        if d == "1":
            ng = one_sculpted
        elif d == "4":
            fitted_four = fit_inter_digit_clean(
                glyph_set,
                gn,
                g,
                glyf,
                new_upm,
                shear,
                max_ink_w,
                digit_cap_h,
                tabular_adv_em=tabular_adv,
            )
            ng = sculpt_four_locked(
                fitted_four,
                glyf,
                new_upm,
                shear,
                target_stem_w=one_stem_w,
                left_extend_em=four_left_ext,
                bar_lift_em=four_bar_lift,
                top_width_ratio=four_top_w_ratio,
            )
        elif d == "7":
            ng = sculpt_seven_locked(
                g,
                glyf,
                new_upm,
                is_bold,
                shear,
                max_ink_w,
                tabular_adv_em=tabular_adv,
                target_top_em=seven_top_h,
                bend_strength=seven_bend,
            )
        else:
            ng = fit_inter_digit_clean(
                glyph_set,
                gn,
                g,
                glyf,
                new_upm,
                shear,
                max_ink_w,
                digit_cap_h,
                tabular_adv_em=tabular_adv,
            )
        ng.recalcBounds(glyf)
        glyf[gn] = ng
        hmtx[gn] = (target_adv, ng.xMin)

    for d, tf_gn in TABULAR_DIGIT_GLYPHS.items():
        if tf_gn in glyf:
            glyf[tf_gn] = copy.deepcopy(glyf[digit_gns[d]])
            hmtx[tf_gn] = hmtx[digit_gns[d]]

    # 3. Neutralize all digit-involving kerning and dampen non-digit micro-kerning.
    refine_gpos_kerning(
        font,
        set(digit_gns.values()) | set(TABULAR_DIGIT_GLYPHS.values()),
        non_digit_damp=kerning_damp,
    )

    # 4. Write RMG Sans identity and SIL OFL 1.1 dual-copyright metadata.
    rename_font_family(font, family, subfamily)


def verify_rmg_sans_font(
    font: TTFont,
    family: str,
    calibration: dict[str, float],
    face_spec: dict[str, object],
) -> None:
    """Verify RMG Sans geometry, tabular digit bounds, collision-free spacing, GPOS, and OFL metadata."""
    upm = font["head"].unitsPerEm
    cmap = font.getBestCmap() or {}
    hmtx = font["hmtx"]
    glyf = font["glyf"]
    italic_deg = font["post"].italicAngle
    shear = math.tan(math.radians(-italic_deg)) if abs(italic_deg) > 0.1 else 0.0

    tabular_adv = float(calibration.get("tabularDigitAdvance", 0.5562))
    one_top_h = float(calibration.get("oneTopHeight", 0.728))
    max_ink_w = float(face_spec["maxDigitInkWidth"])
    descriptors = face_spec.get("descriptors") or {}
    subfamily = subfamily_from_descriptors(descriptors)
    is_bold = str(descriptors.get("weight", "400")) == "700"
    four_left_ext = float(
        calibration.get("fourLeftExtendBold", 0.032) if is_bold else calibration.get("fourLeftExtendRegular", 0.025)
    )
    four_bar_lift = float(
        calibration.get("fourBarLiftBold", 0.016) if is_bold else calibration.get("fourBarLiftRegular", 0.02)
    )

    # 1. Digits 0-9 and *.tf advance width and upright ink width checks.
    digit_gns: set[str] = set()
    for d in "0123456789":
        gn = cmap[ord(d)]
        digit_gns.add(gn)
        tf_gn = TABULAR_DIGIT_GLYPHS[d]
        check_gns = [gn] + ([tf_gn] if tf_gn in glyf else [])
        if tf_gn in glyf:
            digit_gns.add(tf_gn)
        allowed_ink_em = max_ink_w + (four_left_ext if d == "4" else 0.0) + 0.003
        for cur_gn in check_gns:
            adv_em = hmtx[cur_gn][0] / upm
            if abs(adv_em - tabular_adv) > 0.001:
                raise ValueError(
                    f"{family} {subfamily} glyph '{cur_gn}' advance {adv_em:.4f}em != {tabular_adv:.4f}em"
                )
            coords, _, _ = glyf[cur_gn].getCoordinates(glyf)
            uxs = [x - shear * y for x, y in coords]
            ink_em = (max(uxs) - min(uxs)) / upm
            if ink_em > allowed_ink_em:
                raise ValueError(
                    f"{family} {subfamily} glyph '{cur_gn}' upright ink width {ink_em:.4f}em > {allowed_ink_em - 0.003:.4f}em"
                )

    # 2. Digit '1' geometry: cap height, equal top/bottom shaft width, no bottom serif.
    one_g = glyf[cmap[ord("1")]]
    one_coords, _, _ = one_g.getCoordinates(glyf)
    one_pts = [(x - shear * y, float(y)) for x, y in one_coords]
    one_y_max = max(y for _, y in one_pts)
    if abs((one_y_max / upm) - one_top_h) > 0.002:
        raise ValueError(
            f"{family} {subfamily} digit '1' height {one_y_max / upm:.4f}em != {one_top_h:.4f}em"
        )
    bottom_xs = sorted(x for x, y in one_pts if abs(y) <= 2.0)
    top_xs = sorted(x for x, y in one_pts if abs(y - one_y_max) <= 2.0)
    if len(bottom_xs) != 2 or len(top_xs) != 2:
        raise ValueError(f"{family} {subfamily} digit '1' must have clean flat top/bottom without bottom serif")
    bottom_w = bottom_xs[1] - bottom_xs[0]
    top_w = top_xs[1] - top_xs[0]
    if abs(top_w - bottom_w) > 3.0:
        raise ValueError(
            f"{family} {subfamily} digit '1' top shaft width ({top_w:.1f}) != bottom shaft width ({bottom_w:.1f})"
        )

    # 2b. Digit '4' vertical stem width must match digit '1' vertical stem width (upper and lower).
    four_g = glyf[cmap[ord("4")]]
    four_coords, _, _ = four_g.getCoordinates(glyf)
    four_pts = [(x - shear * y, float(y)) for x, y in four_coords]
    four_lower_w = four_pts[8][0] - four_pts[9][0]
    four_upper_w = four_pts[4][0] - four_pts[11][0]
    for part, fw in (("lower", four_lower_w), ("upper", four_upper_w)):
        if abs(fw - bottom_w) > 3.0:
            raise ValueError(
                f"{family} {subfamily} digit '4' {part} stem width ({fw:.1f}) != digit '1' stem width ({bottom_w:.1f})"
            )

    # 3. Digit '7' must contain quadratic Bezier curve control points (off-curve flags).
    seven_g = glyf[cmap[ord("7")]]
    _, _, seven_flags = seven_g.getCoordinates(glyf)
    if not any((flag & 1) == 0 for flag in seven_flags):
        raise ValueError(f"{family} {subfamily} digit '7' is missing quadratic Bezier curve control points")

    # 4. Full alphabet collision audit: all non-'j' pairs must retain safe upright clearance.
    min_pair_gap = 0.017 if abs(italic_deg) <= 0.1 else 0.016
    upright_bounds: dict[str, tuple[float, float, float]] = {}
    for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz":
        gn = cmap[ord(ch)]
        adv = float(hmtx[gn][0])
        coords, _, _ = glyf[gn].getCoordinates(glyf)
        uxs = [x - shear * y for x, y in coords]
        upright_bounds[ch] = (adv, min(uxs), max(uxs))
    for a in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz":
        adv_a, _, umax_a = upright_bounds[a]
        rsb_a = adv_a - umax_a
        for b in "abcdefghijklmnopqrstuvwxyz":
            if b == "j":
                continue
            _, umin_b, _ = upright_bounds[b]
            gap_em = (rsb_a + umin_b) / upm
            if gap_em < min_pair_gap:
                raise ValueError(
                    f"{family} {subfamily} tight letter pair '{a}{b}' gap {gap_em:.4f}em < {min_pair_gap:.3f}em"
                )

    # 5. GPOS must contain zero non-zero kerning values involving any digit glyph.
    if "GPOS" in font and font["GPOS"].table.LookupList:
        for lookup in font["GPOS"].table.LookupList.Lookup:
            if lookup.LookupType != 2:
                continue
            for st in lookup.SubTable:
                if st.Format == 1:
                    for idx, g1 in enumerate(st.Coverage.glyphs):
                        for pvr in st.PairSet[idx].PairValueRecord:
                            if g1 in digit_gns or pvr.SecondGlyph in digit_gns:
                                val = getattr(pvr.Value1, "XAdvance", 0) if pvr.Value1 else 0
                                if val != 0:
                                    raise ValueError(
                                        f"{family} {subfamily} non-zero digit kerning ({g1}, {pvr.SecondGlyph})={val}"
                                    )
                elif st.Format == 2:
                    c1 = st.ClassDef1.classDefs
                    c2 = st.ClassDef2.classDefs
                    d1_classes = {c1.get(gn, 0) for gn in digit_gns if gn in c1}
                    d2_classes = {c2.get(gn, 0) for gn in digit_gns if gn in c2}
                    for cl1, r1 in enumerate(st.Class1Record):
                        for cl2, r2 in enumerate(r1.Class2Record):
                            if cl1 in d1_classes or cl2 in d2_classes:
                                val = getattr(r2.Value1, "XAdvance", 0) if r2.Value1 else 0
                                if val != 0:
                                    raise ValueError(
                                        f"{family} {subfamily} non-zero digit class kerning ({cl1}, {cl2})={val}"
                                    )

    # 6. Verify OS/2 vendor ID and name table metadata match RMG Sans and SIL OFL 1.1 requirements.
    actual_vendor = font["OS/2"].achVendID
    if actual_vendor != RMG_SANS_VENDOR_ID:
        raise ValueError(
            f"{family} {subfamily} OS/2.achVendID mismatch: got {actual_vendor!r}, expected {RMG_SANS_VENDOR_ID!r}"
        )

    name_table = font["name"]
    if any(record.platformID == 1 for record in name_table.names):
        raise ValueError(f"{family} {subfamily} must not contain legacy Mac platformID=1 name records")
    if any(record.nameID == 12 for record in name_table.names):
        raise ValueError(f"{family} {subfamily} must not contain upstream nameID=12 designer URL records")

    ps_sub = subfamily.replace(" ", "")
    expected_ps = f"{family.replace(' ', '')}-{ps_sub}"
    expected_full = f"{family} {subfamily}" if subfamily != "Regular" else family
    expected_names = {
        0: RMG_SANS_COPYRIGHT,
        1: family,
        2: subfamily,
        3: f"4.001;RMG;{expected_ps}",
        4: expected_full,
        5: RMG_SANS_VERSION,
        6: expected_ps,
        7: RMG_SANS_TRADEMARK,
        8: RMG_SANS_MANUFACTURER,
        9: RMG_SANS_DESIGNER,
        10: RMG_SANS_DESCRIPTION,
        11: RMG_SANS_URL,
        13: RMG_SANS_LICENSE,
        14: RMG_SANS_LICENSE_URL,
        16: family,
        17: subfamily,
    }
    for nid, expected_val in expected_names.items():
        actual_val = name_table.getName(nid, 3, 1, 0x409)
        if actual_val is None or actual_val.toUnicode() != expected_val:
            raise ValueError(
                f"{family} {subfamily} nameID={nid} mismatch: got {actual_val.toUnicode() if actual_val else None!r}"
            )


def encode_face(
    source_bytes: bytes,
    family: str,
    calibration: dict[str, float],
    face_spec: dict[str, object],
) -> tuple[bytes, bytes]:
    """Derive one RMG Sans face from an Inter TTF and serialize both TTF and WOFF2 bytes."""
    ttf_font = TTFont(BytesIO(source_bytes), recalcTimestamp=False)
    build_rmg_sans_face(ttf_font, family, calibration, face_spec)
    ttf_font.flavor = None
    ttf_output = BytesIO()
    ttf_font.save(ttf_output, reorderTables=True)
    ttf_font.close()

    woff2_font = TTFont(BytesIO(source_bytes), recalcTimestamp=False)
    build_rmg_sans_face(woff2_font, family, calibration, face_spec)
    woff2_font.flavor = "woff2"
    woff2_output = BytesIO()
    woff2_font.save(woff2_output, reorderTables=True)
    woff2_font.close()

    return ttf_output.getvalue(), woff2_output.getvalue()


def verify_font_bytes(
    content: bytes,
    expected_format: str,
    expected_cmap: set[int],
    expected_uvs: dict[tuple[int, int], str | bool | None],
    family: str,
    calibration: dict[str, float],
    face_spec: dict[str, object],
) -> None:
    """Verify binary signature, exact cmap / variation-sequence parity, and RMG Sans invariants."""
    if expected_format == "ttf":
        if content[:4] not in (b"\x00\x01\x00\x00", b"true"):
            raise ValueError("Generated resource is not a TrueType (TTF) font")
    elif expected_format == "woff2":
        if content[:4] != b"wOF2":
            raise ValueError("Generated resource is not a WOFF2 font")
    else:
        raise ValueError(f"Unsupported font format: {expected_format}")

    generated = TTFont(BytesIO(content), recalcTimestamp=False)
    actual_cmap = generated.getBestCmap() or {}
    if set(actual_cmap) != expected_cmap:
        raise ValueError(f"Generated {expected_format.upper()} cmap differs from source Inter font")
    if variation_sequences(generated) != expected_uvs:
        raise ValueError(f"Generated {expected_format.upper()} variation sequences differ from source Inter font")
    verify_rmg_sans_font(generated, family, calibration, face_spec)
    generated.close()


def process(check: bool) -> None:
    metadata = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    family = str(metadata["family"])
    calibration = metadata["calibration"]
    face_specs = metadata["faces"]

    if not check:
        DIST_TTF_DIR.mkdir(parents=True, exist_ok=True)
        DIST_WOFF2_DIR.mkdir(parents=True, exist_ok=True)

    expected_ttf_names: set[str] = set()
    expected_woff2_names: set[str] = set()
    total_source = total_ttf = total_woff2 = 0

    for face_spec in face_specs:
        source_path = SOURCE_FONT_DIR / face_spec["file"]
        source_bytes = source_path.read_bytes()
        original = TTFont(BytesIO(source_bytes), recalcTimestamp=False)
        original_cmap = set(original.getBestCmap() or {})
        original_uvs = variation_sequences(original)
        original.close()

        stem = str(face_spec["outputStem"])
        ttf_name = f"{stem}.ttf"
        woff2_name = f"{stem}.woff2"
        ttf_path = DIST_TTF_DIR / ttf_name
        woff2_path = DIST_WOFF2_DIR / woff2_name
        expected_ttf_names.add(ttf_name)
        expected_woff2_names.add(woff2_name)

        print(
            f"{'Checking' if check else 'Building'} {family} ({face_spec['file']} -> {stem}.{{ttf,woff2}})",
            flush=True,
        )

        if check:
            ttf_bytes = ttf_path.read_bytes()
            woff2_bytes = woff2_path.read_bytes()
        else:
            ttf_bytes, woff2_bytes = encode_face(source_bytes, family, calibration, face_spec)

        verify_font_bytes(
            ttf_bytes,
            "ttf",
            original_cmap,
            original_uvs,
            family,
            calibration,
            face_spec,
        )
        verify_font_bytes(
            woff2_bytes,
            "woff2",
            original_cmap,
            original_uvs,
            family,
            calibration,
            face_spec,
        )

        if not check:
            ttf_path.write_bytes(ttf_bytes)
            woff2_path.write_bytes(woff2_bytes)

        print(
            f"  {len(source_bytes):,} source bytes -> {len(ttf_bytes):,} TTF bytes, {len(woff2_bytes):,} WOFF2 bytes",
            flush=True,
        )
        total_source += len(source_bytes)
        total_ttf += len(ttf_bytes)
        total_woff2 += len(woff2_bytes)

    for out_dir, ext, expected in (
        (DIST_TTF_DIR, "*.ttf", expected_ttf_names),
        (DIST_WOFF2_DIR, "*.woff2", expected_woff2_names),
    ):
        if not out_dir.exists():
            continue
        stale = {p.name for p in out_dir.glob(ext)} - expected
        if stale:
            if check:
                raise ValueError(f"Stale generated files in {out_dir}: {', '.join(sorted(stale))}")
            for name in sorted(stale):
                (out_dir / name).unlink()

    print(
        f"Total: {total_source:,} source bytes -> {total_ttf:,} TTF bytes, {total_woff2:,} WOFF2 bytes",
        flush=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify generated TTF and WOFF2 assets without changing files")
    args = parser.parse_args()
    try:
        process(args.check)
    except Exception as error:
        sys.exit(f"Font build failed: {error}")


if __name__ == "__main__":
    main()
