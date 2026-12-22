#!/usr/bin/env python3
"""Generate clean, minimal PCB-style GitHub contribution SVGs (stdlib only)."""

from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import gzip
import json
import os
import pathlib
import sys
import time
import urllib.error
import urllib.request
from typing import Any
from xml.sax.saxutils import escape

API_GRAPHQL = "https://api.github.com/graphql"

LEVEL_MAP = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}


@dataclasses.dataclass(frozen=True)
class Theme:
    name: str
    board: str
    edge: str
    silk: str
    muted: str
    hole: str
    mount_ring: str
    trace: str
    trace_active: str
    pulse: str
    pad_hole: str
    pad_border0: str
    chip_body: str
    chip_stroke: str
    chip_pin: str
    pads: tuple[str, str, str, str, str]


THEMES: dict[str, Theme] = {
    "matte-black": Theme(
        name="matte-black",
        board="#141517",
        edge="#2a2d32",
        silk="#e6e6e3",
        muted="#84878c",
        hole="#0a0b0d",
        mount_ring="#b8963e",
        trace="#322e24",
        trace_active="#5c4d24",
        pulse="#f5cf6b",
        pad_hole="#141517",
        pad_border0="#2a2d32",
        chip_body="#0e0f11",
        chip_stroke="#b8963e",
        chip_pin="#9ea4ad",
        pads=("#1d1f23", "#594a22", "#8a702d", "#c29b38", "#f0cb66"),
    ),
    "silk-cream": Theme(
        name="silk-cream",
        board="#f5f4ef",
        edge="#d6d3c9",
        silk="#1e2022",
        muted="#6b6e72",
        hole="#d8d5cc",
        mount_ring="#c59f3c",
        trace="#dcd9ce",
        trace_active="#b8c9bc",
        pulse="#1d7a49",
        pad_hole="#f5f4ef",
        pad_border0="#d6d3c9",
        chip_body="#1e2022",
        chip_stroke="#c59f3c",
        chip_pin="#8f96a0",
        pads=("#e8e6df", "#a7c4b0", "#5f9c74", "#28764a", "#c99a2e"),
    ),
    "fr4-green": Theme(
        name="fr4-green",
        board="#0e4729",
        edge="#1b6b41",
        silk="#f1f5ef",
        muted="#93c9ab",
        hole="#072013",
        mount_ring="#d4af37",
        trace="#1a5e3b",
        trace_active="#2f8f5c",
        pulse="#f4d06f",
        pad_hole="#0e4729",
        pad_border0="#1f6e44",
        chip_body="#14171a",
        chip_stroke="#d4af37",
        chip_pin="#cbd5e1",
        pads=("#125231", "#2f7d54", "#66a35e", "#c9a236", "#f5d061"),
    ),
    "osh-purple": Theme(
        name="osh-purple",
        board="#2b1949",
        edge="#4a2c7d",
        silk="#f5f3ff",
        muted="#b8a4df",
        hole="#140a24",
        mount_ring="#d8b44c",
        trace="#3d2469",
        trace_active="#6540a1",
        pulse="#ffe066",
        pad_hole="#2b1949",
        pad_border0="#4a2c7d",
        chip_body="#16121d",
        chip_stroke="#d8b44c",
        chip_pin="#cbd5e1",
        pads=("#341f57", "#674598", "#9871c2", "#cfa843", "#f6d56f"),
    ),
    "solder-blue": Theme(
        name="solder-blue",
        board="#113254",
        edge="#1f5080",
        silk="#f0f6fc",
        muted="#8cb4db",
        hole="#081a2d",
        mount_ring="#c9d1d9",
        trace="#194470",
        trace_active="#2e6ea8",
        pulse="#7dd3fc",
        pad_hole="#113254",
        pad_border0="#24598c",
        chip_body="#101820",
        chip_stroke="#c9d1d9",
        chip_pin="#cbd5e1",
        pads=("#153d66", "#2c6496", "#4b8fc2", "#9ec5e6", "#f0f7ff"),
    ),
}


@dataclasses.dataclass
class CalendarData:
    username: str
    total_contributions: int
    weeks: list[list[tuple[str, int, int]]]  # (date, count, level)
    months: list[tuple[int, str]]
    active_days: int
    longest_streak: int
    longest_streak_cells: list[tuple[int, int]]


