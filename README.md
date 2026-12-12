# bburmabbur v1.0.2（仅限非商用）

- **软件名称**：`bburmabbur`
- **版本**：`1.0.2`
- **使用许可**：**仅允许非商用使用（CC BY-NC 4.0）**，严禁任何商业用途。
- **独立说明**：与其他相关项目完全独立，互不影响。

## v1.0.2 主要更新

1. **绘画保留**：切换到下一字时，前面已绘画的字笔迹保留；返回时仍能看到该字的绘画。同一彝文字支持多张图。
2. **进度保存**：自动/手动保存进度，下次打开从上次位置继续。至少完成 **5 个不同彝文字** 才允许导出 ZIP。
3. **手势导航**：田字格区域上下滑动（或鼠标滚轮）更换彝文字；左右滑动（或 Shift+滚轮）更换该字已绘画的不同图片。
4. **字体导出**：写完全部 1165 个彝文字后，可导出 TTF/OTF。支持在选择界面中为每个字指定使用哪一张图（默认第一张）。
5. **打开数据文件夹**：一键打开本地保存目录。
6. **手写识别测试**：对当前画布内容与本字已有样本做简单相似度比较，相似度过低或过高时给出提示，鼓励用户多画该字样本。

## GitHub 云端构建 Windows 软件

推送到 GitHub 后，`.github/workflows/build-windows.yml` 将在 `windows-latest` 上自动使用 PyInstaller 打包生成 `bburmabbur_v1.0.2.exe`（内置 Python 运行时与依赖，含 fonttools）。

## 本地运行与打包命令

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
python build_exe.py
```

## 数据位置

默认保存在用户目录下的 `bburmabbur_HandwriteData` 文件夹，进度文件为 `progress_v102.json`。
