#!/usr/bin/env bash
# GitGui 맥(macOS)용 설치·실행·종료 메뉴. 더블클릭용은 setup/mac/gitgui.command.
# 파이썬은 시스템/Homebrew 의 python3 로 만드는 .venv, 또는 conda(Miniforge·Anaconda) 환경 중 고른다.
# 고른 환경은 setup/mac/.gitgui_env 에 저장한다(저장소에는 올리지 않는다). 맥 기본 bash 3.2 에서도 돈다.
set -u

HERE="$(cd "$(dirname "$0")" && pwd -P)"
ROOT="$(cd "$HERE/../.." && pwd -P)"
CFG="$HERE/.gitgui_env"
REQ="$ROOT/requirements.txt"
VENV="$ROOT/.venv"
APP_ARGS=("$@")

say()  { printf '%s\n' "$*"; }
warn() { printf '\033[33m%s\033[0m\n' "$*"; }
ok()   { printf '\033[32m%s\033[0m\n' "$*"; }
err()  { printf '\033[31m%s\033[0m\n' "$*"; }
pause() { read -r -p "계속하려면 Enter " _; }

# ---------- 환경 찾기 ----------
find_conda() {
    local d
    for d in "$HOME/miniforge3" "$HOME/mambaforge" "$HOME/miniconda3" "$HOME/anaconda3" \
             "/opt/homebrew/Caskroom/miniforge/base" "/opt/miniconda3" "/opt/anaconda3" "/usr/local/anaconda3"; do
        [ -x "$d/bin/conda" ] && { echo "$d"; return; }
    done
    local c; c="$(command -v conda 2>/dev/null)" && [ -n "$c" ] && { dirname "$(dirname "$c")"; return; }
    return 1
}

py_ver() { "$1" -c 'import sys;print("%d.%d"%sys.version_info[:2])' 2>/dev/null; }

# 3.9~3.13 인 python3 후보 목록(줄마다 "경로 버전")
find_pythons() {
    local seen="" p v
    for p in /opt/homebrew/bin/python3* /usr/local/bin/python3* /usr/bin/python3 "$(command -v python3 2>/dev/null)"; do
        [ -x "$p" ] || continue
        case "$p" in *-config) continue ;; esac
        case "$seen" in *"|$p|"*) continue ;; esac
        v="$(py_ver "$p")" || continue
        [ -n "$v" ] || continue
        local minor="${v#3.}"
        [ "${v%%.*}" = "3" ] && [ "$minor" -ge 9 ] 2>/dev/null && [ "$minor" -le 13 ] && { seen="$seen|$p|"; echo "$p $v"; }
    done
}

# ---------- 설정 저장/읽기 (KEY=값 한 줄씩) ----------
save_cfg() { { echo "KIND=$1"; echo "PYTHON=$2"; echo "CONDA=$3"; echo "NAME=$4"; } > "$CFG"; }
KIND=""; PYTHON=""; CONDA=""; NAME=""
load_cfg() {
    KIND=""; PYTHON=""; CONDA=""; NAME=""
    [ -f "$CFG" ] || return 1
    while IFS='=' read -r k v; do
        case "$k" in KIND) KIND="$v" ;; PYTHON) PYTHON="$v" ;; CONDA) CONDA="$v" ;; NAME) NAME="$v" ;; esac
    done < "$CFG"
    [ -n "$PYTHON" ]
}
need_env() {
    load_cfg && [ -x "$PYTHON" ] && return 0
    warn "설치된 환경이 없습니다. 먼저 1번(설치)을 하세요."; return 1
}

