#!/bin/bash
# 우분투 14.04 에서 GitGui 실행 (install_chroot.sh 로 만든 20.04 chroot 안에서 돈다).
#
#   bash setup/ubuntu/gitgui.sh [저장소_경로]        (sudo 를 붙이지 않는다. 필요한 곳은 스크립트가 알아서 sudo 를 쓴다)
#
# 실행하면 번호 메뉴가 나온다.
#   1) 마운트 + 프로그램 실행 (프로그램을 끝내면 마운트도 같이 해제)
#   2) 마운트만
#   3) 마운트 해제만
#   0) 나가기
#
# 환경 변수
#   GITGUI_ROOT   chroot 위치 (기본 /opt/gitgui-root)
#   GITGUI_BINDS  저장소가 /home /tmp /media /mnt 밖에 있을 때 같이 연결할 폴더들 (공백으로 구분, 예: "/work /data")
#   GITGUI_UMOUNT=1  메뉴 없이 마운트를 해제하고 끝낸다
set -e

ROOT="${GITGUI_ROOT:-/opt/gitgui-root}"
# 같은 경로로 연결할 호스트 폴더. 저장소와 이 프로그램이 이 안에 있어야 한다.
BINDS="/home /tmp /media /mnt $GITGUI_BINDS"

if [ "$(id -u)" -eq 0 ]; then
    echo "sudo 없이 일반 사용자로 실행하세요: bash $0" >&2
    exit 1
fi

if [ ! -x "$ROOT/bin/bash" ]; then
    echo "chroot 환경이 없습니다. 먼저: sudo bash setup/ubuntu/install_chroot.sh" >&2
    exit 1
fi

# 이 chroot 에서 앱이 실행 중인지 본다. (다른 창이 떠 있으면 마운트를 해제하면 안 된다.)
app_running() {
    pgrep -f "chroot $ROOT /usr/bin/setpriv" >/dev/null
}

# chroot 아래에 연결된 것을 모두 찾아 안쪽(깊은 경로)부터 해제한다.
umount_all() {
    if app_running; then
        echo "실행 중인 앱이 있어 마운트를 해제하지 않습니다. 앱을 모두 끈 뒤 다시 하세요."
        return 0
    fi
    sudo bash -c '
    awk -v r="$1" "index(\$2, r \"/\") == 1 {print \$2}" /proc/mounts | sort -r | while read -r m; do
        umount "$m" 2>/dev/null || umount -l "$m"
    done
    ' _ "$ROOT"
    echo "마운트를 해제했습니다."
}

if [ "$GITGUI_UMOUNT" = "1" ]; then
    umount_all
    exit 0
fi

# 심볼릭 링크를 풀어 실제 경로로 맞춘다(링크가 가리키는 곳도 연결 대상 안에 있어야 chroot 안에서 보인다).
HERE="$(cd "$(dirname "$0")/../.." && pwd -P)"
ARGS=()
for a in "$@"; do
    if [ -d "$a" ]; then ARGS+=("$(cd "$a" && pwd -P)"); else ARGS+=("$a"); fi
done

# 이 프로그램과 저장소가 연결 대상 안에 있는지 확인한다.
check_bound() {
    for b in $BINDS; do case "$1/" in "$b"/*) return 0;; esac; done
    echo "경고: $1 는 chroot 에 연결되지 않습니다. GITGUI_BINDS=\"$1\" 를 앞에 붙여 다시 실행하세요." >&2
    return 1
}

# 아직 연결되지 않은 것만 연결한다 (sudo 한 번으로 처리).
# --rbind: /mnt/hdd_data 처럼 그 아래에 따로 마운트된 디스크도 함께 보이게 한다.
mount_all() {
    check_bound "$HERE" || return 1
    for a in "${ARGS[@]}"; do [ -d "$a" ] && { check_bound "$a" || return 1; }; done
    sudo bash -c '
    ROOT="$1"; shift
    for d in proc sys dev dev/pts; do mountpoint -q "$ROOT/$d" || mount --bind "/$d" "$ROOT/$d"; done
    for b in "$@"; do
        [ -d "$b" ] || continue
        mkdir -p "$ROOT$b"
        mountpoint -q "$ROOT$b" || mount --rbind "$b" "$ROOT$b"
    done
    cp /etc/resolv.conf "$ROOT/etc/resolv.conf"
    ' _ "$ROOT" $BINDS
    echo "마운트했습니다."
}

# 일반 사용자 권한으로 chroot 안에서 실행한다. 화면(X11)·ssh 키·git 설정은 홈 폴더로 그대로 쓴다.
# 14.04 의 chroot 는 --userspec 를 쓰면 20.04 의 libnss 를 잘못 불러 멈춘다.
# 그래서 root 로 들어간 뒤, 안쪽 20.04 의 setpriv 가 숫자 ID 로 권한을 낮춘다.
run_app() {
    sudo chroot "$ROOT" /usr/bin/setpriv \
        --reuid="$(id -u)" --regid="$(id -g)" --groups="$(id -G | tr ' ' ',')" \
        /usr/bin/env \
        HOME="$HOME" USER="$(id -un)" \
        DISPLAY="$DISPLAY" XAUTHORITY="${XAUTHORITY:-$HOME/.Xauthority}" \
        SSH_AUTH_SOCK="$SSH_AUTH_SOCK" \
        LANG=ko_KR.UTF-8 LC_ALL=ko_KR.UTF-8 \
        QT_QPA_PLATFORM=xcb QT_XCB_GL_INTEGRATION=none \
        PATH=/usr/local/bin:/usr/bin:/bin \
        python3 "$HERE/run.py" "${ARGS[@]}" \
        2> >(grep --line-buffered -v 'OpenType support missing' >&2)   # 글꼴 경고(동작에 영향 없음)만 거른다
}

while true; do
    echo
    echo "===== GitGui (우분투 14.04 chroot) ====="
    echo " 1) 마운트 + 프로그램 실행 (끝내면 마운트도 해제)"
    echo " 2) 마운트만"
    echo " 3) 마운트 해제만"
    echo " 0) 나가기"
    read -r -p "번호를 고르세요: " n
    case "$n" in
        1)
            mount_all || continue
            rc=0
            run_app || rc=$?
            [ "$rc" -eq 0 ] || echo "프로그램이 오류 코드 $rc 로 끝났습니다."
            umount_all
            break ;;
        2) mount_all || true ;;
        3) umount_all ;;
        0) break ;;
        *) echo "0~3 중에서 고르세요." ;;
    esac
done
