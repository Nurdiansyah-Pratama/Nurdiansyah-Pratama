#!/usr/bin/env python3
"""
Generate live, animated Tokyo Night SVG cards for Nurdiansyah-Pratama's GitHub Profile.
Zero external dependencies — uses Python standard library only.
Works locally (via `gh auth token` or `--input`) and inside GitHub Actions (`GITHUB_TOKEN`).
"""

from __future__ import annotations

import argparse
import html
import json
import math
import os
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "Nurdiansyah-Pratama")

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    name
    login
    followers { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      nodes {
        name
        stargazerCount
        forkCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name color }
          }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      totalRepositoryContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            color
          }
        }
      }
    }
    pullRequests { totalCount }
    issues { totalCount }
  }
}
"""


def get_token() -> str:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        return token.strip()
    try:
        res = subprocess.run(
            ["gh", "auth", "token"],
            capture_output=True,
            text=True,
            check=True,
        )
        return res.stdout.strip()
    except Exception as exc:
        raise RuntimeError(
            "No GITHUB_TOKEN found and `gh auth token` failed."
        ) from exc


def fetch_github_data(username: str) -> dict:
    token = get_token()
    payload = json.dumps(
        {"query": GRAPHQL_QUERY, "variables": {"login": username}}
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "Nurdiansyah-Pratama-Profile-Generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    if "errors" in body:
        raise RuntimeError(f"GraphQL errors: {body['errors']}")
    return body["data"]["user"]


def compute_streaks(days: list[dict]) -> tuple[int, int]:
    curr = 0
    for idx, day in enumerate(reversed(days)):
        if day["contributionCount"] > 0:
            curr += 1
        elif idx == 0:
            # Today may not have a contribution yet; keep active streak if yesterday had one
            continue
        else:
            break

    longest = 0
    run = 0
    for day in days:
        if day["contributionCount"] > 0:
            run += 1
            if run > longest:
                longest = run
        else:
            run = 0
    return curr, longest


def compute_rank(commits: int, prs: int, issues: int, repos: int, contribs: int) -> tuple[str, float]:
    score = (
        min(commits / 250.0, 1.0) * 0.35
        + min(prs / 40.0, 1.0) * 0.25
        + min(repos / 40.0, 1.0) * 0.20
        + min(contribs / 300.0, 1.0) * 0.15
        + min(issues / 15.0, 1.0) * 0.05
    )
    pct = max(0.32, min(score, 0.96))
    if pct >= 0.85:
        grade = "S"
    elif pct >= 0.72:
        grade = "A+"
    elif pct >= 0.58:
        grade = "A"
    elif pct >= 0.45:
        grade = "B+"
    else:
        grade = "B"
    return grade, pct


def render_github_stats_svg(user: dict) -> str:
    cc = user["contributionsCollection"]
    cal = cc["contributionCalendar"]
    total_contribs = cal["totalContributions"]
    commits = cc["totalCommitContributions"]
    prs = user["pullRequests"]["totalCount"]
    issues = user["issues"]["totalCount"]
    repos = user["repositories"]["totalCount"]
    stars = sum(r["stargazerCount"] for r in user["repositories"]["nodes"])
    all_days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    curr_streak, _ = compute_streaks(all_days)

    grade, pct = compute_rank(commits, prs, issues, repos, total_contribs)
    radius = 40
    circumference = 2 * math.pi * radius
    dash_offset = circumference * (1.0 - pct)

    fifth_row = (
        ("Total Stars Earned", f"{stars:,}", "#e0af68",
         "M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279l-3.046 2.97.719 4.192a.751.751 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25Z")
        if stars > 0 else
        ("Current Streak", f"{curr_streak} days", "#e0af68",
         "M7.998 1.5c.39 0 .744.236.893.597l1.39 3.368 3.635.29a.966.966 0 0 1 .55 1.696l-2.768 2.37.844 3.553a.966.966 0 0 1-1.44 1.046L8 12.517l-3.102 1.903a.966.966 0 0 1-1.44-1.046l.844-3.553-2.768-2.37a.966.966 0 0 1 .55-1.696l3.635-.29 1.39-3.368a.966.966 0 0 1 .89-.597Z")
    )

    rows = [
        ("Total Contributions (1Y)", f"{total_contribs:,}", "#7dcfff",
         "M8 2a.75.75 0 0 1 .75.75v4.5h4.5a.75.75 0 0 1 0 1.5h-4.5v4.5a.75.75 0 0 1-1.5 0v-4.5h-4.5a.75.75 0 0 1 0-1.5h4.5v-4.5A.75.75 0 0 1 8 2Z"),
        ("Commits (Past Year)", f"{commits:,}", "#7aa2f7",
         "M10.5 7.75a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0Zm1.43.75a4.002 4.002 0 0 1-7.86 0H.75a.75.75 0 0 1 0-1.5h3.32a4.002 4.002 0 0 1 7.86 0h3.32a.75.75 0 0 1 0 1.5h-3.32Z"),
        ("Pull Requests", f"{prs:,}", "#bb9af7",
         "M1.5 3.25a2.25 2.25 0 1 1 3 2.122v5.256a2.251 2.251 0 1 1-1.5 0V5.372A2.25 2.25 0 0 1 1.5 3.25Zm5.677-.177L9.573.677A.25.25 0 0 1 10 .854V2.5h1A2.5 2.5 0 0 1 13.5 5v5.628a2.251 2.251 0 1 1-1.5 0V5a1 1 0 0 0-1-1h-1v1.646a.25.25 0 0 1-.427.177L7.177 3.427a.25.25 0 0 1 0-.354Z"),
        ("Public Repositories", f"{repos:,}", "#9ece6a",
         "M2 2.5A2.5 2.5 0 0 1 4.5 0h8.75a.75.75 0 0 1 .75.75v12.5a.75.75 0 0 1-.75.75h-2.5a.75.75 0 0 1 0-1.5h1.75v-2h-8a1 1 0 0 0-.714 1.7.75.75 0 1 1-1.072 1.05A2.495 2.495 0 0 1 2 11.5Zm10.5-1h-8a1 1 0 0 0-1 1v6.708A2.486 2.486 0 0 1 4.5 9h8Z"),
        fifth_row,
    ]

    row_svg = []
    start_y = 69
    step_y = 26
    for i, (label, val, color, path_d) in enumerate(rows):
        y = start_y + i * step_y
        row_svg.append(
            f'''    <g transform="translate(24, {y})">
      <svg x="0" y="-12" width="15" height="15" viewBox="0 0 16 16" fill="{color}">
        <path d="{path_d}"/>
      </svg>
      <text x="24" y="0" class="stat-label">{html.escape(label)}</text>
      <text x="292" y="0" text-anchor="end" class="stat-val" fill="{color}">{html.escape(val)}</text>
    </g>'''
        )

    return f'''<svg width="495" height="205" viewBox="0 0 495 205" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Nurdiansyah Pratama GitHub Stats">
  <defs>
    <linearGradient id="sAccent" x1="0" y1="0" x2="495" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#7aa2f7"/>
      <stop offset="50%" stop-color="#bb9af7"/>
      <stop offset="100%" stop-color="#7dcfff"/>
    </linearGradient>
    <linearGradient id="ringGrad" x1="-40" y1="-40" x2="40" y2="40" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#7dcfff"/>
      <stop offset="50%" stop-color="#7aa2f7"/>
      <stop offset="100%" stop-color="#bb9af7"/>
    </linearGradient>
    <clipPath id="sClip"><rect width="495" height="205" rx="12"/></clipPath>
  </defs>
  <style>
    .card-title {{
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
      font-size: 16px; font-weight: 700; fill: #7aa2f7;
    }}
    .badge-txt {{
      font-family: ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace;
      font-size: 9.5px; font-weight: 600; fill: #7dcfff; letter-spacing: 0.6px;
    }}
    .stat-label {{
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
      font-size: 12.5px; font-weight: 500; fill: #a9b1d6;
    }}
    .stat-val {{
      font-family: ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace;
      font-size: 13px; font-weight: 700;
    }}
    .rank-grade {{
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
      font-size: 27px; font-weight: 800; fill: #c0caf5;
    }}
    .rank-sub {{
      font-family: ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace;
      font-size: 9.5px; fill: #787c99; letter-spacing: 0.5px;
    }}
    @keyframes ringGlow {{
      0%, 100% {{ opacity: 0.20; }}
      50% {{ opacity: 0.45; }}
    }}
    .ring-glow {{ animation: ringGlow 3.2s ease-in-out infinite; }}
  </style>
  <g clip-path="url(#sClip)">
    <rect width="495" height="205" fill="#131624"/>
    <rect x="0" y="0" width="495" height="3" fill="url(#sAccent)"/>

    <text x="24" y="33" class="card-title">GitHub Overview</text>
    <rect x="386" y="17" width="85" height="20" rx="10" fill="#7dcfff" fill-opacity="0.10" stroke="#7dcfff" stroke-opacity="0.3"/>
    <text x="428.5" y="30" text-anchor="middle" class="badge-txt">LIVE STATS</text>
    <line x1="24" y1="45" x2="471" y2="45" stroke="#292e42" stroke-width="1"/>

{chr(10).join(row_svg)}

    <!-- Divider -->
    <line x1="336" y1="58" x2="336" y2="184" stroke="#292e42" stroke-width="1" stroke-dasharray="3 3"/>

    <!-- Rank Ring -->
    <g transform="translate(412, 115)">
      <circle cx="0" cy="0" r="{radius + 4}" stroke="url(#ringGrad)" stroke-width="2" fill="none" class="ring-glow"/>
      <circle cx="0" cy="0" r="{radius}" stroke="#1f2335" stroke-width="7.5" fill="none"/>
      <circle cx="0" cy="0" r="{radius}" stroke="url(#ringGrad)" stroke-width="7.5" stroke-linecap="round" fill="none"
              transform="rotate(-90)" stroke-dasharray="{circumference:.2f}" stroke-dashoffset="{dash_offset:.2f}"/>
      <text x="0" y="9" text-anchor="middle" class="rank-grade">{grade}</text>
      <text x="0" y="62" text-anchor="middle" class="rank-sub">ACTIVITY RANK</text>
    </g>
  </g>
  <rect x="0.75" y="0.75" width="493.5" height="203.5" rx="11.5" stroke="#292e42" stroke-width="1.5"/>
</svg>
'''


def render_top_languages_svg(user: dict) -> str:
    langs: dict[str, dict] = {}
    for r in user["repositories"]["nodes"]:
        for edge in r["languages"]["edges"]:
            name = edge["node"]["name"]
            color = edge["node"]["color"] or "#7aa2f7"
            size = edge["size"]
            if name not in langs:
                langs[name] = {"size": 0, "color": color}
            langs[name]["size"] += size

    total = sum(v["size"] for v in langs.values()) or 1
    top = sorted(langs.items(), key=lambda kv: kv[1]["size"], reverse=True)[:8]
    top_sum = sum(v["size"] for _, v in top) or 1

    bar_x = 24
    bar_w = 447
    bar_segments = []
    cur_x = 0.0
    for name, info in top:
        seg_w = (info["size"] / top_sum) * bar_w
        bar_segments.append(
            f'      <rect x="{cur_x:.2f}" y="0" width="{seg_w + 0.6:.2f}" height="10" fill="{info["color"]}"/>'
        )
        cur_x += seg_w

    legend_items = []
    for idx, (name, info) in enumerate(top):
        col = idx % 2
        row = idx // 2
        x = 24 if col == 0 else 264
        pct_x = 200 if col == 0 else 207
        y = 104 + row * 25
        pct = info["size"] / total * 100.0
        legend_items.append(
            f'''    <g transform="translate({x}, {y})">
      <circle cx="5" cy="-4" r="4.5" fill="{info["color"]}"/>
      <text x="17" y="0" class="lang-name">{html.escape(name)}</text>
      <text x="{pct_x}" y="0" text-anchor="end" class="lang-pct">{pct:.1f}%</text>
    </g>'''
        )

    return f'''<svg width="495" height="205" viewBox="0 0 495 205" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Nurdiansyah Pratama Most Used Languages">
  <defs>
    <linearGradient id="lAccent" x1="0" y1="0" x2="495" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#bb9af7"/>
      <stop offset="50%" stop-color="#7aa2f7"/>
      <stop offset="100%" stop-color="#9ece6a"/>
    </linearGradient>
    <clipPath id="lClip"><rect width="495" height="205" rx="12"/></clipPath>
    <clipPath id="barClip"><rect x="0" y="0" width="{bar_w}" height="10" rx="5"/></clipPath>
  </defs>
  <style>
    .card-title {{
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
      font-size: 16px; font-weight: 700; fill: #bb9af7;
    }}
    .badge-txt {{
      font-family: ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace;
      font-size: 9.5px; font-weight: 600; fill: #9ece6a; letter-spacing: 0.6px;
    }}
    .lang-name {{
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
      font-size: 12.5px; font-weight: 500; fill: #c0caf5;
    }}
    .lang-pct {{
      font-family: ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace;
      font-size: 12px; font-weight: 600; fill: #9aa5ce;
    }}
  </style>
  <g clip-path="url(#lClip)">
    <rect width="495" height="205" fill="#131624"/>
    <rect x="0" y="0" width="495" height="3" fill="url(#lAccent)"/>

    <text x="24" y="33" class="card-title">Most Used Languages</text>
    <rect x="378" y="17" width="93" height="20" rx="10" fill="#9ece6a" fill-opacity="0.10" stroke="#9ece6a" stroke-opacity="0.3"/>
    <text x="424.5" y="30" text-anchor="middle" class="badge-txt">OWNED REPOS</text>
    <line x1="24" y1="45" x2="471" y2="45" stroke="#292e42" stroke-width="1"/>

    <!-- Stacked progress bar -->
    <g transform="translate({bar_x}, 62)" clip-path="url(#barClip)">
      <rect x="0" y="0" width="{bar_w}" height="10" fill="#1f2335"/>
{chr(10).join(bar_segments)}
    </g>

{chr(10).join(legend_items)}
  </g>
  <rect x="0.75" y="0.75" width="493.5" height="203.5" rx="11.5" stroke="#292e42" stroke-width="1.5"/>
</svg>
'''


def monotone_cubic_path(points: list[tuple[float, float]]) -> str:
    """Build a smooth SVG path using Fritsch-Carlson monotone cubic Hermite splines."""
    n = len(points)
    if n < 2:
        return ""
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]

    dx = [xs[i + 1] - xs[i] for i in range(n - 1)]
    dy = [ys[i + 1] - ys[i] for i in range(n - 1)]
    slopes = [dy[i] / dx[i] if dx[i] != 0 else 0.0 for i in range(n - 1)]

    tangents = [0.0] * n
    tangents[0] = slopes[0]
    tangents[-1] = slopes[-1]
    for i in range(1, n - 1):
        if slopes[i - 1] * slopes[i] <= 0:
            tangents[i] = 0.0
        else:
            w1 = 2 * dx[i] + dx[i - 1]
            w2 = dx[i] + 2 * dx[i - 1]
            tangents[i] = (w1 + w2) / (w1 / slopes[i - 1] + w2 / slopes[i])

    # Clamp tangents for strict monotonicity
    for i in range(n - 1):
        if slopes[i] == 0:
            tangents[i] = 0.0
            tangents[i + 1] = 0.0
        else:
            a = tangents[i] / slopes[i]
            b = tangents[i + 1] / slopes[i]
            h = math.hypot(a, b)
            if h > 3.0:
                t = 3.0 / h
                tangents[i] = t * a * slopes[i]
                tangents[i + 1] = t * b * slopes[i]

    cmds = [f"M {xs[0]:.2f} {ys[0]:.2f}"]
    for i in range(n - 1):
        h = dx[i] / 3.0
        c1x = xs[i] + h
        c1y = ys[i] + tangents[i] * h
        c2x = xs[i + 1] - h
        c2y = ys[i + 1] - tangents[i + 1] * h
        cmds.append(
            f"C {c1x:.2f} {c1y:.2f}, {c2x:.2f} {c2y:.2f}, {xs[i + 1]:.2f} {ys[i + 1]:.2f}"
        )
    return " ".join(cmds)


def render_activity_graph_svg(user: dict) -> str:
    cal = user["contributionsCollection"]["contributionCalendar"]
    all_days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    days = all_days[-30:]
    curr_streak, _ = compute_streaks(all_days)

    counts = [d["contributionCount"] for d in days]
    total_30 = sum(counts)
    peak_val = max(counts) if counts else 0
    peak_idx = counts.index(peak_val) if counts else 0

    y_max = max(4, int(math.ceil(peak_val / 4.0) * 4))
    left, right = 54.0, 868.0
    top, bottom = 74.0, 214.0
    plot_w = right - left
    plot_h = bottom - top

    pts = []
    n = len(days)
    for i, c in enumerate(counts):
        x = left + (i / max(n - 1, 1)) * plot_w
        y = bottom - (c / y_max) * plot_h
        pts.append((x, y))

    line_path = monotone_cubic_path(pts)
    area_path = f"{line_path} L {right:.2f} {bottom:.2f} L {left:.2f} {bottom:.2f} Z"

    # Horizontal gridlines (4 divisions)
    grid_svg = []
    for step in range(5):
        val = int(round(y_max * step / 4))
        gy = bottom - (step / 4.0) * plot_h
        grid_svg.append(
            f'    <line x1="{left:.1f}" y1="{gy:.1f}" x2="{right:.1f}" y2="{gy:.1f}" stroke="#292e42" stroke-width="1" stroke-dasharray="4 4"/>'
            f'\n    <text x="{left - 10:.1f}" y="{gy + 4:.1f}" text-anchor="end" class="axis-lbl">{val}</text>'
        )

    # X-axis labels every 5 days + last day
    x_labels = []
    tick_indices = list(range(0, n, 5))
    if (n - 1) not in tick_indices:
        if n - 1 - tick_indices[-1] < 3:
            tick_indices[-1] = n - 1
        else:
            tick_indices.append(n - 1)
    for idx in tick_indices:
        dt = datetime.strptime(days[idx]["date"], "%Y-%m-%d")
        lbl = dt.strftime("%b %d")
        x_labels.append(
            f'    <text x="{pts[idx][0]:.1f}" y="{bottom + 20:.1f}" text-anchor="middle" class="axis-lbl">{lbl}</text>'
        )

    # Data dots
    dots_svg = []
    for i, (px, py) in enumerate(pts):
        c = counts[i]
        if i == peak_idx and peak_val > 0:
            dots_svg.append(
                f'    <circle cx="{px:.2f}" cy="{py:.2f}" r="9" fill="#bb9af7" class="peak-halo"/>'
                f'\n    <circle cx="{px:.2f}" cy="{py:.2f}" r="4.5" fill="#bb9af7" stroke="#131624" stroke-width="2"/>'
            )
        elif c > 0:
            dots_svg.append(
                f'    <circle cx="{px:.2f}" cy="{py:.2f}" r="3.4" fill="#7dcfff" stroke="#131624" stroke-width="1.5"/>'
            )

    # Peak callout tag
    peak_tag = ""
    if peak_val > 0:
        px, py = pts[peak_idx]
        tag_x = min(max(px, left + 44), right - 44)
        tag_y = max(top - 4, py - 15)
        peak_tag = (
            f'    <rect x="{tag_x - 34:.1f}" y="{tag_y - 12:.1f}" width="68" height="18" rx="9" fill="#1f2335" stroke="#bb9af7" stroke-opacity="0.7"/>'
            f'\n    <text x="{tag_x:.1f}" y="{tag_y + 0.5:.1f}" text-anchor="middle" class="peak-lbl">Peak: {peak_val}</text>'
        )

    return f'''<svg width="900" height="255" viewBox="0 0 900 255" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Nurdiansyah Pratama 30-Day Contribution Activity Graph">
  <defs>
    <linearGradient id="gTop" x1="0" y1="0" x2="900" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#7aa2f7"/>
      <stop offset="50%" stop-color="#bb9af7"/>
      <stop offset="100%" stop-color="#7dcfff"/>
    </linearGradient>
    <linearGradient id="strokeGrad" x1="{left}" y1="0" x2="{right}" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#7aa2f7"/>
      <stop offset="55%" stop-color="#bb9af7"/>
      <stop offset="100%" stop-color="#7dcfff"/>
    </linearGradient>
    <linearGradient id="areaGrad" x1="0" y1="{top}" x2="0" y2="{bottom}" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#7aa2f7" stop-opacity="0.34"/>
      <stop offset="55%" stop-color="#bb9af7" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="#131624" stop-opacity="0.0"/>
    </linearGradient>
    <clipPath id="gClip"><rect width="900" height="255" rx="12"/></clipPath>
  </defs>
  <style>
    .g-title {{
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
      font-size: 16px; font-weight: 700; fill: #7dcfff;
    }}
    .pill-lbl {{
      font-family: ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace;
      font-size: 10.5px; font-weight: 600;
    }}
    .axis-lbl {{
      font-family: ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace;
      font-size: 10.5px; fill: #787c99;
    }}
    .peak-lbl {{
      font-family: ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace;
      font-size: 9.5px; font-weight: 700; fill: #e0d4ff;
    }}
    @keyframes peakPulse {{
      0%, 100% {{ opacity: 0.22; }}
      50% {{ opacity: 0.55; }}
    }}
    .peak-halo {{ animation: peakPulse 2.4s ease-in-out infinite; }}
  </style>
  <g clip-path="url(#gClip)">
    <rect width="900" height="255" fill="#131624"/>
    <rect x="0" y="0" width="900" height="3" fill="url(#gTop)"/>

    <text x="24" y="34" class="g-title">Contribution Activity Graph (Last 30 Days)</text>

    <!-- Summary pills -->
    <rect x="536" y="17" width="120" height="22" rx="11" fill="#7aa2f7" fill-opacity="0.12" stroke="#7aa2f7" stroke-opacity="0.35"/>
    <text x="596" y="31.5" text-anchor="middle" class="pill-lbl" fill="#7aa2f7">{total_30} Contribs</text>

    <rect x="666" y="17" width="104" height="22" rx="11" fill="#bb9af7" fill-opacity="0.12" stroke="#bb9af7" stroke-opacity="0.35"/>
    <text x="718" y="31.5" text-anchor="middle" class="pill-lbl" fill="#bb9af7">Peak {peak_val}/day</text>

    <rect x="780" y="17" width="96" height="22" rx="11" fill="#9ece6a" fill-opacity="0.12" stroke="#9ece6a" stroke-opacity="0.35"/>
    <text x="828" y="31.5" text-anchor="middle" class="pill-lbl" fill="#9ece6a">Streak {curr_streak}d</text>

    <line x1="24" y1="48" x2="876" y2="48" stroke="#292e42" stroke-width="1"/>

    <!-- Gridlines & Y axis -->
{chr(10).join(grid_svg)}

    <!-- Area + Curve -->
    <path d="{area_path}" fill="url(#areaGrad)"/>
    <path d="{line_path}" stroke="url(#strokeGrad)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" fill="none"/>

    <!-- Data points -->
{chr(10).join(dots_svg)}
{peak_tag}

    <!-- X axis -->
{chr(10).join(x_labels)}
  </g>
  <rect x="0.75" y="0.75" width="898.5" height="253.5" rx="11.5" stroke="#292e42" stroke-width="1.5"/>
</svg>
'''


def render_snake_svg(user: dict, dark: bool = True) -> str:
    """
    Generate an initial animated Contribution Snake SVG using real 52-week contribution calendar data.
    Compatible with Platane/snk output filenames so GitHub Actions seamlessly takes over updates.
    """
    cal = user["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"][-52:]

    cell = 12
    gap = 4
    step = cell + gap
    pad_x = 34
    pad_y = 32
    width = 900
    height = 175

    if dark:
        bg = "#0d1117"
        border = "#292e42"
        empty = "#161b22"
        levels = ["#161b22", "#1e3a5f", "#3b5998", "#7aa2f7", "#bb9af7"]
        snake_head = "#7dcfff"
        snake_body = ["#7aa2f7", "#8998f7", "#9b8cf7", "#ad83f7", "#bb9af7"]
        lbl_color = "#787c99"
    else:
        bg = "#ffffff"
        border = "#d0d7de"
        empty = "#ebedf0"
        levels = ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"]
        snake_head = "#6f42c1"
        snake_body = ["#7950f2", "#845ef7", "#9775fa", "#b197fc", "#d0bfff"]
        lbl_color = "#57606a"

    def level_color(count: int) -> str:
        if count <= 0:
            return levels[0]
        if count <= 2:
            return levels[1]
        if count <= 5:
            return levels[2]
        if count <= 10:
            return levels[3]
        return levels[4]

    # Build real contribution grid + serpentine path points across active columns
    rects = []
    path_pts = []
    for col_idx, week in enumerate(weeks):
        days = week["contributionDays"]
        col_x = pad_x + col_idx * step
        for row_idx, day in enumerate(days):
            row_y = pad_y + row_idx * step
            c = day["contributionCount"]
            fill = level_color(c)
            rects.append(
                f'    <rect x="{col_x}" y="{row_y}" width="{cell}" height="{cell}" rx="2.5" fill="{fill}"/>'
            )

        # Serpentine snake trajectory visiting every column cleanly
        if col_idx % 2 == 0:
            r_top = pad_y + 0 * step + cell / 2
            r_bot = pad_y + (len(days) - 1) * step + cell / 2
            path_pts.append((col_x + cell / 2, r_top))
            path_pts.append((col_x + cell / 2, r_bot))
        else:
            r_top = pad_y + 0 * step + cell / 2
            r_bot = pad_y + (len(days) - 1) * step + cell / 2
            path_pts.append((col_x + cell / 2, r_bot))
            path_pts.append((col_x + cell / 2, r_top))

    # Build closed smooth serpentine path for SMIL animateMotion
    motion_cmds = [f"M {path_pts[0][0]:.1f} {path_pts[0][1]:.1f}"]
    for px, py in path_pts[1:]:
        motion_cmds.append(f"L {px:.1f} {py:.1f}")
    motion_path = " ".join(motion_cmds)

    dur = 28.0
    offset = 10.5  # Start mid-grid so the animated neon snake & trail are immediately visible
    snake_segments = []
    # Body segments trailing behind head
    for idx, color in enumerate(reversed(snake_body)):
        seg_num = len(snake_body) - idx
        size = max(7.5, 11.8 - seg_num * 0.7)
        half = size / 2
        begin = f"-{offset - seg_num * 0.16:.2f}s"
        snake_segments.append(
            f'''    <rect x="-{half:.1f}" y="-{half:.1f}" width="{size:.1f}" height="{size:.1f}" rx="3" fill="{color}" opacity="{0.95 - seg_num * 0.09:.2f}">
      <animateMotion dur="{dur:.1f}s" begin="{begin}" repeatCount="indefinite" path="{motion_path}"/>
    </rect>'''
        )
    # Glowing snake head
    snake_segments.append(
        f'''    <g>
      <circle cx="0" cy="0" r="9" fill="{snake_head}" opacity="0.30"/>
      <rect x="-6.5" y="-6.5" width="13" height="13" rx="3.5" fill="{snake_head}"/>
      <animateMotion dur="{dur:.1f}s" begin="-{offset:.2f}s" repeatCount="indefinite" path="{motion_path}"/>
    </g>'''
    )

    total = cal["totalContributions"]
    return f'''<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Nurdiansyah Pratama Contribution Snake">
  <rect x="0.75" y="0.75" width="{width - 1.5}" height="{height - 1.5}" rx="12" fill="{bg}" stroke="{border}" stroke-width="1.5"/>
  <text x="34" y="21" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="11" fill="{lbl_color}">{total} contributions in the last year · live contribution snake</text>
  <g>
{chr(10).join(rects)}
  </g>
  <g>
{chr(10).join(snake_segments)}
  </g>
  <g transform="translate(736, 154)">
    <text x="0" y="9" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="10" fill="{lbl_color}">Less</text>
    <rect x="30" y="0" width="10" height="10" rx="2" fill="{levels[0]}"/>
    <rect x="44" y="0" width="10" height="10" rx="2" fill="{levels[1]}"/>
    <rect x="58" y="0" width="10" height="10" rx="2" fill="{levels[2]}"/>
    <rect x="72" y="0" width="10" height="10" rx="2" fill="{levels[3]}"/>
    <rect x="86" y="0" width="10" height="10" rx="2" fill="{levels[4]}"/>
    <text x="102" y="9" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="10" fill="{lbl_color}">More</text>
  </g>
</svg>
'''


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate GitHub Profile SVG cards.")
    parser.add_argument("--username", default=USERNAME)
    parser.add_argument("--input", help="Optional local GraphQL JSON file instead of live API.")
    parser.add_argument("--outdir", default="assets", help="Output directory for main cards.")
    parser.add_argument("--snake-dir", help="Optional output directory for snake SVGs.")
    args = parser.parse_args()

    if args.input:
        with open(args.input, "r", encoding="utf-8") as f:
            raw = json.load(f)
        user = raw["data"]["user"] if "data" in raw else raw
    else:
        user = fetch_github_data(args.username)

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    (outdir / "github-stats.svg").write_text(render_github_stats_svg(user), encoding="utf-8")
    (outdir / "top-languages.svg").write_text(render_top_languages_svg(user), encoding="utf-8")
    (outdir / "activity-graph.svg").write_text(render_activity_graph_svg(user), encoding="utf-8")
    print(f"Generated stats, top-languages, and activity-graph SVGs in {outdir}")

    if args.snake_dir:
        sdir = Path(args.snake_dir)
        sdir.mkdir(parents=True, exist_ok=True)
        (sdir / "github-contribution-grid-snake-dark.svg").write_text(
            render_snake_svg(user, dark=True), encoding="utf-8"
        )
        (sdir / "github-contribution-grid-snake.svg").write_text(
            render_snake_svg(user, dark=False), encoding="utf-8"
        )
        print(f"Generated contribution snake SVGs in {sdir}")


if __name__ == "__main__":
    main()
