"""Render the public GitHub contribution calendar as a self-contained, animated SVG."""
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "td" and "data-date" in attrs and "data-level" in attrs:
            self.days[date.fromisoformat(attrs["data-date"])] = int(attrs["data-level"])


def draw(days):
    start = min(days)
    offset = (start.weekday() + 1) % 7
    cells = {divmod((day - start).days + offset, 7): level for day, level in days.items()}
    active = sorted(cell for cell, level in cells.items() if level)
    origin = (0, 3)
    route = [origin]
    visits = {}
    for target in [*active, origin]:
        x, y = route[-1]
        tx, ty = target
        while (x, y) != target:
            if x != tx:
                x += 1 if tx > x else -1
            else:
                y += 1 if ty > y else -1
            route.append((x, y))
            visits.setdefault((x, y), len(route) - 1)
    colors = ["#22362e", "#36674e", "#4c9266", "#75bb7e", "#a3dc98"]
    width = 16 + 12 * (max(x for x, y in cells) + 1)
    output = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 100" role="img">',
              '<title>Den8er · GitHub contributions / Активность GitHub</title>',
              '<style>@media(prefers-reduced-motion:reduce){.moving{display:none}}</style>',
              '<rect width="100%" height="100%" rx="8" fill="#101c17"/>']
    for (x, y), level in cells.items():
        output.append(f'<rect x="{8+12*x}" y="{8+12*y}" width="10" height="10" rx="2" fill="{colors[level]}"/>')
        if level and (x,y) in visits:
            fraction = visits[x,y] / max(1,len(route)-1)
            if 0 < fraction < 1:
                output.append(f'<rect class="moving" x="{8+12*x}" y="{8+12*y}" width="10" height="10" rx="2" fill="{colors[0]}" opacity="0"><animate attributeName="opacity" values="0;1;1" keyTimes="0;{fraction:.6f};1" calcMode="discrete" dur="24s" repeatCount="indefinite"/></rect>')
    path = "M" + " L".join(f"{13+12*x},{13+12*y}" for x,y in route)
    if len(route)>1:
        for delay, radius, color in [(0,4,"#95ac77"),(.10,4,"#c5d593"),(.20,5,"#ffdc8c")]:
            output.append(f'<circle class="moving" r="{radius}" fill="{color}"><animateMotion path="{path}" dur="24s" begin="-{delay}s" repeatCount="indefinite"/></circle>')
    output.append("</svg>")
    return "\n".join(output)


if __name__ == "__main__":
    request = Request("https://github.com/users/Den8er/contributions", headers={"User-Agent":"Den8er-profile"})
    with urlopen(request, timeout=30) as response:
        calendar = Calendar()
        calendar.feed(response.read().decode())
    if len(calendar.days) < 350:
        raise RuntimeError("Incomplete public calendar")
    destination = Path(__file__).resolve().parents[1] / "docs" / "contributions.svg"
    destination.write_text(draw(calendar.days), encoding="utf-8")
