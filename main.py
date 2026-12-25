#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Точка входа для утилиты управления OWON SPE3051.
"""
import sys
from main_window import OwonPSUWindow


def main():
    try:
        app = OwonPSUWindow(port='COM7')  # Укажите ваш COM-порт
        app.run()
    except Exception as e:
        print(f"Критическая ошибка при запуске: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()