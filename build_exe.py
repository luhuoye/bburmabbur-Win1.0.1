import PyInstaller.__main__

PyInstaller.__main__.run([
    "main.py",
    "--name=凉山彝文手写采集器_Win",
    "--onefile",
    "--windowed",
    "--clean",
])
