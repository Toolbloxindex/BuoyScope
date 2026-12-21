"""Generate the six-page research note from checked local study records."""

from pathlib import Path
import math
import json
import io

import argparse

import matplotlib
from pypdf import PdfReader
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor

HERE = Path(__file__).resolve().parent
BASE = HERE.parent


def read(name):
    return json.loads((BASE / name).read_bytes())


D = read("vectors/confirmation.json")
A = D["summary"]
B = A["summaries"]["eight"]
U = A["totals"]
ROWS = D["missions"]
M = B["mse"]
HGT = read("height/metrics.json")
DEV = read("vectors/development.json")
assert A["status"] == "GO" and all(A["gates"].values())
assert U["joint"] == 568367 and B["scored"] == 16994 and B["eligible"] == 18327
assert len(ROWS) == 18 and B["day_wins"] == 6 and A["both_wins"] == 18
assert round(M["recovered"], 3) == 7.327 and round(M["affine"], 3) == 12.084
assert HGT["primary"]["ml"] is False
fonts = Path(matplotlib.get_data_path()) / "fonts/ttf"
for a, b in {
    "sans": "DejaVuSans",
    "mono": "DejaVuSansMono",
    "bold": "DejaVuSans-Bold",
    "book": "STIXGeneral",
    "title": "STIXGeneralBol",
    "italic": "STIXGeneralItalic",
}.items():
    fm.registerFont(TTFont(a, str(fonts / (b + ".ttf"))))
W, H = 612, 792
L, R = 46, 566
ink = "#15373C"
light = "#476069"
brand = "#006958"
gold = "#B34526"
blue = "#3B6688"
line = "#CEDCD7"
pale = "#E9F5EF"
sand = "#FCF2E9"
white = "#FFFFFF"
fog = "#F1F4F4"
graph = "#B9CAC4"
dest = io.BytesIO()
c = canvas.Canvas(dest, pagesize=(W, H), pageCompression=1, invariant=1, lang="en")
c.setAuthor("BuoyScope")
c.setTitle("BuoyScope | Recovering course from resampled velocities")
c.setSubject("An archive-specific check on course and speed in DUNEX surface drifters")
c.setCreator("BuoyScope / note/build.py")
ISSUES = set()


def rect(x, y, w, h, color, roundness=0):
    c.setFillColor(HexColor(color))
    c.roundRect(x, H - y - h, w, h, roundness, stroke=0, fill=1)


def dot(x, y, r, color):
    c.setFillColor(HexColor(color))
    c.circle(x, H - y, r, fill=1, stroke=0)


def rule(x, y, u, v, col=line, s=0.6, dash=None):
    c.setLineWidth(s)
    c.setStrokeColor(HexColor(col))
    if dash:
        c.setDash(dash)
    c.line(x, H - y, u, H - v)
    if dash:
        c.setDash()


def path(coords, col, s=1.6):
    it = iter(coords)
    x, y = next(it)
    p = c.beginPath()
    p.moveTo(x, H - y)
    for x, y in it:
        p.lineTo(x, H - y)
    c.setLineWidth(s)
    c.setStrokeColor(HexColor(col))
    c.drawPath(p, fill=0, stroke=1)


def width(t, f, size):
    return sum(
        fm.stringWidth(ch, "sans" if f == "book" and ch in "₂⁻¹" else f, size)
        for ch in str(t)
    )


def at(x, y, t, size=10, f="sans", col=ink, anchor="left", limit=None):
    t = str(t)
    w = width(t, f, size)
    px = x - w * (1 if anchor == "right" else 0.5 if anchor == "center" else 0)
    if px < 12 or px + w > W - 12 or (limit and w > limit + 0.1):
        raise ValueError((t, round(w, 1), x, y, limit))
    if f == "book" and any(ch in t for ch in "₂⁻¹"):
        import re

        for seg in re.split("([₂⁻¹]+)", t):
            if seg:
                px += at(px, y, seg, size, "sans" if seg[0] in "₂⁻¹" else "book", col)
        return w
    for ch in t:
        if ord(ch) > 127 and ord(ch) not in fm.getFont(f).face.charWidths:
            ISSUES.add((f, ch))
    c.setFillColor(HexColor(col))
    c.setFont(f, size)
    c.drawString(px, H - y, t)
    return w


