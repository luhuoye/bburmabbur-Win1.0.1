import os
import time
import zipfile
import platform
from PyQt6.QtGui import QImage, QPainter
from PyQt6.QtCore import Qt


def save_sample_dual_format(canvas, output_dir: str, char_info: dict, user_id: str) -> tuple[str, str]:
    os.makedirs(output_dir, exist_ok=True)
    ts = int(time.time() * 1000)
    safe_uid = "".join(c for c in user_id if c.isalnum() or c in ("_", "-")) or "anon"
    base_name = f"{char_info['hex']}_{char_info['char']}_{safe_uid}_{ts}"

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
        f'data-char="{char_info["char"]}" data-unicode="{char_info["code"]}" data-user="{safe_uid}">',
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


def export_dataset_zip(output_dir: str, zip_path: str, user_id: str) -> int:
    files = [f for f in os.listdir(output_dir) if f.endswith((".svg", ".png"))]
    info_text = (
        "凉山彝文手写数据集众包贡献清单\n"
        f"贡献者ID: {user_id}\n"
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
