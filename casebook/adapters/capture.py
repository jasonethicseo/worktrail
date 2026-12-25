"""사용자 발화 원문 수집 — 확장 157호 (2026-09-25, 스레드 595). 맥에서 도는 쪽이다. 서버 쪽은 core/utterances.py.

    capture_prompt(hook_input)   UserPromptSubmit 훅: 원문을 spool 에 쓰고, 같은 턴 에이전트에게 source_ref 를 알린다
    capture_choice(hook_input)   Claude Code PostToolUse: 선택 답변은 tool_use_id 로 따로 남긴다
    capture_invocation(...)      Antigravity PreInvocation 훅: 같은 일을 한 턴에 한 번만 한다(아래 Antigravity 절)
    upload_once(send)            one-shot 업로더: spool 을 비워 저장 위치로 보낸다. 실패분은 남겨 다음 기회에 다시

입력 경로와 업로드 경로를 가른다(D17990 · D18009). 훅은 사람이 엔터를 친 순간 동기로 돌기 때문에 네트워크를 타지
않는다 — 디스크에 한 파일을 쓰고(fsync) ref 를 돌려주면 끝이다. 올리는 일은 따로 띄운 한 번짜리 프로세스가 하고,
실패하면 파일이 그대로 남아 다음 프롬프트나 다음 SessionStart 가 다시 띄운다. 서버는 prompt_id 로 중복을 버린다.

ref 는 서버가 발급하지 않는다(D17988). 호스트가 UserPromptSubmit 입력에 주는 식별자를 쓴다 — Claude Code 는 prompt_id,
Codex 는 turn_id. 옛 판이라 없으면 여기서 uuid 를 만든다(Gemini CLI·Antigravity 는 늘 이쪽이다 — 입력에 턴 식별자가
없다). 어느 쪽이든 같은 턴에 에이전트가 안다.

호스트마다 따로 켜진다. 표지는 그 호스트의 훅이 처음 원문을 쓸 때 생긴다(active-<호스트>). 프록시는 호출한 호스트의
표지만 본다 — Claude Code 훅만 깔린 맥에서 Codex 가 ref 없는 결정을 쓰다 막히면 안 되기 때문이다(그쪽은 채팅처럼
add_utterance 로 원문을 붙인다).

저장 위치는 사람이 설치 때 고른 것을 따른다(D18010): local 이면 이 맥의 DB, server 면 서버. 원문 저장이 처음 켜질 때
한 번 알린다 — 그 문장은 사용자가 쓴다(NOTICE, 아래).
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import time
import uuid
from typing import Any, Callable

# MCP 호스트 이름(clientInfo.name) → 훅이 쓰는 호스트 열쇠. 여기 있는 호스트만 원문을 턴마다 스스로 남길 수 있다.
# 실측(2026-11-24, 스텁 MCP 서버가 받은 initialize): agy 1.5.5 "antigravity-client" · Gemini CLI 0.70.0
# "gemini-cli-mcp-client". Antigravity 앱과 Gemini 앱의 agy 에도 같은 문자열이 하나씩 들어 있다.
HOSTS = {"claude-code": "claude-code", "codex-mcp-client": "codex",
         "antigravity-client": "antigravity", "gemini-cli-mcp-client": "gemini-cli"}
DEFAULT_HOST = "claude-code"
# 프롬프트 훅의 이벤트 이름. Gemini CLI 는 BeforeAgent 에서 같은 모양(hookSpecificOutput.additionalContext)을 받는다.
# Antigravity 는 프롬프트 제출 이벤트가 없어 capture_invocation 이 따로 맡는다.
PROMPT_EVENT = {"gemini-cli": "BeforeAgent"}
DEFAULT_DIR = "~/.casebook/capture"
BATCH_BYTES = 700_000                   # 원격 문의 요청 상한(1 MiB) 안쪽
BATCH_ITEMS = 50
_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{7,63}$")

# 원문 저장이 처음 켜질 때 사람에게 한 번 보이는 안내. 문장은 사용자가 쓴다(자리표시 — 받으면 바꾸고 판을 올린다).
# 판이 바뀌면 한 번 더 보인다.
NOTICE_VERSION = "1"   # 자리표시(draft-1)를 본 사람에게도 실제 문구를 한 번 보인다
NOTICE = {
    "ko": "Worktrail: 이제부터 입력한 프롬프트 원문이 Worktrail 저장 위치(이 맥 또는 연결한 서버)에 함께 저장됩니다.",
    "en": "Worktrail: From now on, your prompts are saved verbatim to Worktrail's storage (this Mac or the server you connected).",
}


def base_dir() -> pathlib.Path:
    return pathlib.Path(os.environ.get("CASEBOOK_CAPTURE_DIR") or DEFAULT_DIR).expanduser()


def spool_dir() -> pathlib.Path:
    return base_dir() / "spool"


def _mark(host: str) -> pathlib.Path:
    return base_dir() / f"active-{host}"


def active(host: str = DEFAULT_HOST) -> bool:
    """이 맥에서 그 호스트의 원문 수집이 돌고 있나 — 그 훅이 한 번이라도 원문을 썼으면 표지가 있다."""
    return not disabled() and _mark(host).is_file()


def client_active(mcp_client: str | None) -> bool:
    """MCP 호출을 한 호스트가 원문을 스스로 남기는가 — 프록시와 로컬 문이 capture 표시를 정할 때 쓴다."""
    host = HOSTS.get(mcp_client or "")
    return bool(host) and active(host)


def disabled() -> bool:
    """끄는 길: ~/.casebook/capture/off 파일. 있으면 훅은 아무것도 남기지 않고 capture 표시도 서지 않는다."""
    return (base_dir() / "off").exists()


def _write_atomic(path: pathlib.Path, data: bytes) -> None:
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    try:
        fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError:
        pass


def ref_line(prompt_id: str) -> str:
    """에이전트가 같은 턴에 받는 줄. 기록 도구의 source_refs 설명과 같은 말을 쓴다.

    셋째 줄은 기록 지시다(#626, D18838). 세션 시작 규칙만으로는 결정이 뒤집히는 턴을 통째로 건너뛰었다 —
    v3 실험에서 다섯 중 둘. 발화마다 그 턴 바로 앞에 놓아, 전역 지시 없이도 설치된 훅으로 모두에게 들어간다."""
    return (f"casebook source_ref: {prompt_id}\n"
            "If a decision, constraint, focus or note you record comes from what the engineer said in this prompt, "
            f"pass source_refs=[\"{prompt_id}\"] (and observed_from=\"user\" on note_turn).\n"
            "Before you end this turn, record in Worktrail what it settled: a decision made or reversed → decide "
            "(a reversal supersedes the old one), a constraint → constrain, a hypothesis checked and dropped → rule_out, "
            "what the machine showed → note_turn. Skip only a turn that settled nothing.")


def _notice(lang: str) -> str | None:
    mark = base_dir() / "notice"
    try:
        if mark.read_text().strip() == NOTICE_VERSION:
            return None
    except OSError:
        pass
    _write_atomic(mark, NOTICE_VERSION.encode())
    return NOTICE.get(lang) or NOTICE["en"]


def _str(v: Any) -> str | None:
    return v if isinstance(v, str) else None


def _store(prompt: str, pid: str, host: str, session_id: str | None, worktree: str | None,
           now: Callable[[], float]) -> None:
    item = {"prompt_id": pid, "content": prompt, "said_at": int(now() * 1000), "client": host,
            "session_id": session_id, "worktree": worktree}
    spool = spool_dir()
    spool.mkdir(parents=True, exist_ok=True)
    _write_atomic(spool / f"{pid}.json", json.dumps(item, ensure_ascii=False).encode())
    if not active(host):
        _write_atomic(_mark(host), str(int(now())).encode())


def capture_prompt(hook_input: dict[str, Any], lang: str = "en", now: Callable[[], float] = time.time,
                   host: str = DEFAULT_HOST) -> dict[str, Any]:
    """UserPromptSubmit(Gemini CLI 는 BeforeAgent) 한 번. 원문을 spool 에 쓰고 훅 JSON 을 돌려준다. 쓸 게 없으면 {}."""
    if disabled():
        return {}
    prompt = hook_input.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip():
        return {}
    pid = next((v for v in (hook_input.get("prompt_id"), hook_input.get("turn_id"))
                if isinstance(v, str) and _ID_RE.match(v)), None) or uuid.uuid4().hex
    _store(prompt, pid, host, _str(hook_input.get("session_id")), _str(hook_input.get("cwd")), now)
    out: dict[str, Any] = {"hookSpecificOutput": {"hookEventName": PROMPT_EVENT.get(host, "UserPromptSubmit"),
                                                  "additionalContext": ref_line(pid)}}
    note = _notice(lang)
    if note:
        out["systemMessage"] = note
    return out


def capture_choice(hook_input: dict[str, Any]) -> dict[str, Any]:
    """Claude Code AskUserQuestion 한 번을 한 건으로 남긴다. 질문 문장이 답의 열쇠다."""
    if disabled() or hook_input.get("tool_name") != "AskUserQuestion":
        return {}
    response = hook_input.get("tool_response")
    if isinstance(response, str):
        try:
            response = json.loads(response)
        except ValueError:
            return {}
    inputs = hook_input.get("tool_input")
    if not isinstance(response, dict) or not isinstance(inputs, dict):
        return {}
    questions = inputs.get("questions")
    answers = response.get("answers")
    annotations = response.get("annotations")
    if not isinstance(questions, list) or not questions or not isinstance(answers, dict):
        return {}
    lines = ["AskUserQuestion 선택 답변 (프롬프트 아님)"]
    remaining = answers.copy()
    for q in questions:
        if not isinstance(q, dict):
            return {}
        question, options = q.get("question"), q.get("options")
        if not isinstance(question, str) or not question.strip() or not isinstance(options, list) or not options:
            return {}
        labels = [o.get("label") if isinstance(o, dict) else None for o in options]
        answer = remaining.pop(question, None)
        values = answer if isinstance(answer, list) else [answer]
        if not values or not all(isinstance(v, str) and v.strip() for v in labels + values):
            return {}
        lines.extend(["", f"에이전트 질문: {question}", "제시된 선택지: " + " / ".join(labels)])
        lines.extend(f"사용자 답변: {v}" for v in values)
        annotation = annotations.get(question) if isinstance(annotations, dict) else None
        if isinstance(annotation, dict) and isinstance(annotation.get("notes"), str) and annotation["notes"].strip():
            lines.append("사용자 메모: " + annotation["notes"])
    if remaining:
        return {}
    pid = _str(hook_input.get("tool_use_id"))
    if not pid or not _ID_RE.fullmatch(pid):
        pid = uuid.uuid4().hex
    _store("\n".join(lines), pid, DEFAULT_HOST, _str(hook_input.get("session_id")), _str(hook_input.get("cwd")), time.time)
    context = (f"casebook source_ref: {pid}\n"
               f'For decisions, constraints or notes based on this answer, use source_refs=["{pid}"] '
               "instead of the preceding prompt's ref.")
    return {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": context}}


# ── Antigravity ────────────────────────────────────────────────────────────────
# 문서(antigravity.google/docs/hooks): 프롬프트 제출 이벤트가 없다. 사람의 말은 모든 이벤트 입력의 lastUserInput 에
# 실리고, PreInvocation 은 모델을 부를 때마다(도구 한 번 쓰고 다시 부를 때도) 온다. 주입한 단계는 대화 기록에 남는다.
# 그래서 한 턴에 한 번만 남기고 한 번만 알린다. invocationNum 이 사람 메시지마다 0 으로 돌아가는지는 문서에 없으므로
# 그것 하나에 기대지 않는다: 0 이면 새 턴, 열린 턴 표지가 없으면 새 턴, 표지의 문장과 다르면 새 턴. Stop 이 표지를
# 지운다 — 같은 말을 두 번 연달아 쳐도 둘째가 남는다.

def _conv_key(conversation: str | None) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "_", conversation or "")[:64] or "_"


def _turn_mark(conversation: str | None) -> pathlib.Path:
    return base_dir() / "turns" / f"{_conv_key(conversation)}.json"


# 작업 폴더 표지. Antigravity 는 MCP 서버를 작업 공간마다가 아니라 하나만, 작업 폴더 없이 띄운다(실측 2026-11-26:
# Gemini 앱의 agy 가 띄운 프록시의 cwd 는 "/"). 그 프록시는 어느 저장소의 일인지 모른다 — resume 의 anchor 가
# path:/ 로 찍히고, worktree 없이 연 스레드는 path:/ 저장소에 선다. PreInvocation 은 모델을 부를 때마다 작업
# 공간을 싣고 오므로, 대화마다 여기 적어 두고 프록시가 읽는다(mcp_proxy.Proxy.where). Stop 이 지운다.
# 원문 수집을 꺼도(off) 이 표지는 남긴다 — 프롬프트가 아니라 폴더 경로다.
WHERE_FRESH = 600   # 초. 모델 호출 하나가 도구 호출을 내기까지보다 넉넉하다 — 더 오래된 표지는 끝난 턴으로 본다


def _where_mark(conversation: str | None) -> pathlib.Path:
    return base_dir() / "where" / f"{_conv_key(conversation)}.json"


def note_where(hook_input: dict[str, Any], host: str = "antigravity", now: Callable[[], float] = time.time) -> None:
    """이 대화가 지금 일하는 폴더(workspacePaths 의 첫 폴더)를 적는다. 폴더가 없으면 아무것도 적지 않는다."""
    paths = hook_input.get("workspacePaths")
    worktree = next((p for p in paths if isinstance(p, str) and p), None) if isinstance(paths, list) else None
    if not worktree:
        return
    mark = _where_mark(_str(hook_input.get("conversationId")))
    mark.parent.mkdir(parents=True, exist_ok=True)
    _write_atomic(mark, json.dumps({"worktree": worktree, "host": host, "at": int(now())}).encode())


def where(host: str | None, now: Callable[[], float] = time.time) -> str | None:
    """작업 폴더 없이 뜬 프록시가 쓸 worktree. 그 호스트의 열린 턴이 모두 한 폴더를 가리킬 때만 그 폴더를 준다.

    서로 다른 폴더의 대화가 동시에 돌고 있으면 고르지 않는다(None) — 호출에는 대화 식별자가 실려 오지 않아 어느
    대화의 호출인지 알 수 없고, 틀린 저장소에 스레드를 여느니 부른 쪽이 worktree 를 대게 하는 편이 낫다."""
    if not host:
        return None
    found: set[str] = set()
    try:
        marks = list((base_dir() / "where").glob("*.json"))
    except OSError:
        return None
    for mark in marks:
        try:
            d = json.loads(mark.read_text())
        except (OSError, ValueError):
            continue
        wt = d.get("worktree") if isinstance(d, dict) else None
        if not (isinstance(wt, str) and d.get("host") == host and os.path.isdir(wt)):
            continue
        at = d.get("at")
        if isinstance(at, (int, float)) and now() - at <= WHERE_FRESH:
            found.add(os.path.realpath(wt))
    return found.pop() if len(found) == 1 else None


def capture_invocation(hook_input: dict[str, Any], now: Callable[[], float] = time.time,
                       host: str = "antigravity") -> dict[str, Any]:
    """Antigravity PreInvocation. 새 턴이면 원문을 spool 에 쓰고 ref 를 injectSteps 로 알린다. 같은 턴이면 {}.

    처음 켜질 때의 안내(NOTICE)는 여기서 쓰지 않는다 — Antigravity 에서 사람에게 보이는 자리를 아직 확인하지
    못했다. 표지를 세우지 않으므로 안내는 다음에 Claude Code·Codex·Gemini CLI 프롬프트에서 보인다."""
    try:
        note_where(hook_input, host, now)       # 같은 턴의 둘째 호출에도 다시 적는다 — 표지가 묵지 않게
    except OSError:
        pass
    if disabled():
        return {}
    prompt = hook_input.get("lastUserInput")
    if not isinstance(prompt, str) or not prompt.strip():
        return {}
    conversation = _str(hook_input.get("conversationId"))
    mark = _turn_mark(conversation)
    digest = hashlib.sha256(prompt.encode()).hexdigest()
    try:
        prev = json.loads(mark.read_text())
    except (OSError, ValueError):
        prev = None
    first = hook_input.get("invocationNum") == 0
    if not first and isinstance(prev, dict) and prev.get("sha") == digest:
        return {}
    paths = hook_input.get("workspacePaths")
    worktree = next((p for p in paths if isinstance(p, str)), None) if isinstance(paths, list) else None
    pid = uuid.uuid4().hex
    _store(prompt, pid, host, conversation, worktree, now)
    mark.parent.mkdir(parents=True, exist_ok=True)
    _write_atomic(mark, json.dumps({"prompt_id": pid, "sha": digest, "at": int(now())}).encode())
    return {"injectSteps": [{"systemMessage": {"systemMessage": ref_line(pid)}}]}


def end_turn(hook_input: dict[str, Any]) -> dict[str, Any]:
    """Antigravity Stop. 열린 턴 표지와 작업 폴더 표지를 지운다. {} 는 멈춤을 막지 않는다(decision 이 continue 일
    때만 계속 돈다)."""
    conversation = _str(hook_input.get("conversationId"))
    for mark in (_turn_mark(conversation), _where_mark(conversation)):
        try:
            mark.unlink()
        except OSError:
            pass
    return {}


def pending() -> list[pathlib.Path]:
    try:
        return sorted((p for p in spool_dir().glob("*.json")), key=lambda p: p.stat().st_mtime)
    except OSError:
        return []


def _batches(paths: list[pathlib.Path]):
    batch: list[tuple[pathlib.Path, dict]] = []
    size = 0
    for p in paths:
        try:
            item = json.loads(p.read_text(encoding="utf-8"))   # 한국어 Windows 의 기본은 cp949 다. 쓰는 쪽은 UTF-8
        except (OSError, ValueError):
            continue                     # 쓰다 만 파일은 원자적 쓰기라 없다 — 읽을 수 없으면 건너뛰고 남긴다
        n = len(json.dumps(item, ensure_ascii=False).encode())
        if batch and (size + n > BATCH_BYTES or len(batch) >= BATCH_ITEMS):
            yield batch
            batch, size = [], 0
        batch.append((p, item))
        size += n
    if batch:
        yield batch


def upload_once(send: Callable[[list[dict]], Any]) -> dict[str, int]:
    """spool 을 한 번 비운다. 다른 업로더가 돌고 있으면 아무것도 안 한다. 보내다 실패하면 거기서 멈추고 남긴다."""
    from casebook.adapters.device_login import _file_lock   # Windows 에는 fcntl 이 없다 — 두 쪽을 다 아는 자물쇠를 쓴다
    with _file_lock(spool_dir() / ".lock", wait=0) as held:
        if not held:
            return {"sent": 0, "left": len(pending()), "busy": 1}
        sent = 0
        for batch in _batches(pending()):
            try:
                send([item for _p, item in batch])
            except Exception:            # noqa: BLE001 — 남겨 두고 다음 기회에 다시 보낸다
                break
            for p, _item in batch:
                try:
                    p.unlink()
                except OSError:
                    pass
            sent += len(batch)
        return {"sent": sent, "left": len(pending())}


def spawn_upload(script: str) -> None:
    """업로더를 띄우고 기다리지 않는다. 출력을 훅의 파이프에 물리지 않는다 — 물리면 호스트가 끝날 때까지 기다린다."""
    if not pending():
        return
    try:
        subprocess.Popen([sys.executable, script, "upload"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True)
    except OSError:
        pass
