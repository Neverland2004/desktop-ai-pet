#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Windows 双击启动入口。
先设置 PyQt5 的 Qt 插件路径，再运行 main.py，避免 pythonw 找不到平台插件。
"""

import os
import runpy


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)

try:
    import PyQt5

    pyqt_dir = os.path.dirname(PyQt5.__file__)
    platform_dir = os.path.join(pyqt_dir, "Qt5", "plugins", "platforms")
    if os.path.exists(os.path.join(platform_dir, "qwindows.dll")):
        os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = platform_dir
except Exception:
    pass

runpy.run_path(os.path.join(BASE_DIR, "main.py"), run_name="__main__")
