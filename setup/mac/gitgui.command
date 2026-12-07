#!/usr/bin/env bash
# 맥 더블클릭용: 터미널이 열리며 설치·실행·종료 메뉴가 뜬다.
# 처음 한 번 실행 권한이 필요하다:  chmod +x setup/mac/gitgui.command setup/mac/gitgui_mac.sh
exec bash "$(cd "$(dirname "$0")" && pwd -P)/gitgui_mac.sh" "$@"
