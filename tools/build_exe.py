# -*- coding: utf-8 -*-
"""GitGui 를 실행 파일로 빌드한다(PyInstaller 필요). 지금 쓰는 운영체제용으로만 만들어진다.

    python tools/build_exe.py

결과: dist/GitGui/GitGui.exe. 폴더(dist/GitGui) 를 통째로 옮겨서 쓴다. 쓰는 PC 에도 git 은 있어야 한다.
한 파일(--onefile)로 만들지 않는 이유: 실행할 때마다 압축을 풀어 시작이 느리고, 다시 시작 기능에 처리가 더 필요하다.
"""
import os
import sys

import PyInstaller.__main__

# 아나콘다 환경을 활성화하지 않고 실행하면 ffi.dll 같은 DLL 을 못 찾아 exe 가 시작하자마자 죽는다.
_dll_dir = os.path.join(sys.prefix, "Library", "bin")
if os.path.isdir(_dll_dir):
    os.environ["PATH"] = _dll_dir + os.pathsep + os.environ.get("PATH", "")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "gitgui", "assets")

PyInstaller.__main__.run([
    os.path.join(ROOT, "run.py"),
    "--name", "GitGui",
    "--windowed",                                   # 검은 콘솔 창 없이
    "--noconfirm",
    "--icon", os.path.join(ASSETS, "icon.ico"),
    "--add-data", ASSETS + os.pathsep + "gitgui/assets",
    "--distpath", os.path.join(ROOT, "dist"),
    "--workpath", os.path.join(ROOT, "build"),
    "--specpath", os.path.join(ROOT, "build"),
])