def para(x, y, t, w, sz=13.0, step=16.3, f="book", col=ink, bottom=738):
    acc = ""
    for v in t.split():
        trial = acc + " " + v if acc else v
        if acc and width(trial, f, sz) > w:
            at(x, y, acc, sz, f, col, limit=w)
            acc = v
            y += step
        else:
            acc = trial
    if acc:
        at(x, y, acc, sz, f, col, limit=w)
    if y > bottom:
        raise ValueError(("text extent", t[:22], y, bottom))
    return y


def caption(x, y, t, w=520, bottom=739):
    return para(x, y, t, w, 8.7, 12.4, "sans", light, bottom)


def tag(x, y, t, col=brand):
    at(x, y, t.upper(), 8, "bold", col)


def title(y, t, sz=28):
    at(L, y, t, sz, "title", limit=520)


def link(x, y, label, url, size=9):
    w = at(x, y, label, size, "sans", brand, limit=R - x)
    rule(x, y + 2, x + w, y + 2, brand, 0.45)
    c.linkURL(url, (x, H - y - 3, x + w, H - y + size), relative=0, thickness=0)


def start(n, topic):
    c.bookmarkPage(str(n))
    c.addOutlineEntry(topic, str(n))
    rect(L, 26, 10, 10, brand, 1)
    rect(L + 6, 30, 10, 10, "#6BC3A0", 1)
    at(L + 23, 37, "BuoyScope", 11, "bold")
    at(R, 37, topic.upper(), 8.2, "mono", brand, "right")
    rule(L, 51, R, 51, ink, 1)
    rule(L, 750, R, 750)
    at(L, 766, "OCEAN OBSERVATIONS    /    RESEARCH NOTE    01", 8, "mono", light)
    at(R, 766, f"{n:02d}   /   06", 8.5, "mono", ink, "right")


def finish():
    c.showPage()


def head(y, t):
    at(L, y, t, 16, "title", ink, limit=520)


def cover():
    start(1, "Field result  /  DUNEX")
    tag(L, 84, "Duck, North Carolina    /    October 2021")
    title(129, "Recovering course from resampled", 33)
    title(165, "buoy velocities", 33)
    para(
        L,
        202,
        "Two horizontal velocity fields in a wave archive carry a distinct numerical pattern. Intersecting short linear segments reveals the GPS course and speed that could have produced them. That reconstruction predicts the buoy’s displacement substantially better on 18 later missions.",
        508,
        14.4,
        18.3,
        bottom=260,
    )
    rect(L, 285, 520, 112, ink, 10)
    for i, (val, label, t) in enumerate(
        [
            (
                f"{B['relative_gain']['published']:.1%}",
                "lower mean squared error",
                "versus published vectors",
            ),
            (
                f"{B['relative_gain']['affine']:.1%}",
                "lower mean squared error",
                "versus an in-sample fit",
            ),
            (f"{B['coverage']:.1%}", "of eligible intervals", "covered by the test"),
        ]
    ):
        x = L + 20 + 166 * i
        at(x, 333, val, 30, "title", "#ADFFDD")
        at(x, 355, label, 9, "bold", white, limit=151)
        at(x, 373, t, 9, "sans", "#CFEBE6", limit=151)
    head(438, "How closely does integrated velocity follow the GPS track?")
    caption(
        L,
        457,
        "Eight-second displacement MSE in square metres. Shorter bars mean less error.",
    )
    keys = [
        ("published", "As distributed"),
        ("units", "Units corrected only"),
        ("still", "No displacement"),
        ("affine", "Fitted per mission"),
        ("recovered", "Recovered course and speed"),
    ]
    for j, (k, label) in enumerate(keys):
        y = 486 + 25 * j
        col = gold if k == "published" else brand if k == "recovered" else light
        at(L, y, label, 9.3, "bold" if k == "recovered" else "sans", col, limit=170)
        rect(220, y - 9, 270, 9, fog, 2)
        rect(220, y - 9, 270 * M[k] / max(M[t] for t, _ in keys), 9, col, 2)
        at(R, y, f"{M[k]:.3f}", 10, "mono", col, "right")
    caption(
        L,
        613,
        "16,994 of 18,327 eligible windows. All methods use identical windows. Average within each mission first, then give missions equal weight. Each fitted map sees the evaluation positions. The decoder sees only time and two velocity components.",
        520,
        653,
    )
    rect(L, 663, 520, 68, pale, 7)
    para(
        L + 14,
        685,
        "The result supports a research tool for a specific archive. Both velocity and position come from the same GPS. The original receiver messages and absolute physical accuracy remain unverified.",
        492,
        12.3,
        15.2,
        bottom=723,
    )
    finish()


