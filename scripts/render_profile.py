"""Draw the profile README's two panels from live GitHub data.

  spectrum-*.svg  the last year of contributions, one bar per week
  mixer-*.svg     the ten largest languages across public repos, as EQ faders

Standard library only. Usage: GITHUB_TOKEN=... python scripts/render_profile.py <login> <outdir>
"""

import json
import math
import os
import sys
import urllib.request
from collections import Counter
from datetime import date
from html import escape
from pathlib import Path

QUERY = """
query($login: String!) {
  user(login: $login) {
    name
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      nodes { languages(first: 20, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } } }
    }
  }
}
"""

# Notebooks store their cell outputs, so their size says little about code written.
SKIP_LANGUAGES = {"Jupyter Notebook", "Dockerfile"}

THEMES = {
    "dark": dict(panel="#0b0b10", well="#040406", line="#23232c", text="#f0f0f4",
                 muted="#9a9aa6", accent="#e63462", knob="#d9d9e1", ok="#3fb950"),
    "light": dict(panel="#ffffff", well="#f5f5f8", line="#d9d9e0", text="#17171c",
                  muted="#62626e", accent="#d81f50", knob="#2a2a33", ok="#1a7f37"),
}

W = 880
PAD = 32
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"


def fetch(login, token):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"Bearer {token}", "User-Agent": "profile-readme"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if body.get("errors"):
        raise SystemExit(f"GitHub API error: {body['errors']}")
    return body["data"]["user"]


def text(x, y, value, size, fill, weight=400, anchor="start"):
    return (f'<text x="{x:g}" y="{y:g}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}">{escape(str(value))}</text>')


def svg(height, label, css, body, theme):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {height}" width="{W}" height="{height}" '
        f'role="img" aria-label="{escape(label)}" font-family="{SANS}">'
        f'<style>{css}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>'
        f'<rect x=".5" y=".5" width="{W - 1}" height="{height - 1}" rx="18" '
        f'fill="{theme["panel"]}" stroke="{theme["line"]}"/>'
        f'{"".join(body)}</svg>\n'
    )


def spectrum(user, theme):
    calendar = user["contributionsCollection"]["contributionCalendar"]
    weeks = [(date.fromisoformat(w["contributionDays"][0]["date"]),
              sum(d["contributionCount"] for d in w["contributionDays"])) for w in calendar["weeks"]]
    total = calendar["totalContributions"]
    peak_day, peak = max(weeks, key=lambda w: w[1])
    recent = sum(count for _, count in weeks[-4:])

    top, bottom, height = 128, 318, 400
    room = bottom - top - 22
    step = (W - 2 * PAD) / len(weeks)
    loop = 9  # seconds for one sweep across the year

    css = (
        ".b{transform-box:fill-box;transform-origin:bottom;"
        f"animation:rise .9s cubic-bezier(.2,.8,.2,1) backwards,play {loop}s ease-out infinite}}"
        "@keyframes rise{from{transform:scaleY(0)}}"
        "@keyframes play{0%{filter:brightness(1.55)}12%,100%{filter:brightness(1)}}"
        f".h{{animation:sweep {loop}s linear 1.4s infinite}}"
        f"@keyframes sweep{{from{{transform:translateX(0);opacity:.7}}to{{transform:translateX({W - 2 * PAD}px);opacity:.7}}}}"
    )

    body = [
        f'<circle cx="{PAD + 32}" cy="64" r="32" fill="{theme["accent"]}"/>',
        f'<path d="M{PAD + 32} 48v15M{PAD + 22.5} 55.5a13 13 0 1 0 19 0" fill="none" '
        'stroke="#fff" stroke-width="3.6" stroke-linecap="round"/>',
        text(PAD + 84, 62, user["name"], 38, theme["text"], 700),
        text(PAD + 85, 92, "Backend developer. Open source after hours.", 18, theme["muted"]),
        text(W - PAD, 62, f"{total:,}", 38, theme["accent"], 700, "end"),
        text(W - PAD, 92, "contributions in a year", 18, theme["muted"], anchor="end"),
        f'<rect x="1" y="{top}" width="{W - 2}" height="{bottom - top}" fill="{theme["well"]}"/>',
        f'<path d="M1 {top}H{W - 1}M1 {bottom}H{W - 1}" stroke="{theme["line"]}"/>',
    ]
    month, last_label = None, -99
    for i, (day, count) in enumerate(weeks):
        # Square root keeps quiet weeks visible next to the peak.
        level = math.sqrt(count / peak) if peak else 0
        h = max(3, level * room)
        x = PAD + i * step
        body.append(
            f'<rect class="b" x="{x:.1f}" y="{bottom - h:.1f}" width="{step - 4:.1f}" height="{h:.1f}" rx="2" '
            f'fill="{theme["accent"]}" fill-opacity="{0.35 + 0.65 * level:.2f}" '
            f'style="animation-delay:{i * 0.015:.2f}s,{1.4 + loop * i / len(weeks):.2f}s"/>'
        )
        if day.month != month:
            if month is not None and i - last_label >= 4 and i < len(weeks) - 1:
                body.append(text(x, bottom + 26, day.strftime("%b"), 15, theme["muted"]))
                last_label = i
            month = day.month
    body += [
        f'<rect class="h" x="{PAD - 2}" y="{top + 1}" width="1.5" height="{bottom - top - 2}" '
        f'fill="{theme["text"]}" opacity="0"/>',
        f'<path d="M1 {bottom + 40}H{W - 1}" stroke="{theme["line"]}"/>',
        f'<circle cx="{PAD + 6}" cy="{height - 21}" r="5" fill="{theme["ok"] if recent else theme["muted"]}"/>',
        text(PAD + 20, height - 15, f"{recent} in the last 4 weeks", 16, theme["text"], 600),
        text(W - PAD, height - 15, f"Loudest week: {peak}, {peak_day.strftime('%b %Y')}", 16,
             theme["muted"], anchor="end"),
    ]
    label = (f"{user['name']}. {total:,} contributions in the last year, drawn as an audio spectrum "
             f"with one bar per week. Busiest week: {peak} in {peak_day.strftime('%B %Y')}.")
    return svg(height, label, css, body, theme)


