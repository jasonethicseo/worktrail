#!/usr/bin/env python3
"""Claude Code 훅 — 확장 14호 (2026-09-04). 기록 시점을 사람 기억이 아니라 호스트 이벤트가 정한다.

    python tools/hooks/casebook_hook.py session-start   # SessionStart(startup|resume|clear|fork): 열린 케이스·focus 주입
    python tools/hooks/casebook_hook.py post-compact    # SessionStart(compact): 활성 케이스 + "요약에만 남은 것을 지금 기록하라"
    python tools/hooks/casebook_hook.py post-commit     # PostToolUse(Bash, async) + git post-commit: HEAD 를 현재 스레드의 change 로 (멱등)
    python tools/hooks/casebook_hook.py checkpoint WHY  # PreCompact · SessionEnd: 현재 스레드에 branch/HEAD/dirty 관찰을 남긴다
    python tools/hooks/casebook_hook.py prompt [codex]  # UserPromptSubmit: 사람이 친 원문을 spool 에 쓰고 source_ref 를 알린다
    python tools/hooks/casebook_hook.py choice          # PostToolUse(AskUserQuestion): 선택 답변의 source_ref 를 알린다
    python tools/hooks/casebook_hook.py upload          # one-shot 업로더 — prompt·choice·session-start 가 띄운다(확장 157호)
    python tools/hooks/casebook_hook.py stop antigravity  # Antigravity Stop: 열린 턴 표지를 지운다(capture.end_turn)

마지막 인자가 호스트 열쇠(capture.HOSTS 의 값)면 그 호스트의 입력·출력 모양을 쓴다 — 없으면 Claude Code.
  gemini-cli   ~/.gemini/settings.json. 입력·출력이 Claude Code 와 같은 모양이다(BeforeAgent 의 prompt, cwd,
               hookSpecificOutput.additionalContext). 도구 뒤 훅에 async 칸이 없어 post-commit 은 떼어 돌린다.
  antigravity  ~/.gemini/config/hooks.json. 입력은 camelCase(lastUserInput, conversationId, workspacePaths)이고
               맥락 주입은 injectSteps 의 systemMessage 하나뿐이다. 사람에게만 보이는 줄(systemMessage)은 stderr 로.
               프롬프트 훅은 PreInvocation 에 걸고 한 턴에 한 번만 남긴다(capture.capture_invocation).

확장 29호: 본문 렌더링은 casebook/core/hookctx.py 에 있다(원격 `hook` 도구와 공유). 모드가 server 면
sqlite 를 열지 않고 원격 문을 부른다 — git 사실만 여기서 읽어 실어 보낸다. 모드 판정은 core/clientmode.py.
둘 다 SessionStart 훅이다. Claude Code 문서(hooks#sessionstart · hooks-guide "re-inject context after
compaction"): 컨텍스트 주입(additionalContext)은 SessionStart 에서만 되고, PreCompact 는 압축 직전에 모델 턴이
없으며 출력이 버려지고, PostCompact 는 표시 전용이다. 그래서 "압축 전에 기록"은 불가능하고, 압축 직후 첫 턴에
기록하게 하는 것이 닿을 수 있는 가장 이른 시점이다 — SessionStart 의 startup_reason=compact 가 그 자리다.

설정은 .mcp.json 의 casebook 서버 env(CASEBOOK_DB · CASEBOOK_MCP_EMAIL)를 그대로 읽는다 — MCP 와 같은
DB·같은 사용자. 활성 스레드는 현재 worktree 의 열린 바인딩을 우선한다. 바인딩이 없으면 read_log 의
마지막 resume 케이스가 아직 open 일 때만 대체한다. 닫힌 케이스는 활성으로 주입하지 않는다.
출력은 Claude Code 훅 JSON. 어떤 실패도 세션을 막지 않는다 — 예외는 삼키고 빈 JSON 을 낸다.
"""
from __future__ import annotations

import json
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

def _config() -> tuple[str, str]:
    """로컬 모드에서 어느 DB 의 누구로 기록하나. 환경변수 → .mcp.json → 문과 같은 기본값.

    마지막 기본값이 core/clientmode.py 에서 나오는 것이 중요하다. 전에는 여기서 자기 설치 폴더의
    casebook.db 와 빈 이메일로 떨어져, 설치본의 훅 다섯이 MCP 문과 다른 파일을 열고 "no user" 로
    조용히 죽었다 — 커밋이 스레드에 붙지 않는 것이 그 증상이었다."""
    from casebook.core import clientmode
    db = os.environ.get("CASEBOOK_DB"); email = os.environ.get("CASEBOOK_MCP_EMAIL")
    try:
        env = json.loads((ROOT / ".mcp.json").read_text())["mcpServers"]["casebook"]["env"]
        db = db or env.get("CASEBOOK_DB"); email = email or env.get("CASEBOOK_MCP_EMAIL")
    except Exception:  # noqa: BLE001
        pass
    db = (db or "").strip()
    email = (email or "").strip().lower()
    return (db or clientmode.local_db()), (email or clientmode.DEFAULT_EMAIL)


