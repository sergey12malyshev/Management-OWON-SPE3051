#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# main.py

"""
Entry point for the OWON SPE3051 power supply control utility.
"""
import sys
from main_window import OwonPSUWindow


def main():
    try:
        app = OwonPSUWindow()
        app.run()
    except Exception as e:
        print(f"[main.py] Error: {e!r}")
        sys.exit(1)


if __name__ == "__main__":
    main()