def mechanism():
    start(2, "A falsifiable processing hypothesis")
    title(95, "How a bearing can change meaning")
    para(
        L,
        129,
        "A VTG message gives true course clockwise from north in degrees and speed over ground in km/h [4]. The public processing program reads these numbers directly. It feeds course into cosine and sine, multiplying each by speed. The output files label the resulting east and north components in m/s [1–3].",
        517,
        bottom=192,
    )
    theta = 252.40
    phi = math.radians(theta)
    z = [3.6 * math.cos(theta), 3.6 * math.sin(theta)]
    v = [math.sin(phi), math.cos(phi)]
    rect(L, 209, 520, 191, fog, 10)
    x, y = 159, 305
    for r in [29, 57, 72]:
        c.setStrokeColor(HexColor(line))
        c.setLineWidth(0.9)
        c.circle(x, H - y, r, fill=0, stroke=1)
    rule(x - 77, y, x + 77, y, graph)
    rule(x, y - 77, x, y + 77, graph)
    for dx, dy, s in [(0, -83, "N"), (0, 89, "S"), (-86, 3, "W"), (86, 3, "E")]:
        at(x + dx, y + dy, s, 8, "bold", light, "center")
    for vec, col in [(z, gold), (v, brand)]:
        u, w = vec
        mag = math.hypot(u, w)
        a, b = u / mag, -w / mag
        q = x + 70 * a
        r = y + 70 * b
        rule(x, y, q, r, col, 2.4)
        path(
            [
                (q - a * 9 - b * 4, r - b * 9 + a * 4),
                (q, r),
                (q - a * 9 + b * 4, r - b * 9 - a * 4),
            ],
            col,
            2.4,
        )
    dot(x, y, 3, ink)
    tag(278, 237, "Synthetic example")
    at(278, 262, "Course 252.40°  /  Speed 3.60 km/h", 11, "bold", ink, limit=276)
    for j, (label, vec, col, unit) in enumerate(
        [
            ("Encoded pair", z, gold, ""),
            ("East and north after decoding", v, brand, " m/s"),
        ]
    ):
        ys = 292 + j * 48
        at(278, ys, label, 9, "bold", col)
        at(278, ys + 18, f"({vec[0]:+.3f}, {vec[1]:+.3f})" + unit, 10, "mono", col)
    at(278, 382, "Both arrows show direction only.", 8.7, "sans", light)
    head(437, "What to look for in the files")
    para(
        L,
        462,
        "Write the two numbers as one complex value with east as the real part. Let s be the numeric speed in km/h and h the numeric course in degrees. The candidate input convention and the intended velocity have different interpretations.",
        517,
        bottom=510,
    )
    at(63, 537, "Encoded", 9.6, "bold", gold)
    at(172, 537, "z = s [cos(h) + i sin(h)]", 11.2, "mono", ink)
    at(63, 565, "Recovered", 9.6, "bold", brand)
    at(172, 565, "v = (s / 3.6) [sin(πh/180) + i cos(πh/180)]", 10.9, "mono", ink)
    rule(L, 587, R, 587)
    head(619, "A direct code check")
    para(
        L,
        644,
        "In the deposited version 1.0 [3], lines 295–298 of buildIndividualMissionNC.py contain the course calculation. Lines 376–409 of build_final_nc.py record the output units. The same calculation appears in the linked source snapshot. This evidence motivates the test. The exact processing history of any file remains unknown.",
        517,
        bottom=707,
    )
    caption(
        L,
        727,
        "Run source_audit.py to verify the released software hashes and the Dryad identifiers.",
    )
    finish()


