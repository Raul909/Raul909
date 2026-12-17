"""Build the cards shown on the profile README. Standard library only.

Draws three cards from the GitHub API (stats, languages, activity) and saves a
copy of the third-party ones, so the README only loads images from this repo.
If a third-party service is down, the last copy that worked is kept.

Usage: GITHUB_TOKEN=... python3 scripts/render_profile.py <login> <outdir>
"""

import json
import os
import sys
import urllib.request
from collections import Counter
from datetime import date
from html import escape
from pathlib import Path

LEETCODE_USER = "Raul5756"

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
    pullRequests(states: MERGED) { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 20, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name color } } }
        releases(first: 50) { nodes { releaseAssets(first: 30) { nodes { downloadCount } } } }
      }
    }
  }
}
"""

SUMMARY = "https://github-profile-summary-cards.vercel.app/api/cards"
SNAPSHOTS = {
    "streak": "https://streak-stats.demolab.com?user={login}&theme=tokyonight&hide_border=true"
              "&date_format=M%20j%5B%2C%20Y%5D&card_width=495",
    "trophies": "https://github-profile-trophy-nu.vercel.app/?username={login}&theme=tokyonight&no-frame=true"
                "&no-bg=false&column=6&margin-w=10&margin-h=10&rank=SECRET,SSS,SS,S,AAA,AA,A",
    "productive-time": SUMMARY + "/productive-time?username={login}&theme=tokyonight&utcOffset=5.5",
    "repos-per-language": SUMMARY + "/repos-per-language?username={login}&theme=tokyonight",
    "most-commit-language": SUMMARY + "/most-commit-language?username={login}&theme=tokyonight",
    "profile-details": SUMMARY + "/profile-details?username={login}&theme=tokyonight",
    "leetcode": f"https://leetcard.jacoblin.cool/{LEETCODE_USER}?theme=dark&font=Fira%20Code&ext=heatmap&border=0",
}

# Tokyo Night
BG, TITLE, ICON, TEXT, MUTED, GRID = "#1a1b27", "#70a5fd", "#bf91f3", "#38bdae", "#a9b1d6", "#2a2c3f"
FONT = "'Segoe UI',Ubuntu,-apple-system,'Helvetica Neue',Arial,sans-serif"

# Notebooks store their cell outputs, so their size says little about code written.
SKIP_LANGUAGES = {"Jupyter Notebook"}

# Octicons, MIT License, GitHub Inc.
ICONS = {
    "star": "M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279l-3.046 2.97.719 4.192a.751.751 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25Zm0 2.445L6.615 5.5a.75.75 0 0 1-.564.41l-3.097.45 2.24 2.184a.75.75 0 0 1 .216.664l-.528 3.084 2.769-1.456a.75.75 0 0 1 .698 0l2.77 1.456-.53-3.084a.75.75 0 0 1 .216-.664l2.24-2.183-3.096-.45a.75.75 0 0 1-.564-.41L8 2.694Z",
    "git-merge": "M5.45 5.154A4.25 4.25 0 0 0 9.25 7.5h1.378a2.251 2.251 0 1 1 0 1.5H9.25A5.734 5.734 0 0 1 5 7.123v3.505a2.25 2.25 0 1 1-1.5 0V5.372a2.25 2.25 0 1 1 1.95-.218ZM4.25 13.5a.75.75 0 1 0 0-1.5.75.75 0 0 0 0 1.5Zm8.5-4.5a.75.75 0 1 0 0-1.5.75.75 0 0 0 0 1.5ZM5 3.25a.75.75 0 1 0 0 .005V3.25Z",
    "git-commit": "M11.93 8.5a4.002 4.002 0 0 1-7.86 0H.75a.75.75 0 0 1 0-1.5h3.32a4.002 4.002 0 0 1 7.86 0h3.32a.75.75 0 0 1 0 1.5Zm-1.43-.75a2.5 2.5 0 1 0-5 0 2.5 2.5 0 0 0 5 0Z",
    "download": "M2.75 14A1.75 1.75 0 0 1 1 12.25v-2.5a.75.75 0 0 1 1.5 0v2.5c0 .138.112.25.25.25h10.5a.25.25 0 0 0 .25-.25v-2.5a.75.75 0 0 1 1.5 0v2.5A1.75 1.75 0 0 1 13.25 14Z M7.25 7.689V2a.75.75 0 0 1 1.5 0v5.689l1.97-1.969a.749.749 0 1 1 1.06 1.06l-3.25 3.25a.749.749 0 0 1-1.06 0L4.22 6.78a.749.749 0 1 1 1.06-1.06l1.97 1.969Z",
    "repo": "M2 2.5A2.5 2.5 0 0 1 4.5 0h8.75a.75.75 0 0 1 .75.75v12.5a.75.75 0 0 1-.75.75h-2.5a.75.75 0 0 1 0-1.5h1.75v-2h-8a1 1 0 0 0-.714 1.7.75.75 0 1 1-1.072 1.05A2.495 2.495 0 0 1 2 11.5Zm10.5-1h-8a1 1 0 0 0-1 1v6.708A2.486 2.486 0 0 1 4.5 9h8ZM5 12.25a.25.25 0 0 1 .25-.25h3.5a.25.25 0 0 1 .25.25v3.25a.25.25 0 0 1-.4.2l-1.45-1.087a.249.249 0 0 0-.3 0L5.4 15.7a.25.25 0 0 1-.4-.2Z",
}


def get(url, data=None, headers=None):
    request = urllib.request.Request(url, data=data, headers={"User-Agent": "profile-readme", **(headers or {})})
    with urllib.request.urlopen(request, timeout=40) as response:
        return response.read()


def fetch(login, token):
    payload = json.dumps({"query": QUERY, "variables": {"login": login}}).encode()
    body = json.loads(get("https://api.github.com/graphql", payload, {"Authorization": f"Bearer {token}"}))
    if body.get("errors"):
        raise SystemExit(f"GitHub API error: {body['errors']}")
    return body["data"]["user"]


def text(x, y, value, size, fill, weight=400, anchor="start", extra=""):
    return (f'<text x="{x:g}" y="{y:g}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
            f'text-anchor="{anchor}"{extra}>{escape(str(value))}</text>')


def card(width, height, label, body, css=""):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        f'role="img" aria-label="{escape(label)}" font-family="{escape(FONT)}"><style>'
        f'.in{{animation:in .6s ease-out backwards}}@keyframes in{{from{{opacity:0;transform:translateY(6px)}}}}{css}'
        "@media (prefers-reduced-motion:reduce){*{animation:none!important}}</style>"
        f'<rect width="{width}" height="{height}" rx="6" fill="{BG}"/>{"".join(body)}</svg>\n'
    )


def stats_card(user):
    repos = user["repositories"]
    contributions = user["contributionsCollection"]
    total = contributions["contributionCalendar"]["totalContributions"]
    downloads = sum(a["downloadCount"] for r in repos["nodes"]
                    for rel in r["releases"]["nodes"] for a in rel["releaseAssets"]["nodes"])
    rows = [
        ("star", "Total Stars", sum(r["stargazerCount"] for r in repos["nodes"])),
        ("git-commit", "Commits (last year)", contributions["totalCommitContributions"]),
        ("git-merge", "Merged Pull Requests", user["pullRequests"]["totalCount"]),
        ("download", "App Downloads", downloads),
        ("repo", "Public Repos", repos["totalCount"]),
    ]
    body = [text(25, 38, "GitHub Statistics", 18, TITLE, 600)]
    for i, (icon, label, value) in enumerate(rows):
        y = 72 + i * 25
        body.append(f'<g class="in" style="animation-delay:{0.15 * (i + 1):.2f}s">'
                    f'<path transform="translate(25 {y - 13})" fill="{ICON}" d="{ICONS[icon]}"/>'
                    + text(50, y, f"{label}:", 14, TEXT, 600) + text(220, y, f"{value:,}", 14, TEXT, 700) + "</g>")
    body += [
        f'<circle cx="395" cy="104" r="52" fill="none" stroke="{TITLE}" stroke-opacity=".2" stroke-width="6"/>',
        f'<circle class="ring" cx="395" cy="104" r="52" fill="none" stroke="{TITLE}" stroke-width="6" '
        'stroke-linecap="round" pathLength="100" stroke-dasharray="100"/>',
        text(395, 108, f"{total:,}", 24, ICON, 700, "middle"),
        text(395, 126, "last 12 months", 11, TEXT, 400, "middle"),
        text(395, 182, "Contributions", 13, TITLE, 600, "middle"),
    ]
    css = ".ring{transform:rotate(-90deg);transform-origin:395px 104px;animation:ring 1.2s ease-out backwards}" \
          "@keyframes ring{from{stroke-dashoffset:100}}"
    label = f"GitHub statistics. Contributions in the last 12 months: {total:,}. " + ". ".join(f"{n}: {v:,}" for _, n, v in rows)
    return card(495, 195, label, body, css)


def languages_card(user):
    sizes, colors = Counter(), {}
    for repo in user["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            if name not in SKIP_LANGUAGES:
                sizes[name] += edge["size"]
                colors[name] = edge["node"]["color"] or MUTED
    top = sizes.most_common(10)
    total = sum(size for _, size in top) or 1
    width, left = 600, 25
    bar = width - 2 * left
    body = [text(left, 38, "Most Used Languages", 18, TITLE, 600),
            f'<clipPath id="bar"><rect class="bar" x="{left}" y="56" width="{bar}" height="10" rx="5"/></clipPath>',
            '<g clip-path="url(#bar)">']
    x = left
    for name, size in top:
        w = bar * size / total
        body.append(f'<rect x="{x:.2f}" y="56" width="{w + 0.5:.2f}" height="10" fill="{colors[name]}"/>')
        x += w
    body.append("</g>")
    for i, (name, size) in enumerate(top):
        cx, cy = left + (i % 2) * (bar / 2), 96 + (i // 2) * 24
        body.append(f'<g class="in" style="animation-delay:{0.08 * i:.2f}s">'
                    f'<circle cx="{cx + 6:g}" cy="{cy - 4.5:g}" r="5.5" fill="{colors[name]}"/>'
                    + text(cx + 20, cy, f"{name}  {100 * size / total:.1f}%", 14, TEXT) + "</g>")
    css = f".bar{{transform-origin:{left}px 0;animation:bar 1s ease-out backwards}}@keyframes bar{{from{{transform:scaleX(0)}}}}"
    label = "Most used languages: " + ", ".join(f"{n} {100 * s / total:.1f}%" for n, s in top)
    return card(width, 78 + 24 * ((len(top) + 1) // 2) + 12, label, body, css)


def activity_card(user):
    weeks = [(date.fromisoformat(w["contributionDays"][0]["date"]),
              sum(d["contributionCount"] for d in w["contributionDays"]))
             for w in user["contributionsCollection"]["contributionCalendar"]["weeks"]]
    width, height, left, right, top, bottom = 1000, 320, 64, 30, 72, 262
    peak = max(count for _, count in weeks) or 1
    unit = next(u for u in (5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 5000) if peak / u <= 5)
    limit = unit * -(-peak // unit)
    points = [(left + i * (width - left - right) / (len(weeks) - 1), bottom - (bottom - top) * count / limit)
              for i, (_, count) in enumerate(weeks)]
    line = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points)
    body = [text(width / 2, 38, "Contribution Activity Graph", 20, TITLE, 600, "middle"),
            f'<defs><linearGradient id="fill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{ICON}" '
            f'stop-opacity=".55"/><stop offset="1" stop-color="{ICON}" stop-opacity=".04"/></linearGradient></defs>']
    for value in range(0, limit + 1, unit):
        y = bottom - (bottom - top) * value / limit
        body += [f'<path d="M{left} {y:.1f}H{width - right}" stroke="{GRID}"/>',
                 text(left - 10, y + 4, value, 12, MUTED, anchor="end")]
    month, last = weeks[0][0].month, -9
    for i, (day, _) in enumerate(weeks):
        if day.month != month:
            month = day.month
            if i - last >= 3:
                body.append(text(points[i][0], bottom + 22, day.strftime("%b"), 13, MUTED, anchor="middle"))
                last = i
    body += [f'<path class="in" d="{line}L{points[-1][0]:.1f} {bottom}L{left} {bottom}Z" fill="url(#fill)"/>',
             f'<path class="line" d="{line}" fill="none" stroke="{ICON}" stroke-width="2.5" '
             'stroke-linejoin="round" pathLength="100" stroke-dasharray="100"/>']
    body += [f'<circle class="in" cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{TITLE}"/>' for x, y in points]
    body.append(text(width / 2, height - 10, "Contributions per week, last 12 months", 13, TEXT, anchor="middle"))
    css = ".line{animation:draw 2s ease-out backwards}@keyframes draw{from{stroke-dashoffset:100}}"
    return card(width, height, f"Contributions per week over the last 12 months. Busiest week: {peak}.", body, css)


def snapshot(name, url, login, out):
    """Save a third-party card, falling back to the copy published last time."""
    published = f"https://raw.githubusercontent.com/{login}/{login}/output/{name}.svg"
    for source in (url.format(login=login), published):
        try:
            content = get(source)
            if b"<svg" in content[:2000]:
                (out / f"{name}.svg").write_bytes(content)
                print(f"{name}: {'fresh' if source != published else 'kept the last copy'}")
                return
        except OSError as error:
            print(f"{name}: {error}")
    print(f"::warning::No image available for {name}")


def main():
    login, out = sys.argv[1], Path(sys.argv[2])
    user = fetch(login, os.environ["GITHUB_TOKEN"])
    out.mkdir(parents=True, exist_ok=True)
    (out / "stats.svg").write_text(stats_card(user), encoding="utf-8")
    (out / "languages.svg").write_text(languages_card(user), encoding="utf-8")
    (out / "activity.svg").write_text(activity_card(user), encoding="utf-8")
    for name, url in SNAPSHOTS.items():
        snapshot(name, url, login, out)


if __name__ == "__main__":
    main()
