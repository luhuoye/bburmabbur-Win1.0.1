import sys
import os
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QListWidget,
    QListWidgetItem, QLineEdit, QPushButton, QLabel, QComboBox, QSlider,
    QCheckBox, QFileDialog, QMessageBox, QColorDialog, QGroupBox
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from yi_chars import get_all_yi_characters
from canvas_widget import YiCanvasWidget
from exporter import save_sample_dual_format, export_dataset_zip


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("凉山彝文手写数据采集工具 v1.0 (Windows 众包版)")
        self.resize(1120, 720)
        self.data_dir = os.path.join(os.path.expanduser("~"), "LiangshanYi_HandwriteData")
        os.makedirs(self.data_dir, exist_ok=True)

        self.all_chars = get_all_yi_characters()
        self.current_char_data = self.all_chars[0]
        self._init_ui()
        self._load_char_list(self.all_chars)

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)

        left_panel = QVBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("搜索彝文 / 拼音 / Unicode(如 A000)...")
        self.search_input.textChanged.connect(self._on_search)
        left_panel.addWidget(self.search_input)

        self.char_list = QListWidget()
        self.char_list.setFont(QFont("Microsoft Yi Baiti", 16))
        self.char_list.currentRowChanged.connect(self._on_char_selected)
        left_panel.addWidget(self.char_list)

        self.progress_label = QLabel("已采集: 0 份样本 (共 1165 字)")
        left_panel.addWidget(self.progress_label)
        main_layout.addLayout(left_panel, 2)

        center_panel = QVBoxLayout()
        self.header_label = QLabel("当前书写: ꀀ (U+A000)")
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
        btn_save_next = QPushButton("保存 (SVG+PNG) 并写下一字 →")
        btn_save_next.setStyleSheet("background-color: #2E7D32; color: white; font-weight: bold; padding: 8px;")
        btn_save_next.clicked.connect(self._save_and_next)

        action_bar.addWidget(btn_undo)
        action_bar.addWidget(btn_redo)
        action_bar.addWidget(btn_clear)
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

        export_box = QGroupBox("众包数据导出 (百度贴吧分享)")
        export_layout = QVBoxLayout(export_box)
        self.uid_input = QLineEdit()
        self.uid_input.setPlaceholderText("输入您的贴吧ID或昵称")
        export_layout.addWidget(QLabel("贡献者昵称:"))
        export_layout.addWidget(self.uid_input)

        btn_zip = QPushButton("一键打包导出 ZIP 压缩包")
        btn_zip.setStyleSheet("background-color: #1565C0; color: white; font-weight: bold; padding: 8px;")
        btn_zip.clicked.connect(self._export_zip)
        export_layout.addWidget(btn_zip)

        guide = QLabel(
            "【众包参与步骤】\n"
            "1. 书写后点击「保存并写下一字」\n"
            "2. 完成后点击「一键打包导出 ZIP」\n"
            "3. 将 ZIP 上传至百度网盘，把分享链接发到贴吧帖子里即可！"
        )
        guide.setWordWrap(True)
        export_layout.addWidget(guide)
        right_panel.addWidget(export_box)

        right_panel.addStretch()
        main_layout.addLayout(right_panel, 3)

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
        self.header_label.setText(f"当前书写: {item_data['char']}  ({item_data['code']} · {item_data['pinyin']})")
        self.canvas.set_character(item_data["char"])

    def _pick_color(self):
        color = QColorDialog.getColor(self.canvas.brush_color, self)
        if color.isValid():
            self.canvas.brush_color = color

    def _save_and_next(self):
        if not self.canvas.strokes:
            QMessageBox.warning(self, "提示", "画布为空，请先书写彝文字再保存！")
            return
        uid = self.uid_input.text().strip() or "tieba_user"
        save_sample_dual_format(self.canvas, self.data_dir, self.current_char_data, uid)
        count = len([f for f in os.listdir(self.data_dir) if f.endswith(".png")])
        self.progress_label.setText(f"已采集: {count} 份样本 (共 1165 字)")

        next_row = self.char_list.currentRow() + 1
        if next_row < self.char_list.count():
            self.char_list.setCurrentRow(next_row)
        else:
            QMessageBox.information(self, "完成", "当前列表已全部书写完成！请点击右侧导出 ZIP。")

    def _export_zip(self):
        uid = self.uid_input.text().strip() or "tieba_user"
        default_name = f"LiangshanYi_Dataset_{uid}.zip"
        zip_path, _ = QFileDialog.getSaveFileName(self, "保存手写数据集 ZIP", default_name, "ZIP 压缩包 (*.zip)")
        if zip_path:
            total = export_dataset_zip(self.data_dir, zip_path, uid)
            QMessageBox.information(
                self, "打包成功",
                f"成功打包 {total} 组（SVG + PNG）手写数据！\n保存路径：{zip_path}\n\n请将此压缩包上传百度网盘并回帖分享链接。"
            )


if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())
