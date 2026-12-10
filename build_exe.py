import os
import PyInstaller.__main__

icon_arg = "--icon=" + os.path.join("assets", "app_icon.ico")
add_data_arg = "--add-data=" + os.path.join("assets", "app_icon.png") + os.pathsep + "assets"

PyInstaller.__main__.run([
    "main.py",
    "--name=凉山彝文手写采集器_Win_v1.0.1",
    "--onefile",
    "--windowed",
    "--clean",
    icon_arg,
    add_data_arg,
])