def _open(db_path: str, email: str):
    from casebook.core.db import SqliteDB
    from casebook.core import reads, vitals
    db = SqliteDB(db_path)
    reads.ensure(db)
    user = db.get_by("user", "email", email)
    if user is None:
        # #541 — 문(mcp_server.build_from_env)과 같이 만든다. 플러그인은 MCP 서버와 SessionStart 훅이 함께 떠서,
        # 첫 세션에 훅이 먼저 오면 "no user mcp@local" 로 첫 화면이 비었다.
        user = db.add("user", {"name": email.split("@")[0], "email": email, "password": None})
    return db, user["id"], vitals


def _worktree() -> str:
    """훅이 보는 worktree. 훅 입력 JSON 의 cwd(세션의 작업 디렉터리)가 먼저다 — Claude Code 의 worktree 세션
    (.claude/worktrees/<name>)에서는 CLAUDE_PROJECT_DIR 이 원래 저장소를 가리켜, 그 값을 먼저 쓰면 worktree 에서
    만든 커밋이 원래 checkout 에 바인딩된 스레드에 붙는다(2026-09-05 ddcbb23 → #446 오귀속). git post-commit 훅처럼
    stdin 이 없는 경로는 종전 순서(CLAUDE_PROJECT_DIR → CASEBOOK_WORKTREE → cwd)."""
    cwd = HOOK_INPUT.get("cwd") if isinstance(HOOK_INPUT, dict) else None
    if isinstance(cwd, str) and cwd and os.path.isdir(cwd):
        return cwd
    return os.environ.get("CLAUDE_PROJECT_DIR") or os.environ.get("CASEBOOK_WORKTREE") or os.getcwd()


def _app(db_path: str):
    """훅은 기록만 쓴다 — Worktrail 로 세운다 (확장 130호, D16054). 전에는 모델을 못 부르는 Casebook 을
    세웠는데, 로컬 설치 묶음과 공개 트리에는 이제 조사 모듈(core/app·no_search)이 없다."""
    from casebook.core.worktrail import Worktrail
    db, uid, _v = _open(db_path, _config()[1])
    return Worktrail(db), uid


def _resolve_mode() -> tuple[str, str | None]:
    """확장 29호 — 얇은 클라이언트. server 모드면 훅은 sqlite 를 열지 않고 원격 `hook` 도구를 부른다.
    모드 판정은 core/clientmode.py 한 곳에서 한다 — server 인데 주소가 없으면 ModeError 로 올라와
    로컬 DB 에 조용히 쌓이지 않는다."""
    from casebook.core.clientmode import resolve
    return resolve()


def _remote(url: str, event: str, wt: str, why: str, reason: str) -> dict:
    """git 사실은 여기(맥)서 읽어 실어 보낸다 — 서버는 git 을 모른다. 10초 안에 답이 없으면 실패로(훅 상한 15초)."""
    from casebook.core import threads
    facts = threads.local_facts(wt)
    return _remote_tool(url, "hook", {"event": event, "facts": facts, "why": why, "reason": reason})


def _remote_tool(url: str, tool: str, args: dict, read_timeout: int = 10) -> dict:
    """원격 문의 숨은 도구 하나를 부른다 — hook(훅 이벤트)과 record_utterances(원문 업로더)가 쓴다."""
    import anyio
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    # 확장 96호 — 로그인해 두었으면 주소에서 토큰을 떼고 머리로 붙는다. 훅이 여기서 빠지면
    # 구형 경로를 닫는 순간 다섯이 **조용히** 죽는다 — 사람은 기록이 쌓이는 줄 알고 계속 일한다.
    # 확장 103호 — 머리를 한 번 박지 않고 요청마다 다는 인증기를 쓴다(붙는 방법은 한 자리).
    from casebook.adapters.device_login import route_auth
    to, auth = route_auth(url)

    async def go():
        client = None
        if auth is not None:
    # 확장 102호 — SDK 의 create_mcp_http_client 로 만든다. 맨 httpx2.AsyncClient 는 timeout 5초에
    # follow_redirects 가 꺼져 있고, SDK 것은 connect 30초·read 300초에 redirect 를 따라간다.
            from mcp.shared._httpx_utils import create_mcp_http_client
            client = create_mcp_http_client(auth=auth)
        try:
            async with streamable_http_client(to, http_client=client) as (r, w):
                return await _call(r, w)
        finally:
            if client is not None:
                await client.aclose()

    async def _call(r, w):
        async with ClientSession(r, w, read_timeout_seconds=read_timeout) as sess:
            await sess.initialize()
            res = await sess.call_tool(tool, args)
            text = res.content[0].text if res.content else "{}"
            if text.startswith("casebook error:"):
                raise RuntimeError(text)
            return json.loads(text)
    return anyio.run(go)


