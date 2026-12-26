"""Draws the profile's SVGs from live GitHub data and refreshes the repo list in README.md."""
import base64
import json
import math
import os
import random
import re
import urllib.request
from datetime import date
from html import escape
from pathlib import Path

USER = "0xaExe"
MAX_REPOS = 7
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
WIDTH = 846

BG, PANEL, LINE = "#0d1117", "#131a1f", "#2b3d35"
GREEN, MID, RED = "#7fc79a", "#3f7a58", "#c9736e"
TEXT, DIM, WHITE, BLUE, AMBER = "#c3cad1", "#87919b", "#e2e7ec", "#86b3d9", "#d3b27a"

# Used when a repo has no description on GitHub.
DESCRIPTIONS = {
    "claude-pentest-agent": "Turns Claude Code into a scope-gated pentest operator: 54 subagents and a findings database.",
    "Dorki": "Old-school Google dorking from the terminal.",
    "dumpi": "Checks leaked Google Maps API keys against multiple endpoints.",
    "crazycurl": "Pulls and sorts files from URL lists, even buried in noisy lines.",
    "silabs-poc": "Proof of concept.",
}

TOOLS = {
    "pentest": ["burp suite", "metasploit", "wireshark"],
    "systems": ["kali", "parrot os", "linux"],
    "languages": ["python", "go", "bash", "javascript"],
    "workflow": ["docker", "git"],
}

# Rows of the profile card; None draws an empty line.
CARD = [
    ("OS", "Windows, Kali, Parrot OS"),
    ("Uptime", "{uptime}"),
    ("Host", "Egypt Info Center"),
    ("Kernel", "Penetration Tester"),
    ("Education", "Helwan University, Faculty of Science"),
    None,
    ("Focus.Security", "Web & API, Active Directory"),
    ("Focus.AI", "Agents for authorized testing"),
    ("Focus.Learning", "OffSec OSAI"),
    None,
    ("Languages.Programming", "Python, Go, Bash, JavaScript"),
    ("Languages.Real", "Arabic, English"),
    ("Hobbies", "CTFs"),
]
CONTACT = [
    ("LinkedIn", "abdalla-mohamed-81b1b9349"),
    ("X", "@0xaExe"),
    ("TryHackMe", "abdallamoe30"),
]
# Left out of the line count: this repo is mostly generated, the other builds on 0xSteph/pentest-ai-agents.
NOT_MY_LINES = {USER, "claude-pentest-agent"}

QUERY = """
query($login: String!) {
  user(login: $login) {
    id createdAt
    followers { totalCount }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date weekday contributionCount } }
      }
    }
    repositories(first: 50, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC,
                 orderBy: {field: PUSHED_AT, direction: DESC}) {
      nodes {
        name description url stargazerCount
        primaryLanguage { name }
        defaultBranchRef { target { ... on Commit { history(first: 10) {
          totalCount
          nodes { abbreviatedOid messageHeadline committedDate }
        } } } }
      }
    }
  }
}
"""


LINES_QUERY = """
query($login: String!, $repo: String!, $author: ID!, $after: String) {
  repository(owner: $login, name: $repo) {
    defaultBranchRef { target { ... on Commit { history(first: 100, after: $after, author: {id: $author}) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes { additions deletions parents { totalCount } }
    } } } }
  }
}
"""


def graphql(token, query, **variables):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": {"login": USER, **variables}}).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if "errors" in body:
        raise SystemExit(f"GitHub API error: {body['errors']}")
    return body["data"]


def fetch(token):
    user = graphql(token, QUERY)["user"]
    repos = user["repositories"]["nodes"]
    commits = added = deleted = 0
    for repo in repos:
        after, more = None, bool(repo["defaultBranchRef"])
        while more:
            data = graphql(token, LINES_QUERY, repo=repo["name"], author=user["id"], after=after)
            page = data["repository"]["defaultBranchRef"]["target"]["history"]
            commits += 0 if after else page["totalCount"]
            if repo["name"] in NOT_MY_LINES:
                break
            own = [c for c in page["nodes"] if c["parents"]["totalCount"] < 2]  # a merge repeats its branch's lines
            added += sum(c["additions"] for c in own)
            deleted += sum(c["deletions"] for c in own)
            after, more = page["pageInfo"]["endCursor"], page["pageInfo"]["hasNextPage"]
    user["stats"] = {
        "uptime": uptime(date.fromisoformat(user["createdAt"][:10]), date.today()),
        "repos": len(repos),
        "stars": sum(repo["stargazerCount"] for repo in repos),
        "followers": user["followers"]["totalCount"],
        "commits": commits,
        "added": added,
        "deleted": deleted,
    }
    return user


