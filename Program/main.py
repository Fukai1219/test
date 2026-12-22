"""金铲铲阵容编辑器（第一版 MVP）入口。

运行：
    E:\\test-vibecoding\\.venv\\Scripts\\python.exe E:\\test-vibecoding\\Program\\main.py
"""
from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