def inverse():
    start(3, "Recovering latent samples")
    title(95, "The information between samples")
    para(
        L,
        129,
        "A 12 Hz grid samples a path through pairs of numbers. The 4 Hz GPS observations may fall between samples. A lookup applied to every displayed pair usually acts on a mixture. The timing of each change in slope is the missing piece.",
        519,
        bottom=179,
    )
    rect(L, 193, 520, 167, fog, 9)
    v = (162, 223)
    left = lambda d: (162 - 65 * d, 223 + 67 * d)
    right = lambda d: (162 + 65 * d, 223 + 46 * d)
    a, b, c1, d = left(1.39), left(0.39), right(0.61), right(1.61)
    rule(*a, *b, ink, 2.1)
    rule(*b, *v, brand, 1.3, [3, 3])
    rule(*c1, *v, brand, 1.3, [3, 3])
    rule(*c1, *d, ink, 2.1)
    rule(*b, *c1, gold, 1.9, [4, 3])
    for p, l in zip([a, b, c1, d], ["A", "B", "C", "D"]):
        dot(*p, 3.8, ink)
        at(p[0], p[1] + 16, l, 9, "bold", ink, "center")
    dot(*v, 4.4, brand)
    at(v[0], v[1] - 11, "Hidden turn", 8.6, "bold", brand, "center")
    tag(291, 221, "One change in slope")
    para(
        291,
        246,
        "Call the three observed slopes a, b and c. If a fraction u of the middle time interval comes before the turn, its slope is a mixture.",
        253,
        11.9,
        14.4,
        bottom=291,
    )
    at(291, 311, "b = u a + (1 − u)c", 10.9, "mono")
    at(291, 335, "u = (b − c)·(a − c) / |a − c|²", 10.3, "mono")
    caption(
        L,
        382,
        "Schematic in component space. A–B and C–D show pure segments. The formula uses the real two-dimensional dot product. It also recovers a change in speed along a straight line.",
        520,
        408,
    )
    head(434, "A finite angle test")
    para(
        L,
        457,
        "Extend the first segment for u of the middle time interval. Require the projected turn to match a speed and a course on grids spaced by 0.01. To see why the course is unique, consider the difference between two candidate numbers. It is an integer multiple of 0.01 between 0.01 and 360. Its circular distance can be small only near a multiple of 2π.",
        519,
        bottom=536,
    )
    para(
        L,
        548,
        "Checking the 57 positive multiples of 2π below 360 and the initial spacing gives a minimum separation of 0.000076758 radians. That exceeds twice the acceptance tolerance of 0.00000001 radians. A stationary point has no identifiable course.",
        518,
        bottom=596,
    )
    head(625, "Abstention is part of the estimator")
    para(
        L,
        648,
        "Reject a slope change of 0.001 or less or a relative mismatch at least one part in a billion. Join recovered points only if their gap is at most 0.60 s and re-encoding reproduces every intervening sample within 0.0000001 in the archive’s numeric units. Require bracketing over the whole displacement interval. A missed turn can still fit the local model.",
        519,
        bottom=719,
    )
    finish()


def missions():
    start(4, "Mission-level evidence")
    title(94, "The full six-date comparison")
    para(
        L,
        126,
        "Each row is one reserved mission. The last three columns give displacement MSE in square metres. Coverage uses disjoint eight-second windows with valid positions and velocities throughout. The fitted map has its own two-by-two matrix and intercept for each mission.",
        519,
        bottom=173,
    )
    labels = [
        (53, "ID"),
        (92, "Oct."),
        (183, "Used / valid"),
        (256, "Covered"),
        (322, "Skill"),
        (409, "Published"),
        (483, "Fitted"),
        (556, "Recovered"),
    ]
    for j, (x, s) in enumerate(labels):
        at(x, 203, s, 8.35, "bold", light, "left" if j == 0 else "right")
    rule(L, 213, R, 213, ink)
    used = possible = 0
    for j, r in enumerate(ROWS):
        y = 232 + 22 * j
        u = r["tests"]["eight"]
        m = u["model"]
        used += u["n"]
        possible += u["eligible"]
        ratio = u["n"] / u["eligible"]
        if ratio < 0.7:
            rect(L, y - 14, 520, 21, sand)
        elif j % 2 == 0:
            rect(L, y - 14, 520, 21, fog)
        labels2 = [
            r["mission"],
            r["day"][-2:],
            f"{u['n']:,} / {u['eligible']:,}",
            f"{ratio:.1%}",
            f"{m['recovered']['skill']:.3f}",
            *[f"{m[k]['mse']:.3f}" for k in ["published", "affine", "recovered"]],
        ]
        for k, ((x, _), s) in enumerate(zip(labels, labels2)):
            at(
                x,
                y,
                s,
                9,
                "mono",
                brand if k == 7 else gold if k == 3 and ratio < 0.7 else ink,
                "left" if k == 0 else "right",
            )
    assert used == B["scored"] and possible == B["eligible"]
    rule(L, 621, R, 621, ink)
    at(53, 642, "All", 9, "bold", ink)
    vals = [
        f"{used:,} / {possible:,}",
        f"{used / possible:.1%}",
        f"{B['skill']['recovered']:.3f}",
        *[f"{M[k]:.3f}" for k in ["published", "affine", "recovered"]],
    ]
    for (x, _), s in zip(labels[2:], vals):
        at(x, 642, s, 8.95, "mono", brand, "right")
    caption(
        L,
        671,
        "Coverage below 70% is shaded orange. The preregistered 70% coverage gate applies to the pooled count. Skill is one minus squared vector error divided by observed displacement energy. The last row uses pooled counts and equal mission weights for errors and skill.",
        519,
        700,
    )
    caption(
        L,
        724,
        "Removing each trace’s mean displacement leaves a median skill of 0.501. All six date averages favor recovery.",
        519,
        740,
    )
    finish()


