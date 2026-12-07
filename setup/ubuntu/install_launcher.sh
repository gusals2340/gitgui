#!/bin/bash
# 우분투 메뉴/바탕화면에 GitGui 실행 아이콘(귀여운 아이콘 포함)을 만든다. 한 번만 하면 된다.
#   bash setup/ubuntu/install_launcher.sh
# 아이콘을 더블클릭하면 터미널이 열리며 번호 메뉴가 뜬다(실행 권한이 없어도 bash 로 부르므로 동작한다).
# 폴더를 옮기면 다시 실행한다.
set -e
HERE="$(cd "$(dirname "$0")/../.." && pwd -P)"
ICON="$HERE/gitgui/assets/icon.png"
chmod +x "$HERE"/setup/ubuntu/*.sh 2>/dev/null || true
sed -i 's/\r$//' "$HERE"/setup/ubuntu/*.sh 2>/dev/null || true   # 윈도우에서 복사하며 생긴 CRLF 제거

make_desktop() {   # $1 = 만들 .desktop 경로
    cat > "$1" <<EOF
[Desktop Entry]
Type=Application
Name=GitGui
Comment=개인용 Git UI
Exec=bash "$HERE/setup/ubuntu/gitgui.sh"
Icon=$ICON
Terminal=true
Categories=Development;
EOF
    chmod +x "$1"
    echo "만들었습니다: $1"
}

mkdir -p "$HOME/.local/share/applications"
make_desktop "$HOME/.local/share/applications/gitgui.desktop"
for d in "$HOME/바탕화면" "$HOME/Desktop"; do
    [ -d "$d" ] && make_desktop "$d/GitGui.desktop" && break
done
echo "끝. 바탕화면 아이콘이 '실행 허용' 을 물으면 허용하세요(우클릭 → 속성 → 권한)."
echo "터미널에서는 ./setup/ubuntu/gitgui.sh 로 바로 실행됩니다."
