"""make_icons.py -- Diskinfer new app icon: full asset generator.

Design (design units: master canvas = 1024 px, graphic bbox = 800 px):
  * two similar right triangles
      - left  (big):   right angle top-left,    legs 0.75 x 0.75
      - right (small): right angle bottom-right, legs 0.50 x 0.50
  * both hypotenuses slope -1 (parallel, 45 deg diagonal channel), channel
    perpendicular width 0.085
  * bottom edges aligned (right triangle bottom = left triangle bottom)
  * every corner is a circular arc, radius = 0.09 x the triangle's short leg
  * fill: linear gradient #0B1E3A -> #1E4FD8 -> #2F6BFF along the 45 deg diagonal

Run:  python make_icons.py [output_dir]
"""
from __future__ import annotations

import json
import math
import os
import shutil
import sys

from PIL import Image, ImageDraw, ImageFont

import iconlib as il

# ---------------------------------------------------------------------------
# master parameters
# ---------------------------------------------------------------------------

CANVAS = 1024

DESIGN = dict(h1=0.75, h2=0.50, r=1.00, gap=0.085, dx=0.6202, radii_k=0.09)
EMB = il.Emblem(**DESIGN)

MARK_GRADIENT = [(0.00, "#0B1E3A"), (0.48, "#1E4FD8"), (1.00, "#2F6BFF")]
BG_GRADIENT = [(0.00, "#0B1E3A"), (0.55, "#12306E"), (1.00, "#1E4FD8")]
LIGHT_BG_GRADIENT = [(0.00, "#FFFFFF"), (0.55, "#F4F8FF"), (1.00, "#DCE7FA")]
ADAPTIVE_BG_GRADIENT = [(0.00, "#08172E"), (0.55, "#0B1E3A"), (1.00, "#1E4FD8")]

CONTENT = dict(   # graphic (emblem bbox long side) as a fraction of the canvas
    master=800 / CANVAS,
    mark_white=800 / CANVAS,
    squircle=0.70,
    play=0.68,
    legacy=0.68,
    ico=0.92,
    ico_dark=0.70,
    adaptive_fg=0.432,   # bbox diagonal = 66dp safe circle (626.5 px of 1024)
)

SQUIRCLE_N = 4.5

ICO_SIZES = [16, 24, 32, 48, 64, 128, 256]

WHITE = (255, 255, 255)

FONTS = {}


def F(path: str, size: int) -> ImageFont.FreeTypeFont:
    key = (path, size)
    if key not in FONTS:
        FONTS[key] = ImageFont.truetype(path, size)
    return FONTS[key]


F_LAT = r"C:\Windows\Fonts\segoeui.ttf"
F_LATB = r"C:\Windows\Fonts\segoeuib.ttf"
F_CN = r"C:\Windows\Fonts\msyh.ttc"
F_CNB = r"C:\Windows\Fonts\simhei.ttf"   # msyhbd.ttc face 0 misses many CJK glyphs


# ---------------------------------------------------------------------------
# geometry helpers
# ---------------------------------------------------------------------------


def placed(canvas: float, content: float, center=None):
    return EMB.placed(content=content, canvas=canvas, center=center)


def mark_polys(left, right, rad_l, rad_r):
    return [il.rounded_polygon(left, [rad_l] * 3), il.rounded_polygon(right, [rad_r] * 3)]


def bbox_of(polys):
    xs = [p[0] for poly in polys for p in poly]
    ys = [p[1] for poly in polys for p in poly]
    return min(xs), min(ys), max(xs), max(ys)


def mark_geometry(canvas: float, content: float, center=None):
    """Placed rounded polygons, centred on their *visible* (rounded) bbox."""
    (left, right), (rl, rr) = placed(canvas, content, center)
    polys = mark_polys(left, right, rl, rr)
    x0, y0, x1, y1 = bbox_of(polys)
    cx, cy = (canvas / 2.0, canvas / 2.0) if center is None else center
    dx, dy = cx - (x0 + x1) / 2.0, cy - (y0 + y1) / 2.0
    left = [(x + dx, y + dy) for x, y in left]
    right = [(x + dx, y + dy) for x, y in right]
    polys = mark_polys(left, right, rl, rr)
    return left, right, rl, rr, polys


def render_mark(canvas: int, content: float, fill: str = "gradient", ss: int = 4,
                center=None, gradient_stops=None) -> Image.Image:
    """RGBA image of the two-triangle mark."""
    left, right, rl, rr, polys = mark_geometry(canvas, content, center)
    mask = il.polygon_mask((canvas, canvas), polys, ss=ss)
    if fill == "gradient":
        x0, y0, x1, y1 = bbox_of(polys)
        grad = il.LinearGradient.from_hex(
            (x0, y0), (x1, y1), gradient_stops or MARK_GRADIENT
        ).render((canvas, canvas), dither=0.5)
        layer = grad.convert("RGBA")
        layer.putalpha(mask)
    elif fill == "white":
        layer = Image.new("RGBA", (canvas, canvas), WHITE + (255,))
        layer.putalpha(mask)
    else:
        raise ValueError(fill)
    return layer


def render_squircle(canvas: int, mark_content: float, dark: bool = True,
                    ss: int = 3, mark_ss: int = 4) -> Image.Image:
    """Full-bleed squircle app icon (gradient background + mark)."""
    sq = il.superellipse_mask((canvas, canvas), n=SQUIRCLE_N, ss=ss)
    stops = BG_GRADIENT if dark else LIGHT_BG_GRADIENT
    bg = il.LinearGradient.from_hex((0, 0), (canvas, canvas), stops).render(
        (canvas, canvas), dither=0.4
    )
    icon = il.composite_masked(None, sq, bg, (canvas, canvas))
    mark = render_mark(canvas, mark_content, fill="white" if dark else "gradient",
                       ss=mark_ss)
    return Image.alpha_composite(icon, mark)


# ---------------------------------------------------------------------------
# SVG
# ---------------------------------------------------------------------------


def build_master_svg(path: str) -> None:
    left, right, rl, rr, pl = mark_geometry(CANVAS, CONTENT["master"] * CANVAS)
    d_left = il.rounded_polygon_svg(left, [rl] * 3)
    d_right = il.rounded_polygon_svg(right, [rr] * 3)
    x0, y0, x1, y1 = bbox_of(pl)
    g = il.LinearGradient.from_hex((x0, y0), (x1, y1), MARK_GRADIENT)
    svg = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">
  <!-- Diskinfer icon master (transparent), 2026-12.
       Two similar right triangles with parallel 45deg hypotenuses and a uniform
       diagonal channel; every corner is a circular arc (r = 9% of the short leg).
       Left triangle: legs 0.75 x 0.75 (bbox 0..0.75 design units), right: 0.50 x 0.50,
       bottom edges aligned, channel perpendicular width 0.085. -->
  <defs>
    <linearGradient id="dk-blue" gradientUnits="userSpaceOnUse"
                    x1="{g.p0[0]:.3f}" y1="{g.p0[1]:.3f}" x2="{g.p1[0]:.3f}" y2="{g.p1[1]:.3f}">
      {g.css_stops()}
    </linearGradient>
  </defs>
  <g fill="url(#dk-blue)">
    <path d="{d_left}"/>
    <path d="{d_right}"/>
  </g>
