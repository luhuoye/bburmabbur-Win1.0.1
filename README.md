# bburmabbur v1.0.1（仅限非商用）

- **软件名称**：`bburmabbur`
- **版本**：`1.0.1`
- **使用许可**：**仅允许非商用使用（CC BY-NC 4.0）**，严禁任何商业用途。
- **独立说明**：与 `Bburmazhy`（v1.0.1）完全独立，互不影响。

## GitHub 云端构建 Windows 软件

推送到 GitHub 后，`.github/workflows/build-windows.yml` 将在 `windows-latest` 上自动使用 PyInstaller 打包生成 `bburmabbur_v1.0.1.exe`（内置 Python 运行时与依赖）。

## 本地运行与打包命令

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
python build_exe.py
```