# ---------- 1. 설치 ----------
install_env() {
    say; say "[설치] 파이썬 종류를 고르세요."
    say " 1  시스템/Homebrew 파이썬으로 .venv 만들기"
    say " 2  conda 에 새 환경 만들기(파이썬 버전 지정)"
    say " 3  conda 의 기존 환경 사용"
    say " 0  취소"
    read -r -p "번호: " k
    local python="" kind="" conda="" name=""
    case "$k" in
    1)
        local list; list="$(find_pythons)"
        if [ -z "$list" ]; then
            warn "쓸 수 있는 파이썬(3.9~3.13)을 못 찾았습니다."
            if command -v brew >/dev/null 2>&1; then
                read -r -p "Homebrew 로 python@3.11 을 설치할까요? (y/N) " a
                [ "$a" = "y" ] && brew install python@3.11 && warn "끝나면 1번을 다시 하세요."
            else
                warn "  - Homebrew(https://brew.sh) 설치 뒤 'brew install python@3.11 git' 을 하거나, 2번(conda)을 쓰세요."
            fi
            return
        fi
        local i=0 line
        while IFS= read -r line; do i=$((i+1)); say " $i  $line"; done <<< "$list"
        read -r -p "사용할 파이썬 번호: " n
        local base; base="$(sed -n "${n}p" <<< "$list" | cut -d' ' -f1)"
        [ -n "$base" ] || { warn "취소했습니다."; return; }
        if [ -x "$VENV/bin/python" ]; then warn ".venv 가 이미 있어 다시 만들지 않고 패키지만 갱신합니다."
        else say "venv 만드는 중..."; "$base" -m venv "$VENV" || { err "venv 생성 실패"; return; }; fi
        python="$VENV/bin/python"; kind="venv"
        ;;
    2|3)
        conda="$(find_conda)" || { warn "conda 를 못 찾았습니다. 1번을 쓰거나 Miniforge(brew install --cask miniforge)를 먼저 설치하세요."; return; }
        if [ "$k" = "2" ]; then
            read -r -p "환경 이름 [gitgui]: " name; name="${name:-gitgui}"
            read -r -p "파이썬 버전 [3.11]: " ver; ver="${ver:-3.11}"
            if [ -x "$conda/envs/$name/bin/python" ]; then warn "환경 '$name' 이 이미 있어 그대로 씁니다."
            else say "conda 환경 만드는 중(몇 분 걸림)..."; "$conda/bin/conda" create -n "$name" "python=$ver" -y || { err "conda create 실패"; return; }; fi
        else
            local envs=() d
            for d in "$conda"/envs/*/; do [ -x "${d}bin/python" ] && envs+=("$(basename "$d")"); done
            [ "${#envs[@]}" -gt 0 ] || { warn "기존 환경이 없습니다. 2번으로 새로 만드세요."; return; }
            local i=0 e
            for e in "${envs[@]}"; do i=$((i+1)); say " $i  $e  ($(py_ver "$conda/envs/$e/bin/python"))"; done
            read -r -p "환경 번호: " n
            name="${envs[$((n-1))]:-}"
            [ -n "$name" ] || { warn "취소했습니다."; return; }
        fi
        python="$conda/envs/$name/bin/python"; kind="conda"
        ;;
    *) return ;;
    esac
    save_cfg "$kind" "$python" "$conda" "$name"
    pip_install "$python"
}

pip_install() {
    say; say "pip 와 패키지 설치 중..."
    "$1" -m pip install --upgrade pip
    read -r -p "pip 추가 옵션(프록시·저장소 등, 없으면 Enter): " extra
    # shellcheck disable=SC2086
    "$1" -m pip install -r "$REQ" $extra || { err "패키지 설치에 실패했습니다. 위 오류를 확인하세요."; return; }
    "$1" -c 'import PySide6;print("PySide6", PySide6.__version__, "설치됨")'
    ok "설치 완료."
}

# ---------- 실행 / 종료 ----------
app_pids() { pgrep -f "$ROOT/run.py" 2>/dev/null; }

start_app() {   # $1 = wait 이면 끝날 때까지 기다림
    need_env || return
    [ -n "$(app_pids)" ] && { warn "이미 실행 중입니다. 먼저 종료(4번)하세요."; return; }
    if [ "${1:-}" = "wait" ]; then
        say "실행 중... (창을 닫으면 메뉴로 돌아옵니다)"
        "$PYTHON" "$ROOT/run.py" "${APP_ARGS[@]+"${APP_ARGS[@]}"}"
    else
        nohup "$PYTHON" "$ROOT/run.py" "${APP_ARGS[@]+"${APP_ARGS[@]}"}" >/dev/null 2>&1 &
        ok "백그라운드로 실행했습니다(PID $!)."
    fi
}

stop_app() {
    local p; p="$(app_pids)"
    [ -z "$p" ] && { warn "실행 중인 GitGui 가 없습니다."; return; }
    for x in $p; do kill "$x" 2>/dev/null && ok "종료했습니다(PID $x)."; done
}

# ---------- 기타 ----------
show_info() {
    load_cfg || { warn "설정 없음(아직 설치 전)."; return; }
    say "종류: $KIND"; say "파이썬: $PYTHON"; say "버전: $(py_ver "$PYTHON")"
    say "실행 중: $(app_pids | wc -l | tr -d ' ') 개"
    [ -x "$PYTHON" ] && "$PYTHON" -m pip list 2>/dev/null | grep -E "^(PySide6|pip) "
    if command -v git >/dev/null 2>&1; then say "git: $(git --version)"
    else warn "git: 없음 — 'xcode-select --install' 또는 'brew install git' 을 하세요."; fi
}
pip_free() {
    need_env || return
    read -r -p "pip 인자(예: list, install 패키지, show PySide6): " t
    # shellcheck disable=SC2086
    [ -n "$t" ] && "$PYTHON" -m pip $t
}
remove_env() {
    need_env || return
    stop_app
    read -r -p "'$PYTHON' 환경을 삭제합니다. 되돌릴 수 없습니다. 삭제할까요? (y/N) " a
    [ "$a" = "y" ] || return
    if [ "$KIND" = "venv" ]; then rm -rf "$VENV"; else "$CONDA/bin/conda" env remove -n "$NAME" -y; fi
    rm -f "$CFG"; ok "삭제했습니다."
}

# ---------- 메뉴 ----------
[ -n "${GITGUI_MAC_NOMENU:-}" ] && return 0 2>/dev/null   # 시험용: 함수만 불러오고 메뉴는 열지 않는다
while true; do
    clear
    ok "=== GitGui (맥) ==="
    if load_cfg; then say "환경: $KIND  $PYTHON"; else warn "환경: (설치 전)"; fi
    say "실행 상태: $([ -n "$(app_pids)" ] && echo 실행\ 중 || echo 꺼짐)"
    say
    say " 1  설치 / 환경 바꾸기 (파이썬 선택 + pip 설치)"
    say " 2  실행 (백그라운드, 메뉴 유지)"
    say " 3  실행하고 끝날 때까지 기다리기 (오류 로그 보임)"
    say " 4  실행 중인 앱 종료"
    say " 5  패키지 설치 / 갱신 (pip install -r requirements.txt)"
    say " 6  pip 명령 직접 입력"
    say " 7  환경 정보"
    say " 8  환경 삭제"
    say " 0  나가기 (실행 중인 앱은 그대로 둠)"
    read -r -p $'\n번호: ' m || exit 0
    case "$m" in
        1) install_env ;;
        2) start_app ;;
        3) start_app wait ;;
        4) stop_app ;;
        5) need_env && pip_install "$PYTHON" ;;
        6) pip_free ;;
        7) show_info ;;
        8) remove_env ;;
        0) exit 0 ;;
        *) warn "0~8 중에서 고르세요." ;;
    esac
    [ "$m" = "3" ] || pause
done
