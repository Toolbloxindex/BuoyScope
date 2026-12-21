"""Generate the README figure from the equal-mission date summaries."""

from pathlib import Path
import argparse, json

HERE = Path(__file__).resolve().parent
RESULT = json.loads((HERE.parent / "vectors/confirmation.json").read_bytes())["summary"]
B = RESULT["summaries"]["eight"]
dates = B["by_day"]
green = "#00786c"
red = "#bb482b"
blue = "#506e7b"
ink = "#15373c"


def build():
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="437" viewBox="0 0 1000 437" role="img" aria-labelledby="title desc">',
        '<title id="title">Eight-second displacement error on six new dates</title>',
        '<desc id="desc">The recovered velocities have smaller average squared displacement error than both the released components and a correction fitted separately for each deployment, on every date.</desc>',
        '<rect x="1" y="1" width="998" height="435" rx="19" fill="#f3f6f1" stroke="#cfdfd8"/>',
        '<g font-family="Inter,Segoe UI,Arial,sans-serif">',
    ]

    def text(x, y, label, size=16, color=ink, weight=500, anchor="start"):
        out.append(
            f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" fill="{color}" font-weight="{weight}">{label}</text>'
        )

    def line(x, y, u, v, col, width=1):
        out.append(
            f'<path d="M{x} {y}L{u} {v}" stroke="{col}" stroke-width="{width}"/>'
        )

    def mark(x, y, i):
        if i == 0:
            out.append(
                f'<circle cx="{x}" cy="{y}" r="6.3" fill="{green}" stroke="white" stroke-width="1.6"/>'
            )
        if i == 1:
            out.append(
                f'<rect x="{x - 5.8}" y="{y - 5.8}" width="11.6" height="11.6" rx="1" fill="{blue}" stroke="white" stroke-width="1"/>'
            )
        if i == 2:
            out.append(
                f'<path d="M{x} {y - 7.5}l7 7.5 -7 7.5 -7 -7.5z" fill="{red}" stroke="white" stroke-width="1"/>'
            )

    text(32, 43, "Displacement error fell on all six dates", 29, ink, 700)
    text(
        32,
        73,
        "Mean squared error in m²   /   Equal weight per mission   /   Lower is better",
        16,
        blue,
    )
    for i, (label, x) in enumerate(
        [("Recovered", 39), ("Fitted per mission", 205), ("Published", 417)]
    ):
        mark(x, 107, i)
        text(x + 15, 113, label, 16, [green, blue, red][i], 650)
    right = [718, 815, 928]
    for x, label, col in zip(
        right, ["Recovered", "Fitted", "Published"], [green, blue, red]
    ):
        text(x, 154, label, 14, col, 700, "end")
    for x in range(0, 101, 20):
        line(132 + 4.62 * x, 168, 132 + 4.62 * x, 383, "#cfdfd8")
        text(132 + 4.62 * x, 154, str(x), 13, blue, 500, "middle")
    for i, (day, r) in enumerate(sorted(dates.items())):
        y = 189 + 35 * i
        text(33, y + 5, "Oct " + day[-2:], 16, ink, 620)
        vals = [r["mse"][n] for n in ("recovered", "affine", "published")]
        pos = [round(132 + 4.62 * x, 3) for x in vals]
        line(pos[0], y, pos[-1], y, "#a4b9b4", 2)
        for k in (2, 1, 0):
            mark(pos[k], y + [-5.5, 5.5, 0][k], k)
            text(
                right[k],
                y + 5,
                f"{vals[k]:.2f}",
                16,
                [green, blue, red][k],
                630 if k == 0 else 520,
                "end",
            )
    line(32, 389, 961, 389, "#bbd2cc")
    text(
        32,
        417,
        "DUNEX   ·   18 missions   ·   16,994 scored windows   ·   Position reference shares the GPS receiver",
        15,
        blue,
    )
    out.append("</g></svg>")
    return ("\n".join(out) + "\n").encode()


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--check", action="store_true")
    p = HERE / "six-dates.svg"
    if cli.parse_args().check:
        assert p.read_bytes() == build()
    else:
        p.write_bytes(build())
