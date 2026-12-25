#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# main.py
"""
Точка входа для утилиты управления OWON SPE3051.
"""
import sys
from main_window import OwonPSUWindow


def main():
    try:
        app = OwonPSUWindow()
        app.run()
    except Exception as e:
        print(f"Критическая ошибка при запуске: {e!r}")
        sys.exit(1)


if __name__ == "__main__":
    main()