</svg>
'''
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(svg)


def build_squircle_svg(path: str, dark: bool = True) -> None:
    content = CONTENT["squircle"] * CANVAS
    left, right, rl, rr, polys = mark_geometry(CANVAS, content)
    d_left = il.rounded_polygon_svg(left, [rl] * 3)
    d_right = il.rounded_polygon_svg(right, [rr] * 3)
    x0, y0, x1, y1 = bbox_of(polys)
    mg = il.LinearGradient.from_hex((x0, y0), (x1, y1), MARK_GRADIENT)
    bg_stops = BG_GRADIENT if dark else LIGHT_BG_GRADIENT
    bg = il.LinearGradient.from_hex((0, 0), (CANVAS, CANVAS), bg_stops)
    sq_path = il.superellipse_svg_path((CANVAS, CANVAS), n=SQUIRCLE_N, count=32)
    mark_fill = "#FFFFFF" if dark else "url(#mark-blue)"
    svg = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">
  <!-- Diskinfer squircle icon ({"deep-blue gradient background + white mark" if dark else "light background + gradient mark"}). -->
  <defs>
    <linearGradient id="bg-blue" gradientUnits="userSpaceOnUse"
                    x1="0" y1="0" x2="1024" y2="1024">
      {bg.css_stops()}
    </linearGradient>
    <linearGradient id="mark-blue" gradientUnits="userSpaceOnUse"
                    x1="{mg.p0[0]:.3f}" y1="{mg.p0[1]:.3f}" x2="{mg.p1[0]:.3f}" y2="{mg.p1[1]:.3f}">
      {mg.css_stops()}
    </linearGradient>
  </defs>
  <path d="{sq_path}" fill="url(#bg-blue)"/>
  <g fill="{mark_fill}">
    <path d="{d_left}"/>
    <path d="{d_right}"/>
  </g>
</svg>
'''
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(svg)


# ---------------------------------------------------------------------------
# ICO writer (Pillow save, pre-rendered frames -> PNG-compressed entries)
# ---------------------------------------------------------------------------


def save_ico(frames: dict[int, Image.Image], path: str) -> None:
    sizes = sorted(frames)
    main = frames[256]
    others = [frames[s] for s in sizes if s != 256]
    main.save(path, format="ICO", sizes=[(s, s) for s in sizes], append_images=others)


def ico_frames(make_frame) -> dict[int, Image.Image]:
    return {s: make_frame(s) for s in ICO_SIZES}


# ---------------------------------------------------------------------------
# small drawing helpers
# ---------------------------------------------------------------------------


