"""Draw an annual GitHub calendar with a snake traversing its weekly grid."""
from collections import deque
from datetime import date
from html.parser import HTMLParser
import json
from pathlib import Path
import re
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


def path_to(start, target, weeks, blocked=None):
    """Return a shortest edge-adjacent path, excluding the starting cell."""
    queue = deque([start])
    previous = {start: None}
    while queue:
        cell = queue.popleft()
        if cell == target:
            path = []
            while cell != start:
                path.append(cell)
                cell = previous[cell]
            return list(reversed(path))
        x, y = cell
        for neighbor in ((x-1, y), (x+1, y), (x, y-1), (x, y+1)):
            nx, ny = neighbor
            if 0 <= nx < weeks and 0 <= ny < 7 and neighbor != blocked and neighbor not in previous:
                previous[neighbor] = cell
                queue.append(neighbor)
    raise ValueError(f"No calendar path to {target}")


def search_route(weeks, active):
    """Close the loop on the last bite so the next round starts in place."""
    # Leave this cell untouched until the end. The head finishes where it began.
    origin = max(active, default=(weeks-1, 0))
    route = [origin]
    seconds = [0.0]
    eaten = {}
    remaining = set(active) - {origin}
    step_time = 0.24

    def move(target, closing=False):
        nonlocal step_time
        blocked = None if closing else origin
        for cell in path_to(route[-1], target, weeks, blocked):
            route.append(cell)
            seconds.append(seconds[-1] + step_time)
            if cell in remaining or (closing and cell in active and cell == origin):
                remaining.discard(cell)
                eaten[cell] = seconds[-1]
                step_time = max(0.075, step_time * 0.65)

    # Always head back inside the field at the start of a round.
    inward = -1 if origin[0] >= weeks//2 else 1
    if weeks > 1:
        move((origin[0]+inward, origin[1]))

    # On a sparse calendar, the snake explores beyond the cluster of active dates.
    if len(active) < 6:
        far_side = 0 if origin[0] >= weeks//2 else weeks-1
        mid = (3*far_side + origin[0])//4
        for waypoint in ((route[-1][0], (origin[1]+3)%7), (mid, 3), (mid, 5)):
            if waypoint != origin:
                move(waypoint)
    elif len(route) == 1:
        move((origin[0], (origin[1]+1)%7))

    while remaining:
        x, y = route[-1]
        target = min(remaining, key=lambda cell: (abs(cell[0]-x) + abs(cell[1]-y), cell))
        move(target)

    move(origin, closing=True)
    return route, seconds, eaten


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
    route, seconds, eaten = search_route(weeks, active)
    duration = seconds[-1] + 0.12
    colors = ["#1c2922", "#36674e", "#4c9266", "#75bb7e", "#a3dc98"]
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="169" viewBox="0 0 {width} 169" role="img">',
           f'<title>Den8er · {total} contributions / вкладов · {start} — {end}</title>',
           '<style>text{font:15px monospace;fill:#dfebdf}.moving{pointer-events:none}@media(prefers-reduced-motion:reduce){.moving{display:none}}</style>',
           f'<rect width="{width}" height="169" rx="12" fill="#080e0a"/>',
           f'<text x="{left}" y="26">{start} — {end} · {total} contributions / вкладов</text>']
    for day, level, count in days:
        week, weekday = divmod((day - start).days + offset, 7)
        x, y = left + spacing*week, top + spacing*weekday
        out.append(f'<rect x="{x}" y="{y}" width="13" height="13" rx="2" fill="{colors[level]}"><title>{day}: {count}</title></rect>')
        if count:
            fraction = max(0.000001, eaten[week, weekday] / duration)
            out.append(f'<rect class="moving" x="{x}" y="{y}" width="13" height="13" rx="2" fill="{colors[0]}" opacity="0"><animate attributeName="opacity" values="0;1;1" keyTimes="0;{fraction:.6f};1" calcMode="discrete" dur="{duration:.4f}s" repeatCount="indefinite"/></rect>')
    points = [(left + 6.5 + spacing*w, top + 6.5 + spacing*d) for w, d in route]
    times = [at / duration for at in seconds]
    values = ";".join(f"{x} {y}" for x, y in points + [points[-1]])
    keys = ";".join(f"{t:.6f}" for t in times+[1])
    for delay, radius, color in [(.24,4,"#5a9f69"),(.16,4.4,"#79bf85"),(.08,4.8,"#a1d796"),(0,5.5,"#ffce75")]:
        out.append(f'<circle class="moving" r="{radius}" fill="{color}"><animateTransform attributeName="transform" type="translate" values="{values}" keyTimes="{keys}" dur="{duration:.4f}s" begin="{(-duration+delay if delay else 0):.6f}s" repeatCount="indefinite"/></circle>')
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
    (base / "docs/contribution-snake.svg").write_text(draw(days), encoding="utf-8")
    print(f"{len(days)} calendar days, {sum(n for _,_,n in days)} contributions")