def challenges():
    start(5, "Alternative explanations")
    title(95, "How brittle is the result?")
    head(137, "Grid matches identify a pattern, with an important ambiguity")
    para(
        L,
        161,
        "Most accepted corners cluster extremely close to one particular grid. A rotation by the tested fraction of a radian destroys the match. A shift by its own spacing, however, leaves nearly every match intact. Position agreement and the published calculation are essential to interpreting the coordinates.",
        517,
        bottom=222,
    )
    for j, (key, label, col) in enumerate(
        [
            ("joint", "Numerical course in radians", brand),
            ("ordinary", "Conventional 0.01-degree grid", light),
            ("rotated", "Grid shifted by √2 − 1 radians", light),
            ("offset", "Grid shifted by 0.01 radians", gold),
        ]
    ):
        y = 248 + j * 22
        at(L, y, label, 9.3, "sans", col)
        rect(231, y - 8, 238, 8, fog, 1)
        if U[key]:
            rect(231, y - 8, 238 * U[key] / U["joint"], 8, col, 1)
        at(R, y, f"{U[key]:,}", 9.8, "mono", col, "right")
    caption(
        L,
        329,
        "Counts require a positive speed on the 0.01 grid as well as an angle match. Zero speeds are excluded. The two formulations agree at every one of 498,526 common nonzero corners.",
        517,
        348,
    )
    head(383, "Connections and time scale")
    for x, s in [
        (L, "Test"),
        (271, "Covered"),
        (356, "Skill"),
        (453, "vs published"),
        (R, "vs fitted"),
    ]:
        at(x, 411, s, 8.5, "bold", light, "left" if x == L else "right")
    rule(L, 421, R, 421)
    for j, (k, label) in enumerate(
        [
            ("two", "2 seconds"),
            ("eight", "8 seconds"),
            ("dense", "8 s, gaps ≤0.32 s"),
            ("loose", "8 s, gap rule only"),
            ("long", "32 seconds"),
        ]
    ):
        r = A["summaries"][k]
        y = 440 + 22 * j
        col = brand if k == "eight" else ink
        at(L, y, label, 9.3, "bold" if k == "eight" else "sans", col)
        for x, s in zip(
            [271, 356, 453, R],
            [
                f"{r['coverage']:.1%}",
                f"{r['skill']['recovered']:.3f}",
                f"{r['relative_gain']['published']:.1%}",
                f"{r['relative_gain']['affine']:.1%}",
            ],
        ):
            at(x, y, s, 9.7, "mono", col, "right")
    caption(
        L,
        555,
        "The last two columns report reductions in MSE. All 18 missions remain evaluable in all comparisons.",
        520,
        571,
    )
    head(597, "What omitted intervals cost")
    para(
        L,
        622,
        "Mission 43 covers only 335 of 780 eligible intervals. As a sensitivity check, giving every omitted interval zero motion yields 9.013 m² versus 45.485 m² using the published fields on the full eligible set. In use, the tool leaves those estimates missing.",
        518,
        bottom=672,
    )
    para(
        L,
        699,
        "The median fitted speed multiplier was 1.062 and fitted rotation was −2.59°. Neither was applied. A common receiver, lag, smoothing or course retention can cause residual error.",
        518,
        bottom=735,
    )
    finish()