def checker_bg(size, a="#FFFFFF", b="#DDE4F0", block=16):
    w, h = size
    img = Image.new("RGBA", (w, h), il.hex_rgb(a) + (255,))
    d = ImageDraw.Draw(img)
    for y in range(0, h, block):
        for x in range(0, w, block):
            if ((x // block) + (y // block)) % 2 == 0:
                d.rectangle([x, y, x + block - 1, y + block - 1], fill=il.hex_rgb(b) + (255,))
    return img


def panel(size, color, radius=18, border=None, bg_img=None):
    w, h = size
    if bg_img is not None:
        base = bg_img.convert("RGBA").resize((w, h))
    else:
        base = Image.new("RGBA", (w, h), il.hex_rgb(color) + (255,))
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.paste(base, (0, 0), m)
    if border:
        ImageDraw.Draw(out).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius,
                                              outline=il.hex_rgb(border) + (255,), width=1)
    return out


def paste(dst: Image.Image, src: Image.Image, x, y):
    dst.alpha_composite(src, (int(round(x)), int(round(y))))


def paste_center(dst, src, cx, cy):
    paste(dst, src, cx - src.width / 2, cy - src.height / 2)


def scaled(img, size, resample=Image.Resampling.LANCZOS):
    return img.resize((size, size), resample)


def gradient_panel(size, stops):
    return il.LinearGradient.from_hex((0, 0), (size[0], size[1]), stops).render(size).convert("RGBA")


# ---------------------------------------------------------------------------
# README
# ---------------------------------------------------------------------------


def write_readme(out: str) -> None:
    left, right, rl, rr, polys = mark_geometry(CANVAS, CONTENT["master"] * CANVAS)
    L, R = left, right
    x0, y0, x1, y1 = bbox_of(polys)
    readme = f"""# Diskinfer 新图标 · icon assets

设计：两个同向直角三角形（左大右小），45° 平行斜边 + 均匀白色斜缝负空间，
主题色深蓝对角渐变，所有角为大圆角。所有文件为 sRGB，PNG 带 alpha。

## 几何参数（master 1024 坐标系）

| 项目 | 数值 |
|---|---|
| 画布 | 1024 x 1024 px |
| 可见图形 bbox | {x1 - x0:.0f} x {y1 - y0:.0f} px（倒圆后的实际外接框），左右留白 {x0:.0f} px、上下留白 {y0:.0f} px |
| 理论顶点 bbox | 800 x 800 px（虚线框；顶点为未倒圆的理论尖角） |
| 左三角（大） | 直角在左上，直角边 0.75 x 0.75 设计单位 = 800 x 800 px |
| 左三角理论顶点 | TL({L[0][0]:.0f},{L[0][1]:.0f}) · TR({L[1][0]:.0f},{L[1][1]:.0f}) · BL({L[2][0]:.0f},{L[2][1]:.0f}) |
| 右三角（小） | 直角在右下，直角边 0.50 x 0.50 = 533 x 533 px |
| 右三角理论顶点 | TR({R[0][0]:.0f},{R[0][1]:.0f}) · BR({R[1][0]:.0f},{R[1][1]:.0f}) · BL({R[2][0]:.0f},{R[2][1]:.0f}) |
| 斜边 | 两条均 TR→BL，斜率 -1（45°），互相平行 |
| 斜缝宽度 | 垂直宽 91 px（轴向 128 px），均匀一致 |
| 对齐 | 两三角底边对齐（右三角底边 = 左三角底边） |
| 圆角 | 每个角为圆弧，R = 短边 x 9%；左 R={rl:.0f} px，右 R={rr:.0f} px |
| 渐变（mark） | #0B1E3A 0% → #1E4FD8 48% → #2F6BFF 100%，45° 左上→右下，覆盖可见图形 bbox |
| 渐变（深色底） | #0B1E3A 0% → #12306E 55% → #1E4FD8 100%，覆盖整个方形 |

> 说明：三角形尖角倒圆后，可见外接框比"理论顶点 bbox"窄（左尖角/右下尖角被圆角内切），
> 输出时按**可见外接框**做视觉居中对齐（Gravity=center），因此左右留白对称。

设计关系：`右三角 dx = h2 + gap*sqrt(2)`（底边对齐）。修改 `tools/make_icons.py`
顶部 `DESIGN` / `CONTENT` 即可整体重生成。

## 文件清单

### master/
- `diskinfer-icon-master-1024.png` — **1024 透明底 master**（渐变图形，四周 112 px 留白）
- `diskinfer-icon-master.svg` — **可编辑 SVG 源文件**（path + linearGradient，纯矢量）
- `diskinfer-icon-mark-white-1024.png` — 白色图形 + 透明底（深色背景用）
- `diskinfer-icon-squircle-dark-1024.png/.svg` — 方圆形深色主图标（深蓝渐变底 + 白图形，图形占 70%）
- `diskinfer-icon-squircle-light-1024.png/.svg` — 方圆形浅色备选（浅底 + 蓝渐变图形）
- `design-spec.png` — 几何标注图（坐标/半径/斜缝/gradient）
- `icon-params.json` — 全部关键参数的机器可读版本

### windows/
- `diskinfer.ico` — **Windows 多尺寸 ICO**：16/24/32/48/64/128/256，PNG 压缩内嵌，
  透明底 + 渐变图形（图形占 92%，视觉占满）；每档按矢量重新渲染，小尺寸清晰
- `diskinfer-dark.ico` — 备选：方圆形深色底 + 白图形（深色任务栏更醒目）
- `diskinfer-icon-1024.png` — ICO 的 1024 px 预览源图（透明）
- `ico-preview.png` — 各尺寸实际大小 + 4x 像素检查

### android/
- `adaptive/ic_launcher_foreground-1024.png` — **adaptive 前景层**（透明底，白色图形，
  图形外接圆位于 66dp 安全区内，content 442 px = 层 43.2%）
- `adaptive/ic_launcher_background-1024.png` — **adaptive 背景层**（1024 全出血深蓝渐变）
- `adaptive/ic_launcher_monochrome-1024.png` — Android 13 主题图标单色层（白图形）
- `adaptive/adaptive-preview.png` — 前景/背景/合成 + circle/squircle/rounded 遮罩预览
- `adaptive-light/` — 浅色备选（浅底 + 蓝渐变图形）
- `adaptive-density/mipmap-{{mdpi,hdpi,xhdpi,xxhdpi,xxxhdpi}}/` — 108/162/216/324/432 px
  的 `ic_launcher_foreground/background/monochrome.png`（108dp 分密度层，直接可拷）
- `mipmap-{{mdpi,hdpi,xhdpi,xxhdpi,xxxhdpi}}/ic_launcher.png` — 传统图标 **48/72/96/144/192 px**
  （方圆形深色底 + 白图形，图形占 68%）
- `mipmap-anydpi-v26/ic_launcher.xml` — adaptive-icon XML（引用 @mipmap 图层）
- `play/play-store-512.png` — **512x512 Play 商店图**（不透明方底，商店自动圆角）
- `play/play-store-512-rounded.png` — 512 圆角预览版

### tools/
- `make_icons.py` / `iconlib.py` — 生成脚本（Pillow + numpy，无 cairosvg 依赖）
  重新生成：`python tools/make_icons.py <输出目录>`

### preview.png
拼图：透明/深色/浅色三种呈现 + 256/128/64/48 实际尺寸（深色/浅色底）+
Android 遮罩预览 + Play 512 + 16/24/32 像素放大检查。

## 接入方法

### Android（mipmap 目录命名）
1. 传统图标：把 `android/mipmap-*/ic_launcher.png` 分别拷到
   `app/src/main/res/mipmap-mdpi|hdpi|xhdpi|xxhdpi|xxxhdpi/ic_launcher.png`
   （覆盖现有文件；目录名必须完全一致）。
2. Adaptive 图标：把 `android/adaptive-density/mipmap-*/` 里的三个 PNG 拷到
   `app/src/main/res/mipmap-*/`，把 `android/mipmap-anydpi-v26/ic_launcher.xml`
   拷到 `app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml`（引用 @mipmap 图层，
   替换原有的 @color/@drawable 版本；原有 drawable/ic_launcher_*.xml 可删除）。
3. `AndroidManifest.xml` 的 `android:icon="@mipmap/ic_launcher"` / `roundIcon` 不用改
   （本工程 minSdk 26，启动器统一走 adaptive XML + 遮罩）。
4. Play 商店图标上传 `android/play/play-store-512.png`（不透明 512 方图）。

### Windows（WinUI / Win32）
1. **WinUI 3 / WPF / WinForms**：把 `windows/diskinfer.ico` 放到项目（如
   `Assets/diskinfer.ico`），在 .csproj 中加
   `<ApplicationIcon>Assets\\diskinfer.ico</ApplicationIcon>`（exe 图标 / 任务栏 / 资源管理器）。
2. 运行时窗口图标：`AppWindow.SetIcon(Path.Combine(AppContext.BaseDirectory, "Assets", "diskinfer.ico"));`
   （WinForms 亦可 `Form.Icon = new Icon(path)`）。
3. 打包 MSIX 时：`Package.appxmanifest` 的 Square44x44/Square150x150/StoreLogo 等
   用 master PNG 缩放导出；本目录的 `diskinfer-icon-1024.png` 可直接作为源图。
4. 深色任务栏更醒目可用 `windows/diskinfer-dark.ico`；Python/PyInstaller 用
   `--icon windows/diskinfer.ico`。

## 说明
- 颜色模式 sRGB；PNG 均带 alpha；ICO 全部为 PNG 压缩内嵌条目（Pillow 写入）。
- 未修改 Diskinfer 现有源码/资源，所有产物仅在本目录。
- 若要微调斜率/比例/缝宽/圆角：改 `tools/make_icons.py` 顶部参数后重跑；
  `icon-params.json` 会同步更新。
"""
    with open(os.path.join(out, "README.md"), "w", encoding="utf-8") as fh:
        fh.write(readme)


# ---------------------------------------------------------------------------
# asset construction
# ---------------------------------------------------------------------------


def make_assets(out: str) -> None:
    for sub in ("master", "windows", "android/adaptive", "android/adaptive-light",
                "android/adaptive-density", "android/mipmap-anydpi-v26", "android/play",
                "tools"):
        os.makedirs(os.path.join(out, sub), exist_ok=True)

    # ---------------- master ----------------
    master = render_mark(CANVAS, CONTENT["master"] * CANVAS, "gradient")
    master.save(os.path.join(out, "master", "diskinfer-icon-master-1024.png"))
    build_master_svg(os.path.join(out, "master", "diskinfer-icon-master.svg"))

    white_mark = render_mark(CANVAS, CONTENT["mark_white"] * CANVAS, "white")
    white_mark.save(os.path.join(out, "master", "diskinfer-icon-mark-white-1024.png"))

    sq_dark = render_squircle(CANVAS, CONTENT["squircle"] * CANVAS, dark=True)
    sq_dark.save(os.path.join(out, "master", "diskinfer-icon-squircle-dark-1024.png"))
    build_squircle_svg(os.path.join(out, "master", "diskinfer-icon-squircle-dark.svg"), dark=True)

    sq_light = render_squircle(CANVAS, CONTENT["squircle"] * CANVAS, dark=False)
    sq_light.save(os.path.join(out, "master", "diskinfer-icon-squircle-light-1024.png"))
    build_squircle_svg(os.path.join(out, "master", "diskinfer-icon-squircle-light.svg"), dark=False)

    # ---------------- windows ----------------
    ico_1024 = render_mark(CANVAS, CONTENT["ico"] * CANVAS, "gradient")
    ico_1024.save(os.path.join(out, "windows", "diskinfer-icon-1024.png"))
    save_ico(ico_frames(lambda s: render_mark(s, CONTENT["ico"] * s, "gradient",
                                              ss=max(4, min(8, 96 // s)))),
             os.path.join(out, "windows", "diskinfer.ico"))
    save_ico(ico_frames(lambda s: render_squircle(s, CONTENT["ico_dark"] * s, dark=True,
                                                  ss=4, mark_ss=8)),
             os.path.join(out, "windows", "diskinfer-dark.ico"))

    # ---------------- android adaptive ----------------
    def adaptive_pair(fg_fill: str, bg_stops, sub: str):
        size = CANVAS
        bg = il.LinearGradient.from_hex((0, 0), (size, size), bg_stops).render(
            (size, size), dither=0.4)
        bg.save(os.path.join(out, "android", sub, "ic_launcher_background-1024.png"))
        fg = render_mark(size, CONTENT["adaptive_fg"] * size, fg_fill)
        fg.save(os.path.join(out, "android", sub, "ic_launcher_foreground-1024.png"))

    adaptive_pair("white", ADAPTIVE_BG_GRADIENT, "adaptive")
    adaptive_pair("gradient", LIGHT_BG_GRADIENT, "adaptive-light")
    mono = render_mark(CANVAS, CONTENT["adaptive_fg"] * CANVAS, "white")
    mono.save(os.path.join(out, "android", "adaptive", "ic_launcher_monochrome-1024.png"))

    # adaptive density layers (mdpi 108 ... xxxhdpi 432)
    dens = {"mdpi": 108, "hdpi": 162, "xhdpi": 216, "xxhdpi": 324, "xxxhdpi": 432}
    for dpi, size in dens.items():
        d = os.path.join(out, "android", "adaptive-density", f"mipmap-{dpi}")
        os.makedirs(d, exist_ok=True)
        bg = il.LinearGradient.from_hex((0, 0), (size, size), ADAPTIVE_BG_GRADIENT).render(
            (size, size), dither=0.3)
        bg.save(os.path.join(d, "ic_launcher_background.png"))
        fg = render_mark(size, CONTENT["adaptive_fg"] * size, "white", ss=4)
        fg.save(os.path.join(d, "ic_launcher_foreground.png"))
        fg.save(os.path.join(d, "ic_launcher_monochrome.png"))

    # legacy mipmaps
    for dpi, size in {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144,
                      "xxxhdpi": 192}.items():
        d = os.path.join(out, "android", f"mipmap-{dpi}")
        os.makedirs(d, exist_ok=True)
        render_squircle(size, CONTENT["legacy"] * size, dark=True,
                        ss=4, mark_ss=4).save(os.path.join(d, "ic_launcher.png"))

    xml = """<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@mipmap/ic_launcher_background" />
    <foreground android:drawable="@mipmap/ic_launcher_foreground" />
    <monochrome android:drawable="@mipmap/ic_launcher_monochrome" />
</adaptive-icon>
"""
    with open(os.path.join(out, "android", "mipmap-anydpi-v26", "ic_launcher.xml"),
              "w", encoding="utf-8") as fh:
        fh.write(xml)

    # play store
    play = gradient_panel((512, 512), ADAPTIVE_BG_GRADIENT)
    play = Image.alpha_composite(play, render_mark(512, CONTENT["play"] * 512, "white"))
    play.convert("RGB").save(os.path.join(out, "android", "play", "play-store-512.png"))
    rounded = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    sqm = il.superellipse_mask((512, 512), n=SQUIRCLE_N, ss=3)
    rounded.alpha_composite(il.composite_masked(None, sqm, play.convert("RGB"), (512, 512)))
    rounded.save(os.path.join(out, "android", "play", "play-store-512-rounded.png"))

    # ---------------- params json ----------------
    write_params(os.path.join(out, "master", "icon-params.json"))

    # ---------------- annotated spec + previews ----------------
    render_design_spec(os.path.join(out, "master", "design-spec.png"))
    render_ico_preview(os.path.join(out, "windows", "ico-preview.png"))
    render_adaptive_preview(os.path.join(out, "android", "adaptive", "adaptive-preview.png"))
    render_preview(out)
    write_readme(out)
    # keep the generator with the assets (reproducible builds)
    here = os.path.dirname(os.path.abspath(__file__))
    for f in ("make_icons.py", "iconlib.py"):
        shutil.copy2(os.path.join(here, f), os.path.join(out, "tools", f))
    print("assets written to", out)


# ---------------------------------------------------------------------------
# params dump
# ---------------------------------------------------------------------------


def placed_coords(content_frac: float):
    left, right, rl, rr, polys = mark_geometry(CANVAS, content_frac * CANVAS)
    vx = [p[0] for p in left + right]
    vy = [p[1] for p in left + right]
    x0, y0, x1, y1 = bbox_of(polys)
    return dict(
        left=[[round(x, 2), round(y, 2)] for x, y in left],
        right=[[round(x, 2), round(y, 2)] for x, y in right],
        radius_left=round(rl, 2), radius_right=round(rr, 2),
        bbox=[round(v, 2) for v in (x0, y0, x1, y1)],
        visual_size=[round(x1 - x0, 2), round(y1 - y0, 2)],
        vertex_bbox=[round(min(vx), 2), round(min(vy), 2),
                     round(max(vx), 2), round(max(vy), 2)],
    )


def write_params(path: str) -> None:
    master = placed_coords(CONTENT["master"])
    sq = placed_coords(CONTENT["squircle"])
    ad = placed_coords(CONTENT["adaptive_fg"])
    L, R = EMB.left, EMB.right
    scale = CONTENT["master"] * CANVAS / EMB.design_bbox()[2]
    params = {
        "design": {
            "note": "normalised design units (bbox = 0.75 x 0.75); master canvas 1024 px, graphic bbox 800 px",
            "left_triangle": {
                "vertices": [[round(v, 4) for v in p] for p in L],
                "right_angle": "top-left", "legs": {"width": round(EMB.w1, 4),
                                                    "height": round(EMB.h1, 4)},
                "hypotenuse": "TR -> BL, slope -1",
            },
            "right_triangle": {
                "vertices": [[round(v, 4) for v in p] for p in R],
                "right_angle": "bottom-right", "legs": {"width": round(EMB.w2, 4),
                                                       "height": round(EMB.h2, 4)},
                "hypotenuse": "TR -> BL, slope -1 (parallel to the left one)",
            },
            "bottom_edges_aligned": True,
            "dx_formula": "dx = h2 + gap*sqrt(1+r^2)",
            "channel_width_perpendicular": DESIGN["gap"],
            "channel_width_axis": round(DESIGN["gap"] * math.sqrt(2), 4),
            "corner_rule": "circular arc, radius = 0.09 x triangle short leg, same on all 3 corners",
            "radius_left_design": round(EMB.radii[0], 4),
            "radius_right_design": round(EMB.radii[1], 4),
            "bbox_design": [round(v, 4) for v in EMB.design_bbox()],
            "radii_k": DESIGN["radii_k"],
        },
        "gradient": {
            "direction": "45 deg, top-left -> bottom-right; sRGB",
            "mark_stops": [{"offset": t, "color": c} for t, c in MARK_GRADIENT],
            "background_stops": [{"offset": t, "color": c} for t, c in BG_GRADIENT],
            "adaptive_background_stops": [{"offset": t, "color": c}
                                          for t, c in ADAPTIVE_BG_GRADIENT],
            "note": "mark gradient is defined over the emblem bounding box (userSpaceOnUse); "
                    "background gradient spans the full canvas",
        },
        "master_1024": {
            "content_px": round(CONTENT["master"] * CANVAS, 2),
            **master,
            "note": "content = vertex-bbox side; visible/rounded bbox is narrower (see visual_size)",
            "scale_px_per_design_unit": round(scale, 2),
            "channel_px": round(DESIGN["gap"] * scale, 2),
            "channel_px_axis": round(DESIGN["gap"] * math.sqrt(2) * scale, 2),
        },
        "squircle_1024": {"content_px": round(CONTENT["squircle"] * CANVAS, 2),
                          "squircle_n": SQUIRCLE_N, **sq},
        "adaptive_1024": {"content_px": round(CONTENT["adaptive_fg"] * CANVAS, 2),
                          "safe_circle_px": round(66 / 108 * CANVAS, 1), **ad},
        "sizes": {
            "windows_ico": ICO_SIZES,
            "windows_ico_content_frac": CONTENT["ico"],
            "android_mipmap": {"mdpi": 48, "hdpi": 72, "xhdpi": 96,
                               "xxhdpi": 144, "xxxhdpi": 192},
            "android_mipmap_content_frac": CONTENT["legacy"],
            "adaptive_layer_dp": 108,
            "adaptive_density_px": {"mdpi": 108, "hdpi": 162, "xhdpi": 216,
                                    "xxhdpi": 324, "xxxhdpi": 432},
            "adaptive_fg_content_frac": CONTENT["adaptive_fg"],
            "adaptive_fg_visual_bbox_px": ad["visual_size"],
            "adaptive_fg_bbox_diagonal_px": round(math.hypot(*ad["visual_size"]), 1),
            "play_store": 512,
        },
    }
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(params, fh, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------------------
# annotated design spec
# ---------------------------------------------------------------------------


def render_design_spec(path: str) -> None:
    W, H = 1620, 1240
    img = Image.new("RGB", (W, H), il.hex_rgb("#F7F9FD"))
    d = ImageDraw.Draw(img)
    d.text((48, 34), "Diskinfer 图标几何规范 / icon geometry spec", font=F(F_CNB, 34),
           fill=il.hex_rgb("#13224A"))
    d.text((48, 80),
           "1024x1024 master · 理论顶点 bbox 800x800 px（可见 698x800）· 左三角 0.75x0.75 · 右三角 0.50x0.50 · "
           "斜边斜率 -1 (45°) · 圆角 R=9% 短边",
           font=F(F_CN, 18), fill=il.hex_rgb("#33456F"))

    S = 880
    ox, oy = 60, 150
    scale = S / CANVAS
    d.rectangle([ox, oy, ox + S, oy + S], fill=(255, 255, 255), outline=il.hex_rgb("#C9D3E6"))
    for f in (0.1, 0.9):
        p = ox + f * S
        d.line([p, oy, p, oy + S], fill=il.hex_rgb("#E8EDF6"), width=1)
        p = oy + f * S
        d.line([ox, p, ox + S, p], fill=il.hex_rgb("#E8EDF6"), width=1)

    def T(p):
        return (ox + p[0] * scale, oy + p[1] * scale)

    content = CONTENT["master"] * CANVAS
    left, right, rl, rr, polys = mark_geometry(CANVAS, content)
    x0, y0, x1, y1 = bbox_of(polys)
    grad = il.LinearGradient.from_hex((x0, y0), (x1, y1), MARK_GRADIENT)
    gimg = grad.render((CANVAS, CANVAS), dither=0.5).convert("RGBA")
    mask = il.polygon_mask((CANVAS, CANVAS), polys, ss=3)
    gimg.putalpha(mask)
    gscale = gimg.resize((S, S), Image.Resampling.LANCZOS)
    img.paste(gscale, (ox, oy), gscale)
    d = ImageDraw.Draw(img)

    def dashed(p0, p1, fill, width=1, dash=8, gap=6):
        length = math.dist(p0, p1)
        ux, uy = (p1[0] - p0[0]) / length, (p1[1] - p0[1]) / length
        t = 0.0
        while t < length:
            end = min(t + dash, length)
            d.line([(p0[0] + ux * t, p0[1] + uy * t),
                    (p0[0] + ux * end, p0[1] + uy * end)], fill=fill, width=width)
            t = end + gap

    for p0, p1 in [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)),
                   ((x0, y1), (x1, y1)), ((x0, y0), (x0, y1))]:
        dashed(T(p0), T(p1), il.hex_rgb("#AFC0DC") + (255,))

    pts = [("L-TL", left[0], (-14, 6), "rm"), ("L-TR", left[1], (0, -24), "mb"),
           ("L-BL", left[2], (0, 24), "mt"), ("R-TR", right[0], (14, 4), "lm"),
           ("R-BR", right[1], (14, 4), "lm"), ("R-BL", right[2], (10, 24), "lt")]
    for name, p, off, anchor in pts:
        px, py = T(p)
        d.ellipse([px - 4, py - 4, px + 4, py + 4], fill=il.hex_rgb("#E8452C"))
        d.text((px + off[0], py + off[1]), f"{name} ({p[0]:.0f},{p[1]:.0f})",
               font=F(F_LAT, 13), fill=il.hex_rgb("#8A2A18"), anchor=anchor)

    # channel annotation
    mid = ((left[1][0] + left[2][0]) / 2, (left[1][1] + left[2][1]) / 2)
    u = (left[2][0] - left[1][0], left[2][1] - left[1][1])
    ul = math.hypot(*u)
    u = (u[0] / ul, u[1] / ul)
    n = (-u[1], u[0])
    if n[0] < 0:
        n = (-n[0], -n[1])
    gap_px = DESIGN["gap"] * content / EMB.design_bbox()[2]
    p_a = T(mid)
    p_b = T((mid[0] + n[0] * gap_px / (content / EMB.design_bbox()[2]),
             mid[1] + n[1] * gap_px / (content / EMB.design_bbox()[2])))
    d.line([p_a, p_b], fill=il.hex_rgb("#E8452C"), width=2)
    for p in (p_a, p_b):
        d.ellipse([p[0] - 4, p[1] - 4, p[0] + 4, p[1] + 4], fill=il.hex_rgb("#E8452C"))
    c1 = ((p_a[0] + p_b[0]) / 2, (p_a[1] + p_b[1]) / 2)
    d.ellipse([c1[0] - 11, c1[1] - 11, c1[0] + 11, c1[1] + 11],
              fill=il.hex_rgb("#E8452C"))
    d.text((c1[0], c1[1]), "1", font=F(F_LATB, 13), fill=(255, 255, 255), anchor="mm")

    # radius annotations
    for center_pt, r_px, label in [
            ((left[0][0] + rl, left[0][1] + rl), rl, f"R={rl:.0f}"),
            ((right[1][0] - rr, right[1][1] - rr), rr, f"R={rr:.0f}")]:
        c = T(center_pt)
        d.ellipse([c[0] - r_px * scale, c[1] - r_px * scale,
                   c[0] + r_px * scale, c[1] + r_px * scale],
                  outline=il.hex_rgb("#E8452C"), width=2)
        d.text((c[0], c[1]), label, font=F(F_LAT, 13), fill=il.hex_rgb("#8A2A18"), anchor="mm")

    # gradient direction
    d.line([ox + 24, oy + S - 24, ox + 24 + 110, oy + S - 134],
           fill=il.hex_rgb("#2F6BFF"), width=3)
    d.polygon([(ox + 24 + 110, oy + S - 134), (ox + 24 + 92, oy + S - 128),
               (ox + 24 + 98, oy + S - 148)], fill=il.hex_rgb("#2F6BFF"))
    d.text((ox + 34, oy + S - 20), "gradient 45°   #0B1E3A → #1E4FD8 (48%) → #2F6BFF",
           font=F(F_LAT, 13), fill=il.hex_rgb("#1D3E8F"))
    ly = oy + S + 20
    vw, vh = x1 - x0, y1 - y0
    d.text((ox, ly), "① 白色斜缝：两条斜边严格平行，垂直宽 91 px（轴向 128 px），缝宽均匀",
           font=F(F_CN, 14), fill=il.hex_rgb("#8A2A18"))
    d.text((ox, ly + 26),
           f"圆角：每个角为圆弧 R = 短边 x 9%（左 72 px / 右 48 px）· 虚线 = 理论顶点 bbox 800 x 800 px；"
           f"可见图形（倒圆后）{vw:.0f} x {vh:.0f} px，左右留白 {(x0):.0f} px、上下留白 {(y0):.0f} px",
           font=F(F_CN, 14), fill=il.hex_rgb("#55638A"))

    # right column
    tx = ox + S + 46
    ty = 160
    d.text((tx, ty), "几何参数 / geometry", font=F(F_CNB, 21), fill=il.hex_rgb("#13224A"))
    rows = [
        ("左三角 left", "0.75 x 0.75 → 理论直角边 800 x 800 px"),
        ("", f"理论顶点 TL({left[0][0]:.0f},{left[0][1]:.0f}) TR({left[1][0]:.0f},{left[1][1]:.0f})"
             f" BL({left[2][0]:.0f},{left[2][1]:.0f})"),
        ("", "直角在左上；斜边 TR→BL"),
        ("右三角 right", "0.50 x 0.50 → 理论直角边 533 x 533 px"),
        ("", f"理论顶点 TR({right[0][0]:.0f},{right[0][1]:.0f}) BR({right[1][0]:.0f},{right[1][1]:.0f})"
             f" BL({right[2][0]:.0f},{right[2][1]:.0f})"),
        ("", "直角在右下；底边与左三角对齐"),
        ("斜缝 channel", "垂直宽 91 px（轴向 128 px），贯穿整幅"),
        ("圆角 radius", "短边 x 9% → 左 R=72 px / 右 R=48 px"),
        ("渐变 gradient", "#0B1E3A 0% → #1E4FD8 48% → #2F6BFF 100%"),
        ("", "sRGB，45° 对角（左上 → 右下），覆盖图形 bbox"),
        ("master", f"1024 px；可见图形 {vw:.0f} x {vh:.0f} px；留白 左右 {x0:.0f} / 上下 {y0:.0f} px"),
        ("squircle", "n=4.5，图形 content 717 px (70%)"),
        ("windows ico", "16/24/32/48/64/128/256，图形 content 92%"),
        ("android adaptive", "fg 外接圆 ≤ 66dp 安全区（627 px @1024）"),
        ("", "fg content 442 px（43.2%）；bg 全出血渐变"),
        ("android legacy", "mipmap 48/72/96/144/192，方圆形，图形 68%"),
        ("play store", "512x512 不透明方底（商店会自动圆角）"),
        ("其它平台", "直接使用 master PNG / SVG 缩放"),
    ]
    yy = ty + 40
    for head, detail in rows:
        if head:
            d.text((tx, yy), head, font=F(F_CNB, 15), fill=il.hex_rgb("#13224A"))
            d.text((tx + 168, yy + 2), detail, font=F(F_CN, 13),
                   fill=il.hex_rgb("#55638A"))
            yy += 26
        else:
            d.text((tx + 168, yy + 2), detail, font=F(F_CN, 13), fill=il.hex_rgb("#55638A"))
            yy += 24
    img.save(path)


# ---------------------------------------------------------------------------
# Windows ICO preview strip
# ---------------------------------------------------------------------------


def render_ico_preview(path: str) -> None:
    W, H = 1240, 1080
    page = Image.new("RGBA", (W, H), il.hex_rgb("#0B0F16") + (255,))
    d = ImageDraw.Draw(page)
    d.text((30, 22), "diskinfer.ico  /  diskinfer-dark.ico  —  multi-size check",
           font=F(F_CNB, 24), fill=(235, 242, 255, 255))
    d.text((30, 56), "actual size  256 / 128 / 64 / 48 / 32 / 24 / 16 px",
           font=F(F_LAT, 14), fill=(150, 168, 200, 255))

    rows = [
        ("diskinfer.ico  (transparent, gradient mark)", False,
         lambda s: render_mark(s, CONTENT["ico"] * s, "gradient", ss=max(4, min(8, 96 // s)))),
        ("diskinfer-dark.ico  (squircle, white mark)", True,
         lambda s: render_squircle(s, CONTENT["ico_dark"] * s, dark=True, ss=4, mark_ss=8)),
    ]
    for j, (title, dark_bg, make) in enumerate(rows):
        y = 90 + j * 370
        bgcol = "#141820" if dark_bg else "#F1F4FA"
        d.text((30, y), title, font=F(F_CNB, 16),
               fill=(210, 224, 245, 255))
        p = panel((W - 56, 318), bgcol)
        page.alpha_composite(p, (28, y + 26))
        d = ImageDraw.Draw(page)
        fg = (220, 230, 248, 255) if dark_bg else (44, 60, 98, 255)
        cx = 56
        base = y + 26 + 272
        for s in (256, 128, 64, 48, 32, 24, 16):
            frame = make(s)
            page.alpha_composite(frame, (int(cx), int(base - s)))
            d = ImageDraw.Draw(page)
            d.text((cx + s / 2, base + 10), f"{s}", font=F(F_LATB, 13), fill=fg, anchor="ma")
            cx += s + 24
    # zoom row
    y = 90 + 2 * 370
    d.text((30, y), "pixel check, 16 / 24 / 32 px at 5x / 4x / 3x nearest",
           font=F(F_CNB, 16), fill=(210, 224, 245, 255))
    p = panel((W - 56, 240), "#141820")
    page.alpha_composite(p, (28, y + 26))
    d = ImageDraw.Draw(page)
    zx = 60
    zoom = {16: 5, 24: 4, 32: 3}
    for make, tag in [
            (lambda s: render_mark(s, CONTENT["ico"] * s, "gradient", ss=max(4, 96 // s)),
             "ico transparent"),
            (lambda s: render_squircle(s, CONTENT["ico_dark"] * s, dark=True, ss=4, mark_ss=8),
             "ico dark"),
            (lambda s: render_squircle(s, CONTENT["legacy"] * s, dark=True, ss=4, mark_ss=4),
             "mipmap")]:
        d.text((zx + 4, y + 34), tag, font=F(F_LAT, 12), fill=(160, 176, 208, 255))
        for s in (16, 24, 32):
            big = make(s).resize((s * zoom[s], s * zoom[s]), Image.Resampling.NEAREST)
            page.alpha_composite(big, (zx, y + 56 + (110 - big.height) // 2))
            d = ImageDraw.Draw(page)
            d.text((zx + big.width / 2, y + 178), f"{s}px", font=F(F_LAT, 12),
                   fill=(170, 186, 216, 255), anchor="ma")
            zx += big.width + 22
        zx += 50
    page.convert("RGB").save(path)


# ---------------------------------------------------------------------------
# Android adaptive preview
# ---------------------------------------------------------------------------


def adaptive_composite() -> Image.Image:
    bg = il.LinearGradient.from_hex((0, 0), (CANVAS, CANVAS),
                                    ADAPTIVE_BG_GRADIENT).render((CANVAS, CANVAS)).convert("RGBA")
    fg = render_mark(CANVAS, CONTENT["adaptive_fg"] * CANVAS, "white")
    return Image.alpha_composite(bg, fg)


def mask_shapes(canvas: int = CANVAS, visible: int = 683):
    off = (canvas - visible) // 2
    circle = Image.new("L", (canvas, canvas), 0)
    ImageDraw.Draw(circle).ellipse([off, off, off + visible - 1, off + visible - 1], fill=255)
    squircle = Image.new("L", (canvas, canvas), 0)
    squircle.paste(il.superellipse_mask((visible, visible), n=4.0, ss=3), (off, off))
    rounded = Image.new("L", (canvas, canvas), 0)
    ImageDraw.Draw(rounded).rounded_rectangle(
        [off, off, off + visible, off + visible], radius=int(visible * 0.22), fill=255)
    return {"circle": circle, "squircle": squircle, "rounded": rounded}


def apply_mask(img: Image.Image, mask: Image.Image) -> Image.Image:
    out = img.copy()
    out.putalpha(Image.composite(img.getchannel("A"),
                                 Image.new("L", img.size, 0), mask))
    return out


def render_adaptive_preview(path: str) -> None:
    W, H = 1520, 600
    page = Image.new("RGBA", (W, H), il.hex_rgb("#0B0F16") + (255,))
    d = ImageDraw.Draw(page)
    d.text((30, 20), "Android adaptive icon  —  layers + launcher mask preview",
           font=F(F_CNB, 24), fill=(235, 242, 255, 255))
    d.text((30, 54),
           "108dp layers · 72dp visible · 66dp safe circle · fg mark 43.2% (bbox 442 px) · background full-bleed gradient",
           font=F(F_LAT, 14), fill=(150, 168, 200, 255))

    # fg with guides
    fg = render_mark(CANVAS, CONTENT["adaptive_fg"] * CANVAS, "white")
    fg_panel = checker_bg((300, 300), "#18202E", "#202A3C", block=20)
    fgm = scaled(fg, 280)
    paste_center(page, fgm, 180, 330)
    d = ImageDraw.Draw(page)
    c = 280 / 2
    # safe circle 66/108, visible square 72/108, layer square 108/108
    for frac, col, label in [(1.0, "#5F739B", "108dp layer"),
                             (72 / 108, "#7F93BC", "72dp visible"),
                             (66 / 108, "#E8452C", "66dp safe circle")]:
        R = 280 * frac / 2
        if "circle" in label:
            d.ellipse([180 - R, 330 - R, 180 + R, 330 + R], outline=il.hex_rgb(col), width=2)
        else:
            d.rectangle([180 - R, 330 - R, 180 + R, 330 + R], outline=il.hex_rgb(col), width=1)
    d.text((180, 488), "foreground 1024 (transparent)", font=F(F_LAT, 13),
           fill=(190, 204, 230, 255), anchor="ma")
    d.text((180, 506), "白 mark 落在 66dp 安全圆内", font=F(F_CN, 12),
           fill=(150, 168, 200, 255), anchor="ma")

    # bg
    bg = il.LinearGradient.from_hex((0, 0), (CANVAS, CANVAS),
                                    ADAPTIVE_BG_GRADIENT).render((CANVAS, CANVAS)).convert("RGBA")
    bgs = scaled(bg, 280)
    paste_center(page, bgs, 470, 330)
    d.text((470, 488), "background 1024 (full-bleed)", font=F(F_LAT, 13),
           fill=(190, 204, 230, 255), anchor="ma")
    d.text((470, 506), "深蓝对角渐变 #08172E→#1E4FD8", font=F(F_CN, 12),
           fill=(150, 168, 200, 255), anchor="ma")

    # composite + masks
    comp = adaptive_composite()
    paste_center(page, scaled(comp, 200), 760, 330)
    d.text((760, 452), "composite", font=F(F_LAT, 13), fill=(190, 204, 230, 255), anchor="ma")
    masks = mask_shapes()
    x = 900
    for name in ("circle", "squircle", "rounded"):
        masked = apply_mask(comp, masks[name])
        paste_center(page, scaled(masked, 200), x + 90, 330)
        d.text((x + 90, 452), f"{name} mask", font=F(F_LAT, 13),
               fill=(190, 204, 230, 255), anchor="ma")
        x += 205
    d.text((30, 560),
           "note: fg art is kept inside the 66dp safe circle, so every launcher mask (circle / squircle / rounded square) keeps the full mark. "
           "Layer PNGs per density are in android/adaptive-density/.",
           font=F(F_CN, 13), fill=(130, 148, 180, 255))
    page.convert("RGB").save(path)


# ---------------------------------------------------------------------------
# main preview montage
# ---------------------------------------------------------------------------


def render_preview(out: str) -> None:
    W = 1700
    page = Image.new("RGBA", (W, 2230), il.hex_rgb("#0B0F16") + (255,))
    d = ImageDraw.Draw(page)
    d.text((44, 28), "Diskinfer 新图标预览  /  icon preview", font=F(F_CNB, 34),
           fill=(240, 246, 255, 255))
    d.text((46, 74),
           "两个大圆角直角三角形 · 平行 45° 斜边 + 均匀白色斜缝 · 深蓝对角渐变  |  "
           "gap 91 px · corner R = 9% short leg · mark content 800 px",
           font=F(F_CN, 16), fill=(150, 168, 200, 255))

    # ---- row 1: three big presentations --------------------------------
    y = 120
    pw, ph = 500, 520
    xs = [44, 44 + pw + 28, 44 + 2 * (pw + 28)]
    master_big = render_mark(1024, CONTENT["master"] * 1024, "gradient")
    sq_dark_big = render_squircle(1024, CONTENT["squircle"] * 1024, dark=True)
    sq_light_big = render_squircle(1024, CONTENT["squircle"] * 1024, dark=False)
    icons = [master_big, sq_dark_big, sq_light_big]
    caps_top = ["transparent · light bg", "squircle dark · primary", "squircle light · alt"]
    caps_bot = ["master/diskinfer-icon-master-1024.png",
                "master/diskinfer-icon-squircle-dark-1024.png",
                "master/diskinfer-icon-squircle-light-1024.png"]
    for i in range(3):
        x = xs[i]
        if i == 0:
            p = checker_bg((pw, ph), "#FFFFFF", "#DFE6F2", block=20)
        elif i == 1:
            p = gradient_panel((pw, ph), [(0, "#0E1626"), (1, "#151C2B")])
        else:
            p = panel((pw, ph), "#F1F4FA")
        page.alpha_composite(p, (x, y))
        d = ImageDraw.Draw(page)
        dark_text = i != 0
        d.text((x + 22, y + 14), caps_top[i], font=F(F_CNB, 17),
               fill=(238, 244, 255, 255) if i == 1 else (45, 62, 100, 255))
        ic = scaled(icons[i], 360)
        paste_center(page, ic, x + pw / 2, y + 270)
        d.text((x + pw / 2, y + ph - 46), caps_bot[i], font=F(F_LAT, 12),
               fill=(170, 186, 216, 255) if i == 1 else (120, 136, 168, 255), anchor="ma")
        d.text((x + pw / 2, y + ph - 26), "1024 x 1024 PNG  (squircle = 1024, full-bleed)",
               font=F(F_CN, 12),
               fill=(150, 168, 200, 255) if i == 1 else (120, 136, 168, 255), anchor="ma")

    # ---- row 2: size ladders on dark + light --------------------------
    y = 120 + ph + 26
    row_h = 800
    p_w = (W - 44 * 2 - 28) // 2
    for j, (bgc, tag) in enumerate([("#151922", "dark bg"), ("#F1F4FA", "light bg")]):
        x = 44 + j * (p_w + 28)
        p = panel((p_w, row_h), bgc)
        page.alpha_composite(p, (x, y))
        d = ImageDraw.Draw(page)
        fg_col = (225, 234, 250, 255) if j == 0 else (44, 60, 98, 255)
        muted = (140, 158, 190, 255) if j == 0 else (110, 126, 158, 255)
        # section A: transparent ICO artwork
        d.text((x + 22, y + 14), f"windows ico artwork · transparent mark · {tag}",
               font=F(F_CNB, 17), fill=fg_col)
        d.text((x + 22, y + 42), "actual size  256 / 128 / 64 / 48 px",
               font=F(F_LAT, 13), fill=muted)
        cx = x + 58
        base_y = y + 342
        for s in (256, 128, 64, 48):
            frame = render_mark(s, CONTENT["ico"] * s, "gradient", ss=max(4, min(8, 96 // s)))
            page.alpha_composite(frame, (int(cx), int(base_y - s)))
            d = ImageDraw.Draw(page)
            d.text((cx + s / 2, base_y + 14), str(s), font=F(F_LATB, 15), fill=fg_col, anchor="ma")
            d.text((cx + s / 2, base_y + 34), "transparent", font=F(F_LAT, 11),
                   fill=muted, anchor="ma")
            cx += s + 30
        # section B: squircle app icon
        d.text((x + 22, y + 402), f"squircle app icon · {tag}",
               font=F(F_CNB, 17), fill=fg_col)
        d.text((x + 22, y + 430), "actual size  256 / 128 / 64 / 48 px",
               font=F(F_LAT, 13), fill=muted)
        cx = x + 58
        base_y = y + 726
        for s in (256, 128, 64, 48):
            frame = render_squircle(s, CONTENT["squircle"] * s, dark=True, ss=4, mark_ss=4)
            page.alpha_composite(frame, (int(cx), int(base_y - s)))
            d = ImageDraw.Draw(page)
            d.text((cx + s / 2, base_y + 14), str(s), font=F(F_LATB, 15), fill=fg_col, anchor="ma")
            d.text((cx + s / 2, base_y + 34), "squircle", font=F(F_LAT, 11),
                   fill=muted, anchor="ma")
            cx += s + 30

    # ---- row 3: adaptive + play ---------------------------------------
    y = y + row_h + 26
    row3_h = 360
    p = panel((W - 88, row3_h), "#11161F")
    page.alpha_composite(p, (44, y))
    d = ImageDraw.Draw(page)
    d.text((66, y + 12),
           "android adaptive（deep-blue bg + white mark，66dp 安全区内）  ·  play store 512",
           font=F(F_CNB, 17), fill=(225, 234, 250, 255))
    comp = adaptive_composite()
    masks = mask_shapes()
    x = 70
    for name in ("circle", "squircle", "rounded"):
        masked = apply_mask(comp, masks[name])
        th = scaled(masked, 186)
        paste_center(page, th, x + 93, y + 185)
        d.text((x + 93, y + 300), f"{name} mask", font=F(F_LAT, 14),
               fill=(180, 196, 225, 255), anchor="ma")
        x += 205
    play_sq = Image.open(os.path.join(out, "android", "play", "play-store-512.png")).convert("RGBA")
    play_rd = Image.open(os.path.join(out, "android", "play",
                                      "play-store-512-rounded.png")).convert("RGBA")
    for name, icon in (("play 512 · square", play_sq), ("play 512 · rounded", play_rd)):
        th = scaled(icon, 170)
        paste_center(page, th, x + 100, y + 175)
        d.text((x + 100, y + 300), name, font=F(F_LAT, 13),
               fill=(180, 196, 225, 255), anchor="ma")
        x += 210
    d.text((W - 420, y + 70),
           "fg = 442 px（层 43.2%）\n"
           "背景层全出血渐变，任意 mask 均安全\n"
           "adaptive-light/ 提供浅色备选（蓝渐变 mark + 浅底）",
           font=F(F_CN, 13), fill=(150, 168, 200, 255))

    # ---- row 4: pixel zoom -------------------------------------------
    y = y + row3_h + 26
    row4_h = 260
    p = panel((W - 88, row4_h), "#11161F")
    page.alpha_composite(p, (44, y))
    d = ImageDraw.Draw(page)
    d.text((66, y + 12), "小尺寸像素检查 · pixel zoom 4x nearest",
           font=F(F_CNB, 17), fill=(225, 234, 250, 255))
    zx = 80
    zoom = {16: 5, 24: 4, 32: 3}
    for make, tag in [
            (lambda s: render_mark(s, CONTENT["ico"] * s, "gradient", ss=max(4, 96 // s)),
             "ico transparent"),
            (lambda s: render_squircle(s, CONTENT["ico_dark"] * s, dark=True, ss=4, mark_ss=8),
             "ico dark"),
            (lambda s: render_squircle(s, CONTENT["legacy"] * s, dark=True, ss=4, mark_ss=4),
             "mipmap")]:
        d.text((zx, y + 34), tag, font=F(F_LAT, 12), fill=(160, 176, 208, 255))
        for s in (16, 24, 32):
            big = make(s).resize((s * zoom[s], s * zoom[s]), Image.Resampling.NEAREST)
            page.alpha_composite(big, (zx, y + 62 + (100 - big.height) // 2))
            d = ImageDraw.Draw(page)
            d.text((zx + big.width / 2, y + 176), f"{s}px", font=F(F_LAT, 12),
                   fill=(170, 186, 216, 255), anchor="ma")
            zx += big.width + 20
        zx += 46
    d.text((80, y + 206),
           "16px 时白色斜缝仍有 1~2px，三角轮廓可辨；如需更保守，可在 ICO 16/24 单独把缝宽 +20%（修改 tools/make_icons.py 顶部参数后重跑）。",
           font=F(F_CN, 13), fill=(150, 168, 200, 255))

    # ---- footer -------------------------------------------------------
    mL, mR, mrl, mrr, _mp = mark_geometry(CANVAS, CONTENT["master"] * CANVAS)
    yf = y + row4_h + 22
    d.text((46, yf),
           f"geometry: left ({mL[0][0]:.0f},{mL[0][1]:.0f})({mL[1][0]:.0f},{mL[1][1]:.0f})({mL[2][0]:.0f},{mL[2][1]:.0f}) · "
           f"right ({mR[0][0]:.0f},{mR[0][1]:.0f})({mR[1][0]:.0f},{mR[1][1]:.0f})({mR[2][0]:.0f},{mR[2][1]:.0f}) · "
           f"radii {mrl:.0f}/{mrr:.0f} px · channel 91 px · gradient #0B1E3A→#1E4FD8(48%)→#2F6BFF @45° · master content 800 px",
           font=F(F_LAT, 13), fill=(130, 148, 180, 255))
    d.text((46, yf + 22),
           "deliverables: master/ (png + svg + spec) · windows/ (2 ico + 1024 png) · "
           "android/ (adaptive fg/bg/mono + mipmaps 48–192 + play 512) · README.md",
           font=F(F_LAT, 13), fill=(130, 148, 180, 255))

    page.convert("RGB").save(os.path.join(out, "preview.png"), optimize=True)
    print("preview ->", os.path.join(out, "preview.png"))


# ---------------------------------------------------------------------------
# entry point
# ---------------------------------------------------------------------------


def main() -> None:
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "out")
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)
    make_assets(out)
    for root, _dirs, files in os.walk(out):
        for f in sorted(files):
            p = os.path.join(root, f)
            print(f"{os.path.relpath(p, out):62s} {os.path.getsize(p):>10,d} B")


if __name__ == "__main__":
    main()
