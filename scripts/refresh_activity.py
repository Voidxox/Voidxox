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
PALETTE = ("#e2e5ec", "#bccbf9", "#7b9bf1", "#436bdd", "#1c3fbb")
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
ATOM = {"a": "http://www.w3.org/2005/Atom"}


def fetch(url):
    request = Request(url, headers={"User-Agent": "Voidxox public profile updater"})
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
        '  <rect x=".5" y=".5" width="879" height="222" rx="14" fill="#f6f4ef" stroke="#dedfdc"/>',
        '  <g font-family="system-ui, sans-serif" fill="#17264d">',
        f'    <text x="20" y="51" font-size="31" font-weight="720">{total}</text>',
        '    <text x="20" y="72" font-size="13">contributions in the last year</text>',
        f'    <text x="270" y="51" font-size="31" font-weight="720">{active}</text>',
        '    <text x="270" y="72" font-size="13">active days</text>',
        '    <path d="M20 87H860" stroke="#dedfdc"/>',
    ]
    for day, level in days:
        week, weekday = divmod((day - sunday).days, 7)
        x = 65 + 14.7 * week
        y = 115 + 11.5 * weekday
        if day.day == 1 and week < 52 and (day - first).days >= 6:
            parts.append(f'    <text x="{x:.1f}" y="107" font-size="11" fill="#465779">{MONTHS[day.month - 1]}</text>')
        parts.append(f'    <rect x="{x:.1f}" y="{y:.1f}" width="11.5" height="8.5" rx="1.6" fill="{PALETTE[level]}"/>')

    parts.extend([
        '    <text x="21" y="134" font-size="11" fill="#465779">Mon</text>',
        '    <text x="21" y="157" font-size="11" fill="#465779">Wed</text>',
        '    <text x="21" y="180" font-size="11" fill="#465779">Fri</text>',
        f'    <text x="65" y="210" font-size="11" fill="#465779">{first} / {days[-1][0]}</text>',
        '    <text x="727" y="210" font-size="11" fill="#465779">Less</text>',
    ])
    for i, color in enumerate(PALETTE):
        parts.append(f'    <rect x="{755 + 13 * i}" y="201" width="10" height="9" rx="1.5" fill="{color}"/>')
    parts.extend(['    <text x="826" y="210" font-size="11" fill="#465779">More</text>', '  </g>', '</svg>'])
    return "\n".join(parts) + "\n"


def recent_commits():
    sections = []
    for repo, display_name in PROJECTS:
        repo_url = f"{PROFILE}/{repo}"
        feed = ElementTree.fromstring(fetch(f"{repo_url}/commits/main.atom"))
        entries = feed.findall("a:entry", ATOM)[:2]
        if not entries:
            raise ValueError(f"GitHub did not return commits for {repo}.")

        lines = [f"**[{display_name}]({repo_url}/commits/main)**", ""]
        for entry in entries:
            subject = " ".join(entry.findtext("a:title", namespaces=ATOM).split())
            url = entry.find("a:link", ATOM).get("href")
            updated = entry.findtext("a:updated", namespaces=ATOM)
            commit_day = date.fromisoformat(updated[:10])
            if not re.fullmatch(rf"{re.escape(repo_url)}/commit/[0-9a-f]{{40}}", url) or not subject:
                raise ValueError(f"Unexpected commit entry in {repo}.")
            lines.append(f'- {commit_day} · <a href="{url}">{escape(subject)}</a>')
        sections.append("\n".join(lines))
    return "\n\n".join(sections)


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