HOOK_INPUT: dict = {}


def _log_session_start(reason: str) -> None:
    """확장 19호 — handoff 기회의 분모. 실패해도 주입은 계속된다."""
    try:
        db_path, email = _config()
        db, uid, _v = _open(db_path, email)
        from casebook.core import reads, threads
        cur = threads.current_thread(db, uid, _worktree())
        reads.log(db, uid, "session_start", cur["case_id"] if cur else None, reason)
    except Exception:  # noqa: BLE001
        pass


def _lang() -> str:
    """사람에게 하는 말의 언어 — clientmode.say 와 같은 순서다: 고른 언어가 먼저, 없으면 시스템 언어."""
    try:
        from casebook.core.clientmode import lang, system_lang
        return lang() or system_lang()
    except Exception:  # noqa: BLE001
        return "en"


def _utf8_stdio() -> None:
    """호스트는 훅과 UTF-8 로 주고받는다. 한국어 Windows 의 파이프는 기본이 cp949 라, 두면 한국어 프롬프트를 못 읽고
    한국어 안내는 깨진 채 나간다. errors 를 함께 넘기지 않으면 strict 로 돌아가, LANG 이 빈 맥에서 깨진 바이트가 든
    입력을 통째로 놓친다."""
    for stream in (sys.stdin, sys.stdout):
        try:
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
        except (AttributeError, ValueError, OSError):   # 시험이 바꿔 끼운 스트림 — 그대로 쓴다
            pass


def _host() -> str:
    """훅을 건 호스트 — 설치기가 마지막 인자로 붙인다(prompt codex · checkpoint session-end gemini-cli)."""
    from casebook.adapters import capture
    return next((a for a in sys.argv[2:] if a in capture.HOSTS.values()), capture.DEFAULT_HOST)


def _args(host: str) -> list[str]:
    """호스트 열쇠를 뺀 나머지 인자(checkpoint 의 WHY)."""
    return [a for a in sys.argv[2:] if a != host]


def _normalize(host: str) -> None:
    """Antigravity 는 cwd 를 주지 않는다. run_command 뒤라면 그 명령의 작업 폴더(toolCall.args.Cwd)가, 아니면 작업
    공간의 첫 폴더(workspacePaths)가 훅이 보는 worktree 다 — 커밋은 명령이 돈 폴더에서 일어난다."""
    if host != "antigravity" or isinstance(HOOK_INPUT.get("cwd"), str):
        return
    call = HOOK_INPUT.get("toolCall")
    args = call.get("args") if isinstance(call, dict) else None
    paths = HOOK_INPUT.get("workspacePaths")
    for c in [args.get("Cwd") if isinstance(args, dict) else None, *(paths if isinstance(paths, list) else [])]:
        if isinstance(c, str) and c and os.path.isdir(c):
            HOOK_INPUT["cwd"] = c
            return


def _antigravity(out: dict, cmd: str) -> dict:
    """Claude Code 모양의 출력을 Antigravity 모양으로. session-start 의 맥락만 injectSteps 로 넘기고, 사람에게
    보이라고 쓴 줄은 stderr 로 보낸다 — Antigravity 에서 사람에게만 보이는 자리를 아직 확인하지 못했다."""
    if out.get("systemMessage"):
        print(out["systemMessage"], file=sys.stderr)
    ctx = (out.get("hookSpecificOutput") or {}).get("additionalContext")
    if cmd == "session-start" and ctx:
        return {"injectSteps": [{"systemMessage": {"systemMessage": ctx}}]}
    return {}


def _detach() -> None:
    """빈 답을 먼저 내고 자식이 이어서 한다. Antigravity PostToolUse·Gemini CLI AfterTool 에는 Claude Code 의 async 같은
    칸이 없어, 서버 모드에서 원격 문을 부르는 동안 명령 하나마다 에이전트가 멈춘다."""
    print("{}", flush=True)
    if os.fork() > 0:
        os._exit(0)
    os.setsid()
    fd = os.open(os.devnull, os.O_RDWR)
    for n in (0, 1, 2):
        os.dup2(fd, n)


