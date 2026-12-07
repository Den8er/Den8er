"""Draw an annual GitHub calendar with a snake traversing its weekly grid."""
from datetime import date
from html.parser import HTMLParser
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


def draw(days):
    start, end = days[0][0], days[-1][0]
    total = sum(count for _, _, count in days)
    offset = (start.weekday() + 1) % 7
    weeks = ((end - start).days + offset) // 7 + 1
    width = 960
    spacing = 17
    left = (width - spacing * weeks) // 2
    top = 42
    duration = 26
    cols = range(weeks)
    route = [(week, day) for day in range(7)
             for week in (cols if day % 2 == 0 else reversed(cols))]
    visits = {cell: i for i, cell in enumerate(route)}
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
            fraction = max(0.000001, visits[week, weekday] / (len(route) + 8))
            out.append(f'<rect class="moving" x="{x}" y="{y}" width="13" height="13" rx="2" fill="{colors[0]}" opacity="0"><animate attributeName="opacity" values="0;1;1" keyTimes="0;{fraction:.6f};1" calcMode="discrete" dur="{duration}s" repeatCount="indefinite"/></rect>')
    points = [(left + 6.5 + spacing*w, top + 6.5 + spacing*d) for w, d in route]
    times = [i / (len(route)+8) for i in range(len(route))]
    values = ";".join(f"{x} {y}" for x, y in points + [points[-1]])
    keys = ";".join(f"{t:.6f}" for t in times+[1])
    for delay, radius, color in [(.24,4,"#5a9f69"),(.16,4.4,"#79bf85"),(.08,4.8,"#a1d796"),(0,5.5,"#ffce75")]:
        out.append(f'<circle class="moving" r="{radius}" fill="{color}"><animateTransform attributeName="transform" type="translate" values="{values}" keyTimes="{keys}" dur="{duration}s" begin="{delay}s" repeatCount="indefinite"/></circle>')
    out.append("</svg>")
    return "\n".join(out)


if __name__ == "__main__":
    req = Request("https://github.com/users/Den8er/contributions", headers={"User-Agent":"Den8er-portfolio","Accept-Language":"en"})
    with urlopen(req,timeout=30) as response:
        calendar = Calendar()
        calendar.feed(response.read().decode())
    days = calendar.days()
    (Path(__file__).resolve().parents[1]/"docs/contributions.svg").write_text(draw(days),encoding="utf-8")
    print(f"{len(days)} calendar days, {sum(n for _,_,n in days)} contributions")
