# GitGui 윈도우용 설치·실행·종료 메뉴.
# 더블클릭용은 setupwindowsgitgui.bat 이다. 파이썬은 아나콘다(conda) 환경 또는 내장(시스템) 파이썬의 venv 중 고른다.
# 선택한 환경은 setup\.gitgui_env.json 에 저장한다(저장소에는 올리지 않는다).
param([switch]$Run, [string[]]$AppArgs = @())   # -Run: 메뉴 없이 앱만 실행(바탕화면 바로가기가 쓴다)
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$Root = Split-Path -Parent (Split-Path -Parent $Here)
$Cfg = Join-Path $Here ".gitgui_env.json"
$PidFile = Join-Path $Here ".gitgui.pid"
$Req = Join-Path $Root "requirements.txt"
$VenvDir = Join-Path $Root ".venv"
$PyMin = [version]"3.9"; $PyMax = [version]"3.13"

function Say($m, $c = "Gray") { Write-Host $m -ForegroundColor $c }
function Pause-Key { Read-Host "계속하려면 Enter" | Out-Null }

# ---------- 환경 찾기 ----------
function Find-Conda {
    $c = @("D:\ProgramData\anaconda3", "$env:USERPROFILE\anaconda3", "$env:USERPROFILE\miniconda3",
           "C:\ProgramData\anaconda3", "C:\ProgramData\miniconda3", "$env:LOCALAPPDATA\anaconda3")
    foreach ($d in $c) { if (Test-Path "$d\Scripts\conda.exe") { return $d } }
    $g = Get-Command conda.exe -ErrorAction SilentlyContinue
    if ($g) { return (Split-Path -Parent (Split-Path -Parent $g.Source)) }
    return $null
}

function Py-Version($exe) {
    try { $v = & $exe -c "import sys;print('%d.%d.%d'%sys.version_info[:3])" 2>$null; return [version]$v } catch { return $null }
}

function Find-SystemPythons {
    $found = @{}
    $cands = @()
    $py = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($py) { foreach ($l in (& py -0p 2>$null)) { if ($l -match "([A-Za-z]:\\.*python\.exe)") { $cands += $Matches[1] } } }
    foreach ($n in (Get-Command python.exe -All -ErrorAction SilentlyContinue)) { $cands += $n.Source }
    foreach ($e in $cands) {
        if ($e -like "*\WindowsApps\*") { continue }     # 스토어 가짜 실행 파일
        if (-not (Test-Path $e) -or $found.ContainsKey($e)) { continue }
        $v = Py-Version $e
        if ($v -and $v -ge $PyMin -and $v -lt ([version]"$($PyMax.Major).$($PyMax.Minor + 1)")) { $found[$e] = $v }
    }
    return $found
}

function Load-Cfg { if (Test-Path $Cfg) { return Get-Content $Cfg -Raw -Encoding UTF8 | ConvertFrom-Json } return $null }
function Save-Cfg($kind, $python, $conda, $name) {
    @{ kind = $kind; python = $python; conda = $conda; name = $name } | ConvertTo-Json | Set-Content $Cfg -Encoding UTF8
}

function Need-Env {
    $c = Load-Cfg
    if (-not $c -or -not (Test-Path $c.python)) { Say "설치된 환경이 없습니다. 먼저 1번(설치)을 하세요." Yellow; return $null }
    return $c
}