def uptime(start, today):
    months = (today.year - start.year) * 12 + today.month - start.month - (today.day < start.day)
    years, months = divmod(months, 12)
    parts = [f"{n} {unit}{'' if n == 1 else 's'}" for n, unit in ((years, "year"), (months, "month")) if n]
    return f"{', '.join(parts) or 'less than a month'} on GitHub"


def font_face(family, filename):
    data = base64.b64encode((ROOT / "scripts/fonts" / filename).read_bytes()).decode()
    return f"@font-face{{font-family:{family};src:url(data:font/woff2;base64,{data})}}"


STYLE = (
    font_face("VT", "vt323.woff2")
    + font_face("STM", "share-tech-mono.woff2")
    + f"""
text{{font-family:STM,ui-monospace,Menlo,Consolas,monospace;font-size:14px;fill:{TEXT}}}
.vt{{font-family:VT,STM,monospace}}
.dim{{fill:{DIM}}} .hot{{fill:{GREEN}}} .red{{fill:{RED}}}
.cmd{{fill:{WHITE}}} .name{{fill:{BLUE}}} .num{{fill:{AMBER}}}
.led{{animation:blink 1.6s steps(2) infinite}}
.cur{{animation:blink 1.1s steps(2) infinite}}
.in{{animation:show .01s both}}
.up{{transform-box:fill-box;transform-origin:50% 100%;animation:grow .9s cubic-bezier(.2,.8,.2,1) both}}
@keyframes blink{{50%{{opacity:.15}}}}
@keyframes show{{from{{opacity:0}}}}
@keyframes grow{{from{{transform:scaleY(0)}}}}
@keyframes rain{{from{{transform:translateY(-260px)}}to{{transform:translateY(460px)}}}}
"""
)


def window(width, height, command, body, css=""):
    """Wraps content in a terminal window with a shell prompt and CRT scanlines."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">
<style>{STYLE}{css}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>
<defs>
<pattern id="crt" width="4" height="3" patternUnits="userSpaceOnUse"><path d="M0 .5H4" stroke="#000" stroke-opacity=".38"/></pattern>
<filter id="glow" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="7"/></filter>
<clipPath id="win"><rect width="{width}" height="{height}" rx="6"/></clipPath>
</defs>
<g clip-path="url(#win)">
<rect width="{width}" height="{height}" fill="{BG}"/>
{body}
<rect width="{width}" height="32" fill="{PANEL}"/><path d="M0 32.5H{width}" stroke="{LINE}"/>
<text x="14" y="21"><tspan class="red">root@{USER}</tspan><tspan class="dim">:~#</tspan> <tspan class="cmd">{escape(command)}</tspan></text>
<rect width="{width}" height="{height}" fill="url(#crt)"/>
</g>
<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="6" fill="none" stroke="{LINE}"/>
</svg>
"""


def points(*pairs):
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in pairs)


def prism(x, y, u, v, height, top, left, right):
    """A 3D block. (x, y) is the back corner of its base; u and v are its base edges."""
    a, b = (x + v[0], y + v[1]), (x + u[0] + v[0], y + u[1] + v[1])
    c, d = (x + u[0], y + u[1]), (x, y)
    up = lambda p: (p[0], p[1] - height)
    return (
        f'<polygon points="{points(a, b, up(b), up(a))}" fill="{left}"/>'
        f'<polygon points="{points(b, c, up(c), up(b))}" fill="{right}"/>'
        f'<polygon points="{points(up(a), up(b), up(c), up(d))}" fill="{top}"/>'
    )


def dotted(label, value, columns):
    """`Label: ........ value`, padded to a fixed number of characters. Value is a list of (class, text)."""
    dots = columns - len(label) - 3 - sum(len(text) for _, text in value)
    spans = "".join(f'<tspan class="{css}">{escape(text)}</tspan>' for css, text in value)
    return f'<tspan class="num">{escape(label)}</tspan>:<tspan class="faint"> {"." * dots} </tspan>{spans}'


