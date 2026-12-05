# GitGui

**개인용 Git UI** (Python + PySide6).
자주 바뀌는 상용 클라이언트 대신, 레이아웃과 동작을 고정해두고 혼자 로컬에서 쓰기 위한 도구.

## 설치 / 실행

```bash
pip install -r requirements.txt        # PySide6
python run.py [저장소_경로]
```

- 인자를 주지 않으면 마지막으로 열었던 저장소를 자동으로 연다.
- 시스템에 `git` 실행 파일이 PATH에 있어야 한다 (별도 바인딩 미사용, subprocess 호출).

## 화면 구성

```
메뉴 / 툴바 (열기 · 새로고침 | Fetch Pull Push | 스태시)
├─ 좌: 저장소 목록(맨 위, 클릭으로 전환) + 저장소 트리 (로컬/원격 브랜치, 태그, 스태시)
└─ 우: 탭
   ├─ [작업 트리]  변경됨 | 스테이지됨  →  커밋 메시지 · 커밋/amend  →  diff
   └─ [로그]       커밋 그래프 테이블  →  선택 커밋 상세 diff
상태바: 현재 브랜치 · ahead/behind · 진행 중(merge/rebase) 배너
```

## 구현된 기능

| 영역 | 동작 |
|---|---|
| 작업 트리 | 파일 단위 stage / unstage / discard, 더블클릭 토글, diff 뷰(+/- 색상) |
| 작업 트리 | diff 뷰에서 **헝크 단위** 우클릭 → 스테이지 / 언스테이지 / 되돌리기 |
| 커밋 | 메시지 커밋, `--amend` (체크 시 직전 메시지 자동 채움) |
| 로그 | 그래프(레인 색상·머지 표현), refs 배지, 커밋 상세 |
| 로그 | 좌측 트리에서 로컬/원격 브랜치별 체크박스로 그래프에 포함할 브랜치 선택(루트 체크박스로 일괄, 메뉴 "모든 브랜치 보기"로 필터 해제) |
| 로그 | 맨 위에 "작업 트리 (N개 변경)" 가상 행 — 커밋 안 된 변경이 있으면 표시, 클릭하면 작업 트리 탭으로 이동 |
| 브랜치 | 더블클릭 체크아웃, 원격→로컬 트래킹 생성, 생성/삭제(-d→-D 확인)/이름변경 |
| 통합 | 머지, 리베이스, 체리픽, revert, soft/mixed/hard 리셋(확인) |
| 스태시 | 저장(-u), apply / pop / drop |
| 원격 | Fetch(--all --prune), Pull(+rebase), Push(업스트림 없으면 -u 프롬프트) — 백그라운드 스레드 |
| 상태 | 진행 중 merge/rebase/cherry-pick 감지 배너, 충돌 파일 표시 |
| 파일 | 작업트리/스테이지 파일 우클릭 → Blame, 파일 히스토리(`log --follow`) |
| 보기 | 메뉴 → Reflog, 라이트/다크 테마 전환(선택 저장, Qt 다크모드 동기화 무시) |
| 저장소 | 좌측 상단 목록(최근 연 저장소, 최대 10개) 클릭으로 전환 |

## 아직 없는 것 (다음 단계 후보)

- 헝크 내부 **라인** 단위 스테이징(헝크 단위까지는 지원)
- 3-way 충돌 해결 에디터 (지금은 충돌 파일만 표시 → 외부 편집기로 해결 후 배너에서 계속)
- interactive rebase 편집 UI
- 서브모듈
- 커밋 그래프 곡선 렌더링(현재는 직선)

## 구조

```
run.py                진입점
gitgui/
  app.py              QApplication 부트스트랩
  gitclient.py        git subprocess 래퍼 + dataclass (GitClient / Commit / Ref / RepoStatus …)
  models.py           Qt 모델 + 커밋 그래프 레인 계산(build_graph)
  widgets.py          DiffView(색상 diff) · GraphDelegate(그래프 컬럼 페인팅)
  workers.py          fetch/pull/push 등 비동기 실행 헬퍼
  mainwindow.py       레이아웃 · 액션 · 이벤트 배선
```

git 명령 문자열은 전부 `gitclient.py` 안에만 있다. 동작을 바꾸고 싶으면 거기만 보면 된다.
