import os
import re
import time
import zipfile
import platform
import json
from PyQt6.QtGui import QImage, QPainter, QColor
from PyQt6.QtCore import Qt


def sanitize_tag(text: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\s]+', "_", text.strip())
    return cleaned.strip("_")


def build_contributor_tag(social_id: str, social_name: str) -> str:
    sid = sanitize_tag(social_id)
    sname = sanitize_tag(social_name)
    if sid and sname:
        return f"{sid}_{sname}"
    return sid or sname or "contributor"


def save_sample_dual_format(canvas, output_dir: str, char_info: dict, social_id: str, social_name: str,
                            img_index: int = 0, color_name: str = "") -> tuple[str, str]:
    os.makedirs(output_dir, exist_ok=True)
    ts = int(time.time() * 1000)
    tag = build_contributor_tag(social_id, social_name)
    color_part = f"_{color_name}" if color_name else ""
    base_name = f"{char_info['hex']}_{char_info['char']}_{tag}_{img_index:02d}{color_part}_{ts}"

    png_path = os.path.join(output_dir, f"{base_name}.png")
    img = QImage(512, 512, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    painter = QPainter(img)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    scale_x = 512.0 / max(1, canvas.width())
    scale_y = 512.0 / max(1, canvas.height())
    painter.scale(scale_x, scale_y)
    for stroke in canvas.strokes:
        canvas._render_stroke(painter, stroke)
    painter.end()
    img.save(png_path, "PNG")

    svg_path = os.path.join(output_dir, f"{base_name}.svg")
    w, h = canvas.width(), canvas.height()
    svg_lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="512" height="512" '
        f'data-char="{char_info["char"]}" data-unicode="{char_info["code"]}" '
        f'data-id="{social_id.strip()}" data-name="{social_name.strip()}" data-img-index="{img_index}">',
    ]
    for idx, stroke in enumerate(canvas.strokes):
        if stroke.brush_type == "eraser" or not stroke.points:
            continue
        d_cmds = [f"M {stroke.points[0][0]:.2f} {stroke.points[0][1]:.2f}"]
        for px, py, _ in stroke.points[1:]:
            d_cmds.append(f"L {px:.2f} {py:.2f}")
        pressures = ",".join(f"{p:.2f}" for _, _, p in stroke.points)
        hex_color = stroke.color.name()
        svg_lines.append(
            f'  <path id="stroke_{idx}" d="{" ".join(d_cmds)}" fill="none" stroke="{hex_color}" '
            f'stroke-width="{stroke.base_width:.1f}" stroke-linecap="round" stroke-linejoin="round" '
            f'data-brush="{stroke.brush_type}" data-pressures="{pressures}" />'
        )
    svg_lines.append("</svg>")
    with open(svg_path, "w", encoding="utf-8") as f:
        f.write("\n".join(svg_lines))

    return svg_path, png_path


