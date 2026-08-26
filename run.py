#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GitGui 실행 진입점.

    python run.py [저장소_경로]

인자를 주지 않으면 마지막으로 열었던 저장소를, 그것도 없으면 현재 폴더를 연다.
"""
import sys
from gitgui.app import main

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
