"""Draw an annual GitHub calendar and a snake over contributions on recent active dates."""
from datetime import date
from html.parser import HTMLParser
from math import ceil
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
    active = [(day, count) for day, _, count in days if count]
    recent = active[-5:]
    total = sum(count for _, count in active)
    unit = max(1, ceil(max((count for _, count in recent), default=1) / 36))
    height = 190 + 25 * len(recent)
    colors = ["#22362e", "#36674e", "#4c9266", "#75bb7e", "#a3dc98"]
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 680 {height}" role="img">',
           f'<title>Den8er · {total} contributions / вкладов · {start} — {end}</title>',
           '<style>text{font:12px monospace;fill:#dfebdf}.moving{pointer-events:none}@media(prefers-reduced-motion:reduce){.moving{display:none}}</style>',
           f'<rect width="680" height="{height}" rx="8" fill="#08100c"/>',
           f'<text x="12" y="23">{start} — {end}  ·  {total} contributions / вкладов</text>']
    for day, level, count in days:
        week, weekday = divmod((day - start).days + (start.weekday()+1)%7, 7)
        out.append(f'<rect x="{12+12*week}" y="{36+12*weekday}" width="10" height="10" rx="2" fill="{colors[level]}"><title>{day}: {count}</title></rect>')
    out.append('<text x="12" y="145">Recent active days / Последние активные дни</text>')
    cells = []
    for i, (day, count) in enumerate(recent):
        y = 161+25*i
        out.append(f'<text x="12" y="{y+10}">{day} · {count}</text>')
        for j in range(ceil(count/unit)):
            cells.append((150+14*j, y, min(unit, count-j*unit)))
    for x, y, amount in cells:
        out.append(f'<rect x="{x}" y="{y}" width="10" height="10" rx="2" fill="#88d795"><title>+{amount}</title></rect>')
    if cells:
        # Use the same evenly spaced time slots for movement and consumption.
        points = [(130,cells[0][1]+5)] + [(x+5,y+5) for x,y,_ in cells]
        values = ";".join(f"{x} {y}" for x,y in points+[points[-1]])
        times = [0]+[0.9*i/len(cells) for i in range(1,len(cells)+1)]+[1]
        key_times = ";".join(f"{t:.6f}" for t in times)
        for i, (x,y,_) in enumerate(cells,1):
            out.append(f'<rect class="moving" x="{x}" y="{y}" width="10" height="10" fill="#08100c" opacity="0"><animate attributeName="opacity" values="0;1;1" keyTimes="0;{times[i]:.6f};1" calcMode="discrete" dur="18s" repeatCount="indefinite"/></rect>')
        for delay,radius,color in [(0,3,"#a0b077"),(.10,4,"#cdda93"),(.20,5,"#ffcb69")]:
            out.append(f'<circle class="moving" r="{radius}" fill="{color}"><animateTransform attributeName="transform" type="translate" values="{values}" keyTimes="{key_times}" dur="18s" begin="-{delay}s" repeatCount="indefinite"/></circle>')
    out.append(f'<text x="12" y="{height-10}">1 tile / клетка ≤ {unit}</text></svg>')
    return "\n".join(out)


if __name__ == "__main__":
    req = Request("https://github.com/users/Den8er/contributions", headers={"User-Agent":"Den8er-portfolio","Accept-Language":"en"})
    with urlopen(req,timeout=30) as response:
        calendar = Calendar()
        calendar.feed(response.read().decode())
    days = calendar.days()
    (Path(__file__).resolve().parents[1]/"docs/contributions.svg").write_text(draw(days),encoding="utf-8")
    print(f"{len(days)} calendar days, {sum(n for _,_,n in days)} contributions")
