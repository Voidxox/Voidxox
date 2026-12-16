from datetime import date, timedelta
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen
from xml.etree import ElementTree
import re

ROOT = Path(__file__).resolve().parents[1]
PROFILE = "https://github.com/Voidxox"
PROJECTS = (("void-pulse", "Void Pulse"), ("coast-flight", "Coast Flight"))
PALETTE = ("#e2ceb0", "#efad88", "#db6845", "#ae3424", "#711910")
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
ATOM = {"a": "http://www.w3.org/2005/Atom"}


def fetch(url):
    request = Request(url, headers={"User-Agent": "Voidxox public profile updater", "Accept-Language": "en-US"})
    with urlopen(request, timeout=25) as response:
        return response.read().decode("utf-8")


class ContributionCalendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}

    def handle_starttag(self, tag, attrs):
        if tag != "td":
            return
        values = dict(attrs)
        if "data-date" in values and "data-level" in values:
            self.days[date.fromisoformat(values["data-date"])] = int(values["data-level"])


def contribution_graph():
    page = fetch("https://github.com/users/Voidxox/contributions")
    calendar = ContributionCalendar()
    calendar.feed(page)
    days = sorted(calendar.days.items())
    if not 350 <= len(days) <= 380 or any(level not in range(len(PALETTE)) for _, level in days):
        raise ValueError("GitHub did not return a complete contribution calendar.")

    headline = re.search(
        r'id="js-contribution-activity-description"[^>]*>\s*([\d,]+)\s+contributions?\s+in the last year',
        page,
    )
    total = headline.group(1) if headline else None
    if total is None:
        raise ValueError("GitHub did not return the annual contribution total.")

    first = days[0][0]
    sunday = first - timedelta(days=(first.weekday() + 1) % 7)
    active = sum(level > 0 for _, level in days)
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="880" height="223" viewBox="0 0 880 223" role="img" aria-labelledby="title desc">',
        '  <title id="title">GitHub contribution overview</title>',
        f'  <desc id="desc">{total} contributions across {active} active days, {first} through {days[-1][0]}. Color shows the intensity of activity per day.</desc>',
        '  <defs>',
        '    <pattern id="ink-dots" width="5" height="5" patternUnits="userSpaceOnUse">',
        '      <circle cx="1" cy="1" r=".65" fill="#f4e3c3" opacity=".34"/>',
        '    </pattern>',
        '    <clipPath id="frame"><rect x="1" y="1" width="878" height="221" rx="3"/></clipPath>',
        '  </defs>',
        '  <g clip-path="url(#frame)">',
        '    <rect width="880" height="223" fill="#f4e3c3"/>',
        '    <path d="M0 0H880V85H0Z" fill="#211b18"/>',
        '    <path d="M0 0H236L223 85H0Z" fill="#a32218"/>',
        '    <path d="M652 0H880V85H608Z" fill="url(#ink-dots)" opacity=".75"/>',
        '    <path d="M0 85H880" stroke="#211b18" stroke-width="3"/>',
        '  </g>',
        '  <rect x="1" y="1" width="878" height="221" rx="3" fill="none" stroke="#35231c" stroke-width="2"/>',
        '  <g font-family="system-ui, sans-serif" fill="#211b18">',
        f'    <text x="20" y="48" fill="#fff3db" font-size="35" font-weight="800">{total}</text>',
        '    <text x="20" y="69" fill="#fff3db" font-size="13">contributions in the last year</text>',
        f'    <text x="267" y="48" fill="#fff3db" font-size="35" font-weight="800">{active}</text>',
        '    <text x="267" y="69" fill="#fff3db" font-size="13">active days</text>',
    ]
    for day, level in days:
        week, weekday = divmod((day - sunday).days, 7)
        x = 65 + 14.7 * week
        y = 115 + 11.5 * weekday
        if day.day == 1 and week < 52 and (day - first).days >= 6:
            parts.append(f'    <text x="{x:.1f}" y="107" font-size="11" fill="#5b382b">{MONTHS[day.month - 1]}</text>')
        parts.append(f'    <rect x="{x:.1f}" y="{y:.1f}" width="11.5" height="8.5" rx="1.6" fill="{PALETTE[level]}"/>')

    parts.extend([
        '    <text x="21" y="134" font-size="11" fill="#5b382b">Mon</text>',
        '    <text x="21" y="157" font-size="11" fill="#5b382b">Wed</text>',
        '    <text x="21" y="180" font-size="11" fill="#5b382b">Fri</text>',
        f'    <text x="65" y="210" font-size="11" fill="#5b382b">{first} / {days[-1][0]}</text>',
        '    <text x="727" y="210" font-size="11" fill="#5b382b">Less</text>',
    ])
    for i, color in enumerate(PALETTE):
        parts.append(f'    <rect x="{755 + 13 * i}" y="201" width="10" height="9" rx="1.5" fill="{color}"/>')
    parts.extend(['    <text x="826" y="210" font-size="11" fill="#5b382b">More</text>', '  </g>', '</svg>'])
    return "\n".join(parts) + "\n"


def recent_commits():
    rows = []
    for repo, display_name in PROJECTS:
        repo_url = f"{PROFILE}/{repo}"
        feed = ElementTree.fromstring(fetch(f"{repo_url}/commits/main.atom"))
        entries = feed.findall("a:entry", ATOM)[:2]
        if not entries:
            raise ValueError(f"GitHub did not return commits for {repo}.")

        for entry in entries:
            subject = " ".join(entry.findtext("a:title", namespaces=ATOM).split())
            url = entry.find("a:link", ATOM).get("href")
            updated = entry.findtext("a:updated", namespaces=ATOM)
            commit_day = date.fromisoformat(updated[:10])
            if not re.fullmatch(rf"{re.escape(repo_url)}/commit/[0-9a-f]{{40}}", url) or not subject:
                raise ValueError(f"Unexpected commit entry in {repo}.")
            safe_subject = escape(subject)
            rows.append((
                updated,
                f'<tr><td>{commit_day}</td><td><a href="{repo_url}/commits/main">{display_name}</a></td>'
                f'<td><a href="{url}">{safe_subject}</a></td></tr>',
            ))

    table = [
        '<table width="100%">',
        '<thead><tr><th align="left">日期</th><th align="left">项目</th><th align="left">提交</th></tr></thead>',
        '<tbody>',
    ]
    table.extend(row for _, row in sorted(rows, reverse=True))
    table.extend(["</tbody>", "</table>"])
    return "\n".join(table)


if __name__ == "__main__":
    chart = contribution_graph()
    commits = recent_commits()
    readme = ROOT / "README.md"
    old_readme = readme.read_text(encoding="utf-8")
    start = "<!-- recent-commits:start -->"
    end = "<!-- recent-commits:end -->"
    if old_readme.count(start) != 1 or old_readme.count(end) != 1 or old_readme.index(start) >= old_readme.index(end):
        raise ValueError("README commit markers are missing or out of order.")

    before = old_readme.split(start, 1)[0]
    after = old_readme.split(end, 1)[1]
    readme.write_text(f"{before}{start}\n\n{commits}\n\n{end}{after}", encoding="utf-8", newline="\n")
    (ROOT / "assets" / "contributions.svg").write_text(chart, encoding="utf-8", newline="\n")
