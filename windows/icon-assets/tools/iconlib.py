"""iconlib.py -- geometry + rendering helpers for the Diskinfer icon design.

All geometry is built from two right triangles with large rounded corners.
Coordinate space used by the generator: screen pixels, y grows downwards.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw, ImageFont

Point = tuple[float, float]

# --------------------------------------------------------------------------
# small vector helpers
# --------------------------------------------------------------------------


def sub(a: Point, b: Point) -> Point:
    return (a[0] - b[0], a[1] - b[1])


def add(a: Point, b: Point) -> Point:
    return (a[0] + b[0], a[1] + b[1])


def mul(a: Point, s: float) -> Point:
    return (a[0] * s, a[1] * s)


def dot(a: Point, b: Point) -> float:
    return a[0] * b[0] + a[1] * b[1]


def length(a: Point) -> float:
    return math.hypot(a[0], a[1])


def norm(a: Point) -> Point:
    ln = length(a)
    if ln < 1e-12:
        return (0.0, 0.0)
    return (a[0] / ln, a[1] / ln)


def norm_angle(a: float) -> float:
    """Wrap an angle into (-pi, pi]."""
    while a <= -math.pi:
        a += 2.0 * math.pi
    while a > math.pi:
        a -= 2.0 * math.pi
    return a


# --------------------------------------------------------------------------
# rounded polygon
# --------------------------------------------------------------------------


@dataclass
class ArcCorner:
    tin: Point  # tangent point on the incoming edge
    tout: Point  # tangent point on the outgoing edge
    center: Point  # arc centre
    radius: float
    a0: float  # start angle (screen coords, atan2 convention)
    a1: float  # end angle
    delta: float  # signed sweep, >0 for the clockwise polygons used here
    vertex: Point
    theta: float  # interior angle


def _corner_info(verts: list[Point], radii: list[float], i: int) -> ArcCorner:
    n = len(verts)
    p = verts[i]
    pp = verts[(i - 1) % n]
    pn = verts[(i + 1) % n]
    vp = norm(sub(pp, p))
    vn = norm(sub(pn, p))
    theta = math.acos(max(-1.0, min(1.0, dot(vp, vn))))
    r = radii[i]
    if theta >= math.pi - 1e-9 or r <= 1e-9:
        return ArcCorner(p, p, p, 0.0, 0.0, 0.0, 0.0, p, theta)
    t = r / math.tan(theta / 2.0)
    # never let two neighbouring corners eat more than the edge they share
    t_max = 0.495 * min(length(sub(pp, p)), length(sub(pn, p)))
    if t > t_max:
        t = t_max
        r = t * math.tan(theta / 2.0)
    tin = add(p, mul(vp, t))
    tout = add(p, mul(vn, t))
    bis = norm(add(vp, vn))
    center = add(p, mul(bis, r / math.sin(theta / 2.0)))
    a0 = math.atan2(tin[1] - center[1], tin[0] - center[0])
    a1 = math.atan2(tout[1] - center[1], tout[0] - center[0])
    delta = norm_angle(a1 - a0)
    return ArcCorner(tin, tout, center, r, a0, a1, delta, p, theta)


def rounded_polygon(verts: list[Point], radii: list[float], step_deg: float = 1.5) -> list[Point]:
    """Polygon outline with every corner replaced by a circular arc."""
    pts: list[Point] = []
    n = len(verts)
    for i in range(n):
        c = _corner_info(verts, radii, i)
        if c.delta == 0.0:
            pts.append(c.vertex)
            continue
        pts.append(c.tin)
        steps = max(2, int(math.ceil(abs(math.degrees(c.delta)) / step_deg)))
        for k in range(1, steps + 1):
            a = c.a0 + c.delta * (k / steps)
            pts.append(
                (
                    c.center[0] + c.radius * math.cos(a),
                    c.center[1] + c.radius * math.sin(a),
                )
            )
    return pts


def rounded_polygon_svg(verts: list[Point], radii: list[float], nd: int = 3) -> str:
    """SVG path (M/L/A/Z) for a rounded polygon. Numbers rounded to `nd`."""
    n = len(verts)
    corners = [_corner_info(verts, radii, i) for i in range(n)]
    current = corners[0].tin
    parts = [f"M {current[0]:.{nd}f} {current[1]:.{nd}f}"]
    for i in range(n):
        c = corners[i]
        if c.delta != 0.0:
            sweep = 1 if c.delta > 0 else 0
            parts.append(
                f"L {c.tin[0]:.{nd}f} {c.tin[1]:.{nd}f}"
                f" A {c.radius:.{nd}f} {c.radius:.{nd}f} 0 0 {sweep}"
                f" {c.tout[0]:.{nd}f} {c.tout[1]:.{nd}f}"
            )
        else:
            parts.append(f"L {c.vertex[0]:.{nd}f} {c.vertex[1]:.{nd}f}")
        nxt = corners[(i + 1) % n]
        parts.append(f"L {nxt.tin[0]:.{nd}f} {nxt.tin[1]:.{nd}f}")
    parts[-1] = "Z"
    # drop the duplicated closing line if it matches the start point
    return " ".join(parts)


# --------------------------------------------------------------------------
# gradients
# --------------------------------------------------------------------------


def hex_rgb(s: str) -> tuple[int, int, int]:
    s = s.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


@dataclass
class LinearGradient:
    p0: Point
    p1: Point
    stops: list  # [(t, (r,g,b)), ...] sorted by t

    @classmethod
    def from_hex(cls, p0: Point, p1: Point, stops: list[tuple[float, str]]) -> "LinearGradient":
        return cls(p0, p1, [(t, hex_rgb(c)) for t, c in stops])

    def render(self, size: tuple[int, int], dither: float = 0.5, seed: int = 20261214) -> Image.Image:
        w, h = size
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        dx = self.p1[0] - self.p0[0]
        dy = self.p1[1] - self.p0[1]
        denom = dx * dx + dy * dy
        t = ((xx - self.p0[0]) * dx + (yy - self.p0[1]) * dy) / float(denom)
        t = np.clip(t, 0.0, 1.0)
        ts = np.array([s[0] for s in self.stops], dtype=np.float32)
        cols = np.array([s[1] for s in self.stops], dtype=np.float32)
        out = np.empty((h, w, 3), dtype=np.float32)
        for ch in range(3):
            out[..., ch] = np.interp(t, ts, cols[:, ch])
        if dither > 0.0:
            rng = np.random.default_rng(seed)
            out += rng.uniform(-dither, dither, out.shape).astype(np.float32)
        arr = np.clip(np.rint(out), 0, 255).astype(np.uint8)
        return Image.fromarray(arr, "RGB")

    def css_stops(self, nd: int = 2) -> str:
        out = []
        for t, rgb in self.stops:
            out.append(
                f'<stop offset="{t*100:.{nd}f}%" '
                f'stop-color="#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"/>'
            )
        return "".join(out)


# --------------------------------------------------------------------------
# masks
# --------------------------------------------------------------------------


def polygon_mask(size: tuple[int, int], polys: list[list[Point]], ss: int = 4) -> Image.Image:
    """Anti-aliased 8-bit mask from a list of (already closed) polygons."""
    w, h = size
    big = Image.new("L", (w * ss, h * ss), 0)
    d = ImageDraw.Draw(big)
    for pts in polys:
        xy = [(int(round(x * ss)), int(round(y * ss))) for x, y in pts]
        if len(xy) >= 3:
            d.polygon(xy, fill=255)
    return big.resize((w, h), Image.Resampling.LANCZOS)


def superellipse_mask(size: tuple[int, int], n: float = 4.5, ss: int = 3,
                      inset: float = 0.0) -> Image.Image:
    """'Squircle' mask: |x/a|^n + |y/b|^n <= 1, full bleed by default."""
    w, h = size
    W, H = w * ss, h * ss
    a = (w / 2.0) * (1.0 - inset)
    b = (h / 2.0) * (1.0 - inset)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    x = (xx + 0.5 - W / 2.0) / (a * ss)
    y = (yy + 0.5 - H / 2.0) / (b * ss)
    d = np.abs(x) ** n + np.abs(y) ** n
    arr = (d <= 1.0).astype(np.uint8) * 255
    return Image.fromarray(arr, "L").resize((w, h), Image.Resampling.LANCZOS)


def superellipse_points(size: tuple[int, int], n: float = 4.5, count: int = 96) -> list[Point]:
    """Point list (size-independent) for a full-bleed squircle, y down."""
    w, h = size
    a, b = w / 2.0, h / 2.0
    pts = []
    for k in range(count):
        t = 2.0 * math.pi * k / count
        ct, st = math.cos(t), math.sin(t)
        x = math.copysign(abs(ct) ** (2.0 / n), ct) * a + w / 2.0
        y = math.copysign(abs(st) ** (2.0 / n), st) * b + h / 2.0
        pts.append((x, y))
    return pts


def superellipse_svg_path(size: tuple[int, int], n: float = 4.5, count: int = 32,
                          nd: int = 3) -> str:
    """Cubic-bezier path approximating a superellipse (Catmull-Rom conversion)."""
    pts = superellipse_points(size, n=n, count=count)
    m = len(pts)
    segs = []
    for i in range(m):
        p0 = pts[(i - 1) % m]
        p1 = pts[i]
        p2 = pts[(i + 1) % m]
        p3 = pts[(i + 2) % m]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6.0, p1[1] + (p2[1] - p0[1]) / 6.0)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6.0, p2[1] - (p3[1] - p1[1]) / 6.0)
        segs.append(
            f"C {c1[0]:.{nd}f} {c1[1]:.{nd}f} {c2[0]:.{nd}f} {c2[1]:.{nd}f} "
            f"{p2[0]:.{nd}f} {p2[1]:.{nd}f}"
        )
    return "M " + f"{pts[0][0]:.{nd}f} {pts[0][1]:.{nd}f} " + " ".join(segs) + " Z"


# --------------------------------------------------------------------------
# emblem geometry
# --------------------------------------------------------------------------


@dataclass
class Emblem:
    """Two similar right triangles, left big + right small, one diagonal channel.

    Design units: the left triangle height = h1, right = h2. Hypotenuse slope
    magnitude is r = height / width (both triangles share it, hence parallel
    hypotenuses). The perpendicular channel width is `gap`. `dx` slides the
    right triangle along the diagonal (composition parameter), `dy` follows
    from the parallel-channel constraint.
    """

    h1: float = 0.75
    h2: float = 0.50
    r: float = 1.0        # hypotenuse slope magnitude = height / width
    gap: float = 0.07     # perpendicular width of the white diagonal channel
    dx: float = 0.68      # x offset of the right triangle's BR corner
    radii_k: float = 0.105  # corner radius as fraction of the short leg

    def __post_init__(self) -> None:
        self.w1 = self.h1 / self.r
        self.w2 = self.h2 / self.r
        self.dy = self.h1 + self.h2 + self.gap * math.sqrt(1.0 + self.r * self.r) - self.r * self.dx
        # left triangle: right angle at its top-left; hypotenuse TR -> BL
        self.left = [(0.0, 0.0), (self.w1, 0.0), (0.0, self.h1)]
        # right triangle: right angle at its bottom-right; hypotenuse TR -> BL
        x, y = self.dx, self.dy
        self.right = [(x, y - self.h2), (x, y), (x - self.w2, y)]
        self.radii = [
            self.radii_k * min(self.w1, self.h1),
            self.radii_k * min(self.w2, self.h2),
        ]

    # -- geometry ---------------------------------------------------------
    def design_bbox(self) -> tuple[float, float, float, float]:
        xs = [p[0] for p in self.left + self.right]
        ys = [p[1] for p in self.left + self.right]
        return (min(xs), min(ys), max(xs), max(ys))

    def placed(self, content: float, canvas: float = 1024.0,
               center: Point | None = None) -> tuple[list[list[Point]], list[float]]:
        """Scale emblem so its long bbox side = content, centre bbox on `center`."""
        x0, y0, x1, y1 = self.design_bbox()
        bw, bh = x1 - x0, y1 - y0
        s = content / max(bw, bh)
        cx, cy = (canvas / 2.0, canvas / 2.0) if center is None else center
        ox = cx - (x0 + x1) / 2.0 * s
        oy = cy - (y0 + y1) / 2.0 * s

        def tf(p: Point) -> Point:
            return (ox + p[0] * s, oy + p[1] * s)

        left = [tf(p) for p in self.left]
        right = [tf(p) for p in self.right]
        return [left, right], [self.radii[0] * s, self.radii[1] * s]

    def info(self) -> dict:
        x0, y0, x1, y1 = self.design_bbox()
        return {
            "w1": self.w1, "h1": self.h1, "w2": self.w2, "h2": self.h2,
            "r": self.r, "gap": self.gap, "dx": self.dx, "dy": self.dy,
            "bbox_w": x1 - x0, "bbox_h": y1 - y0,
            "left": self.left, "right": self.right, "radii": self.radii,
        }


# --------------------------------------------------------------------------
# composition helpers
# --------------------------------------------------------------------------


def solid(size: tuple[int, int], color: str) -> Image.Image:
    return Image.new("RGB", size, hex_rgb(color))


def composite_masked(base: Image.Image | None, mask: Image.Image,
                     fill: Image.Image | tuple[int, int, int],
                     size: tuple[int, int]) -> Image.Image:
    if isinstance(fill, tuple):
        layer = Image.new("RGBA", size, fill + (255,))
    else:
        layer = fill.convert("RGBA")
    layer.putalpha(mask)
    if base is None:
        return layer
    return Image.alpha_composite(base, layer)


def paste_checked(img: Image.Image, color_a: str = "#FFFFFF", color_b: str = "#C9D3E3",
                  block: int = 16) -> Image.Image:
    """Composite an RGBA preview over a light checkerboard."""
    w, h = img.size
    bg = Image.new("RGB", (w, h), color_a)
    d = ImageDraw.Draw(bg)
    for y in range(0, h, block):
        for x in range(0, w, block):
            if ((x // block) + (y // block)) % 2 == 0:
                d.rectangle([x, y, x + block - 1, y + block - 1], fill=color_b)
    bg = bg.convert("RGBA")
    return Image.alpha_composite(bg, img)


FONT_REG = r"C:\Windows\Fonts\segoeui.ttf"
FONT_SB = r"C:\Windows\Fonts\segoeuib.ttf"
FONT_LIGHT = r"C:\Windows\Fonts\segoeuil.ttf"


def font(path: str = FONT_REG, size: int = 16) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def text_center(d: ImageDraw.ImageDraw, xy: Point, s: str, f: ImageFont.FreeTypeFont,
                fill=(255, 255, 255, 255)) -> None:
    box = d.textbbox((0, 0), s, font=f)
    d.text((xy[0] - (box[2] - box[0]) / 2.0, xy[1] - (box[3] - box[1]) / 2.0 - box[1]),
           s, font=f, fill=fill)


# --------------------------------------------------------------------------
# preview montage backdrop
# --------------------------------------------------------------------------


def make_panel(size: tuple[int, int], bg: str | Image.Image, radius: int = 18,
               border: str | None = None) -> Image.Image:
    w, h = size
    if isinstance(bg, str):
        base = Image.new("RGB", (w, h), hex_rgb(bg))
    else:
        base = bg.convert("RGB")
    base = base.convert("RGBA")
    if radius > 0:
        m = Image.new("L", (w, h), 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
        out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        out.paste(base, (0, 0), m)
        if border:
            ImageDraw.Draw(out).rounded_rectangle(
                [0, 0, w - 1, h - 1], radius=radius, outline=hex_rgb(border) + (255,), width=1)
        return out
    return base