def human(size):
    return f"{size / 1e6:.1f} MB" if size >= 1e6 else f"{size / 1e3:.0f} KB"


def mixer(user, theme):
    sizes = Counter()
    for repo in user["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            if edge["node"]["name"] not in SKIP_LANGUAGES:
                sizes[edge["node"]["name"]] += edge["size"]
    bands = sizes.most_common(10)

    height, top, travel = 300, 62, 170
    step = (W - 2 * PAD) / max(len(bands), 1)
    css = (
        ".k{animation:slide 1s cubic-bezier(.2,.8,.2,1) backwards}"
        "@keyframes slide{from{transform:translateY(var(--d))}}"
        ".f{transform-box:fill-box;transform-origin:bottom;animation:fill 1s cubic-bezier(.2,.8,.2,1) backwards}"
        "@keyframes fill{from{transform:scaleY(0)}}"
    )
    body = []
    for i, (name, size) in enumerate(bands):
        # Log scale from 10 KB to 10 MB, the way an EQ spaces its bands.
        level = min(1, max(0.04, (math.log10(size) - 4) / 3))
        x = PAD + (i + 0.5) * step
        y = top + travel * (1 - level)
        delay = f"animation-delay:{i * 0.06:.2f}s"
        body += [
            text(x, 40, human(size), 16, theme["text"], 600, "middle"),
            f'<rect x="{x - 15:.1f}" y="{top - 8}" width="30" height="{travel + 16}" rx="15" '
            f'fill="{theme["well"]}" stroke="{theme["line"]}"/>',
            f'<rect class="f" x="{x - 3:.1f}" y="{y:.1f}" width="6" height="{top + travel - y:.1f}" rx="3" '
            f'fill="{theme["accent"]}" style="{delay}"/>',
            f'<rect class="k" x="{x - 13:.1f}" y="{y - 6:.1f}" width="26" height="12" rx="3" '
            f'fill="{theme["knob"]}" style="--d:{top + travel - y:.1f}px;{delay}"/>',
            text(x, 270, name, 16, theme["muted"], anchor="middle"),
        ]
    label = "Languages across my public repos: " + ", ".join(f"{n} {human(s)}" for n, s in bands) + "."
    return svg(height, label, css, body, theme)


def main():
    login, out = sys.argv[1], Path(sys.argv[2])
    user = fetch(login, os.environ["GITHUB_TOKEN"])
    out.mkdir(parents=True, exist_ok=True)
    for name, theme in THEMES.items():
        (out / f"spectrum-{name}.svg").write_text(spectrum(user, theme), encoding="utf-8")
        (out / f"mixer-{name}.svg").write_text(mixer(user, theme), encoding="utf-8")


if __name__ == "__main__":
    main()