def _graphql_post(query: str, variables: dict[str, Any], token: str, retries: int = 3) -> dict[str, Any]:
    payload = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Accept-Encoding": "gzip",
        "User-Agent": "github-profile-circuit/1.0",
        "Connection": "close",
    }
    last_exc: Exception | None = None
    for attempt in range(1, retries + 1):
        req = urllib.request.Request(API_GRAPHQL, data=payload, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read()
                if resp.headers.get("Content-Encoding", "").lower() == "gzip":
                    raw = gzip.decompress(raw)
                data = json.loads(raw.decode("utf-8"))
                if data.get("errors"):
                    raise RuntimeError(f"GraphQL error: {data['errors']}")
                return data
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            if exc.code >= 500 and attempt < retries:
                last_exc = exc
                time.sleep(attempt)
                continue
            raise RuntimeError(f"GitHub API HTTP {exc.code}: {body}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_exc = exc
            if attempt < retries:
                time.sleep(attempt)
                continue
    raise RuntimeError(f"GitHub GraphQL request failed: {last_exc}") from last_exc


def parse_calendar_json(username: str, raw: dict[str, Any]) -> CalendarData:
    user_node = (raw.get("data") or {}).get("user")
    if not user_node:
        user_node = (raw.get("data") or {}).get("viewer")
    if not user_node:
        raise RuntimeError(f"Could not find contribution calendar for '{username}'.")

    cal = user_node["contributionsCollection"]["contributionCalendar"]
    total = int(cal["totalContributions"])
    weeks_raw = cal["weeks"]

    weeks: list[list[tuple[str, int, int]]] = []
    months: list[tuple[int, str]] = []
    prev_month = ""

    active_days = 0
    best_streak: list[tuple[int, int]] = []
    cur_streak: list[tuple[int, int]] = []

    for c_idx, week in enumerate(weeks_raw):
        days_list: list[tuple[str, int, int]] = []
        first_date_str = week["contributionDays"][0]["date"]
        m_name = dt.date.fromisoformat(first_date_str).strftime("%b")
        if m_name != prev_month:
            months.append((c_idx, m_name))
            prev_month = m_name

        for r_idx, day in enumerate(week["contributionDays"]):
            date_str = day["date"]
            count = int(day["contributionCount"])
            level = LEVEL_MAP.get(day["contributionLevel"], 0)
            days_list.append((date_str, count, level))

            if count > 0:
                active_days += 1
                cur_streak.append((c_idx, r_idx))
                if len(cur_streak) > len(best_streak):
                    best_streak = list(cur_streak)
            else:
                cur_streak = []
        weeks.append(days_list)

    # Drop leading repeated month label if column 0 is only a partial tail of last year's month
    if len(months) >= 2 and months[0][1] == months[-1][1] and months[1][0] <= 3:
        months = months[1:]

    return CalendarData(
        username=username,
        total_contributions=total,
        weeks=weeks,
        months=months,
        active_days=active_days,
        longest_streak=len(best_streak),
        longest_streak_cells=best_streak,
    )


def fetch_calendar(username: str, token: str) -> CalendarData:
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
                contributionLevel
              }
            }
          }
        }
      }
    }
    """
    data = _graphql_post(query, {"login": username}, token=token)
    return parse_calendar_json(username, data)


def _format_chip_lines(label: str, year: str) -> tuple[str, str]:
    cleaned = label.strip()
    if len(cleaned) > 10:
        cleaned = cleaned[:10]
    return cleaned.upper(), year


def _build_horizontal_pulse_path(
    row: int,
    num_weeks: int,
    ox: float,
    oy: float,
    step: float,
    cell: float,
    *,
    show_mcu: bool,
    mcu_x: float,
    mcu_y: float,
    mcu_size: float,
) -> str:
    y_row = oy + row * step + cell / 2
    x_end = ox + max(num_weeks - 1, 0) * step + cell / 2
    if not show_mcu:
        x_start = ox + cell / 2
        return f"M {x_start:.1f} {y_row:.1f} L {x_end:.1f} {y_row:.1f}"

    y_pin = mcu_y + 11 + row * 11
    x_pin = mcu_x + mcu_size + 7
    if abs(y_row - y_pin) < 0.1:
        return f"M {x_pin:.1f} {y_row:.1f} L {x_end:.1f} {y_row:.1f}"
    x_mid = x_pin + 16
    bend_x = x_mid + abs(y_row - y_pin) * 0.45
    return (
        f"M {x_pin:.1f} {y_pin:.1f} L {x_mid:.1f} {y_pin:.1f} "
        f"L {bend_x:.1f} {y_row:.1f} L {x_end:.1f} {y_row:.1f}"
    )


def render_svg(
    data: CalendarData,
    theme: Theme,
    *,
    show_mcu: bool = True,
    chip_label: str = "",
    animate: bool = True,
    show_stats_footer: bool = True,
) -> str:
    cell = 11.5
    gap = 4.2
    step = cell + gap
    num_weeks = max(len(data.weeks), 1)
    grid_w = num_weeks * step - gap
    grid_h = 7 * step - gap

    width = 1020.0 if show_mcu else 900.0
    height = 224.0
    ox = 156.0 if show_mcu else (width - grid_w) / 2.0
    oy = 70.0

    mcu_size = 88.0
    mcu_x = 34.0
    mcu_y = oy + (grid_h - mcu_size) / 2.0

    year_label = str(dt.date.today().year)
    main_chip_text, sub_chip_text = _format_chip_lines(
        chip_label or data.username[:8], year_label
    )

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.0f} {height:.0f}" '
        f'width="{width:.0f}" height="{height:.0f}" role="img" '
        f'aria-label="PCB contribution graph for @{escape(data.username)}">',
    ]

    if animate:
        parts.append(
            "<style>"
            ".pcb-pulse-halo{stroke-dasharray:95 1055;animation:pcbHalo 4.8s linear infinite;}"
            ".pcb-pulse-body{stroke-dasharray:48 1102;animation:pcbBody 4.8s linear infinite;}"
            ".pcb-pulse-head{stroke-dasharray:12 1138;animation:pcbHead 4.8s linear infinite;}"
            "@keyframes pcbHalo{from{stroke-dashoffset:95;}to{stroke-dashoffset:-1055;}}"
            "@keyframes pcbBody{from{stroke-dashoffset:48;}to{stroke-dashoffset:-1102;}}"
            "@keyframes pcbHead{from{stroke-dashoffset:12;}to{stroke-dashoffset:-1138;}}"
            "@media (prefers-reduced-motion: reduce){"
            ".pcb-pulse-halo,.pcb-pulse-body,.pcb-pulse-head{display:none;}}"
            "</style>"
        )

    # Board silhouette
    parts.append(
        f'<rect x="2" y="2" width="{width - 4:.0f}" height="{height - 4:.0f}" rx="12" '
        f'fill="{theme.board}" stroke="{theme.edge}" stroke-width="1.4"/>'
    )

    # 4 corner mounting holes
    for hx, hy in ((19, 19), (width - 19, 19), (19, height - 19), (width - 19, height - 19)):
        parts.append(
            f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="6.2" fill="none" '
            f'stroke="{theme.mount_ring}" stroke-width="1.6" opacity="0.82"/>'
            f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="3.2" fill="{theme.hole}"/>'
        )

    # Minimal header
    mono = 'font-family="ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace"'
    parts.append(
        f'<text x="{ox:.1f}" y="34" {mono} font-size="13" font-weight="600" '
        f'fill="{theme.silk}">@{escape(data.username)}</text>'
    )
    parts.append(
        f'<text x="{ox + grid_w:.1f}" y="34" text-anchor="end" {mono} font-size="12" '
        f'fill="{theme.muted}">{data.total_contributions:,} contributions</text>'
    )

    # Month labels
    for idx, m_name in data.months:
        mx = ox + idx * step
        parts.append(
            f'<text x="{mx:.1f}" y="59" {mono} font-size="10.5" fill="{theme.muted}">{m_name}</text>'
        )

    # Horizontal signal rail tracks for real left-to-right PCB pulses
    pulse_tracks: list[tuple[int, str, float, float]] = []
    if animate:
        for row_idx, delay_s, dur_s in ((1, -0.35, 4.8), (3, -1.8, 5.4), (5, -3.2, 4.6)):
            d_rail = _build_horizontal_pulse_path(
                row_idx,
                num_weeks,
                ox,
                oy,
                step,
                cell,
                show_mcu=show_mcu,
                mcu_x=mcu_x,
                mcu_y=mcu_y,
                mcu_size=mcu_size,
            )
            pulse_tracks.append((row_idx, d_rail, delay_s, dur_s))
            if not show_mcu:
                parts.append(
                    f'<path d="{d_rail}" fill="none" stroke="{theme.trace}" '
                    f'stroke-width="1.2" opacity="0.45"/>'
                )
            else:
                x_col0 = ox + cell / 2
                x_end = ox + max(num_weeks - 1, 0) * step + cell / 2
                y_row = oy + row_idx * step + cell / 2
                parts.append(
                    f'<line x1="{x_col0:.1f}" y1="{y_row:.1f}" x2="{x_end:.1f}" y2="{y_row:.1f}" '
                    f'stroke="{theme.trace}" stroke-width="1.2" opacity="0.45"/>'
                )

    # Optional QFP MCU chip (U1) + 7 bus traces into the grid rows
    if show_mcu:
        for r in range(7):
            y_pin = mcu_y + 11 + r * 11
            x_pin = mcu_x + mcu_size + 7
            y_row = oy + r * step + cell / 2
            x_end = ox + cell / 2
            if abs(y_row - y_pin) < 0.1:
                d = f"M {x_pin:.1f} {y_row:.1f} L {x_end:.1f} {y_row:.1f}"
            else:
                x_mid = x_pin + 16
                bend_x = x_mid + abs(y_row - y_pin) * 0.45
                d = f"M {x_pin:.1f} {y_pin:.1f} L {x_mid:.1f} {y_pin:.1f} L {bend_x:.1f} {y_row:.1f} L {x_end:.1f} {y_row:.1f}"
            parts.append(
                f'<path d="{d}" fill="none" stroke="{theme.trace_active}" stroke-width="1.8" '
                f'stroke-linecap="round" stroke-linejoin="round" opacity="0.85"/>'
            )

        # Pins on all 4 sides
        for i in range(7):
            off = 11 + i * 11
            parts.append(
                f'<rect x="{mcu_x + off - 1.7:.1f}" y="{mcu_y - 7:.1f}" width="3.4" height="7" rx="0.5" fill="{theme.chip_pin}"/>'
                f'<rect x="{mcu_x + off - 1.7:.1f}" y="{mcu_y + mcu_size:.1f}" width="3.4" height="7" rx="0.5" fill="{theme.chip_pin}"/>'
                f'<rect x="{mcu_x - 7:.1f}" y="{mcu_y + off - 1.7:.1f}" width="7" height="3.4" rx="0.5" fill="{theme.chip_pin}"/>'
                f'<rect x="{mcu_x + mcu_size:.1f}" y="{mcu_y + off - 1.7:.1f}" width="7" height="3.4" rx="0.5" fill="{theme.chip_pin}"/>'
            )

        parts.append(
            f'<rect x="{mcu_x:.1f}" y="{mcu_y:.1f}" width="{mcu_size:.1f}" height="{mcu_size:.1f}" rx="4" '
            f'fill="{theme.chip_body}" stroke="{theme.chip_stroke}" stroke-width="1.1"/>'
            f'<circle cx="{mcu_x + 12:.1f}" cy="{mcu_y + 12:.1f}" r="2.6" fill="{theme.chip_stroke}" opacity="0.85"/>'
            f'<text x="{mcu_x + mcu_size / 2:.1f}" y="{mcu_y + 37:.1f}" text-anchor="middle" {mono} '
            f'font-size="9.5" fill="{theme.muted}">U1 // QFP</text>'
            f'<text x="{mcu_x + mcu_size / 2:.1f}" y="{mcu_y + 53:.1f}" text-anchor="middle" {mono} '
            f'font-size="11" font-weight="700" fill="#f0f0ec">{escape(main_chip_text)}</text>'
            f'<text x="{mcu_x + mcu_size / 2:.1f}" y="{mcu_y + 69:.1f}" text-anchor="middle" {mono} '
            f'font-size="9.5" fill="{theme.chip_stroke}">{escape(sub_chip_text)}</text>'
        )

    # Copper streak traces across active neighboring days
    for c_idx, days in enumerate(data.weeks):
        for r_idx, (_, _, lvl) in enumerate(days):
            if lvl == 0:
                continue
            cx = ox + c_idx * step + cell / 2
            cy = oy + r_idx * step + cell / 2

            if c_idx + 1 < len(data.weeks) and r_idx < len(data.weeks[c_idx + 1]):
                next_lvl = data.weeks[c_idx + 1][r_idx][2]
                if next_lvl > 0:
                    nx = ox + (c_idx + 1) * step + cell / 2
                    strong = lvl >= 2 and next_lvl >= 2
                    parts.append(
                        f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{nx:.1f}" y2="{cy:.1f}" '
                        f'stroke="{theme.trace_active if strong else theme.trace}" '
                        f'stroke-width="{2.4 if strong else 1.6}"/>'
                    )
            if r_idx + 1 < len(days):
                down_lvl = days[r_idx + 1][2]
                if down_lvl > 0:
                    ny = oy + (r_idx + 1) * step + cell / 2
                    strong = lvl >= 2 and down_lvl >= 2
                    parts.append(
                        f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{cx:.1f}" y2="{ny:.1f}" '
                        f'stroke="{theme.trace_active if strong else theme.trace}" '
                        f'stroke-width="{2.4 if strong else 1.6}"/>'
                    )

    # Layered horizontal signal pulses (glow halo + trail + bright head)
    if animate and pulse_tracks:
        for _, d_rail, delay_s, dur_s in pulse_tracks:
            timing = f"animation-duration:{dur_s:.2f}s;animation-delay:{delay_s:.2f}s"
            parts.append(
                f'<path d="{d_rail}" pathLength="1000" fill="none" stroke="{theme.pulse}" '
                f'stroke-width="4.4" stroke-linecap="round" stroke-linejoin="round" '
                f'opacity="0.18" class="pcb-pulse-halo" style="{timing}"/>'
            )
            parts.append(
                f'<path d="{d_rail}" pathLength="1000" fill="none" stroke="{theme.pulse}" '
                f'stroke-width="2.0" stroke-linecap="round" stroke-linejoin="round" '
                f'opacity="0.58" class="pcb-pulse-body" style="{timing}"/>'
            )
            parts.append(
                f'<path d="{d_rail}" pathLength="1000" fill="none" stroke="{theme.pulse}" '
                f'stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round" '
                f'opacity="0.98" class="pcb-pulse-head" style="{timing}"/>'
            )

    # Clean 2-type components + bare via dot for empty days
    for c_idx, days in enumerate(data.weeks):
        for r_idx, (_, _, lvl) in enumerate(days):
            cx = ox + c_idx * step + cell / 2
            cy = oy + r_idx * step + cell / 2
            if lvl == 0:
                parts.append(
                    f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="2.1" fill="{theme.hole}" '
                    f'stroke="{theme.pad_border0}" stroke-width="0.9"/>'
                )
            elif lvl <= 2:
                bh = 7.6 if lvl == 1 else 8.8
                by = cy - bh / 2
                cap_op = "0.65" if lvl == 1 else "0.85"
                parts.append(
                    f'<rect x="{cx - 5.8:.1f}" y="{by:.1f}" width="11.6" height="{bh:.1f}" rx="1.6" '
                    f'fill="{theme.chip_pin}" opacity="{cap_op}"/>'
                    f'<rect x="{cx - 3.6:.1f}" y="{by + 0.3:.1f}" width="7.2" height="{bh - 0.6:.1f}" rx="0.9" '
                    f'fill="{theme.pads[lvl]}"/>'
                )
            else:
                rad = 5.2 if lvl == 3 else 5.9
                if lvl == 4:
                    parts.append(
                        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="7.1" fill="{theme.pads[lvl]}" opacity="0.22"/>'
                    )
                hole_r = 1.8 if lvl == 3 else 2.1
                hole_op = "0.7" if lvl == 3 else "0.45"
                parts.append(
                    f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{rad:.1f}" fill="{theme.pads[lvl]}"/>'
                    f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{hole_r:.1f}" fill="{theme.pad_hole}" opacity="{hole_op}"/>'
                )

    # Bottom footer (optional minimal stats line on left)
    ly = 191.0
    if show_stats_footer:
        parts.append(
            f'<text x="{ox:.1f}" y="{ly + 8.5:.1f}" {mono} font-size="10.2" fill="{theme.muted}">'
            f'{data.active_days} active days  ·  longest streak {data.longest_streak}d</text>'
        )

    # Compact Less–More legend on bottom right
    lx = ox + grid_w - 122.0
    parts.append(
        f'<text x="{lx:.1f}" y="{ly + 8.5:.1f}" {mono} font-size="10" fill="{theme.muted}">Less</text>'
    )
    for lvl in range(5):
        px = lx + 30.0 + lvl * 13.0
        py = ly + 4.75
        if lvl == 0:
            parts.append(
                f'<circle cx="{px + 4.75:.2f}" cy="{py:.2f}" r="2.2" fill="{theme.hole}" '
                f'stroke="{theme.pad_border0}" stroke-width="0.9"/>'
            )
        elif lvl <= 2:
            op = "0.65" if lvl == 1 else "0.85"
            parts.append(
                f'<rect x="{px:.1f}" y="{py - 3.3:.2f}" width="9.5" height="6.6" rx="1.2" '
                f'fill="{theme.chip_pin}" opacity="{op}"/>'
                f'<rect x="{px + 1.8:.2f}" y="{py - 3.0:.2f}" width="5.9" height="6.0" rx="0.7" '
                f'fill="{theme.pads[lvl]}"/>'
            )
        else:
            rad = 4.2 if lvl == 3 else 4.8
            parts.append(
                f'<circle cx="{px + 4.75:.2f}" cy="{py:.2f}" r="{rad:.1f}" fill="{theme.pads[lvl]}"/>'
                f'<circle cx="{px + 4.75:.2f}" cy="{py:.2f}" r="1.5" fill="{theme.pad_hole}" opacity="0.6"/>'
            )
    parts.append(
        f'<text x="{lx + 98.0:.1f}" y="{ly + 8.5:.1f}" {mono} font-size="10" fill="{theme.muted}">More</text>'
    )

    parts.append("</svg>")
    return "\n".join(parts)


def _str_to_bool(value: str | bool) -> bool:
    if isinstance(value, bool):
        return value
    return value.strip().lower() in ("1", "true", "yes", "on")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate minimal PCB-style GitHub contribution SVGs."
    )
    parser.add_argument(
        "--username",
        default=os.getenv("PCB_USERNAME") or os.getenv("GITHUB_REPOSITORY_OWNER") or "",
        help="GitHub username to fetch.",
    )
    parser.add_argument(
        "--input-json",
        type=pathlib.Path,
        default=None,
        help="Optional local GraphQL response JSON file (for offline testing).",
    )
    parser.add_argument(
        "--dark-theme",
        default=os.getenv("PCB_DARK_THEME", "matte-black"),
        choices=sorted(THEMES.keys()),
    )
    parser.add_argument(
        "--light-theme",
        default=os.getenv("PCB_LIGHT_THEME", "silk-cream"),
        choices=sorted(THEMES.keys()),
    )
    parser.add_argument(
        "--out-dark",
        type=pathlib.Path,
        default=pathlib.Path(os.getenv("PCB_OUT_DARK", "dist/pcb-dark.svg")),
    )
    parser.add_argument(
        "--out-light",
        type=pathlib.Path,
        default=pathlib.Path(os.getenv("PCB_OUT_LIGHT", "dist/pcb-light.svg")),
    )
    parser.add_argument(
        "--show-mcu",
        default=os.getenv("PCB_SHOW_MCU", "true"),
        help="true/false — render the left QFP microcontroller block (U1).",
    )
    parser.add_argument(
        "--chip-label",
        default=os.getenv("PCB_CHIP_LABEL", ""),
        help="Short label laser-etched on U1 (defaults to username).",
    )
    parser.add_argument(
        "--animate",
        default=os.getenv("PCB_ANIMATE", "true"),
        help="true/false — enable subtle CSS signal pulse animation.",
    )
    parser.add_argument(
        "--show-stats-footer",
        default=os.getenv("PCB_SHOW_STATS_FOOTER", "true"),
        help="true/false — show active days & longest streak on bottom left.",
    )
    args = parser.parse_args()

    if not args.username:
        raise RuntimeError("Missing --username (or PCB_USERNAME env var).")

    if args.input_json is not None:
        raw = json.loads(args.input_json.read_text(encoding="utf-8-sig"))
        data = parse_calendar_json(args.username, raw)
    else:
        token = os.getenv("PCB_TOKEN") or os.getenv("GITHUB_TOKEN") or ""
        if not token:
            raise RuntimeError("Missing GITHUB_TOKEN (or PCB_TOKEN) for GitHub GraphQL API.")
        data = fetch_calendar(args.username, token)

    show_mcu = _str_to_bool(args.show_mcu)
    animate = _str_to_bool(args.animate)
    show_stats_footer = _str_to_bool(args.show_stats_footer)

    for out_path, theme_key in (
        (args.out_dark, args.dark_theme),
        (args.out_light, args.light_theme),
    ):
        svg = render_svg(
            data,
            THEMES[theme_key],
            show_mcu=show_mcu,
            chip_label=args.chip_label,
            animate=animate,
            show_stats_footer=show_stats_footer,
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(svg, encoding="utf-8")
        print(f"Wrote {out_path} ({theme_key})")

    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1)