def export_dataset_zip(output_dir: str, zip_path: str, social_id: str, social_name: str,
                       version: str = "1.0.2") -> int:
    files = [f for f in os.listdir(output_dir) if f.endswith((".svg", ".png"))]
    info_text = (
        f"bburmabbur 凉山彝文手写数据集贡献清单 (v{version} · 仅限非商用)\n"
        f"社交平台ID: {social_id.strip() or '未填写'}\n"
        f"社交平台名称/昵称: {social_name.strip() or '未填写'}\n"
        f"采集端平台: Windows ({platform.platform()})\n"
        f"导出时间: {time.strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"有效样本数(组): {len(files) // 2}\n"
        "请将本 ZIP 压缩包上传至百度网盘，并将分享链接回复至贴吧原帖中，感谢支持！\n"
    )
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("contributor_info.txt", info_text)
        for fname in files:
            zf.write(os.path.join(output_dir, fname), arcname=os.path.join("samples", fname))
    return len(files) // 2


def render_strokes_to_image(strokes, width: int = 512, height: int = 512,
                            src_w: int = 520, src_h: int = 520) -> QImage:
    """Render a list of Stroke objects to a transparent QImage."""
    from canvas_widget import Stroke  # local import to avoid cycles if needed
    img = QImage(width, height, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    painter = QPainter(img)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    scale_x = width / max(1, src_w)
    scale_y = height / max(1, src_h)
    painter.scale(scale_x, scale_y)
    # Re-use rendering logic by creating a temporary helper
    class _Helper:
        def _render_stroke(self, p, s):
            # Minimal copy of render for offline use
            pts = s.points
            if not pts:
                return
            p.save()
            c = QColor(s.color)
            if s.brush_type == "eraser":
                p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
                c = QColor(0, 0, 0, 255)
            elif s.brush_type == "highlighter":
                c.setAlphaF(0.32)
            elif s.brush_type == "marker":
                c.setAlphaF(0.68)
            else:
                c.setAlphaF(s.opacity)
            if len(pts) == 1:
                x, y, pr = pts[0]
                r = s.base_width * pr / 2
                p.setBrush(c)
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(x - r, y - r, 2 * r, 2 * r)
                p.restore()
                return
            from PyQt6.QtGui import QPen, QPainterPath
            for i in range(len(pts) - 1):
                x0, y0, p0 = pts[i]
                x1, y1, p1 = pts[i + 1]
                mx, my = (x0 + x1) / 2, (y0 + y1) / 2
                mp = (p0 + p1) / 2
                if s.brush_type == "brush":
                    w = s.base_width * (0.3 + mp * 1.6)
                    cap = Qt.PenCapStyle.RoundCap
                elif s.brush_type == "marker":
                    w = s.base_width * 1.4
                    cap = Qt.PenCapStyle.FlatCap
                elif s.brush_type == "ballpoint":
                    w = max(2.0, s.base_width * 0.45)
                    cap = Qt.PenCapStyle.RoundCap
                else:
                    w = s.base_width * (0.6 + mp * 0.8)
                    cap = Qt.PenCapStyle.RoundCap
                pen = QPen(c, w, Qt.PenStyle.SolidLine, cap, Qt.PenJoinStyle.RoundJoin)
                p.setPen(pen)
                path = QPainterPath()
                path.moveTo(x0, y0)
                path.quadTo(x0, y0, mx, my)
                p.drawPath(path)
            p.restore()

    helper = _Helper()
    for st in strokes:
        helper._render_stroke(painter, st)
    painter.end()
    return img


def export_ttf_from_drawings(drawings: dict, all_chars: list, chosen_indices: dict,
                             output_path: str, font_name: str = "bburmabburYiHand") -> bool:
    """
    Build a simple TrueType font from chosen stroke drawings.
    drawings: {hex: [stroke_list, ...]}
    chosen_indices: {hex: img_idx}
    Requires fontTools.
    """
    try:
        from fontTools.ttLib import TTFont, newTable
        from fontTools.pens.ttGlyphPen import TTGlyphPen
        from fontTools.fontBuilder import FontBuilder
        from fontTools.misc.transform import Transform
    except ImportError:
        return False

    # Collect glyphs that have drawings
    glyph_order = [".notdef"]
    char_map = {}  # unicode -> glyph name
    glyph_paths = {}  # glyph_name -> list of path commands approx

    units_per_em = 1000
    # Normalize canvas ~520 to em square
    scale = units_per_em / 520.0

    for ch_info in all_chars:
        hx = ch_info["hex"]
        if hx not in drawings or not drawings[hx]:
            continue
        idx = chosen_indices.get(hx, 0)
        if idx >= len(drawings[hx]):
            idx = 0
        strokes = drawings[hx][idx]
        if not strokes:
            continue

        gname = f"yi{hx}"
        glyph_order.append(gname)
        char_map[ord(ch_info["char"])] = gname

        # Convert strokes to simple contours (approximate as open paths closed)
        # For simplicity we create a single contour from all points (best-effort)
        points = []
        for st in strokes:
            for x, y, _ in st.points:
                # Flip Y for font coordinate (origin bottom-left)
                fx = x * scale
                fy = (520 - y) * scale
                points.append((fx, fy))
        glyph_paths[gname] = points

    if len(glyph_order) <= 1:
        return False

    try:
        fb = FontBuilder(units_per_em, isTTF=True)
        fb.setupGlyphOrder(glyph_order)
        fb.setupCharacterMap(char_map)

        from fontTools.pens.ttGlyphPen import TTGlyphPen
        glyphs = {}
        metrics = {}
        for gname in glyph_order:
            pen = TTGlyphPen(None)
            if gname == ".notdef":
                # empty
                pass
            elif gname in glyph_paths and glyph_paths[gname]:
                pts = glyph_paths[gname]
                if len(pts) >= 2:
                    pen.moveTo(pts[0])
                    for pt in pts[1:]:
                        pen.lineTo(pt)
                    # close loosely
                    pen.closePath()
            glyphs[gname] = pen.glyph()
            # simple metrics
            metrics[gname] = (units_per_em, 0)  # advance, lsb

        fb.setupGlyf(glyphs)
        fb.setupHorizontalMetrics(metrics)
        fb.setupHorizontalHeader(ascent=850, descent=-150)
        fb.setupOS2()
        fb.setupPost()
        fb.setupNameTable({
            "familyName": font_name,
            "styleName": "Regular",
            "uniqueFontName": f"{font_name}-Regular",
            "fullName": f"{font_name} Regular",
            "version": "1.0.2",
            "psName": font_name.replace(" ", ""),
        })
        fb.setupDummyDSIG()
        fb.save(output_path)
        return True
    except Exception as e:
        print(f"TTF export error: {e}")
        return False


def strokes_similarity(strokes_a: list, strokes_b: list) -> float:
    """
    Very simple similarity score between two stroke lists (0~1).
    Uses total length + bounding box + point count as features.
    Higher = more similar.
    """
    def features(sts):
        total_len = 0.0
        minx = miny = 1e9
        maxx = maxy = -1e9
        npts = 0
        for s in sts:
            pts = s.points if hasattr(s, "points") else s.get("points", [])
            npts += len(pts)
            for i in range(1, len(pts)):
                x0, y0 = pts[i-1][0], pts[i-1][1]
                x1, y1 = pts[i][0], pts[i][1]
                total_len += ((x1-x0)**2 + (y1-y0)**2) ** 0.5
                minx = min(minx, x0, x1)
                maxx = max(maxx, x0, x1)
                miny = min(miny, y0, y1)
                maxy = max(maxy, y0, y1)
        w = max(1, maxx - minx)
        h = max(1, maxy - miny)
        return total_len, w, h, npts

    if not strokes_a or not strokes_b:
        return 0.0
    fa = features(strokes_a)
    fb = features(strokes_b)
    # Relative differences
    scores = []
    for a, b in zip(fa, fb):
        if a + b == 0:
            scores.append(1.0)
        else:
            scores.append(1.0 - abs(a - b) / (a + b + 1e-6))
    return sum(scores) / len(scores)
