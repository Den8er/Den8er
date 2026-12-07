"""Draw an annual GitHub calendar with a snake traversing its weekly grid."""
from collections import deque
from datetime import date
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from random import Random
from urllib.request import Request, urlopen


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cells = {}
        self.counts = {}
        self.tooltip = None
        self.parts = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "td" and "data-date" in attrs:
            self.cells[attrs["id"]] = (date.fromisoformat(attrs["data-date"]), int(attrs["data-level"]))
        elif tag == "tool-tip":
            self.tooltip = attrs.get("for")
            self.parts = []

    def handle_data(self, data):
        if self.tooltip:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "tool-tip" and self.tooltip:
            match = re.match(r"(No|[\d,]+) contributions? on ", "".join(self.parts).strip(), re.I)
            if match:
                value = match[1].lower()
                self.counts[self.tooltip] = 0 if value == "no" else int(value.replace(",", ""))
            self.tooltip = None

    def days(self):
        if len(self.cells) < 350 or not self.cells.keys() <= self.counts.keys():
            raise ValueError("Incomplete GitHub calendar or missing contribution counts")
        days = sorted((day, level, self.counts[key]) for key, (day, level) in self.cells.items())
        if any(bool(level) != bool(count) for day, level, count in days):
            raise ValueError("GitHub intensity and count disagree")
        return days


def neighbors(cell, weeks):
    x, y = cell
    return [(nx, ny) for nx, ny in ((x-1, y), (x+1, y), (x, y-1), (x, y+1))
            if 0 <= nx < weeks and 0 <= ny < 7]


def wander(start, weeks, rng):
    """Walk and backtrack through random unvisited neighbors; cover the entire grid."""
    visited = {start}
    trail = [start]
    while trail:
        cell = trail[-1]
        choices = [candidate for candidate in neighbors(cell, weeks) if candidate not in visited]
        if choices:
            next_cell = rng.choice(choices)
            visited.add(next_cell)
            trail.append(next_cell)
            yield next_cell
        else:
            trail.pop()
            if trail:
                yield trail[-1]


def path_home(start, home, weeks):
    """Join the end of the multi-round animation to its starting point."""
    queue = deque([start])
    previous = {start: None}
    while queue:
        cell = queue.popleft()
        if cell == home:
            path = []
            while cell != start:
                path.append(cell)
                cell = previous[cell]
            return path[::-1]
        for neighbor in neighbors(cell, weeks):
            if neighbor not in previous:
                previous[neighbor] = cell
                queue.append(neighbor)


def search_route(weeks, active, seed, rounds=4):
    rng = Random(seed)
    origin = (0, 3)
    route = [origin]
    seconds = [0.0]
    visibility = {cell: [] for cell in active}

    for _ in range(rounds):
        remaining = set(active)
        step_time = 0.14
        for cell in wander(route[-1], weeks, rng):
            route.append(cell)
            seconds.append(seconds[-1] + step_time)
            if cell in remaining:
                remaining.remove(cell)
                visibility[cell].append((seconds[-1], 0))
                step_time = max(0.05, step_time * 0.75)
            if active and not remaining:
                route.append(cell)
                seconds.append(seconds[-1] + 0.16)
                for events in visibility.values():
                    events.append((seconds[-1], 1))
                break

    for cell in path_home(route[-1], origin, weeks):
        route.append(cell)
        seconds.append(seconds[-1] + 0.14)
    return route, seconds, visibility


def draw(days):
    start, end = days[0][0], days[-1][0]
    total = sum(count for _, _, count in days)
    offset = (start.weekday() + 1) % 7
    weeks = ((end - start).days + offset) // 7 + 1
    width = 960
    spacing = 17
    left = (width - spacing * weeks) // 2
    top = 42
    active = {divmod((day-start).days+offset, 7) for day, _, count in days if count}
    route, seconds, visibility = search_route(weeks, active, end.toordinal())
    duration = seconds[-1]
    colors = ["#1c2922", "#36674e", "#4c9266", "#75bb7e", "#a3dc98"]
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="169" viewBox="0 0 {width} 169" role="img">',
           f'<title>Den8er · {total} contributions / вкладов · {start} — {end}</title>',
           '<style>text{font:15px monospace;fill:#dfebdf}.moving{pointer-events:none}.still{display:none}@media(prefers-reduced-motion:reduce){.moving{display:none}.still{display:inline}}</style>',
           f'<rect width="{width}" height="169" rx="12" fill="#080e0a"/>',
           f'<text x="{left}" y="26">{start} — {end} · {total} contributions / вкладов</text>']
    for day, level, count in days:
        week, weekday = divmod((day - start).days + offset, 7)
        x, y = left + spacing*week, top + spacing*weekday
        box = f'x="{x}" y="{y}" width="13" height="13" rx="2"'
        out.append(f'<rect {box} fill="{colors[0]}"><title>{day}: {count}</title></rect>')
        if count:
            events = visibility[week, weekday]
            keys = ";".join(["0", *(f"{at/duration:.7f}" for at, _ in events if at < duration), "1"])
            values = ";".join(["1", *(str(value) for at, value in events if at < duration), "1"])
            out.append(f'<rect class="still" {box} fill="{colors[level]}"/>')
            out.append(f'<rect class="moving food" {box} fill="{colors[level]}"><animate attributeName="opacity" values="{values}" keyTimes="{keys}" calcMode="discrete" dur="{duration:.5f}s" repeatCount="indefinite"/></rect>')
    points = [(left + 6.5 + spacing*w, top + 6.5 + spacing*d) for w, d in route]
    times = [at / duration for at in seconds]
    values = ";".join(f"{x} {y}" for x, y in points)
    keys = ";".join(f"{t:.7f}" for t in times)
    for delay, radius, color in [(.24,4,"#5a9f69"),(.16,4.4,"#79bf85"),(.08,4.8,"#a1d796"),(0,5.5,"#ffce75")]:
        out.append(f'<circle class="moving" r="{radius}" fill="{color}"><animateTransform attributeName="transform" type="translate" values="{values}" keyTimes="{keys}" dur="{duration:.5f}s" begin="{(-duration+delay if delay else 0):.6f}s" repeatCount="indefinite"/></circle>')
    out.append("</svg>")
    return "\n".join(out)


def merge_verified_days(days, verified):
    """Keep verified owner-visible daily totals without double counting public data."""
    return [(day, *verified[day.isoformat()]) if day.isoformat() in verified
            and verified[day.isoformat()][1] > count else (day, level, count)
            for day, level, count in days]


if __name__ == "__main__":
    req = Request("https://github.com/users/Den8er/contributions", headers={"User-Agent":"Den8er-portfolio","Accept-Language":"en"})
    with urlopen(req,timeout=30) as response:
        calendar = Calendar()
        calendar.feed(response.read().decode())
    base = Path(__file__).resolve().parents[1]
    verified = json.loads((base / "scripts/contribution-snapshot.json").read_text(encoding="utf-8"))
    days = merge_verified_days(calendar.days(), verified)
    (base / "docs/contribution-search.svg").write_text(draw(days), encoding="utf-8")
    print(f"{len(days)} calendar days, {sum(n for _,_,n in days)} contributions")