# ---------- 1. 설치 ----------
function Install-Env {
    Say "`n[설치] 파이썬 종류를 고르세요." Cyan
    Say " 1  내장(시스템) 파이썬으로 .venv 만들기"
    Say " 2  아나콘다에 새 환경 만들기(파이썬 버전 지정)"
    Say " 3  아나콘다의 기존 환경 사용"
    Say " 0  취소"
    $k = Read-Host "번호"
    $python = $null; $kind = $null; $conda = $null; $name = $null
    switch ($k) {
        "1" {
            $list = Find-SystemPythons
            if ($list.Count -eq 0) {
                Say "쓸 수 있는 파이썬($PyMin ~ $PyMax)을 못 찾았습니다." Yellow
                Say "  - python.org 에서 3.11 을 설치하거나, 2번(아나콘다)을 고르세요." Yellow
                $w = Get-Command winget.exe -ErrorAction SilentlyContinue
                if ($w -and (Read-Host "winget 으로 Python 3.11 을 설치할까요? (y/N)") -eq "y") {
                    & winget install -e --id Python.Python.3.11
                    Say "설치가 끝나면 이 메뉴를 다시 열고 1번을 다시 하세요." Yellow
                }
                return
            }
            $keys = @($list.Keys); $i = 0
            foreach ($e in $keys) { $i++; Say (" {0}  {1}  ({2})" -f $i, $e, $list[$e]) }
            $n = [int](Read-Host "사용할 파이썬 번호")
            if ($n -lt 1 -or $n -gt $keys.Count) { Say "취소했습니다." Yellow; return }
            $base = $keys[$n - 1]
            if (Test-Path $VenvDir) { Say ".venv 가 이미 있어 다시 만들지 않고 패키지만 갱신합니다." Yellow }
            else { Say "venv 만드는 중..."; & $base -m venv $VenvDir; if ($LASTEXITCODE) { throw "venv 생성 실패" } }
            $python = Join-Path $VenvDir "Scripts\python.exe"; $kind = "venv"
        }
        { $_ -in "2", "3" } {
            $conda = Find-Conda
            if (-not $conda) { Say "아나콘다를 못 찾았습니다. 1번(내장 파이썬)을 쓰거나 아나콘다/Miniconda 를 먼저 설치하세요." Yellow; return }
            $cx = Join-Path $conda "Scripts\conda.exe"
            if ($k -eq "2") {
                $name = Read-Host "환경 이름 [gitgui]"; if (-not $name) { $name = "gitgui" }
                $ver = Read-Host "파이썬 버전 [3.11]"; if (-not $ver) { $ver = "3.11" }
                if (Test-Path (Join-Path $conda "envs\$name\python.exe")) { Say "환경 '$name' 이 이미 있어 그대로 씁니다." Yellow }
                else { Say "conda 환경 만드는 중(몇 분 걸림)..."; & $cx create -n $name "python=$ver" -y; if ($LASTEXITCODE) { throw "conda create 실패" } }
            } else {
                $envs = @(Get-ChildItem (Join-Path $conda "envs") -Directory | Where-Object { Test-Path "$($_.FullName)\python.exe" })
                if (-not $envs) { Say "기존 환경이 없습니다. 2번으로 새로 만드세요." Yellow; return }
                $i = 0; foreach ($e in $envs) { $i++; Say (" {0}  {1}  ({2})" -f $i, $e.Name, (Py-Version "$($e.FullName)\python.exe")) }
                $n = [int](Read-Host "환경 번호")
                if ($n -lt 1 -or $n -gt $envs.Count) { Say "취소했습니다." Yellow; return }
                $name = $envs[$n - 1].Name
            }
            $python = Join-Path $conda "envs\$name\python.exe"; $kind = "conda"
        }
        default { return }
    }
    Save-Cfg $kind $python $conda $name
    Pip-Install $python
}

function Pip-Install($python) {
    Say "`npip 와 패키지 설치 중..." Cyan
    & $python -m pip install --upgrade pip
    $extra = Read-Host "pip 추가 옵션(프록시·저장소 등, 없으면 Enter. 예: --proxy http://주소:포트)"
    $a = @("-m", "pip", "install", "-r", $Req)
    if ($extra) { $a += ($extra -split "\s+") }
    & $python @a
    if ($LASTEXITCODE) { Say "패키지 설치에 실패했습니다. 위 오류를 확인하세요." Red; return }
    & $python -c "import PySide6;print('PySide6', PySide6.__version__, '설치됨')"
    Say "설치 완료." Green
}

# ---------- 2·3. 실행 ----------
function Start-App([bool]$Wait) {
    $c = Need-Env; if (-not $c) { return }
    if (Get-AppProcs) { Say "이미 실행 중입니다. 먼저 종료(4번)하세요." Yellow; return }
    $a = @((Join-Path $Root "run.py")) + $AppArgs
    if ($Wait) {
        Say "실행 중... (창을 닫으면 메뉴로 돌아옵니다)" Cyan
        & $c.python @a
    } else {
        $p = Start-Process -FilePath $c.python -ArgumentList ($a | ForEach-Object { '"' + $_ + '"' }) -WorkingDirectory $Root -WindowStyle Hidden -PassThru
        $p.Id | Set-Content $PidFile
        Say "백그라운드로 실행했습니다(PID $($p.Id))." Green
    }
}

# ---------- 4. 종료 ----------
function Get-AppProcs {
    $c = Load-Cfg; if (-not $c) { return @() }
    $run = (Join-Path $Root "run.py").ToLower()
    @(Get-CimInstance Win32_Process -Filter "Name like 'python%'" | Where-Object { $_.CommandLine -and $_.CommandLine.ToLower().Contains($run) })
}
function Stop-App {
    $ps = Get-AppProcs
    if (-not $ps) { Say "실행 중인 GitGui 가 없습니다." Yellow }
    foreach ($p in $ps) { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue; Say "종료했습니다(PID $($p.ProcessId))." Green }
    Remove-Item $PidFile -ErrorAction SilentlyContinue
}

