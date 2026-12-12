import os
import PyInstaller.__main__

args = [
    "main.py",
    "--name=bburmabbur_v1.0.2",
    "--onefile",
    "--windowed",
    "--clean",
]

ico_file = os.path.join("assets", "app_icon.ico")
png_file = os.path.join("assets", "app_icon.png")

if os.path.exists(ico_file):
    args.append(f"--icon={ico_file}")
if os.path.exists(png_file):
    args.append(f"--add-data={png_file}{os.pathsep}assets")

# Ensure fonttools and numpy are collected
args.extend([
    "--hidden-import=fontTools",
    "--hidden-import=fontTools.ttLib",
    "--hidden-import=fontTools.pens",
    "--hidden-import=fontTools.fontBuilder",
    "--collect-all=fontTools",
])

PyInstaller.__main__.run(args)