def card_svg(stats):
    columns, x, step = 62, 358, 19
    plain = lambda label, value, width=columns: dotted(label, [("name", str(value))], width)
    pair = lambda left, right: f'{plain(*left, 34)}<tspan class="faint"> | </tspan>{plain(*right, columns - 37)}'
    number = lambda key: f"{stats[key]:,}"

    rows = [(f"abdalla@{USER}",)]  # a tuple is a section title
    rows += [plain(row[0], row[1].format(**stats)) if row else "" for row in CARD]
    rows += ["", ("Contact",)] + [plain(*row) for row in CONTACT]
    rows += [
        "",
        ("GitHub Stats",),
        pair(("Repos", number("repos")), ("Stars", number("stars"))),
        pair(("Commits", number("commits")), ("Followers", number("followers"))),
        dotted("Lines of Code", [
            ("name", f"{stats['added'] - stats['deleted']:,}"), ("dim", " ( "), ("hot", f"{number('added')}++"),
            ("dim", ", "), ("red", f"{number('deleted')}--"), ("dim", " )"),
        ], columns),
    ]
    height = 62 + len(rows) * step
    info = []
    for i, row in enumerate(rows):
        y = 62 + i * step
        if isinstance(row, tuple):
            start = x + (len(row[0]) + 1) * 7.56
            info.append(f'<text class="cmd" x="{x}" y="{y}">{row[0]}</text><path d="M{start:.0f} {y - 4.5}H{WIDTH - 20}" stroke="#4a555e"/>')
        elif row:
            info.append(f'<text xml:space="preserve" x="{x}" y="{y}">{row}</text>')

    art = (ROOT / "scripts/portrait.txt").read_text().splitlines()
    top = 32 + (height - 32 - len(art) * 7) / 2 + 6
    portrait = "".join(
        f'<text xml:space="preserve" class="art in" x="22" y="{top + i * 7:.1f}" style="animation-delay:{i * 0.03:.2f}s">{escape(line)}</text>'
        for i, line in enumerate(art) if line.strip()
    )
    css = f".art{{font-size:7px;fill:{WHITE};stroke:{WHITE};stroke-width:.25}} .faint{{fill:#4a555e}}"
    return window(WIDTH, height, "neofetch", portrait + "".join(info), css)


def rain(rng):
    glyphs = "01<>/\\{}[]$#&%=+*;:xXaAeEfF"
    columns = []
    for x in range(12, WIDTH, 27):
        spans = "".join(
            f'<tspan x="{x}" dy="15" opacity="{(i + 1) / 14:.2f}">{escape(rng.choice(glyphs))}</tspan>' for i in range(14)
        )
        duration = rng.uniform(6, 13)
        columns.append(
            f'<text class="hot" style="animation:rain {duration:.1f}s linear -{rng.uniform(0, duration):.1f}s infinite">{spans}</text>'
        )
    return f'<g opacity=".16">{"".join(columns)}</g>'


def longest_streak(days):
    best = run = 0
    for day in days:
        run = run + 1 if day["contributionCount"] else 0
        best = max(best, run)
    return best


