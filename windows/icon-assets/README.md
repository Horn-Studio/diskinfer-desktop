# Diskinfer 新图标 · icon assets

设计：两个同向直角三角形（左大右小），45° 平行斜边 + 均匀白色斜缝负空间，
主题色深蓝对角渐变，所有角为大圆角。所有文件为 sRGB，PNG 带 alpha。

## 几何参数（master 1024 坐标系）

| 项目 | 数值 |
|---|---|
| 画布 | 1024 x 1024 px |
| 可见图形 bbox | 698 x 800 px（倒圆后的实际外接框），左右留白 163 px、上下留白 112 px |
| 理论顶点 bbox | 800 x 800 px（虚线框；顶点为未倒圆的理论尖角） |
| 左三角（大） | 直角在左上，直角边 0.75 x 0.75 设计单位 = 800 x 800 px |
| 左三角理论顶点 | TL(163,112) · TR(963,112) · BL(163,912) |
| 右三角（小） | 直角在右下，直角边 0.50 x 0.50 = 533 x 533 px |
| 右三角理论顶点 | TR(824,379) · BR(824,912) · BL(291,912) |
| 斜边 | 两条均 TR→BL，斜率 -1（45°），互相平行 |
| 斜缝宽度 | 垂直宽 91 px（轴向 128 px），均匀一致 |
| 对齐 | 两三角底边对齐（右三角底边 = 左三角底边） |
| 圆角 | 每个角为圆弧，R = 短边 x 9%；左 R=72 px，右 R=48 px |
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
- `adaptive-density/mipmap-{mdpi,hdpi,xhdpi,xxhdpi,xxxhdpi}/` — 108/162/216/324/432 px
  的 `ic_launcher_foreground/background/monochrome.png`（108dp 分密度层，直接可拷）
- `mipmap-{mdpi,hdpi,xhdpi,xxhdpi,xxxhdpi}/ic_launcher.png` — 传统图标 **48/72/96/144/192 px**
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
   `<ApplicationIcon>Assets\diskinfer.ico</ApplicationIcon>`（exe 图标 / 任务栏 / 资源管理器）。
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
