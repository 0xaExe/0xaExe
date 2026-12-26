"""Draws the profile card (assets/card.svg) from live GitHub data."""
import base64
import json
import os
import urllib.request
from datetime import date
from html import escape
from pathlib import Path

USER = "0xaExe"
ROOT = Path(__file__).resolve().parent.parent
CARD_FILE = ROOT / "assets/card.svg"
WIDTH = 846

BG, PANEL, LINE = "#0d1117", "#131a1f", "#2b3d35"
GREEN, RED = "#7fc79a", "#c9736e"
TEXT, DIM, FAINT, WHITE, BLUE, AMBER = "#c3cad1", "#87919b", "#4a555e", "#e2e7ec", "#86b3d9", "#d3b27a"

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
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      nodes {
        name stargazerCount
        defaultBranchRef { name }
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


def fetch_stats(token):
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
    return {
        "uptime": uptime(date.fromisoformat(user["createdAt"][:10]), date.today()),
        "repos": len(repos),
        "stars": sum(repo["stargazerCount"] for repo in repos),
        "followers": user["followers"]["totalCount"],
        "commits": commits,
        "added": added,
        "deleted": deleted,
    }


def uptime(start, today):
    months = (today.year - start.year) * 12 + today.month - start.month - (today.day < start.day)
    years, months = divmod(months, 12)
    parts = [f"{n} {unit}{'' if n == 1 else 's'}" for n, unit in ((years, "year"), (months, "month")) if n]
    return f"{', '.join(parts) or 'less than a month'} on GitHub"


FONT = base64.b64encode((ROOT / "scripts/fonts/share-tech-mono.woff2").read_bytes()).decode()
STYLE = f"""
@font-face{{font-family:STM;src:url(data:font/woff2;base64,{FONT})}}
text{{font-family:STM,ui-monospace,Menlo,Consolas,monospace;font-size:14px;fill:{TEXT}}}
.dim{{fill:{DIM}}} .faint{{fill:{FAINT}}} .hot{{fill:{GREEN}}} .red{{fill:{RED}}}
.cmd{{fill:{WHITE}}} .name{{fill:{BLUE}}} .num{{fill:{AMBER}}}
.art{{font-size:7px;fill:{WHITE};stroke:{WHITE};stroke-width:.25;animation:show .01s both}}
@keyframes show{{from{{opacity:0}}}}
@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
"""


def window(width, height, command, body):
    """Wraps content in a terminal window with a shell prompt and CRT scanlines."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">
<style>{STYLE}</style>
<defs>
<pattern id="crt" width="4" height="3" patternUnits="userSpaceOnUse"><path d="M0 .5H4" stroke="#000" stroke-opacity=".38"/></pattern>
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
            info.append(f'<text class="cmd" x="{x}" y="{y}">{row[0]}</text><path d="M{start:.0f} {y - 4.5}H{WIDTH - 20}" stroke="{FAINT}"/>')
        elif row:
            info.append(f'<text xml:space="preserve" x="{x}" y="{y}">{row}</text>')

    art = (ROOT / "scripts/portrait.txt").read_text().splitlines()
    top = 32 + (height - 32 - len(art) * 7) / 2 + 6
    portrait = "".join(
        f'<text xml:space="preserve" class="art" x="22" y="{top + i * 7:.1f}" style="animation-delay:{i * 0.03:.2f}s">{escape(line)}</text>'
        for i, line in enumerate(art) if line.strip()
    )
    return window(WIDTH, height, "neofetch", portrait + "".join(info))


if __name__ == "__main__":
    CARD_FILE.write_text(card_svg(fetch_stats(os.environ["GITHUB_TOKEN"])))
