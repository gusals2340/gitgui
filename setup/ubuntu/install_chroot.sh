#!/bin/bash
# 우분투 14.04 에서 GitGui 를 돌리기 위한 20.04(focal) chroot 환경을 만든다. (최초 1회)
#
#   sudo -E bash setup/ubuntu/install_chroot.sh
#
# 프록시를 쓰면 먼저 export http_proxy=... https_proxy=... 를 하고 `sudo -E` 로 실행한다.
# 환경 위치를 바꾸려면: sudo -E GITGUI_ROOT=/경로 bash setup/ubuntu/install_chroot.sh
set -e

ROOT="${GITGUI_ROOT:-/opt/gitgui-root}"
SUITE=focal
MIRROR="${GITGUI_MIRROR:-http://archive.ubuntu.com/ubuntu}"

if [ "$(id -u)" -ne 0 ]; then
    echo "root 권한이 필요합니다: sudo -E bash $0" >&2
    exit 1
fi

echo "== 1/5 debootstrap 준비"
command -v debootstrap >/dev/null || { apt-get update && apt-get install -y debootstrap; }
# 14.04 의 debootstrap 은 focal 스크립트가 없다. gutsy 스크립트를 가리키게 한다(공식 우회 방법).
if [ ! -e "/usr/share/debootstrap/scripts/$SUITE" ]; then
    ln -s gutsy "/usr/share/debootstrap/scripts/$SUITE"
fi

echo "== 2/5 기본 시스템 내려받기 ($ROOT, 약 300MB)"
if [ -x "$ROOT/bin/bash" ]; then
    echo "이미 있습니다. 건너뜁니다."
else
    # 14.04 의 키링에 focal 서명 키가 없을 수 있다. 검증 실패 시에만 검증 없이 다시 시도한다.
    if ! debootstrap --variant=minbase "$SUITE" "$ROOT" "$MIRROR"; then
        echo "경고: 서명 검증이 실패했습니다. 공식 미러($MIRROR)에서 검증 없이 다시 받습니다." >&2
        debootstrap --no-check-gpg --variant=minbase "$SUITE" "$ROOT" "$MIRROR"
    fi
fi

echo "== 3/5 설치용 임시 마운트"
for d in proc sys dev dev/pts; do
    mountpoint -q "$ROOT/$d" || mount --bind "/$d" "$ROOT/$d"
done
cp /etc/resolv.conf "$ROOT/etc/resolv.conf"
trap 'umount "$ROOT/dev/pts" "$ROOT/dev" "$ROOT/sys" "$ROOT/proc" 2>/dev/null || true' EXIT

echo "== 4/5 패키지 설치 (python3, git, Qt 실행용 라이브러리, 한글 글꼴)"
cat > "$ROOT/etc/apt/sources.list" <<EOF
deb $MIRROR $SUITE main universe
deb $MIRROR $SUITE-updates main universe
deb $MIRROR $SUITE-security main universe
EOF
chroot "$ROOT" /bin/bash -e <<'EOS'
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends \
    python3 python3-pip python3-venv git openssh-client ca-certificates locales \
    fonts-nanum fontconfig \
    libgl1 libegl1 libglib2.0-0 libdbus-1-3 libfontconfig1 libxkbcommon0 libxkbcommon-x11-0 \
    libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-randr0 \
    libxcb-render-util0 libxcb-shape0 libxcb-xinerama0 libxcb-xkb1 libxcb-sync1 libxcb-xfixes0
locale-gen ko_KR.UTF-8
fc-cache -f
apt-get clean
EOS

echo "== 5/5 PySide6 설치 (pip, 약 300MB)"
# PySide6 6.7 까지가 focal 의 Python 3.8 을 지원한다. 앱은 QtCore/QtGui/QtWidgets 만 쓰므로 Essentials 로 충분하다.
chroot "$ROOT" /bin/bash -e <<'EOS'
python3 -m pip install --upgrade pip
python3 -m pip install --no-cache-dir "PySide6-Essentials>=6.6,<6.8"
EOS

echo
echo "설치 끝. 실행: bash $(cd "$(dirname "$0")" && pwd)/gitgui.sh [저장소_경로]"