def scope():
    start(6, "Reproduction and credits")
    title(95, "What the result can support")
    para(
        L,
        127,
        "Use the decoder to audit or compare specific GPS fields in the documented release. It estimates the readings consistent with one mechanism. It cannot certify raw messages, establish an instrument fault or determine whether any published scientific conclusion changes. It is unsuitable for navigation or safety decisions.",
        518,
        bottom=187,
    )
    head(218, "Independent checks and the failed learning test")
    para(
        L,
        242,
        "A second implementation on 14 development missions estimated change times from measured slopes, enumerated all angle wraps and integrated on piecewise-linear segments. A JavaScript implementation also matched interval counts, coverage and MSE on each of the 18 reserved missions.",
        518,
        bottom=306,
    )
    para(
        L,
        327,
        "A separate neural model estimated a vertical inertial product from horizontal positions. It scored 0.218 versus 0.185 for a linear estimator over seven later missions on two dates. Both the score and the 0.033 improvement missed the original 0.350 and 0.050 thresholds. This branch stopped. No learned model is used to decode velocities.",
        518,
        bottom=386,
    )
    head(422, "Reproduce the confirmation")
    caption(
        L,
        442,
        "From the package root, use a clean Python 3.12 environment. The data command retrieves 473 MB.",
    )
    rect(L, 454, 520, 77, ink, 7)
    for i, cmd in enumerate(
        [
            "python -m pip install -r requirements.txt",
            "python -B vectors/confirm.py fetch",
            "python -B vectors/confirm.py check",
        ]
    ):
        at(61, 474 + i * 20, cmd, 9.7, "mono", white)
    caption(
        L,
        553,
        "The protocol, code and gates were locked before acquisition. Detector outputs were hashed before opening position fields. Verify the study with vectors/design.md, confirmation.lock.json and forecasts.json.",
        519,
        579,
    )
    head(608, "Archive and method references")
    link(
        L,
        629,
        "[1] Rainville et al. (2023), Earth System Science Data 15, 5135–5151",
        "https://doi.org/10.5194/essd-15-5135-2023",
    )
    link(L, 647, "[2] DUNEX, Zenodo 7757991", "https://doi.org/10.5281/zenodo.7757991")
    link(225, 647, "Dryad, version 2", "https://doi.org/10.5061/dryad.hx3ffbgk0")
    link(
        L,
        665,
        "[3] Processing code v1.0, Zenodo 10198469",
        "https://doi.org/10.5281/zenodo.10198469",
    )
    link(
        291,
        665,
        "[4] VTG field reference",
        "https://www.gpsd.io/NMEA.html#_vtg_track_made_good_and_ground_speed",
    )
    link(
        422,
        665,
        "Parser v1.18.0",
        "https://github.com/Knio/pynmea2/blob/1.18.0/pynmea2/types/talker.py",
    )
    caption(
        L,
        691,
        "DUNEX measurements by E. J. Rainville, J. Thomson, M. Moulton and M. Derakhti, supported by the U.S. Coastal Research Program (USCRP) and the Field Research Facility at Duck, NC. All figures here use summary statistics or synthetic geometry.",
        516,
        718,
    )
    link(
        L,
        736,
        "Archive conditions for scholarly use and reproduction",
        "https://zenodo.org/records/7757991/files/README.md",
        8.6,
    )
    finish()


def build():
    if not __debug__:
        raise SystemExit("enable assertions")
    cli = argparse.ArgumentParser()
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    for fn in (cover, mechanism, inverse, missions, challenges, scope):
        fn()
    c.save()
    if ISSUES:
        raise RuntimeError(sorted(ISSUES))
    v = dest.getvalue()
    doc = PdfReader(io.BytesIO(v))
    assert len(doc.pages) == len(doc.outline) == 6
    pages = [page.extract_text() for page in doc.pages]
    for j, k in enumerate(
        ("82.0%", "252.40", "0.000076758", "16,994", "568,367", "0.218")
    ):
        assert k in pages[j], (k, pages[j][:120])
    print("pages", list(map(len, pages)), "bytes", len(v))
    p = HERE / "BuoyScope.pdf"
    if args.check:
        assert p.read_bytes() == v
    else:
        p.write_bytes(v)


if __name__ == "__main__":
    build()
