# Worktrail

AI와 한 작업, **쌓아 두고 꺼내 쓰세요.**

Worktrail은 Claude Code나 Codex와 한 작업을 기록으로 남기는 Python MCP 서버다. 에이전트가 일하면서 주제별 스레드에 적는다. 원문과 근거, 에이전트의 해석이 따로 남아서 새 세션이나 다른 에이전트에서도 필요한 것만 찾아 근거까지 확인할 수 있다.

기록은 에이전트가 남기므로 빠지는 것이 있을 수 있다. 다른 에이전트에서 보려면 같은 기록에 연결해야 한다.

[샘플 작업 공간](https://casebook-api.syncflo.cloud/demo/#/threads) · [훅 없이 실습하기](#isolated-trial) · [설치](#install) · [사용 문서](https://casebook-api.syncflo.cloud/demo/intro/docs/) · [English](https://github.com/jasonethicseo/worktrail/blob/master/README.md)

## 스레드에 남는 것

스레드 하나는 세션이 바뀌어도 질문이나 변경 하나를 끝까지 따라간다. 여기에 코드 주변의 맥락을 남긴다.

- **초점**에는 작업의 목적과 완료 조건을 적는다.
- **결정과 제약**에는 앞으로 따를 선택이나 규칙, 이유, 에이전트가 기록한 결정 주체가 남는다. 새 결정이 옛 결정을 대체해도 둘 다 읽을 수 있다.
- **증거**는 테스트 결과, 에러, diff처럼 Worktrail이 받은 글 그대로다. 에이전트가 옮겨 적은 글은 실제 출력과 다를 수 있다.
- **노트와 다음 행동**에는 에이전트가 본 것과 결론, 아직 안 풀린 것, 다음에 누가 무엇을 할지가 남는다.

스레드를 열려면 주제가 있어야 한다. 다음 행동에는 누구 차례인지 적어야 한다. 로컬 창에서는 어디까지 왔는지, 다음은 무엇인지, 왜 그런지 볼 수 있다.

## 기록을 쓰는 네 가지 방법

| 사례 | 에이전트에게 부탁하는 말 |
| --- | --- |
| [이어서 하기](https://casebook-api.syncflo.cloud/demo/#/threads/6) | “지난주에 재고가 음수로 내려간 건 어디까지 했지? 다음엔 누가 뭘 해야 해?” |
| [지난 조사](https://casebook-api.syncflo.cloud/demo/#/threads/4) | “주문 취소가 왜 실패했지? 시간 초과 기록이랑 우리 네트워크 문제를 배제한 근거를 보여 줘.” |
| [검증 확인](https://casebook-api.syncflo.cloud/demo/en/workspace.html#/threads/14) | “테스트는 통과했는데 잘못된 입력도 막았어? 수정 전 출력과 재검증 결과를 찾아서 비교해 줘.” |
| [결정 확인](https://casebook-api.syncflo.cloud/demo/en/workspace.html#/find/Postpone) | “연기 버튼을 빼는 데 내가 동의했나? 누가 왜 정했고 나중에 바뀌었는지 알려 줘.” |

앞의 두 사례는 가상 쇼핑몰의 기록이고 뒤의 두 사례는 재구성한 영문 기록이다. 검증 확인은 저장된 결과를 대조하는 일이다. 테스트를 다시 실행하지 않는다.

에이전트는 `find`로 기록에 남은 낱말을 찾는다. 주제 이름이나 비슷한 뜻으로는 찾지 않는다. 현재 상태는 `resume`, 사건 순서는 `trail`, 개별 기록 전문과 연결된 출처는 `inspect`로 본다. 에이전트가 말을 잘못 해석할 수도 있다. 승인 기록이 보이지 않으면 결론을 내리기 전에 확인한다.

## 접근 조건

| 어디서 | 같은 기록을 보는 방법 |
| --- | --- |
| 한 컴퓨터의 Claude Code와 Codex CLI | 같은 사용자로 기본 설정을 쓰면 같은 로컬 DB를 본다. 설정을 바꿨다면 저장 방식과 DB, 계정을 맞춘다. |
| Claude Code | 세션 시작 훅이 있으면 폴더에 연결된 스레드의 제목과 다음 할 일이 뜬다. 플러그인에는 프롬프트와 선택 질문의 답을 저장하는 훅이 들어 있다. |
| Codex CLI | 세션을 열고 열린 스레드를 물어본다. uv 두 줄 설치에는 훅이 없다. 소스에서 설치하면 프롬프트 훅을 추가할 수 있다. |
| 여러 컴퓨터 또는 claude.ai | 같은 계정으로 호스팅 서버에 연결한다. claude.ai 커넥터에는 토큰 없는 MCP 주소를 넣고 OAuth로 로그인한다. |

프롬프트 훅이 켜져 있고 수집에 성공하면 내가 입력한 말의 원문이 저장된다. 훅이 없으면 에이전트가 옮겨 붙일 수 있다. 중요한 내용은 따로 남겨 달라고 해도 된다. 먼저 샘플로 써 보고 훅과 저장 설정을 확인한다.

아래 명령은 맥·리눅스·WSL용이다. [신청 페이지](https://casebook-api.syncflo.cloud/join)에는 윈도우에서 로컬과 서버를 각각 쓰는 지시문이 있다. 윈도우에서 설치 전 과정을 검증하지는 못했다.

## 실제 작업에서 있었던 일

### 62일 뒤

**“그때 그거, 우리 왜 안 썼지?” “썼어요.”**

두 달 전 누군가 포럼 댓글로 제안했다는 것만 기억났다. 이름도 가물가물했고 이미 반영한 건 잊고 있었다. Claude가 Worktrail에서 댓글 원문과 두 번의 결정을 찾아냈다.

[**실제 대화 보기 →**](https://casebook-api.syncflo.cloud/demo/en/handoff.html?lang=ko) · [30초 영상 보기](https://casebook-api.syncflo.cloud/demo/en/worktrail-62-days-ko.mp4)

[영문 기술 글 · 이미 만든 걸 잊었다 (Python 실습 포함)](https://casebook-api.syncflo.cloud/demo/en/blog/two-decisions.html)

### 테스트 133개 통과

일정 관리 앱에서 테스트 133개가 통과했고 5개를 건너뛰었다. 검증표에는 안전 조건이 통과로 적혀 있었다. 원래 요구사항은 입력 검증에 실패하면 결정을 막으라는 것이었다. 검증자가 Worktrail에 저장된 지시, Git의 완료 기준, 테스트 출력을 대조하고 훼손한 입력으로 확인했다. 동작 두 개가 그대로 통과했다. 고친 뒤 다시 확인하니 둘 다 막혔다.

[수정 전후 결과 비교하기 →](https://casebook-api.syncflo.cloud/demo/en/workspace.html#/threads/14) 샘플은 재구성한 영문 기록이다.

### 빠진 버튼

캠페인을 연기하라고 추천할 수 있는 일정 관리 앱을 만들었다. 첫 화면의 버튼은 **확정, 취소** 둘뿐이었다. 연기는 없었다.

설계를 승인한 지 사흘 뒤, 내가 어디까지 승인했는지 에이전트에게 찾아 달라고 했다.

| 찾은 내용 | 출처 |
| --- | --- |
| 버튼 두 개로 진행하는 흐름을 승인했다. 날짜는 나중에 검토할 때 바꾸기로 했다. | 설계 스레드에 남긴 내 결정 |
| 첫 추천부터 연기일 수 있는데 고를 방법이 없었다. | 검토 스레드에서 에이전트가 관찰한 것 |
| 이 제약을 감수하기로 내가 동의했나? | 그 시점에는 결정을 찾지 못했다. |

<details>
<summary><strong>29분 뒤 무엇이 달라졌나?</strong></summary>

기능 동결을 유지하고 제약을 문서에 적기로 했다. 화면은 그대로였다. “내가 승인했나?”에 대한 답이 바뀌었다.

가상의 일정 관리 문제를 다룬 제작자의 실제 작업을 편집한 사례다. [두 시점 다시 보기](https://casebook-api.syncflo.cloud/demo/en/?lang=ko#decisions)에서는 비공개 프로젝트 자료를 드러내지 않고 두 시점을 보여 준다.

</details>

[읽기 전용 작업 공간에서 **Postpone** 검색하기](https://casebook-api.syncflo.cloud/demo/en/workspace.html#/find/Postpone). 앞선 화면 설계, 에이전트의 발견, 나중에 내린 결정을 비교한다. **View evidence**를 누르면 각 기록의 근거가 된 예문이 열린다. 일정 관리 기록은 편집해 재구성했다.

## 얼마나 자주 다시 봤나

내가 쓰려고 Worktrail을 만들었다. 2026년 9월 4일부터 12월 20일까지 한국 시간 기준으로 내 계정에 **스레드 312개**가 남았다. 만든 지 일주일 이상 지나 다시 불러온 스레드는 **78개**, 그중 30일 이상 지나서도 불러온 것은 **33개**다. 내 결정으로 기록된 704건 중 92건이 앞선 결정을 명시적으로 대체했다. 에이전트가 호출한 것도 포함한다. [집계 방법](https://casebook-api.syncflo.cloud/demo/en/guide.html?lang=ko#usage) · [인계 실험과 한계](https://casebook-api.syncflo.cloud/demo/en/guide.html?lang=ko#measure)

<a id="isolated-trial"></a>

## 격리 실습

코딩 에이전트를 설정하지 않고 실제 MCP 서버를 써 본다. 먼저 [실습 스크립트](https://github.com/jasonethicseo/worktrail/blob/master/tools/try_worktrail.py)와 의존성을 검토한다. 맥·리눅스·WSL에서 Git과 Python 3.11 이상을 준비하고 새 폴더에서 실행한다. 복제와 설치에는 네트워크 연결이 필요하다.

```bash
git clone https://github.com/jasonethicseo/worktrail.git && cd worktrail &&
python3 -m venv .venv &&
.venv/bin/python -m pip install -e ".[mcp]" &&
.venv/bin/python tools/try_worktrail.py
```

첫 프로세스가 가상의 지시를 저장하고 주제를 바꾼다. 새 프로세스가 스레드 번호 없이 전송 실패를 찾는다. **PASS**, 실패를 기록하기로 한 결정, 그 근거가 된 지시 원문, 미결인 재시도 정책을 확인한다. 스크립트가 도구를 고른다. 서버나 훅을 등록하지 않고 모델도 부르지 않는다. 정상 종료하면 임시 SQLite DB가 지워진다. 정리할 때는 폴더 밖으로 나와 실습용 복제본과 가상 환경만 지운다.

[온라인에서 같은 사례 보기](https://casebook-api.syncflo.cloud/demo/en/workspace.html#/find/delivery%20failures) · [평소에 부탁하는 말](https://casebook-api.syncflo.cloud/demo/en/guide.html?lang=ko#daily)

<a id="try-two-sessions"></a>

## 두 세션 실습

[설치](#install)한 뒤 연습용 저장소에서 시작한다. 두 번째 부탁은 같은 저장소에서 새 세션을 열고 스레드 번호 없이 한다.

**1 · 결정 남기기**

```text
전송 실패를 로그에 남기기로 한 내 결정을 기록해 줘.
재시도 정책을 제안하고 제안으로 남겨 줘.
재시도는 미결로 둬.
```

**2 · 무엇을 정했는지 묻기**

```text
Worktrail에서 찾아봐. 전송 실패에 대해 뭘 정했지?
출처와 아직 안 정한 것을 보여 줘.
```

**답을 확인한다.** 실패를 기록하는 건 내가 정했다. 재시도 정책은 아직 미결이어야 한다. 에이전트가 구체적인 재시도 간격을 승인했다고 말하면 그 근거를 보여 달라고 한다.

[예시 답변](https://casebook-api.syncflo.cloud/demo/en/?lang=ko#retry) · [샘플 작업 공간](https://casebook-api.syncflo.cloud/demo/#/threads) · [한글 데모](https://casebook-api.syncflo.cloud/demo/)

<a id="install"></a>

## 설치

MCP 서버는 처음 이름인 **`casebook`**으로 등록된다. 새 로컬 설치는 SQLite를 쓰고 Worktrail 계정이 필요 없다. 기존 설정은 호스팅 서버를 가리킬 수 있다. 전환하기 전에 `CASEBOOK_MODE`, `~/.casebook/mode`와 원격 URL 설정을 확인한다.

**업무 프로젝트를 연결하기 전에** [저장 위치, 훅 범위와 제거 방법](https://casebook-api.syncflo.cloud/demo/en/guide.html?lang=ko#remove)을 확인한다. 연습용 저장소를 써도 사용자 단위로 설치한 훅의 범위는 그대로다. 프롬프트 훅을 켜면 다른 프로젝트의 입력도 저장될 수 있다. 새 로컬 설치의 기본 DB는 `~/.casebook/casebook.db`이고 프롬프트는 `~/.casebook/capture/spool`에 임시로 쌓인다. 등록을 해제해도 기록은 남는다.

### Claude Code 플러그인

Claude Code 안에서 한 줄씩 실행한다. Python 3.11 이상 또는 uv가 필요하다.

```text
/plugin marketplace add jasonethicseo/worktrail
/plugin install worktrail@worktrail
```

새 세션을 열고 [두 세션 실습](#try-two-sessions)을 해 본다. 훅이 포함돼 있다. 전에 설치 한 줄을 썼다면 플러그인을 설치할 때 옛 등록과 훅이 정리된다. 새 버전을 자동으로 받으려면 auto-update를 켠다.

### Codex CLI

[uv](https://docs.astral.sh/uv/)가 필요하다. 터미널에서 두 줄을 실행한다.

```bash
uv tool install worktrail
codex mcp add casebook -- "$(uv tool dir --bin)/worktrail"
```

새 세션을 열고 [두 세션 실습](#try-two-sessions)을 해 본다. 새로 설치해 기본 설정을 쓰면 계정 없이 이 컴퓨터에 기록이 남는다. MCP 서버만 등록하므로 프롬프트 훅이나 로컬 창을 쓰려면 아래 소스 설치를 본다. 갱신은 `uv tool upgrade worktrail`로 한다.

다른 MCP 클라이언트에서는 같은 패키지를 설치하고 `echo "$(uv tool dir --bin)/worktrail"`이 출력하는 전체 경로를 실행 명령으로 지정한다.

### 소스에서 설치하기 (훅과 로컬 창)

Git과 Python 3.11 이상으로 새 로컬 설치를 할 때 터미널에서 실행한다. 이미 호스팅 서버를 쓴다면 위의 저장 설정부터 확인한다.

```bash
git clone https://github.com/jasonethicseo/worktrail.git && cd worktrail
python3 -m venv .venv && .venv/bin/pip install -e ".[mcp]"
```

**Codex CLI**

```bash
codex mcp add casebook -- "$PWD/.venv/bin/python" -m casebook.adapters.mcp_proxy
```

프롬프트 원문을 남기려면 [Codex 훅 설치기](https://github.com/jasonethicseo/worktrail/blob/master/tools/hooks/install_codex_hooks.sh)를 검토하고 `sh tools/hooks/install_codex_hooks.sh`를 실행한 뒤 Codex에서 훅을 승인한다.

**Claude Code**

```bash
claude mcp add casebook -s user -- "$PWD/.venv/bin/python" -m casebook.adapters.mcp_proxy
```

훅 일곱 개가 세션 시작, 요약 전후, 체크포인트, 커밋, 선택 질문의 답과 프롬프트 원문을 다룬다. [Claude Code 훅 설치기](https://github.com/jasonethicseo/worktrail/blob/master/tools/hooks/install_claude_hooks.sh)를 검토하고 필요하면 `sh tools/hooks/install_claude_hooks.sh`를 실행한다.

**로컬 창 열기**

```bash
.venv/bin/python -m casebook.adapters.ui_server
```

### 설치 한 줄

구글로 로그인해 [호스팅 사용을 신청](https://casebook-api.syncflo.cloud/join)한다. 설치기를 실행하기 전에 보관·열람·삭제 안내를 읽는다. 신청 화면에서 로컬 또는 서버를 고른다. 내려받기 URL은 공개하지 않는다. 호스팅 서버에서 로그인을 요청하면 `~/.casebook/client/bin/casebook-login`을 쓴다.

### 실습용 등록 해제

사용 중인 세션을 닫는다. 등록 범위를 확인하고 내가 등록한 방식에 맞는 명령만 쓴다.

- Codex CLI · `codex mcp remove casebook`
- Claude Code 플러그인 (사용자 범위) · `claude plugin uninstall worktrail@worktrail`
- Claude Code 소스 설치 (사용자 범위) · `claude mcp remove casebook -s user`

훅을 따로 설치했다면 설정을 백업하고 `~/.codex/hooks.json` 또는 `~/.claude/settings.json`에서 이 복제본의 `tools/hooks/casebook_hook.py`를 가리키는 항목만 지운다. 클라이언트를 다시 시작하고 확인한다. [수집 중지와 실습 기록 정리](https://casebook-api.syncflo.cloud/demo/en/guide.html?lang=ko#remove).

[GitHub Issues](https://github.com/jasonethicseo/worktrail/issues)에 공개할 때는 비공개 프롬프트, 코드, 로그를 뺀다.

## 구조

- `casebook/core`에 스레드, 턴, 증거, 결정과 첫 줄 규칙이 있다.
- `casebook/adapters`에 `mcp_server`(stdio와 HTTP), `mcp_proxy`(얇은 클라이언트), `http_api`, `ui_server`(창), `device_login`, `client_dist`(설치 한 줄이 내주는 것)가 있다.
- `web/worktrail`은 화면, `web/join`은 신청 페이지다.
- `tools/hooks`에는 훅이 있고 `tools/demo_*`는 데모 기록을 만든다.
- `tests`는 `.venv/bin/python -m pytest -q`로 실행한다.

## 라이선스

[Functional Source License 1.1, Apache 2.0 Future License](https://github.com/jasonethicseo/worktrail/blob/master/LICENSE) (FSL-1.1-ALv2). Worktrail은 소스가 공개된 source-available 소프트웨어다. 경쟁 용도 제한과 각 버전 출시 2년 뒤 Apache 2.0으로 전환하는 조건은 라이선스에서 확인한다.

[![jasonethicseo/worktrail MCP server](https://glama.ai/mcp/servers/jasonethicseo/worktrail/badges/score.svg)](https://glama.ai/mcp/servers/jasonethicseo/worktrail)

<!-- mcp-name: io.github.jasonethicseo/worktrail -->
