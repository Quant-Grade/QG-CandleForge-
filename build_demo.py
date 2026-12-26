"""Build the downloadable, offline walkthrough and its two README figures."""
import json
from candleforge import HERE, MINUTE, audit, backfill, load, minute

START = minute("2026-01-01T09:00Z")
VENUES = ["North", "South"]
SYMBOL = "DEMO-USD"
SCOPE = VENUES, SYMBOL, START, START + 24 * MINUTE
MINT, AMBER, LILAC = "#57ddbf", "#ffb55c", "#c6a4ff"
PAPER, SMOKE = "#eef5fa", "#a2b9cb"


def rect(x, y, w, h, color, r=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}" rx="{r}"/>'


def label(x, y, s, size=18, color=PAPER, weight=500, anchor="start"):
    return (f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
            f'font-weight="{weight}" text-anchor="{anchor}">{s}</text>')


def chart(book, venue, summary):
    status = f"{summary['present']} of 48 timestamps present. One disputed close."
    items = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 570" '
             'width="1100" height="570" role="img" aria-labelledby="title">',
             f"<title id=\"title\">{venue} OHLC and both coverage strips. {status}</title>",
             rect(0, 0, 1100, 570, "#0c1823", 18),
             '<g font-family="Segoe UI, DejaVu Sans, sans-serif">']
    # Three candles form the mark on the upper left.
    for j, y in enumerate((43, 32, 38)):
        items += [rect(43+j*13, y-10, 2, 40, MINT), rect(39+j*13, y, 10, 19, MINT, 1)]
    items += [label(94, 60, "CandleForge", 33, PAPER, 700),
              label(1045, 56, "QUANT-GRADE   /   SAMPLE REPLAY", 17, SMOKE, 600, "end"),
              rect(38, 86, 1024, 1, "#304451")]
    for j, (name, value, color) in enumerate([
        ("PRESENT", f"{summary['present']} / 48", PAPER),
        ("MISSING", summary["missing"], AMBER if summary["missing"] else MINT),
        ("REPAIR RANGES", len(summary["gaps"]), PAPER), ("CONFLICTS", 1, LILAC)
    ]):
        x = 42 + j * 263
        items += [label(x, 119, name, 16, SMOKE, 600), label(x, 162, value, 34, color, 700)]
    items += [label(42, 207, f"{venue}   /   DEMO-USD", 20, PAPER, 600),
              label(1048, 207, "1 minute   ·   UTC", 18, SMOKE, 500, "end")]
    scale = lambda price: 374 - (int(price) - 108) * 5
    for p in (108, 116, 124, 132):
        items += [label(86, scale(p)+6, p, 16, SMOKE, 500, "end"),
                  rect(110, scale(p), 935, 1, "#243846")]
    for i in range(24):
        x = 130 + i * 39
        t = START + i * MINUTE
        if i % 4 == 0:
            items.append(label(x, 408, f"09:{i:02}", 16, SMOKE, 500, "middle"))
        for j, feed in enumerate(VENUES):
            key = feed, SYMBOL, t
            rows = book.get(key, [])
            color = AMBER if not rows else LILAC if key in summary["conflicts"] else MINT
            items.append(rect(x-16, 431+37*j, 32, 24, color, 4))
            if color != MINT:
                items.append(label(x, 449+37*j, "!" if rows else "×", 18, "#101a25", 800, "middle"))
            if feed != venue:
                continue
            if color != MINT:
                items += [rect(x-17, 224, 34, 159, "#382d21" if not rows else "#322740", 4),
                          label(x, 312, "!" if rows else "×", 24, color, 700, "middle")]
                continue
            o, high, low, close, _ = rows[0]
            ink = MINT if close >= o else "#f58981"
            items += [rect(x-1, scale(high), 2, scale(low)-scale(high), ink),
                      rect(x-9, scale(max(o, close)), 18, max(3, abs(scale(o)-scale(close))), ink, 2)]
    for j, feed in enumerate(VENUES):
        items.append(label(40, 449+j*37, feed, 17, PAPER, 600))
    for j, (text, color) in enumerate([("Present", MINT), ("Missing", AMBER), ("Conflicting", LILAC)]):
        items += [rect(42+185*j, 528, 14, 14, color, 3), label(65+185*j, 541, text, 17, SMOKE)]
    items.append(label(1046, 541, "09:00 – 09:24   /   end excluded", 17, SMOKE, 500, "end"))
    return "".join(items) + "</g></svg>"


def frames():
    book = load(HERE / "sample/observed.csv")
    supply = load(HERE / "sample/recovery.csv")
    plan = audit(book, *SCOPE)["gaps"]
    steps = ["Both feeds end at 09:23. Neither recorded 09:05. A check of only the newest row misses the hole."]
    for venue, a, b in plan:
        count = (b-a)//MINUTE
        noun = "candle" if count == 1 else "candles"
        steps.append(f"{venue} recovered {count} {noun} from {a:%H:%M} up to, but excluding, {b:%H:%M} UTC.")
    steps.append("Repeat pass requested zero ranges. South still has two different closes at 09:18.")
    result = []
    for i, note in enumerate(steps):
        if 0 < i <= len(plan):
            v, a, b = plan[i-1]
            book = backfill(book, supply, [v], SYMBOL, a, b)
        if i > len(plan):
            book = backfill(book, supply, *SCOPE)
        summary = audit(book, *SCOPE)
        assert len(summary["conflicts"]) == 1 and summary["total"] == 48
        result.append(dict(note=note, missing=summary["missing"],
                           ranges=[f"{v}   {a:%H:%M} – {b:%H:%M}" for v, a, b in summary["gaps"]],
                           charts=[chart(book, v, summary) for v in VENUES]))
    return result


if __name__ == "__main__":
    data = frames()
    for f, chart_svg in [("coverage", data[0]["charts"][0]), ("repaired", data[-1]["charts"][1])]:
        (HERE / f"art/{f}.svg").write_text(chart_svg + "\n", encoding="utf-8")
    shell = (HERE / "template.html").read_text(encoding="utf-8")
    (HERE / "demo.html").write_text(shell.replace("/*FRAMES*/[]", json.dumps(data)), encoding="utf-8")
