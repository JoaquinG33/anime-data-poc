"""Title cards drawn from the data of each work. Original shapes, no images and nothing from outside.

The same work always gets the same card: the seed is its identifier. The motif comes from the genre that the source
declares, and a work without one gets an abstract motif. Seasons of a series share the drawing and change its colours.
Colours live in the stylesheet: shapes only say which role they have (``g`` ground, ``a`` ``b`` forms, ``c`` accent,
``k`` ink), so that a card can be shown as a line drawing or painted.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Mapping
from html import escape
from itertools import pairwise
from random import Random

from markupsafe import Markup

PALETTES = 14
TURNS = 4  # ways to hand out the colours of a palette among the seasons of a series

# First match wins. The labels are the ones of the source, in Spanish or in English.
GENRES = (
    ("cockpit", ("mecha", "ciberpunk", "cyberpunk", "militar", "military")),
    ("orbit", ("ciencia ficción", "science fiction", "space", "espacial", "isekai")),
    ("rush", ("acción", "action", "spokon", "deport", "sport", "artes marciales", "martial", "superh")),
    ("moon", ("terror", "horror", "sobrenatural", "supernatural", "oscura", "dark fantasy", "misterio", "mystery",
              "vampir", "suspens", "thriller", "crim", "crím")),
    ("petals", ("romántic", "romance", "romantic", "mahō shōjo", "magical girl", "yuri", "yaoi", "harem", "ecchi")),
    ("wires", ("escolar", "school", "vida", "slice of life", "iyashikei", "drama", "coming-of-age", "lindas")),
    ("peaks", ("aventura", "adventure", "fantas", "fantás", "histór", "histor", "jidaigeki")),
    ("dots", ("comedia", "comedy", "gag", "parodia", "telecomedia", "sitcom")),
    ("cumulus", ("infantil", "children", "familia", "family", "kodomo")),
    ("waves", ("musical", "music", "idol")),
)  # fmt: skip
PLAIN = ("cuts", "waves", "blocks")  # nothing is claimed about these works

JAPANESE = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff々〆]")
SEASON_MARK = re.compile(
    r"[\s　(（【「〔-]*(?:第\s*[0-9０-９一二三四五六七八九十]+\s*(?:期|シーズン|シリーズ)|シーズン\s*[0-9０-９]+|"
    r"(?:the\s+)?(?:[0-9]+(?:st|nd|rd|th)\s+season|season\s*[0-9]+))[\s　)）】」〕]*$",
    re.IGNORECASE,
)
ASIDE = re.compile(r"^(.+?)\s*[-－―–]\s*([^-－―–]+?)\s*[-－―–]$")  # NARUTO -ナルト-
BREAKS = "のはがをにでと、。!！?？ 　・:：~～〜-－―…」』】）)]"
NEVER_FIRST = BREAKS[7:] + "ぁぃぅぇぉっゃゅょァィゥェォッャュョーン"
TALL = str.maketrans({" ": "", "　": ""})


def _n(value: float) -> str:
    return f"{value:.1f}".rstrip("0").rstrip(".")


class Sheet:
    """Shapes of one card, in drawing order."""

    def __init__(self, w: float, h: float, rng: Random):
        self.w, self.h, self.rng, self.out = w, h, rng, []
        self.u = min(w, h * 1.7) / 100  # a unit that keeps proportions in wide and in narrow cards

    def add(self, tag: str, role: str, **attrs) -> None:
        pairs = "".join(
            f' {k.replace("_", "-")}="{_n(v) if isinstance(v, int | float) else v}"' for k, v in attrs.items()
        )
        self.out.append(f'<{tag} class="{role}"{pairs}/>')

    def disc(self, role: str, x: float, y: float, r: float) -> None:
        self.add("circle", role, cx=x, cy=y, r=r)

    def box(self, role: str, x: float, y: float, w: float, h: float) -> None:
        self.add("rect", role, x=x, y=y, width=w, height=h)

    def poly(self, role: str, *points: tuple[float, float]) -> None:
        self.add("path", role, d="M" + "L".join(f"{_n(x)} {_n(y)}" for x, y in points) + "Z")

    def path(self, role: str, d: str) -> None:
        self.add("path", role, d=d)

    def spark(self, role: str, x: float, y: float, r: float) -> None:
        """The four-pointed glint of painted animation."""
        q = r * 0.12
        self.path(
            role,
            f"M{_n(x)} {_n(y - r)}Q{_n(x + q)} {_n(y - q)} {_n(x + r)} {_n(y)}Q{_n(x + q)} {_n(y + q)} {_n(x)} {_n(y + r)}"
            f"Q{_n(x - q)} {_n(y + q)} {_n(x - r)} {_n(y)}Q{_n(x - q)} {_n(y - q)} {_n(x)} {_n(y - r)}Z",
        )

    def cloud(self, light: str, shade: str, x: float, base: float, w: float, h: float) -> None:
        """Two flat tones and a scalloped edge, as a painted cumulus."""
        rng, count = self.rng, max(4, round(w / h * 3.2))
        tops = []
        for i in range(count + 1):
            t = i / count
            lift = math.sin(math.pi * min(1, max(0, t * 0.92 + 0.04))) ** 0.75
            tops.append((x + w * t, base - h * lift * rng.uniform(0.74, 1)))

        def outline(shift_x: float, shift_y: float, squash: float) -> str:
            points = [(px + shift_x, base - (base - py) * squash + shift_y) for px, py in tops]
            d = f"M{_n(points[0][0])} {_n(base)}L{_n(points[0][0])} {_n(points[0][1])}"
            for (ax, ay), (bx, by) in pairwise(points):
                r = math.hypot(bx - ax, by - ay) * 0.56
                d += f"A{_n(r)} {_n(r)} 0 0 1 {_n(bx)} {_n(by)}"
            return d + f"L{_n(points[-1][0])} {_n(base)}Z"

        self.path(shade, outline(0, 0, 1))
        self.path(light, outline(-w * 0.035, h * 0.02, 0.9))

    def ridge(self, role: str, base: float, height: float, steps: int, lit: str = "") -> None:
        rng, w, h = self.rng, self.w, self.h
        xs = [w * (i + rng.uniform(-0.28, 0.28)) / steps for i in range(steps + 1)]
        xs[0], xs[-1] = -w * 0.05, w * 1.05
        tops = [
            (x, base - height * (rng.uniform(0.55, 1) if i % 2 else rng.uniform(0, 0.28)))
            for i, x in enumerate(xs)
        ]
        self.poly(role, (-9, h + 9), *tops, (w + 9, h + 9))
        if lit:
            for i in range(1, len(tops) - 1, 2):
                (lx, ly), (px, py), (rx, ry) = tops[i - 1 : i + 2]
                # Snow or light: the top of the peak, with a broken lower edge.
                deep = rng.uniform(0.34, 0.5)
                a, b = (
                    (px + (lx - px) * deep, py + (ly - py) * deep),
                    (px + (rx - px) * deep, py + (ry - py) * deep),
                )
                mid = [(a[0] + (b[0] - a[0]) * t, max(a[1], b[1]) + height * drop) for t, drop in
                       ((0.28, 0.1), (0.46, -0.04), (0.66, 0.13), (0.84, -0.02))]  # fmt: skip
                self.poly(lit, (px, py), a, *mid, b)


def cumulus(s: Sheet) -> None:
    rng, w, h, u = s.rng, s.w, s.h, s.u
    side = rng.choice((0.2, 0.8))
    s.disc("c", w * side, h * 0.3, 13 * u)
    s.cloud("a", "b", w * (0.45 if side < 0.5 else -0.1), h * 0.98, w * 0.7, h * rng.uniform(0.62, 0.8))
    s.cloud("a", "b", w * (-0.1 if side < 0.5 else 0.5), h * 1.02, w * 0.62, h * rng.uniform(0.3, 0.42))
    for _ in range(3):
        y = h * rng.uniform(0.1, 0.5)
        s.box("a", w * rng.uniform(0, 0.8), y, w * rng.uniform(0.08, 0.2), 1.1 * u)


def wires(s: Sheet) -> None:
    """A utility pole and its cables over a summer sky: the view of half the walks home in animation."""
    rng, w, h, u = s.rng, s.w, s.h, s.u
    s.cloud("a", "b", w * rng.uniform(0.25, 0.4), h * 1.02, w * 0.9, h * rng.uniform(0.5, 0.7))
    x = w * rng.choice((0.16, 0.84))
    lean = 1.5 * u * rng.choice((-1, 1))
    s.poly(
        "k", (x - 1.5 * u, h + 5), (x - 1.1 * u + lean, -5), (x + 1.1 * u + lean, -5), (x + 1.5 * u, h + 5)
    )
    for k, y in enumerate((0.16, 0.27, 0.42)):
        arm = (15 - 3 * k) * u
        s.box("k", x - arm / 2 + lean * (1 - y), h * y, arm, 1.5 * u)
        for end in (-0.46, 0, 0.46):
            ex, ey = x + arm * end + lean * (1 - y), h * y
            s.box("c" if k == 0 else "k", ex - 0.6 * u, ey - 2.4 * u, 1.2 * u, 2.4 * u)
            for far, drop in ((-0.1 * w, 0.24), (1.1 * w, 0.2)):
                fy = ey + h * rng.uniform(-0.12, 0.06)
                s.path(
                    "l",
                    f"M{_n(ex)} {_n(ey - 2 * u)}Q{_n((ex + far) / 2)} {_n((ey + fy) / 2 + h * drop)} {_n(far)} {_n(fy)}",
                )
    s.box("k", x + 1.6 * u + lean * 0.4, h * 0.5, 5 * u, 9 * u)


def orbit(s: Sheet) -> None:
    rng, w, h, u = s.rng, s.w, s.h, s.u
    for _ in range(9):
        s.spark("a", w * rng.random(), h * rng.random(), rng.uniform(1, 3.2) * u)
    x, y, r = w * rng.choice((0.14, 0.8)), h * rng.uniform(0.62, 0.95), rng.uniform(30, 38) * u
    s.disc("b", x, y, r)
    turn = 1 if x < w / 2 else -1
    s.path("a", f"M{_n(x)} {_n(y - r)}A{_n(r)} {_n(r)} 0 0 {1 if turn > 0 else 0} {_n(x)} {_n(y + r)}"
                f"A{_n(r * 1.5)} {_n(r * 1.5)} 0 0 {0 if turn > 0 else 1} {_n(x)} {_n(y - r)}Z")  # fmt: skip
    for k, thick in ((1.42, 2.2), (1.62, 0.8)):
        s.add("ellipse", "r", cx=x, cy=y, rx=r * k, ry=r * k * 0.27, stroke_width=thick * u,
              transform=f"rotate({-16 * turn} {_n(x)} {_n(y)})")  # fmt: skip
    mx, my, mr = w * (0.72 if turn > 0 else 0.24), h * 0.24, rng.uniform(6, 9) * u
    s.disc("c", mx, my, mr)
    s.spark("c", w * (0.5 + 0.1 * turn), h * 0.16, 5 * u)


def cockpit(s: Sheet) -> None:
    """Sight of a pilot: arcs, marks and a target."""
    rng, w, h, u = s.rng, s.w, s.h, s.u
    x, y = w * rng.choice((0.28, 0.72)), h * rng.uniform(0.42, 0.58)
    s.poly("b", (0, h * 0.72), (w, h * 0.5), (w, h + 5), (0, h + 5))
    s.poly("a", (0, h * 0.86), (w, h * 0.64), (w, h * 0.68), (0, h * 0.9))
    for r, width, dash in ((40, 5, (34, 12)), (31, 1, (4, 3)), (24, 2.4, (50, 20))):
        s.add("circle", "r", cx=x, cy=y, r=r * u, stroke_width=width * u,
              stroke_dasharray=f"{_n(dash[0] * u)} {_n(dash[1] * u)}",
              transform=f"rotate({rng.randrange(360)} {_n(x)} {_n(y)})")  # fmt: skip
    s.disc("c", x, y, 9 * u)
    for angle in range(4):
        dx, dy = math.cos(angle * math.pi / 2), math.sin(angle * math.pi / 2)
        s.path(
            "l", f"M{_n(x + dx * 13 * u)} {_n(y + dy * 13 * u)}L{_n(x + dx * 48 * u)} {_n(y + dy * 48 * u)}"
        )
    for k in range(5):
        s.box("c", w * 0.04, h * 0.1 + k * 3.6 * u, rng.uniform(3, 14) * u, 1.6 * u)


def rush(s: Sheet) -> None:
    """Parallel speed lines. They never come out of a point."""
    rng, w, h, u = s.rng, s.w, s.h, s.u
    slope = rng.choice((-1, 1)) * rng.uniform(0.28, 0.42) * h

    def streak(role: str, y: float, thick: float, start: float, end: float) -> None:
        ya, yb = y + slope * (0.5 - start), y + slope * (0.5 - end)
        s.poly(role, (w * start, ya), (w * end, yb - thick / 2), (w * end, yb + thick / 2))

    s.poly(
        "b",
        (-5, h * 0.34 + slope / 2),
        (w + 5, h * 0.34 - slope / 2),
        (w + 5, h * 0.86 - slope / 2),
        (-5, h * 0.86 + slope / 2),
    )
    s.poly(
        "a",
        (-5, h * 0.44 + slope / 2),
        (w + 5, h * 0.44 - slope / 2),
        (w + 5, h * 0.72 - slope / 2),
        (-5, h * 0.72 + slope / 2),
    )
    for _ in range(16):
        start, left = rng.uniform(-0.2, 0.7), rng.random() < 0.5
        end = start + rng.uniform(0.3, 0.8)
        role = rng.choice("kkbac")
        streak(
            role,
            h * rng.uniform(-0.1, 1.1),
            rng.uniform(0.6, 4) * u,
            *((start, end) if left else (end, start)),
        )


def moon(s: Sheet) -> None:
    rng, w, h, u = s.rng, s.w, s.h, s.u
    x, y, r = w * rng.uniform(0.3, 0.7), h * 0.46, rng.uniform(30, 36) * u
    s.disc("c", x, y, r)
    for _ in range(4):
        s.disc(
            "a", x + r * rng.uniform(-0.6, 0.6), y + r * rng.uniform(-0.6, 0.5), r * rng.uniform(0.06, 0.17)
        )
    for k in range(5):
        cy, cw, ch = (
            h * (0.2 + 0.15 * k) + rng.uniform(-3, 3) * u,
            w * rng.uniform(0.3, 0.62),
            rng.uniform(3.4, 6) * u,
        )
        cx = x + w * rng.uniform(-0.5, 0.5) - cw / 2
        s.add("rect", "b" if k % 2 else "a", x=cx, y=cy, width=cw, height=ch, rx=ch / 2)
    s.ridge("k", h * 0.96, h * 0.2, 9)


def petals(s: Sheet) -> None:
    rng, w, h, u = s.rng, s.w, s.h, s.u
    s.disc("a", w * rng.choice((0.1, 0.9)), h * 0.9, 44 * u)
    for k in range(19):
        size = (rng.uniform(15, 24) if k < 4 else rng.uniform(3.5, 9)) * u
        t = rng.random()
        x, y = w * t, h * ((0.1 + 0.8 * t + rng.uniform(-0.45, 0.45)) % 1.1)
        role = "b" if k < 2 else rng.choice("abc")
        # A petal with its notch.
        s.add("path", role, transform=f"translate({_n(x)} {_n(y)}) rotate({rng.randrange(360)}) scale({_n(size)})",
              d="M0 1C-.75 .45-.7-.5-.2-.95L0-.7 .2-.95C.7-.5 .75 .45 0 1Z")  # fmt: skip


def peaks(s: Sheet) -> None:
    rng, w, h, u = s.rng, s.w, s.h, s.u
    s.disc("c", w * rng.uniform(0.2, 0.8), h * 0.34, rng.uniform(15, 20) * u)
    s.ridge("a", h * 0.72, h * 0.5, 7, "g")
    s.ridge("b", h * 0.92, h * 0.42, 6, "a")
    s.ridge("k", h * 1.02, h * 0.22, 9)
    y = h * rng.uniform(0.1, 0.25)
    for k in range(3):  # birds
        bx, by = w * 0.5 + (k * 7 - 7) * u, y + (k % 2) * 4 * u
        s.path("l", f"M{_n(bx - 2.4 * u)} {_n(by - 1.2 * u)}Q{_n(bx - u)} {_n(by - 1.6 * u)} {_n(bx)} {_n(by)}"
                    f"Q{_n(bx + u)} {_n(by - 1.6 * u)} {_n(bx + 2.4 * u)} {_n(by - 1.2 * u)}")  # fmt: skip


def dots(s: Sheet) -> None:
    """Screen tone that grows towards a corner, and a balloon."""
    rng, w, h, u = s.rng, s.w, s.h, s.u
    flip, step = rng.random() < 0.5, 6.4 * u
    x, y, r = w * (0.3 if flip else 0.7), h * 0.5, 34 * u
    spikes = 22
    points = []
    for k in range(spikes * 2):
        a, far = math.pi * k / spikes, r * (rng.uniform(1.25, 1.5) if k % 2 else 1)
        points.append((x + math.cos(a) * far * 1.25, y + math.sin(a) * far))
    s.poly("a", *points)
    rows, cols = int(h / step) + 2, int(w / step) + 2
    d = ""
    for j in range(rows):
        for i in range(cols):
            cx, cy = (i + (j % 2) / 2) * step, j * step * 0.87
            t = (cx / w if flip else 1 - cx / w) * 0.62 + (cy / h) * 0.5 - 0.34
            if t > 0.06:
                q = min(0.6, t * 0.72) * step
                d += f"M{_n(cx - q)} {_n(cy)}a{_n(q)} {_n(q)} 0 1 0 {_n(2 * q)} 0a{_n(q)} {_n(q)} 0 1 0 {_n(-2 * q)} 0"
    s.path("b", d + "Z")
    for _ in range(3):
        s.spark("c", w * rng.uniform(0.1, 0.9), h * rng.uniform(0.1, 0.4), rng.uniform(5, 9) * u)


def waves(s: Sheet) -> None:
    rng, w, h, u = s.rng, s.w, s.h, s.u
    phase, length = rng.uniform(0, 1), w * rng.uniform(0.5, 0.75)
    s.disc("c", w * rng.uniform(0.2, 0.8), h * 0.3, 15 * u)
    for k, role in enumerate("abagbk"):
        y, lift = h * (0.34 + 0.13 * k), h * (0.16 - 0.012 * k)
        x = -length * (phase + 0.23 * k) % length - length
        d = f"M{_n(x)} {_n(y)}"
        while x < w + length:
            d += f"q{_n(length / 4)} {_n(-lift)} {_n(length / 2)} 0t{_n(length / 2)} 0"
            x += length
        s.path(role, d + f"V{_n(h + 9)}H-{_n(length * 2)}Z")


def cuts(s: Sheet) -> None:
    """Flat colours split by slanted cuts."""
    rng, w, h, u = s.rng, s.w, s.h, s.u
    lean, x = rng.choice((-1, 1)) * h * rng.uniform(0.3, 0.55), w * rng.uniform(0.08, 0.2)
    for role in ("b", "a", "g", "c", "b"):
        width = w * rng.uniform(0.07, 0.3)
        s.poly(
            role,
            (x + lean / 2, -5),
            (x + width + lean / 2, -5),
            (x + width - lean / 2, h + 5),
            (x - lean / 2, h + 5),
        )
        x += width + w * rng.choice((0, 0.03, 0.06))
    s.disc("c", w * rng.uniform(0.6, 0.9), h * rng.uniform(0.25, 0.75), 11 * u)


def blocks(s: Sheet) -> None:
    rng, w, h, u = s.rng, s.w, s.h, s.u
    x = -2 * u
    for layer, role in (("far", "a"), ("near", "b")):
        x = -2 * u
        while x < w:
            bw, bh = (
                rng.uniform(9, 20) * u,
                h * (rng.uniform(0.35, 0.78) if layer == "far" else rng.uniform(0.16, 0.5)),
            )
            s.box(role, x, h - bh, bw, bh + 5)
            if layer == "near":
                d = ""
                for row in range(int(bh / (5 * u))):
                    for col in range(int(bw / (4.4 * u)) - 1):
                        if rng.random() < 0.42:
                            d += f"M{_n(x + (col * 4 + 2.4) * u)} {_n(h - bh + (row * 5 + 2.6) * u)}h{_n(2 * u)}v{_n(2.4 * u)}h{_n(-2 * u)}z"
                if d:
                    s.path("c", d)
            x += bw + rng.choice((0, 0, 2.5)) * u
    s.disc("c", w * rng.uniform(0.2, 0.8), h * 0.2, 7 * u)


MOTIFS: dict[str, Callable[[Sheet], None]] = {
    f.__name__: f
    for f in (cumulus, wires, orbit, cockpit, rush, moon, petals, peaks, dots, waves, cuts, blocks)
}


def motif(genre: str | None, seed: str) -> str:
    label = (genre or "").casefold()
    for name, words in GENRES:
        if any(word in label for word in words):
            return name
    return PLAIN[Random(seed + "plain").randrange(len(PLAIN))]


def _get(row: Mapping, key: str):
    try:
        return row[key]
    except (KeyError, IndexError):
        return None


def lettering(row: Mapping) -> str:
    """The name as it would be on screen: the Japanese one if the source has it, without its season number."""
    names = (_get(row, "series_japanese"), row["japanese"], _get(row, "series"), row["title"])
    japanese = next((n for n in names if n and JAPANESE.search(n)), None)
    name = japanese or _get(row, "series") or row["title"]
    name = SEASON_MARK.sub("", name).strip() or name
    return ASIDE.sub(r"\1 \2", name)


def _script(char: str) -> str:
    return (
        "kana"
        if "\u3040" <= char <= "\u309f"
        else "kata"
        if "\u30a0" <= char <= "\u30ff"
        else "other"
        if ord(char) < 0x2E80
        else "kanji"
    )


def _advance(text: str) -> float:
    """Width in ems of the display face, close enough: the line is fitted afterwards."""
    return sum(1.0 if ord(c) > 0x2E7F else 0.36 if c in " .,:;!'iIl|()-" else 0.72 for c in text) or 1


def _lines(text: str, most: int) -> list[str]:
    """Break where a phrase ends, and never leave a line much longer than the others."""
    width = _advance(text)
    if not JAPANESE.search(text):
        words, count = text.split(), min(most, max(1, round(width / 7)))
        lines, goal = [], width / count
        for word in words:
            if lines and (_advance(lines[-1]) + _advance(word) <= goal * 1.15 or len(lines) == most):
                lines[-1] += " " + word
            else:
                lines.append(word)
        return lines
    count = min(most, max(1, math.ceil(width / 7.5)))
    lines, rest = [], text
    for left in range(count, 1, -1):
        goal = len(rest) / left

        def cost(i: int, rest: str = rest, goal: float = goal) -> float:
            """Distance to an even split, in characters, plus what it costs to break right there."""
            before, after = rest[i - 1], rest[i]
            if after in NEVER_FIRST:
                return 99
            kind = (
                0
                if before in " 　"
                else 1
                if before in BREAKS
                else 2
                if _script(before) != _script(after)
                else 4
            )
            return abs(i - goal) + kind * 0.9

        cut = min(range(1, len(rest)), key=cost)
        lines.append(rest[:cut].strip())
        rest = rest[cut:].strip()
    return [line for line in (*lines, rest) if line]


def _column(text: str, x: float, h: float, step: float) -> str:
    """One character under another. Each is placed by hand because browsers disagree on vertical text."""
    out, size, top = [], step * 0.95, (h - step * len(text)) / 2
    for i, char in enumerate(text):
        middle = top + step * (i + 0.5)
        turn = f' transform="rotate(90 {_n(x)} {_n(middle)})"' if char in "ー〜~" else ""
        out.append(
            f'<text class="t" x="{_n(x)}" y="{_n(middle + size * 0.37)}" font-size="{_n(size)}"{turn}>{escape(char)}</text>'
        )
    return "".join(out)


def _title(s: Sheet, text: str, calm: bool) -> str:
    """Every line is set to the full measure, wider or narrower, as phototype was for the screen."""
    rng, w, h = s.rng, s.w, s.h
    text = text if len(text) <= 46 else text[:44].rstrip() + "…"
    pure = all(ord(c) > 0x2E7F for c in text.translate(TALL))
    tall = text.translate(TALL)
    if calm and pure and 2 <= len(tall) <= 5 and w > h and rng.random() < 0.7:
        return _column(tall, w * rng.choice((0.24, 0.5, 0.76)), h, min(h * 0.9 / len(tall), w * 0.3))
    lines = _lines(text, 4 if w < h * 2.4 else 2)
    room_w, room_h = w * 0.84, h * 0.8
    sizes = [min(room_w / _advance(line), room_h * 0.62) for line in lines]
    total = sum(sizes) * 1.02
    squeeze = min(1, room_h / total)
    y = (h - total * squeeze) / 2
    out = []
    for line, size in zip(lines, sizes, strict=True):
        size *= squeeze
        natural = size * _advance(line)
        fit = min(room_w, natural * 1.28)  # long and short lines meet in the same measure
        y += size * 0.88
        out.append(f'<text class="t" x="{_n(w / 2)}" y="{_n(y)}" font-size="{_n(size)}" textLength="{_n(fit)}" '
                   f'lengthAdjust="spacingAndGlyphs">{escape(line)}</text>')  # fmt: skip
        y += size * 0.14
    tilt = 0 if calm else rng.choice((-7, -5, 5))
    body = "".join(out)
    return f'<g transform="rotate({tilt} {_n(w / 2)} {_n(h / 2)})">{body}</g>' if tilt else body


def lettering_only(row: Mapping, w: int = 600, h: int = 360) -> Markup | None:
    """The Japanese name alone, for a scene. ``None`` if the source does not give it: nothing is translated here."""
    text = lettering(row)
    if not JAPANESE.search(text):
        return None
    self = look(row)
    sheet = Sheet(w, h, Random(self["seed"] + "scene"))
    return Markup(_title(sheet, text, self["motif"] in CALM))


def scene(name: str, seed: str, w: int = 1440, h: int = 420) -> Markup:
    """A motif without a title, for the pages that are not about one work."""
    sheet = Sheet(w, h, Random(seed))
    sheet.box("g", -5, -5, w + 10, h + 10)
    MOTIFS[name](sheet)
    return Markup("".join(sheet.out))


SKY = (1440, 620)


def sky(quarter: int) -> Markup:
    """Clouds of each season. The relief in front of them is not invented: see ``relief``."""
    w, h = SKY
    s = Sheet(w, h, Random(f"sky{quarter}"))
    if quarter == 3:  # the towering clouds of summer
        s.cloud("a", "b", w * 0.5, h * 0.9, w * 0.62, h * 0.74)
        s.cloud("a", "b", -w * 0.12, h * 0.96, w * 0.5, h * 0.36)
    elif quarter == 4:  # high, broken clouds
        for k in range(26):
            y = h * (0.08 + 0.022 * k)
            s.add("rect", "a" if k % 3 else "b", x=w * s.rng.uniform(-0.1, 0.9), y=y, width=w * s.rng.uniform(0.05, 0.3),
                  height=s.rng.uniform(4, 13), rx=6)  # fmt: skip
    elif quarter == 2:
        for x, size in ((0.02, 0.3), (0.42, 0.24), (0.7, 0.4)):
            s.cloud("a", "b", w * x, h * s.rng.uniform(0.5, 0.72), w * size, h * size * 0.62)
    else:
        for k in range(7):
            s.add("rect", "a" if k % 2 else "b", x=w * s.rng.uniform(-0.1, 0.8), y=h * (0.16 + 0.08 * k),
                  width=w * s.rng.uniform(0.16, 0.5), height=s.rng.uniform(10, 26), rx=13)  # fmt: skip
    return Markup("".join(s.out))


FLAKES = {1: "M0-6a6 6 0 1 0 .1 0z", 2: "M0 8C-6 4-6-4-2-8L0-6 2-8C6-4 6 4 0 8Z", 3: "M0-9Q1-1 9 0Q1 1 0 9Q-1 1-9 0Q-1-1 0-9Z",
          4: "M0 9L-1 4-7 6-5 1-9-3-4-3-3-8 0-5 3-8 4-3 9-3 5 1 7 6 1 4Z"}  # fmt: skip


def flakes(quarter: int, count: int = 26) -> list[dict]:
    """Snow, petals, glints or leaves. They fall once and stay."""
    rng = Random(f"flakes{quarter}")
    return [
        {"d": FLAKES[quarter], "x": round(rng.uniform(20, SKY[0] - 20)), "y": round(rng.uniform(20, SKY[1] * 0.8)),
         "size": round(rng.uniform(0.5, 1.7), 2), "turn": rng.randrange(360), "wait": k % 6}
        for k in range(count)
    ]  # fmt: skip


def relief(counts: Mapping[tuple[int, int], int], years: list[int], quarter: int) -> Markup:
    """A mountain range made of the catalogue: each summit is a year, and its height, how many works started.

    There is one range for each season, and the nearest one is the season on screen.
    """
    order = [(quarter + k - 1) % 4 + 1 for k in (1, 2, 3, 0)]
    top = max((counts.get((y, q), 0) for y in years for q in order), default=0) or 1
    out = []
    for depth, q in enumerate(order):
        base, height = 62 + depth * 11, 58 - depth * 6
        points = [(i + 0.5, base - height * counts.get((y, q), 0) / top) for i, y in enumerate(years)]
        line = "L".join(
            f"{_n(x)} {y:.2f}" for x, y in ((0, points[0][1] + 3), *points, (len(years), points[-1][1] + 3))
        )
        out.append(f'<path class="far-{3 - depth}" d="M0 101L{line}L{len(years)} 101Z"/>')
    return Markup("".join(out))


CALM = {"cumulus", "wires", "moon", "petals", "peaks", "waves", "orbit"}


def look(row: Mapping) -> dict:
    """Identity of a work: what it shares with its seasons, and what tells them apart."""
    family = _get(row, "parent") or row["id"]
    rng = Random(family + "palette")
    ordinal = row["ordinal"] or 1
    name = motif(_get(row, "series_genre") or _get(row, "genre"), family)
    return {
        "seed": family,
        "palette": rng.randrange(PALETTES) + 1,
        "turn": (ordinal - 1) % TURNS,
        "motif": name,
    }


def card(row: Mapping, w: int = 320, h: int = 180, *, title: bool = True) -> Markup:
    """Contents of an ``svg``. The colours are given by the classes of whoever contains it."""
    self = look(row)
    sheet = Sheet(w, h, Random(f"{self['seed']}{self['motif']}"))
    sheet.box("g", -5, -5, w + 10, h + 10)
    MOTIFS[self["motif"]](sheet)
    body = "".join(sheet.out)
    if title:
        body += _title(sheet, lettering(row), self["motif"] in CALM)
    return Markup(body)
