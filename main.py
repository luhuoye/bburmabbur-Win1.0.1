import sys
import os
import json
import time
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QListWidget,
    QListWidgetItem, QLineEdit, QPushButton, QLabel, QComboBox, QSlider,
    QCheckBox, QFileDialog, QMessageBox, QColorDialog, QGroupBox, QDialog,
    QSpinBox, QProgressBar, QInputDialog
)
from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QFont, QIcon, QDesktopServices
from yi_chars import get_all_yi_characters
from canvas_widget import YiCanvasWidget, Stroke
from exporter import (
    save_sample_dual_format, export_dataset_zip, build_contributor_tag,
    export_ttf_from_drawings, strokes_similarity
)

APP_VERSION = "1.0.2"
MIN_CHARS_FOR_EXPORT = 5


def resource_path(rel_path: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel_path)


class FontSelectDialog(QDialog):
    """Dialog to choose which image of each character will be used for TTF/OTF export."""

    def __init__(self, parent, all_chars, drawings, chosen_indices):
        super().__init__(parent)
        self.setWindowTitle("选择每个彝文字用于字体的图片（左右切换图，上下切换字）")
        self.resize(700, 780)
        self.all_chars = all_chars
        self.drawings = drawings
        self.chosen = dict(chosen_indices)  # hex -> idx
        self.current_row = 0
        self._build_ui()
        self._load_current()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        self.header = QLabel()
        self.header.setFont(QFont("Microsoft YaHei", 14, QFont.Weight.Bold))
        self.header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.header)

        self.canvas = YiCanvasWidget()
        self.canvas.show_ghost = True
        self.canvas.trace_mode = True
        self.canvas.setEnabled(False)  # view only
        layout.addWidget(self.canvas, 1)

        nav = QHBoxLayout()
        btn_prev_char = QPushButton("↑ 上一字")
        btn_next_char = QPushButton("↓ 下一字")
        btn_prev_img = QPushButton("← 上一图")
        btn_next_img = QPushButton("→ 下一图")
        btn_prev_char.clicked.connect(lambda: self._change_char(-1))
        btn_next_char.clicked.connect(lambda: self._change_char(1))
        btn_prev_img.clicked.connect(lambda: self._change_img(-1))
        btn_next_img.clicked.connect(lambda: self._change_img(1))
        nav.addWidget(btn_prev_char)
        nav.addWidget(btn_next_char)
        nav.addWidget(btn_prev_img)
        nav.addWidget(btn_next_img)
        layout.addLayout(nav)

        self.canvas.swipe_detected.connect(self._on_swipe)

        btn_row = QHBoxLayout()
        btn_ok = QPushButton("确认选择并关闭")
        btn_ok.setStyleSheet("background:#2E7D32;color:white;font-weight:bold;padding:10px;")
        btn_ok.clicked.connect(self.accept)
        btn_cancel = QPushButton("取消")
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_ok)
        btn_row.addWidget(btn_cancel)
        layout.addLayout(btn_row)

    def _on_swipe(self, direction: str):
        if direction == "up":
            self._change_char(-1)
        elif direction == "down":
            self._change_char(1)
        elif direction == "left":
            self._change_img(-1)
        elif direction == "right":
            self._change_img(1)

    def _change_char(self, delta: int):
        self.current_row = max(0, min(len(self.all_chars) - 1, self.current_row + delta))
        self._load_current()

    def _change_img(self, delta: int):
        ch = self.all_chars[self.current_row]
        hx = ch["hex"]
        imgs = self.drawings.get(hx, [])
        if not imgs:
            return
        cur = self.chosen.get(hx, 0)
        new_idx = max(0, min(len(imgs) - 1, cur + delta))
        self.chosen[hx] = new_idx
        self._load_current()

    def _load_current(self):
        ch = self.all_chars[self.current_row]
        hx = ch["hex"]
        imgs = self.drawings.get(hx, [])
        idx = self.chosen.get(hx, 0)
        if imgs:
            idx = max(0, min(len(imgs) - 1, idx))
            self.chosen[hx] = idx
            self.canvas.set_character(ch["char"], keep_strokes=True)
            self.canvas.load_strokes(imgs[idx])
        else:
            self.canvas.set_character(ch["char"])
            self.canvas.clear_canvas()
        total_done = sum(1 for h, lst in self.drawings.items() if lst)
        self.header.setText(
            f"{ch['char']}  {ch['code']}  ·  图 {idx+1}/{max(1,len(imgs))}  "
            f"(已有绘画 {total_done}/1165)"
        )


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"bburmabbur v{APP_VERSION} - 凉山彝文手写数据采集工具 (仅限非商用)")
        self.resize(1200, 780)

        icon_file = resource_path(os.path.join("assets", "app_icon.png"))
        if os.path.exists(icon_file):
            self.setWindowIcon(QIcon(icon_file))

        self.data_dir = os.path.join(os.path.expanduser("~"), "bburmabbur_HandwriteData")
        os.makedirs(self.data_dir, exist_ok=True)
        self.config_path = os.path.join(self.data_dir, "user_profile.json")
        self.progress_path = os.path.join(self.data_dir, "progress_v102.json")

        self.all_chars = get_all_yi_characters()
        self.current_char_data = self.all_chars[0]
        self.current_char_idx = 0

        # drawings[hex] = list of stroke_dicts lists
        self.drawings: dict[str, list[list[dict]]] = {}
        # current image index per hex
        self.img_indices: dict[str, int] = {}
        # which image chosen for font
        self.font_chosen: dict[str, int] = {}

        self._init_ui()
        self._load_default_profile()
        self._load_progress()
        self._load_char_list(self.all_chars)
        self._load_current_image()
        self._refresh_ui_state()

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)

        # ---- Left panel ----
        left_panel = QVBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("搜索彝文 / 拼音 / Unicode(如 A071)...")
        self.search_input.textChanged.connect(self._on_search)
        left_panel.addWidget(self.search_input)

        self.char_list = QListWidget()
        self.char_list.setFont(QFont("Microsoft Yi Baiti", 16))
        self.char_list.currentRowChanged.connect(self._on_char_selected)
        left_panel.addWidget(self.char_list)

        self.progress_label = QLabel("已采集: 0 字 · 0 张图")
        left_panel.addWidget(self.progress_label)

        btn_open_folder = QPushButton("打开数据文件夹")
        btn_open_folder.clicked.connect(self._open_data_folder)
        left_panel.addWidget(btn_open_folder)

        main_layout.addLayout(left_panel, 2)

        # ---- Center panel ----
        center_panel = QVBoxLayout()
        self.header_label = QLabel("当前书写: ꀀ (U+A000) · 本字第 1/1 张")
        self.header_label.setFont(QFont("Microsoft YaHei", 14, QFont.Weight.Bold))
        self.header_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        center_panel.addWidget(self.header_label)

        tip = QLabel("提示：上下滑动/滚轮换字 · Shift+滚轮或左右滑换本字不同图 · 至少写 5 个字才能导出 ZIP")
        tip.setWordWrap(True)
        tip.setStyleSheet("color:#555;font-size:12px;")
        center_panel.addWidget(tip)

        self.canvas = YiCanvasWidget()
        self.canvas.swipe_detected.connect(self._on_swipe)
        center_panel.addWidget(self.canvas, 1)

        action_bar = QHBoxLayout()
        btn_undo = QPushButton("撤销")
        btn_undo.clicked.connect(self.canvas.undo)
        btn_redo = QPushButton("重做")
        btn_redo.clicked.connect(self.canvas.redo)
        btn_clear = QPushButton("清空当前图")
        btn_clear.clicked.connect(self._clear_current_image)

        btn_new_img = QPushButton("＋ 新建本字图")
        btn_new_img.setStyleSheet("background:#6A1B9A;color:white;font-weight:bold;padding:6px;")
        btn_new_img.clicked.connect(self._add_new_image_for_char)

        btn_save_progress = QPushButton("保存进度")
        btn_save_progress.setStyleSheet("background:#0277BD;color:white;font-weight:bold;padding:6px;")
        btn_save_progress.clicked.connect(lambda: self._save_progress(show_msg=True))

        btn_next = QPushButton("下一字 →")
        btn_next.setStyleSheet("background:#2E7D32;color:white;font-weight:bold;padding:8px;")
        btn_next.clicked.connect(lambda: self._change_char(1))

        action_bar.addWidget(btn_undo)
        action_bar.addWidget(btn_redo)
        action_bar.addWidget(btn_clear)
        action_bar.addWidget(btn_new_img)
        action_bar.addWidget(btn_save_progress)
        action_bar.addWidget(btn_next, 2)
        center_panel.addLayout(action_bar)
        main_layout.addLayout(center_panel, 5)

        # ---- Right panel ----
        right_panel = QVBoxLayout()

        brush_box = QGroupBox("笔刷与输入设备")
        brush_layout = QVBoxLayout(brush_box)
        self.brush_combo = QComboBox()
        self.brush_combo.addItems([
            "钢笔 (压感粗细)", "毛笔 (墨韵笔锋)", "马克笔 (半透明方头)",
            "圆珠笔 (细锐均匀)", "铅笔 (颗粒质感)", "荧光笔 (宽幅高亮)", "橡皮擦"
        ])
        brush_keys = ["pen", "brush", "marker", "ballpoint", "pencil", "highlighter", "eraser"]
        self.brush_combo.currentIndexChanged.connect(
            lambda idx: setattr(self.canvas, "brush_type", brush_keys[idx])
        )
        brush_layout.addWidget(QLabel("选择笔刷:"))
        brush_layout.addWidget(self.brush_combo)

        self.width_slider = QSlider(Qt.Orientation.Horizontal)
        self.width_slider.setRange(2, 28)
        self.width_slider.setValue(8)
        self.width_slider.valueChanged.connect(lambda v: setattr(self.canvas, "base_width", float(v)))
        brush_layout.addWidget(QLabel("笔迹粗细:"))
        brush_layout.addWidget(self.width_slider)

        btn_color = QPushButton("选择墨水颜色")
        btn_color.clicked.connect(self._pick_color)
        brush_layout.addWidget(btn_color)
        brush_layout.addWidget(QLabel("支持: 鼠标 / 触摸屏 / 数位板压感"))
        right_panel.addWidget(brush_box)

        ghost_box = QGroupBox("田字格虚影辅助")
        ghost_layout = QVBoxLayout(ghost_box)
        chk_ghost = QCheckBox("显示彝文虚影")
        chk_ghost.setChecked(True)
        chk_ghost.toggled.connect(lambda c: (setattr(self.canvas, "show_ghost", c), self.canvas.update()))
        ghost_layout.addWidget(chk_ghost)

        chk_mode = QCheckBox("描红模式 (取消勾选→左上角临摹)")
        chk_mode.setChecked(True)
        chk_mode.toggled.connect(lambda c: (setattr(self.canvas, "trace_mode", c), self.canvas.update()))
        ghost_layout.addWidget(chk_mode)

        alpha_slider = QSlider(Qt.Orientation.Horizontal)
        alpha_slider.setRange(5, 60)
        alpha_slider.setValue(22)
        alpha_slider.valueChanged.connect(
            lambda v: (setattr(self.canvas, "ghost_opacity", v / 100.0), self.canvas.update())
        )
        ghost_layout.addWidget(QLabel("虚影透明度:"))
        ghost_layout.addWidget(alpha_slider)
        right_panel.addWidget(ghost_box)

        export_box = QGroupBox("贡献者信息与导出 (必填至少一项)")
        export_layout = QVBoxLayout(export_box)

        self.social_id_input = QLineEdit()
        self.social_id_input.setPlaceholderText("贴吧ID / 抖音号 / 微信号等")
        export_layout.addWidget(QLabel("贴吧ID / 社交媒体ID:"))
        export_layout.addWidget(self.social_id_input)

        self.social_name_input = QLineEdit()
        self.social_name_input.setPlaceholderText("贴吧昵称 / 社交媒体名称")
        export_layout.addWidget(QLabel("贴吧名称 / 社交媒体名称:"))
        export_layout.addWidget(self.social_name_input)

        btn_save_default = QPushButton("设为默认ID / 名称")
        btn_save_default.clicked.connect(self._save_default_profile)
        export_layout.addWidget(btn_save_default)

        btn_export_imgs = QPushButton("导出当前全部图片 (PNG+SVG)")
        btn_export_imgs.clicked.connect(self._export_all_images)
        export_layout.addWidget(btn_export_imgs)

        btn_zip = QPushButton("打包导出 ZIP 压缩包")
        btn_zip.setStyleSheet("background-color: #1565C0; color: white; font-weight: bold; padding: 8px;")
        btn_zip.clicked.connect(self._export_zip)
        export_layout.addWidget(btn_zip)

        btn_ttf = QPushButton("导出 TTF/OTF 字体 (需写完1165字)")
        btn_ttf.setStyleSheet("background-color: #E65100; color: white; font-weight: bold; padding: 8px;")
        btn_ttf.clicked.connect(self._export_font)
        export_layout.addWidget(btn_ttf)

        btn_recog = QPushButton("手写识别测试 (相似度提示)")
        btn_recog.clicked.connect(self._test_recognition)
        export_layout.addWidget(btn_recog)

        guide = QLabel(
            f"【v{APP_VERSION} 说明】\n"
            "1. 同一彝文可写多张图，切字后返回仍保留\n"
            "2. 进度自动保存，下次打开继续\n"
            "3. 至少 5 个不同字才可导出 ZIP\n"
            "4. 写完全部 1165 字后可导出字体\n"
            "5. 手写测试：画出后对比已有样本相似度"
        )
        guide.setWordWrap(True)
        export_layout.addWidget(guide)
        right_panel.addWidget(export_box)
        right_panel.addStretch()
        main_layout.addLayout(right_panel, 3)

    # ---------- Profile ----------
    def _load_default_profile(self):
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                self.social_id_input.setText(cfg.get("social_id", ""))
                self.social_name_input.setText(cfg.get("social_name", ""))
            except Exception:
                pass

    def _save_default_profile(self):
        sid = self.social_id_input.text().strip()
        sname = self.social_name_input.text().strip()
        if not sid and not sname:
            QMessageBox.warning(self, "提示", "贴吧/社交媒体 ID 与名称至少填写一个后再设为默认！")
            return
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump({"social_id": sid, "social_name": sname}, f, ensure_ascii=False, indent=2)
        QMessageBox.information(self, "保存成功", "已设为默认ID/名称，下次打开软件将自动填充。")

    def _validate_contributor(self) -> tuple[bool, str, str]:
        sid = self.social_id_input.text().strip()
        sname = self.social_name_input.text().strip()
        if not sid and not sname:
            QMessageBox.warning(
                self, "请填写贡献者信息",
                "贴吧ID与名称（或其他社交媒体ID或名称）至少填写一个！"
            )
            return False, "", ""
        return True, sid, sname

    # ---------- Progress persistence ----------
    def _save_progress(self, show_msg: bool = False):
        # First commit current canvas to drawings
        self._commit_current_canvas()
        data = {
            "version": APP_VERSION,
            "current_char_idx": self.current_char_idx,
            "drawings": self.drawings,
            "img_indices": self.img_indices,
            "font_chosen": self.font_chosen,
            "saved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        try:
            with open(self.progress_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            if show_msg:
                QMessageBox.information(self, "进度已保存", f"已保存到\n{self.progress_path}")
        except Exception as e:
            if show_msg:
                QMessageBox.warning(self, "保存失败", str(e))

    def _load_progress(self):
        if not os.path.exists(self.progress_path):
            return
        try:
            with open(self.progress_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.drawings = data.get("drawings", {})
            self.img_indices = {k: int(v) for k, v in data.get("img_indices", {}).items()}
            self.font_chosen = {k: int(v) for k, v in data.get("font_chosen", {}).items()}
            idx = int(data.get("current_char_idx", 0))
            self.current_char_idx = max(0, min(len(self.all_chars) - 1, idx))
            self.current_char_data = self.all_chars[self.current_char_idx]
        except Exception as e:
            print(f"Load progress error: {e}")

    def closeEvent(self, event):
        self._save_progress(show_msg=False)
        event.accept()

    # ---------- Drawing management ----------
    def _commit_current_canvas(self):
        """Save current canvas strokes into drawings for the current char/index."""
        hx = self.current_char_data["hex"]
        if hx not in self.drawings:
            self.drawings[hx] = []
        idx = self.img_indices.get(hx, 0)
        strokes_data = self.canvas.get_strokes_data()
        # Only keep if has content or already exists a slot
        if strokes_data or (idx < len(self.drawings[hx])):
            while len(self.drawings[hx]) <= idx:
                self.drawings[hx].append([])
            self.drawings[hx][idx] = strokes_data

    def _load_current_image(self):
        hx = self.current_char_data["hex"]
        imgs = self.drawings.get(hx, [])
        idx = self.img_indices.get(hx, 0)
        self.canvas.set_character(self.current_char_data["char"], keep_strokes=True)
        if imgs and 0 <= idx < len(imgs):
            self.canvas.load_strokes(imgs[idx])
        else:
            self.canvas.clear_canvas()
            if hx not in self.drawings:
                self.drawings[hx] = [[]]
            self.img_indices[hx] = 0

    def _add_new_image_for_char(self):
        self._commit_current_canvas()
        hx = self.current_char_data["hex"]
        if hx not in self.drawings:
            self.drawings[hx] = []
        self.drawings[hx].append([])
        self.img_indices[hx] = len(self.drawings[hx]) - 1
        self.canvas.clear_canvas()
        self._refresh_ui_state()

    def _clear_current_image(self):
        self.canvas.clear_canvas()
        hx = self.current_char_data["hex"]
        idx = self.img_indices.get(hx, 0)
        if hx in self.drawings and idx < len(self.drawings[hx]):
            self.drawings[hx][idx] = []

    def _count_unique_chars(self) -> int:
        return sum(1 for lst in self.drawings.values() if any(len(s) > 0 for s in lst))

    def _count_total_images(self) -> int:
        return sum(sum(1 for s in lst if s) for lst in self.drawings.values())

    def _refresh_ui_state(self):
        hx = self.current_char_data["hex"]
        imgs = self.drawings.get(hx, [])
        idx = self.img_indices.get(hx, 0)
        n_imgs = max(1, len(imgs))
        has_content = any(len(s) > 0 for s in imgs) if imgs else False
        self.header_label.setText(
            f"当前书写: {self.current_char_data['char']}  "
            f"({self.current_char_data['code']} · {self.current_char_data['pinyin']})  "
            f"[本字第 {idx+1}/{n_imgs} 张{' · 有内容' if has_content else ''}]"
        )
        uniq = self._count_unique_chars()
        total_img = self._count_total_images()
        self.progress_label.setText(f"已采集: {uniq} 字 · {total_img} 张图  (需≥{MIN_CHARS_FOR_EXPORT}字可导出ZIP)")

    # ---------- Navigation ----------
    def _on_swipe(self, direction: str):
        if direction in ("up", "down"):
            self._change_char(-1 if direction == "up" else 1)
        elif direction in ("left", "right"):
            self._change_image(-1 if direction == "left" else 1)

    def _change_char(self, delta: int):
        self._commit_current_canvas()
        new_idx = self.current_char_idx + delta
        if 0 <= new_idx < len(self.all_chars):
            self.current_char_idx = new_idx
            self.current_char_data = self.all_chars[new_idx]
            # Sync list selection without recursive trigger if possible
            self.char_list.blockSignals(True)
            self.char_list.setCurrentRow(new_idx)
            self.char_list.blockSignals(False)
            self._load_current_image()
            self._refresh_ui_state()
            self._save_progress(show_msg=False)

    def _change_image(self, delta: int):
        self._commit_current_canvas()
        hx = self.current_char_data["hex"]
        imgs = self.drawings.get(hx, [[]])
        if not imgs:
            self.drawings[hx] = [[]]
            imgs = self.drawings[hx]
        cur = self.img_indices.get(hx, 0)
        new_idx = max(0, min(len(imgs) - 1, cur + delta))
        self.img_indices[hx] = new_idx
        self._load_current_image()
        self._refresh_ui_state()

    def _on_char_selected(self, row: int):
        if row < 0:
            return
        self._commit_current_canvas()
        item_data = self.char_list.item(row).data(Qt.ItemDataRole.UserRole)
        self.current_char_data = item_data
        # Find index in all_chars
        for i, c in enumerate(self.all_chars):
            if c["hex"] == item_data["hex"]:
                self.current_char_idx = i
                break
        self._load_current_image()
        self._refresh_ui_state()

    def _load_char_list(self, items):
        self.char_list.blockSignals(True)
        self.char_list.clear()
        for item in items:
            lw = QListWidgetItem(f"{item['char']}   [{item['code']}] {item['pinyin']}")
            lw.setData(Qt.ItemDataRole.UserRole, item)
            self.char_list.addItem(lw)
        self.char_list.blockSignals(False)
        # Restore selection
        if 0 <= self.current_char_idx < len(items):
            self.char_list.setCurrentRow(self.current_char_idx)
        elif items:
            self.char_list.setCurrentRow(0)

    def _on_search(self, text: str):
        kw = text.strip().upper()
        if not kw:
            self._load_char_list(self.all_chars)
            return
        filtered = [
            c for c in self.all_chars
            if kw in c["char"] or kw in c["code"] or kw in c["pinyin"] or kw in c["hex"]
        ]
        self._load_char_list(filtered)

    def _pick_color(self):
        color = QColorDialog.getColor(self.canvas.brush_color, self)
        if color.isValid():
            self.canvas.brush_color = color

    def _open_data_folder(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(self.data_dir))

    # ---------- Export ----------
    def _export_all_images(self):
        ok, sid, sname = self._validate_contributor()
        if not ok:
            return
        self._commit_current_canvas()
        count = 0
        for ch in self.all_chars:
            hx = ch["hex"]
            imgs = self.drawings.get(hx, [])
            for i, strokes_data in enumerate(imgs):
                if not strokes_data:
                    continue
                # Temporarily load and save
                self.canvas.load_strokes(strokes_data)
                save_sample_dual_format(self.canvas, self.data_dir, ch, sid, sname, img_index=i)
                count += 1
        self._load_current_image()
        QMessageBox.information(self, "导出完成", f"已导出 {count} 组 PNG+SVG 到\n{self.data_dir}")

    def _export_zip(self):
        ok, sid, sname = self._validate_contributor()
        if not ok:
            return
        uniq = self._count_unique_chars()
        if uniq < MIN_CHARS_FOR_EXPORT:
            QMessageBox.warning(
                self, "字数不足",
                f"当前仅完成 {uniq} 个不同彝文字。\n至少需要 {MIN_CHARS_FOR_EXPORT} 个字才能导出 ZIP。\n请继续绘画！"
            )
            return
        # First dump all images
        self._commit_current_canvas()
        for ch in self.all_chars:
            hx = ch["hex"]
            imgs = self.drawings.get(hx, [])
            for i, strokes_data in enumerate(imgs):
                if not strokes_data:
                    continue
                self.canvas.load_strokes(strokes_data)
                save_sample_dual_format(self.canvas, self.data_dir, ch, sid, sname, img_index=i)
        self._load_current_image()

        tag = build_contributor_tag(sid, sname)
        default_name = f"bburmabbur_v{APP_VERSION}_{tag}.zip"
        zip_path, _ = QFileDialog.getSaveFileName(self, "保存手写数据集 ZIP", default_name, "ZIP 压缩包 (*.zip)")
        if zip_path:
            total = export_dataset_zip(self.data_dir, zip_path, sid, sname, version=APP_VERSION)
            QMessageBox.information(
                self, "打包成功",
                f"成功打包 {total} 组（SVG + PNG）手写数据！\n保存路径：{zip_path}\n\n"
                "请将此压缩包上传百度网盘并回帖分享链接。"
            )

    def _export_font(self):
        ok, sid, sname = self._validate_contributor()
        if not ok:
            return
        self._commit_current_canvas()
        uniq = self._count_unique_chars()
        if uniq < 1165:
            QMessageBox.warning(
                self, "字库未完成",
                f"当前已完成 {uniq}/1165 个彝文字。\n必须写完全部 1165 个字才能导出 TTF/OTF 字体。"
            )
            return

        # Let user choose which image per char
        dlg = FontSelectDialog(self, self.all_chars, self.drawings, self.font_chosen)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        self.font_chosen = dlg.chosen

        path, _ = QFileDialog.getSaveFileName(
            self, "保存字体文件",
            f"bburmabburYiHand_v{APP_VERSION}.ttf",
            "TrueType Font (*.ttf);;OpenType Font (*.otf)"
        )
        if not path:
            return

        # Convert drawings to Stroke objects for exporter
        stroke_drawings = {}
        for hx, img_list in self.drawings.items():
            stroke_drawings[hx] = []
            for sd in img_list:
                stroke_drawings[hx].append([Stroke.from_dict(d) for d in sd])

        success = export_ttf_from_drawings(
            stroke_drawings, self.all_chars, self.font_chosen, path
        )
        if success:
            QMessageBox.information(self, "字体导出成功", f"已生成字体：\n{path}\n\n注意：手写字体为示意轮廓，实际使用建议进一步用专业工具修整。")
        else:
            QMessageBox.warning(
                self, "导出失败",
                "字体生成失败。请确认已安装 fonttools（pip install fonttools）。\n"
                "或检查是否每个字都有有效笔迹。"
            )

    def _test_recognition(self):
        """Simple handwriting similarity test against saved samples of current char."""
        self._commit_current_canvas()
        hx = self.current_char_data["hex"]
        imgs = self.drawings.get(hx, [])
        current = self.canvas.get_strokes_data()
        if not current:
            QMessageBox.information(self, "提示", "请先在画布上写一些笔画再测试。")
            return
        if not imgs or all(not s for s in imgs):
            QMessageBox.information(
                self, "提示",
                f"当前字「{self.current_char_data['char']}」还没有保存任何样本。\n"
                "请先用「＋ 新建本字图」或切换后再回来积累样本。"
            )
            return

        scores = []
        for i, sample in enumerate(imgs):
            if not sample:
                continue
            # Convert current and sample to Stroke for the helper
            sim = strokes_similarity(
                [Stroke.from_dict(d) for d in current],
                [Stroke.from_dict(d) for d in sample]
            )
            scores.append((i, sim))

        if not scores:
            QMessageBox.information(self, "结果", "没有可比较的样本。")
            return

        scores.sort(key=lambda x: -x[1])
        best_idx, best_score = scores[0]
        high_count = sum(1 for _, s in scores if s > 0.75)

        msg = f"与本字已有样本的最高相似度：{best_score:.1%}（第 {best_idx+1} 张）\n"
        if best_score < 0.45:
            msg += "\n⚠️ 相似度偏低，建议多画几张本字样本，提升识别稳定性。"
        elif high_count >= 3:
            msg += f"\nℹ️ 有 {high_count} 张样本相似度都较高，可适当减少重复，或换其他字继续。"
        else:
            msg += "\n✓ 匹配正常，可继续积累其他字。"
        QMessageBox.information(self, "手写识别测试结果", msg)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    icon_file = resource_path(os.path.join("assets", "app_icon.png"))
    if os.path.exists(icon_file):
        app.setWindowIcon(QIcon(icon_file))
    win = MainWindow()
    win.show()
    sys.exit(app.exec())