# ---------- 기타 ----------
function Show-Info {
    $c = Load-Cfg
    if (-not $c) { Say "설정 없음(아직 설치 전)." Yellow; return }
    Say "종류: $($c.kind)`n파이썬: $($c.python)`n버전: $(Py-Version $c.python)`n실행 중: $(@(Get-AppProcs).Count) 개"
    if (Test-Path $c.python) { & $c.python -m pip list 2>$null | Select-String "PySide6|pip " }
    $g = Get-Command git.exe -ErrorAction SilentlyContinue
    Say ("git: " + $(if ($g) { & git --version } else { "없음 — GitGui 는 git 이 PATH 에 있어야 합니다." }))
}
function Remove-Env {
    $c = Need-Env; if (-not $c) { return }
    Stop-App
    if ((Read-Host "'$($c.python)' 환경을 삭제합니다. 되돌릴 수 없습니다. 삭제할까요? (y/N)") -ne "y") { return }
    if ($c.kind -eq "venv") { Remove-Item $VenvDir -Recurse -Force }
    else { & (Join-Path $c.conda "Scripts\conda.exe") env remove -n $c.name -y }
    Remove-Item $Cfg -ErrorAction SilentlyContinue
    Say "삭제했습니다." Green
}

# ---------- 2. 바탕화면 바로가기 ----------
function New-Shortcut {
    $bat = Join-Path $Here "gitgui.bat"
    $icon = Join-Path $Root "gitguissets\icon.ico"
    $desk = [Environment]::GetFolderPath("Desktop")
    $lnk = Join-Path $desk "GitGui.lnk"
    $s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
    $s.TargetPath = $bat
    $s.Arguments = "-Run"          # 메뉴 없이 앱만 바로 실행
    $s.WorkingDirectory = $Root
    $s.WindowStyle = 7             # 검은 창은 최소화
    $s.IconLocation = "$icon,0"
    $s.Description = "GitGui"
    $s.Save()
    Say "만들었습니다: $lnk" Green
    Say "더블클릭하면 메뉴 없이 앱만 실행됩니다. 폴더를 옮기면 이 메뉴에서 2번을 다시 하세요."
}

# ---------- 시작 ----------
if ($env:GITGUI_WIN_NOMENU) { return }   # 시험용: 함수만 불러오고 메뉴는 열지 않는다
if ($Run) {                               # 메뉴 없이 앱만 실행
    if (-not (Need-Env)) { Read-Host "환경이 없습니다. 메뉴로 열어 1번(설치)을 먼저 하세요. Enter" | Out-Null }
    else { Start-App $false }
    return
}
while ($true) {
    Clear-Host
    Say "=== GitGui (윈도우) ===" Cyan
    $c = Load-Cfg
    if ($c) { Say "환경: $($c.kind)  $($c.python)" } else { Say "환경: (설치 전)" Yellow }
    Say "실행 상태: $(if (@(Get-AppProcs).Count) { '실행 중' } else { '꺼짐' })"
    Say ""
    Say " 1  설치 (처음 한 번: 파이썬 선택 + pip 설치)"
    Say " 2  바탕화면에 바로가기(아이콘) 만들기 (아이콘 = 앱만 바로 실행)"
    Say " 3  앱 실행 (GUI만)"
    Say " 4  실행 중인 앱 종료"
    Say " 5  패키지 갱신 (pip install -r requirements.txt)"
    Say " 6  환경 정보"
    Say " 7  환경 삭제"
    Say " 0  나가기 (실행 중인 앱은 그대로 둠)"
    $m = Read-Host "`n번호"
    $pause = $true
    try {
        switch ($m) {
            "1" { Install-Env }
            "2" { New-Shortcut }
            "3" {
                $log = (Read-Host "오류 로그를 보며 실행할까요? (y/N)") -eq "y"
                Start-App $log
                if ($log) { $pause = $false }
            }
            "4" { Stop-App }
            "5" { $e = Need-Env; if ($e) { Pip-Install $e.python } }
            "6" { Show-Info }
            "7" { Remove-Env }
            "0" { return }
            default { Say "0~7 중에서 고르세요." Yellow }
        }
    } catch { Say "오류: $($_.Exception.Message)" Red }
    if ($pause) { Pause-Key }
}