def activity_svg(calendar):
    week, day_edge = (13.6, 3.5), (-9.2, 6.6)
    tile = lambda edge: (edge[0] * 0.84, edge[1] * 0.84)
    origin = (84, 156)
    weeks = calendar["weeks"]
    days = [day for w in weeks for day in w["contributionDays"]]
    peak = max(days, key=lambda day: day["contributionCount"])
    active = sum(1 for day in days if day["contributionCount"])

    floor, towers, months, seen = [], [], [], None
    for i, w in enumerate(weeks):
        for day in w["contributionDays"]:
            x = origin[0] + i * week[0] + day["weekday"] * day_edge[0]
            y = origin[1] + i * week[1] + day["weekday"] * day_edge[1]
            count = day["contributionCount"]
            if not count:
                floor.append(prism(x, y, tile(week), tile(day_edge), 2.5, "#1c3027", "#14221c", "#111c17"))
                continue
            height = 20 + 105 * math.sqrt(count / peak["contributionCount"])
            block = prism(x, y, tile(week), tile(day_edge), height, "#b3d9c1", MID, "#2a523b")
            cx = x + (tile(week)[0] + tile(day_edge)[0]) / 2
            towers.append(
                f'<ellipse cx="{cx:.1f}" cy="{y + 5:.1f}" rx="17" ry="9" fill="{GREEN}" opacity=".2" filter="url(#glow)"/>'
                f'<g class="up" style="animation-delay:{0.3 + i * 0.02:.2f}s">{block}</g>'
                f'<text class="vt num in" x="{cx:.1f}" y="{y - height - 5:.1f}" text-anchor="middle" '
                f'style="font-size:18px;animation-delay:{1.2 + i * 0.02:.2f}s">{count}</text>'
            )
        month = w["contributionDays"][0]["date"][5:7]
        if month != seen and i < len(weeks) - 1:
            if seen:
                name = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()[int(month) - 1]
                x = origin[0] + i * week[0] + 7.6 * day_edge[0]
                y = origin[1] + i * week[1] + 7.6 * day_edge[1] + 12
                months.append(f'<text class="dim" x="{x:.1f}" y="{y:.1f}" style="font-size:12px">{name}</text>')
            seen = month

    v = (day_edge[0] * 7, day_edge[1] * 7)
    ox, oy = origin
    scan = (
        f'<g class="scan"><polygon points="{points((ox, oy), (ox + v[0], oy + v[1]), (ox + v[0], oy + v[1] - 62), (ox, oy - 62))}" '
        f'fill="{GREEN}" opacity=".13"/><path d="M{ox} {oy}l{v[0]:.1f} {v[1]:.1f}" stroke="{GREEN}" stroke-width="2"/></g>'
    )
    span = len(weeks)
    css = (
        ".scan{animation:scan 7s linear infinite}"
        f"@keyframes scan{{to{{transform:translate({span * week[0]:.0f}px,{span * week[1]:.0f}px)}}}}"
    )
    stats = [
        (calendar["totalContributions"], "contributions, last year"),
        (active, "active days"),
        (longest_streak(days), "longest streak, days"),
    ]
    readout = "".join(
        f'<text class="vt num" x="{24 + i * 215}" y="398" style="font-size:44px">{value}</text>'
        f'<text class="dim" x="{24 + i * 215}" y="418" style="font-size:13px">{label}</text>'
        for i, (value, label) in enumerate(stats)
    )
    body = rain(random.Random(USER)) + "".join(floor) + "".join(months) + scan + "".join(towers) + readout
    return window(WIDTH, 436, "./activity --3d --last-year", body, css)


def rack(x, y, units):
    """An isometric server rack: one unit per doubling of the commit count."""
    u, v, height = (46, 15), (-34, 17), 13
    parts = [f'<ellipse cx="{x + 6}" cy="{y + 18}" rx="50" ry="20" fill="{GREEN}" opacity=".1" filter="url(#glow)"/>']
    for i in range(units):
        base = y - i * (height + 3)
        parts.append(prism(x, base, u, v, height, "#3a664d", "#1b2d24", "#15231c"))
        front = (x + v[0], base + v[1])
        slope = u[1] / u[0]
        for led in range(3):
            lx = front[0] + 7 + led * 8
            ly = front[1] + (lx - front[0]) * slope - height / 2
            parts.append(
                f'<circle class="led" cx="{lx:.1f}" cy="{ly:.1f}" r="1.9" fill="{GREEN}" style="animation-delay:-{(i * 5 + led * 3) % 16 / 10}s"/>'
            )
        parts.append(f'<path d="M{front[0] + 33} {front[1] + 33 * slope - 6.5:.1f}l38 {38 * slope:.1f}" stroke="{MID}" stroke-width="2"/>')
    return "".join(parts)


def clip(text, limit):
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def wrap(text, limit, lines):
    rows = [""]
    for word in text.split():
        if len(rows[-1]) + len(word) + 1 > limit and rows[-1]:
            rows.append("")
        rows[-1] = f"{rows[-1]} {word}".strip()
    return rows if len(rows) <= lines else rows[: lines - 1] + [clip(" ".join(rows[lines - 1 :]), limit)]


def history(repo):
    branch = repo["defaultBranchRef"]
    if not branch:
        return {"totalCount": 0, "nodes": []}
    commits = branch["target"]["history"]
    own = [c for c in commits["nodes"] if not c["messageHeadline"].startswith("Merge ")]
    return {"totalCount": commits["totalCount"], "nodes": own}


def description(repo):
    return repo["description"] or DESCRIPTIONS.get(repo["name"], "No description yet.")


