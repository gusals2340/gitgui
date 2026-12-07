#!/bin/bash
# 우분투 14.04 에서 GitGui 실행 (install_chroot.sh 로 만든 20.04 chroot 안에서 돈다).
#
#   bash setup/gitgui.sh [저장소_경로]
#
# 환경 변수
#   GITGUI_ROOT   chroot 위치 (기본 /opt/gitgui-root)
#   GITGUI_BINDS  저장소가 /home 밖에 있을 때 같이 연결할 폴더들 (공백으로 구분, 예: "/work /data")
#   GITGUI_UMOUNT=1  연결한 폴더를 모두 해제하고 끝낸다
set -e

ROOT="${GITGUI_ROOT:-/opt/gitgui-root}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
# 같은 경로로 연결할 호스트 폴더. 저장소와 이 프로그램이 이 안에 있어야 한다.
BINDS="/home /tmp /media /mnt $GITGUI_BINDS"
SYS="proc sys dev dev/pts"

if [ ! -x "$ROOT/bin/bash" ]; then
    echo "chroot 환경이 없습니다. 먼저: sudo -E bash $HERE/setup/install_chroot.sh" >&2
    exit 1
fi

if [ "$GITGUI_UMOUNT" = "1" ]; then
    for d in $(echo $BINDS | tr ' ' '\n' | tac) ; do sudo umount "$ROOT$d" 2>/dev/null || true; done
    for d in dev/pts dev sys proc; do sudo umount "$ROOT/$d" 2>/dev/null || true; done
    echo "연결을 해제했습니다."
    exit 0
fi

# 인자로 받은 저장소 경로는 chroot 안에서도 같은 경로여야 하므로 절대 경로로 바꾼다.
ARGS=()
for a in "$@"; do
    if [ -d "$a" ]; then ARGS+=("$(cd "$a" && pwd)"); else ARGS+=("$a"); fi
done

# 이 프로그램과 저장소가 연결 대상 안에 있는지 확인한다.
check_bound() {
    for b in $BINDS; do case "$1/" in "$b"/*) return 0;; esac; done
    echo "경고: $1 는 chroot 에 연결되지 않습니다. GITGUI_BINDS=\"$1\" 를 앞에 붙여 다시 실행하세요." >&2
    return 1
}
check_bound "$HERE" || exit 1
for a in "${ARGS[@]}"; do [ -d "$a" ] && { check_bound "$a" || exit 1; }; done

# 아직 연결되지 않은 것만 연결한다 (sudo 한 번으로 처리).
sudo bash -c '
ROOT="$1"; shift
for d in proc sys dev dev/pts; do mountpoint -q "$ROOT/$d" || mount --bind "/$d" "$ROOT/$d"; done
for b in "$@"; do
    [ -d "$b" ] || continue
    mkdir -p "$ROOT$b"
    mountpoint -q "$ROOT$b" || mount --bind "$b" "$ROOT$b"
done
cp /etc/resolv.conf "$ROOT/etc/resolv.conf"
' _ "$ROOT" $BINDS

# 일반 사용자 권한으로 chroot 안에서 실행한다. 화면(X11)·ssh 키·git 설정은 홈 폴더로 그대로 쓴다.
exec sudo chroot --userspec="$(id -u):$(id -g)" "$ROOT" /usr/bin/env \
    HOME="$HOME" USER="$(id -un)" \
    DISPLAY="$DISPLAY" XAUTHORITY="${XAUTHORITY:-$HOME/.Xauthority}" \
    SSH_AUTH_SOCK="$SSH_AUTH_SOCK" \
    LANG=ko_KR.UTF-8 LC_ALL=ko_KR.UTF-8 \
    QT_QPA_PLATFORM=xcb QT_XCB_GL_INTEGRATION=none \
    PATH=/usr/local/bin:/usr/bin:/bin \
    python3 "$HERE/run.py" "${ARGS[@]}"
