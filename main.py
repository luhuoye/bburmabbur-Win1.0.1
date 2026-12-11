import sys
import os
import json
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QListWidget,
    QListWidgetItem, QLineEdit, QPushButton, QLabel, QComboBox, QSlider,
    QCheckBox, QFileDialog, QMessageBox, QColorDialog, QGroupBox
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QIcon
from yi_chars import get_all_yi_characters
from canvas_widget import YiCanvasWidget
from exporter import save_sample_dual_format, export_dataset_zip, build_contributor_tag

APP_VERSION = "1.0.1"


def resource_path(rel_path: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel_path)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"bburmabbur v{APP_VERSION} - 凉山彝文手写数据采集工具 (仅限非商用)")
        self.resize(1160, 750)

        icon_file = resource_path(os.path.join("assets", "app_icon.png"))
        if os.path.exists(icon_file):
            self.setWindowIcon(QIcon(icon_file))

        self.data_dir = os.path.join(os.path.expanduser("~"), "bburmabbur_HandwriteData")
        os.makedirs(self.data_dir, exist_ok=True)
        self.config_path = os.path.join(self.data_dir, "user_profile.json")

        self.all_chars = get_all_yi_characters()
        self.current_char_data = self.all_chars[0]
        self._init_ui()
        self._load_default_profile()
        self._load_char_list(self.all_chars)
        self._refresh_counts()

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)

        left_panel = QVBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("搜索彝文 / 拼音 / Unicode(如 A071)...")
        self.search_input.textChanged.connect(self._on_search)
        left_panel.addWidget(self.search_input)

        self.char_list = QListWidget()
        self.char_list.setFont(QFont("Microsoft Yi Baiti", 16))
        self.char_list.currentRowChanged.connect(self._on_char_selected)
        left_panel.addWidget(self.char_list)

        self.progress_label = QLabel("已采集: 0 份样本 (支持同字多张)")
        left_panel.addWidget(self.progress_label)
        main_layout.addLayout(left_panel, 2)

        center_panel = QVBoxLayout()
        self.header_label = QLabel("当前书写: ꀀ (U+A000) · 本字已存 0 张")
        self.header_label.setFont(QFont("Microsoft YaHei", 15, QFont.Weight.Bold))
        self.header_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        center_panel.addWidget(self.header_label)

        self.canvas = YiCanvasWidget()
        center_panel.addWidget(self.canvas, 1)

        action_bar = QHBoxLayout()
        btn_undo = QPushButton("撤销")
        btn_undo.clicked.connect(self.canvas.undo)
        btn_redo = QPushButton("重做")
        btn_redo.clicked.connect(self.canvas.redo)
        btn_clear = QPushButton("清空画布")
        btn_clear.clicked.connect(self.canvas.clear_canvas)

        btn_save_more = QPushButton("保存当前张 (继续写同字)")
        btn_save_more.setStyleSheet("background-color: #0277BD; color: white; font-weight: bold; padding: 8px;")
        btn_save_more.clicked.connect(self._save_stay_same_char)

        btn_save_next = QPushButton("保存并写下一字 →")
        btn_save_next.setStyleSheet("background-color: #2E7D32; color: white; font-weight: bold; padding: 8px;")
        btn_save_next.clicked.connect(self._save_and_next)

        action_bar.addWidget(btn_undo)
        action_bar.addWidget(btn_redo)
        action_bar.addWidget(btn_clear)
        action_bar.addWidget(btn_save_more, 2)
        action_bar.addWidget(btn_save_next, 2)
        center_panel.addLayout(action_bar)
        main_layout.addLayout(center_panel, 5)

        right_panel = QVBoxLayout()

        brush_box = QGroupBox("笔刷与输入设备设置")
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
        brush_layout.addWidget(QLabel("支持设备: 鼠标 / 触摸屏(Win Ink) / 数位板压感"))
        right_panel.addWidget(brush_box)

        ghost_box = QGroupBox("田字格虚影辅助")
        ghost_layout = QVBoxLayout(ghost_box)
        chk_ghost = QCheckBox("显示彝文虚影")
        chk_ghost.setChecked(True)
        chk_ghost.toggled.connect(lambda c: (setattr(self.canvas, "show_ghost", c), self.canvas.update()))
        ghost_layout.addWidget(chk_ghost)

        chk_mode = QCheckBox("描红模式 (取消勾选切换为左上角临摹)")
        chk_mode.setChecked(True)
        chk_mode.toggled.connect(lambda c: (setattr(self.canvas, "trace_mode", c), self.canvas.update()))
        ghost_layout.addWidget(chk_mode)

        alpha_slider = QSlider(Qt.Orientation.Horizontal)
        alpha_slider.setRange(5, 60)
        alpha_slider.setValue(22)
        alpha_slider.valueChanged.connect(
            lambda v: (setattr(self.canvas, "ghost_opacity", v / 100.0), self.canvas.update())
        )
        ghost_layout.addWidget(QLabel("虚影深浅透明度:"))
        ghost_layout.addWidget(alpha_slider)
        right_panel.addWidget(ghost_box)

        export_box = QGroupBox("贡献者信息与数据导出 (必填至少一项)")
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

        btn_zip = QPushButton("一键打包导出 ZIP 压缩包")
        btn_zip.setStyleSheet("background-color: #1565C0; color: white; font-weight: bold; padding: 8px;")
        btn_zip.clicked.connect(self._export_zip)
        export_layout.addWidget(btn_zip)

        guide = QLabel(
            f"【v{APP_VERSION} 众包说明】\n"
            "1. 填写贴吧/社交媒体ID或名称（至少填一项，可设为默认）\n"
            "2. 同一彝文可多次点击「保存当前张」采集不同笔迹\n"
            "3. 导出 ZIP 上传百度网盘，回帖分享链接即可"
        )
        guide.setWordWrap(True)
        export_layout.addWidget(guide)
        right_panel.addWidget(export_box)

        right_panel.addStretch()
        main_layout.addLayout(right_panel, 3)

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

    def _count_for_hex(self, hex_code: str) -> int:
        return len([f for f in os.listdir(self.data_dir) if f.startswith(f"{hex_code}_") and f.endswith(".png")])

    def _refresh_counts(self):
        total = len([f for f in os.listdir(self.data_dir) if f.endswith(".png")])
        char_cnt = self._count_for_hex(self.current_char_data["hex"])
        self.progress_label.setText(f"已采集总计: {total} 张样本 (1165字库)")
        self.header_label.setText(
            f"当前书写: {self.current_char_data['char']}  "
            f"({self.current_char_data['code']} · {self.current_char_data['pinyin']})  "
            f"[本字已存 {char_cnt} 张]"
        )

    def _load_char_list(self, items):
        self.char_list.clear()
        for item in items:
            lw = QListWidgetItem(f"{item['char']}   [{item['code']}] {item['pinyin']}")
            lw.setData(Qt.ItemDataRole.UserRole, item)
            self.char_list.addItem(lw)
        if items:
            self.char_list.setCurrentRow(0)

    def _on_search(self, text: str):
        kw = text.strip().upper()
        if not kw:
            self._load_char_list(self.all_chars)
            return
        filtered = [
            c for c in self.all_chars
            if kw in c["char"] or kw in c["code"] or kw in c["pinyin"]
        ]
        self._load_char_list(filtered)

    def _on_char_selected(self, row: int):
        if row < 0:
            return
        item_data = self.char_list.item(row).data(Qt.ItemDataRole.UserRole)
        self.current_char_data = item_data
        self.canvas.set_character(item_data["char"])
        self._refresh_counts()

    def _pick_color(self):
        color = QColorDialog.getColor(self.canvas.brush_color, self)
        if color.isValid():
            self.canvas.brush_color = color

    def _do_save_current(self) -> bool:
        if not self.canvas.strokes:
            QMessageBox.warning(self, "提示", "画布为空，请先书写彝文字再保存！")
            return False
        ok, sid, sname = self._validate_contributor()
        if not ok:
            return False
        save_sample_dual_format(self.canvas, self.data_dir, self.current_char_data, sid, sname)
        self._refresh_counts()
        return True

    def _save_stay_same_char(self):
        if self._do_save_current():
            self.canvas.clear_canvas()

    def _save_and_next(self):
        if self._do_save_current():
            next_row = self.char_list.currentRow() + 1
            if next_row < self.char_list.count():
                self.char_list.setCurrentRow(next_row)
            else:
                self.canvas.clear_canvas()
                QMessageBox.information(self, "完成", "当前列表已全部书写完成！请点击右侧导出 ZIP。")

    def _export_zip(self):
        ok, sid, sname = self._validate_contributor()
        if not ok:
            return
        tag = build_contributor_tag(sid, sname)
        default_name = f"bburmabbur_v{APP_VERSION}_{tag}.zip"
        zip_path, _ = QFileDialog.getSaveFileName(self, "保存手写数据集 ZIP", default_name, "ZIP 压缩包 (*.zip)")
        if zip_path:
            total = export_dataset_zip(self.data_dir, zip_path, sid, sname)
            QMessageBox.information(
                self, "打包成功",
                f"成功打包 {total} 组（SVG + PNG）手写数据！\n保存路径：{zip_path}\n\n请将此压缩包上传百度网盘并回帖分享链接。"
            )


if __name__ == "__main__":
    app = QApplication(sys.argv)
    icon_file = resource_path(os.path.join("assets", "app_icon.png"))
    if os.path.exists(icon_file):
        app.setWindowIcon(QIcon(icon_file))
    win = MainWindow()
    win.show()
    sys.exit(app.exec())