def repo_svg(repo, wide):
    width = WIDTH if wide else 415
    commits = history(repo)
    units = min(6, 1 + int(math.log2(commits["totalCount"] + 1)))
    facts = [f"{commits['totalCount']} commits"]
    if repo["primaryLanguage"]:
        facts.insert(0, repo["primaryLanguage"]["name"])
    if repo["stargazerCount"]:
        facts.append(f"{repo['stargazerCount']} stars")

    x = 128
    body = [rack(54, 133, units), f'<text class="vt name" x="{x}" y="70" style="font-size:29px">{escape(clip(repo["name"], 24))}</text>']
    for i, row in enumerate(wrap(description(repo), 35, 3)):
        body.append(f'<text x="{x}" y="{94 + i * 18}">{escape(row)}</text>')
    body.append(f'<text class="dim" x="{x}" y="163" style="font-size:13px">{escape("  |  ".join(facts))}</text>')
    if wide:
        body.append(f'<path d="M424.5 50V166" stroke="{LINE}"/><text class="dim" x="444" y="66" style="font-size:13px">git log --oneline</text>')
        for i, commit in enumerate(commits["nodes"][:4]):
            body.append(
                f'<text x="444" y="{92 + i * 23}" style="font-size:13px"><tspan class="num">{commit["abbreviatedOid"][:7]}</tspan> '
                f'{escape(clip(commit["messageHeadline"], 44))}</text>'
            )
    return window(width, 180, f"cd {clip(repo['name'], 30)}", "".join(body))


def log_svg(repos):
    commits = sorted(
        ((c["committedDate"], repo["name"], c["messageHeadline"]) for repo in repos for c in history(repo)["nodes"]),
        reverse=True,
    )[:8]
    rows = [
        f'<g class="in" style="animation-delay:{0.4 + i * 0.35:.2f}s"><text x="20" y="{62 + i * 25}"><tspan class="dim">{date[:10]}</tspan>'
        f'<tspan class="name" x="112">[{escape(clip(name, 22))}]</tspan><tspan x="312">{escape(clip(message, 66))}</tspan></text></g>'
        for i, (date, name, message) in enumerate(commits)
    ]
    y = 62 + len(commits) * 25
    rows.append(f'<rect class="cur" x="20" y="{y - 12}" width="9" height="15" fill="{GREEN}"/>')
    return window(WIDTH, y + 16, "tail -f commits.log", "".join(rows))


def tools_svg():
    body = []
    for i, (group, tools) in enumerate(TOOLS.items()):
        x = 24 + i * 205
        body.append(f'<text class="vt name" x="{x}" y="70" style="font-size:29px">{escape(group)}/</text>')
        branches = "".join(f"M{x + 4} {95.5 + j * 25}h14" for j in range(len(tools)))
        body.append(f'<path d="M{x + 4}.5 82V{96 + (len(tools) - 1) * 25}{branches}" fill="none" stroke="{MID}"/>')
        for j, tool in enumerate(tools):
            body.append(f'<text x="{x + 26}" y="{100 + j * 25}" style="font-size:16px">{escape(tool)}</text>')
    return window(WIDTH, 96 + max(map(len, TOOLS.values())) * 25, "tree ~/tools", "".join(body))


def repo_links(repos):
    links = []
    for i, repo in enumerate(repos):
        wide = i == 0 and len(repos) % 2
        alt = escape(f"{repo['name']}: {description(repo)}", quote=True)
        links.append(f'<a href="{repo["url"]}"><img src="assets/repo-{repo["name"]}.svg" width="{"100%" if wide else "49%"}" alt="{alt}" /></a>')
    return "\n".join(links)


def build(user):
    repos = [r for r in user["repositories"]["nodes"] if r["name"] != USER][:MAX_REPOS]
    ASSETS.mkdir(exist_ok=True)
    for old in ASSETS.glob("repo-*.svg"):
        old.unlink()
    (ASSETS / "card.svg").write_text(card_svg(user["stats"]))
    (ASSETS / "activity.svg").write_text(activity_svg(user["contributionsCollection"]["contributionCalendar"]))
    (ASSETS / "commits.svg").write_text(log_svg(repos))
    (ASSETS / "tools.svg").write_text(tools_svg())
    for i, repo in enumerate(repos):
        (ASSETS / f"repo-{repo['name']}.svg").write_text(repo_svg(repo, i == 0 and len(repos) % 2))
    readme = ROOT / "README.md"
    section = f"<!-- repos:start -->\n{repo_links(repos)}\n<!-- repos:end -->"
    readme.write_text(re.sub(r"<!-- repos:start -->.*<!-- repos:end -->", lambda _: section, readme.read_text(), flags=re.S))


if __name__ == "__main__":
    build(fetch(os.environ["GITHUB_TOKEN"]))