def _prompt(host: str, choice: bool = False) -> dict:
    """UserPromptSubmit 또는 AskUserQuestion. 네트워크를 타지 않는다: spool 에 쓰고 ref 를 돌려준 뒤 업로더를 띄운다."""
    from casebook.adapters import capture
    if choice:
        out = capture.capture_choice(HOOK_INPUT)
        if not out:
            return {}
    elif host == "antigravity":
        out = capture.capture_invocation(HOOK_INPUT, host=host)
    else:
        out = capture.capture_prompt(HOOK_INPUT, _lang(), host=host)
    capture.spawn_upload(str(pathlib.Path(__file__).resolve()))
    return out


def _stop() -> dict:
    from casebook.adapters import capture
    return capture.end_turn(HOOK_INPUT)


def _upload() -> dict:
    """one-shot 업로더(D18009). 저장 위치는 사람이 고른 모드를 따른다(D18010): server 면 원격 문, local 이면 이 맥의 DB."""
    from casebook.adapters import capture
    _mode, url = _resolve_mode()
    if url:
        def send(items):
            out = _remote_tool(url, "record_utterances", {"items": items}, read_timeout=30)
            if not isinstance(out, dict) or "stored" not in out:
                raise RuntimeError(f"unexpected answer: {out!r}")
    else:
        from casebook.core import utterances
        db_path, email = _config()
        db, uid, _v = _open(db_path, email)

        def send(items):
            utterances.record(db, uid, items)
    return capture.upload_once(send)


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    _utf8_stdio()
    try:
        raw = sys.stdin.read()
        HOOK_INPUT.update(json.loads(raw) if raw.strip() else {})
    except Exception:  # noqa: BLE001
        pass
    try:
        host = _host()
    except Exception:  # noqa: BLE001 — 패키지를 못 읽어도 아래가 같은 실패를 알린다
        host = "claude-code"
    _normalize(host)
    if cmd in ("prompt", "choice", "upload", "stop"):
        try:
            if cmd in ("prompt", "choice"):
                out = _prompt(host, choice=cmd == "choice")
            else:
                out = _stop() if cmd == "stop" else _upload()
        except Exception as exc:  # noqa: BLE001 — 원문 수집 실패가 입력을 막으면 안 된다
            out = {}
            if cmd == "prompt" and host != "antigravity":
                out = {"systemMessage": f"casebook hook (prompt) skipped: {exc}"}
            else:
                print(f"casebook hook ({cmd}) skipped: {exc}", file=sys.stderr)
        print(json.dumps(out if cmd != "upload" else {}, ensure_ascii=False))
        return
    if cmd == "post-commit" and host in ("antigravity", "gemini-cli"):
        _detach()
    if cmd == "session-start":
        try:                     # 지난 세션에서 못 올린 원문을 다시 보낸다 — 기다리지 않는다
            from casebook.adapters import capture
            capture.spawn_upload(str(pathlib.Path(__file__).resolve()))
        except Exception:  # noqa: BLE001
            pass
    try:
        if cmd not in ("session-start", "post-compact", "post-commit", "checkpoint"):
            raise KeyError(cmd)
        why = next(iter(_args(host)), "") if cmd == "checkpoint" else ""
        reason = ("compact" if cmd == "post-compact" else
                  str(HOOK_INPUT.get("startup_reason") or HOOK_INPUT.get("source") or "startup"))
        wt = _worktree()
        _mode, url = _resolve_mode()
        if url:
            out = _remote(url, cmd, wt, why, reason)
        else:
            from casebook.core import hookctx
            db_path, _email = _config()
            app, uid = _app(db_path)
            out = hookctx.run(app, uid, cmd, wt, why, reason)
    except Exception as exc:  # noqa: BLE001 — 훅 실패가 세션을 막으면 안 된다
        out = {"systemMessage": f"casebook hook ({cmd}) skipped: {exc}"}
    if cmd == "session-start" and os.environ.get("WORKTRAIL_PLUGIN"):
        # #541 — 플러그인으로 돌 때만: 설치기가 깐 MCP 등록·훅을 치우고(D16467) 새 판을 알린다(D16507). 할 말이 있을 때만 말한다.
        from casebook.adapters import plugin_setup
        note = plugin_setup.on_session_start()
        if note:
            out["systemMessage"] = "\n".join(m for m in (out.get("systemMessage"), note) if m)
    if host == "antigravity":
        out = _antigravity(out, cmd)
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
