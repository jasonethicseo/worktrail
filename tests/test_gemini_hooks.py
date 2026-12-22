"""Gemini 계열 훅 — Antigravity(~/.gemini/config/hooks.json)와 Gemini CLI(~/.gemini/settings.json). 보장할 것:
(1) Antigravity PreInvocation 은 모델을 부를 때마다 오지만 원문은 한 턴에 한 번만 남고 ref 도 한 번만 주입된다.
    invocationNum 이 0 이거나, 열린 턴 표지가 없거나(Stop 이 지운다), 문장이 바뀌면 새 턴이다
(2) Gemini CLI BeforeAgent 는 Claude Code 와 같은 모양으로 남기고 알린다(hookEventName 만 다르다)
(3) 프록시는 두 호스트의 MCP 이름(antigravity-client · gemini-cli-mcp-client)으로 그 호스트의 capture 를 본다
(4) session-start 는 Antigravity 에서 injectSteps 로, worktree 는 workspacePaths 에서 읽는다.
    post-commit 은 떼어 돌려 바로 {} 를 내고, 커밋은 명령이 돈 폴더(toolCall.args.Cwd)의 스레드에 붙는다
(5) 설치기는 다른 도구의 훅을 두고, 여러 번 돌려도 하나이고, 백업을 남긴다. 못 읽는 파일은 건드리지 않는다
입력 모양은 2026-11-24 실측(스텁 MCP 서버·덤프 훅)과 공식 문서에서 왔다."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import time

import pytest

from casebook.adapters import capture
from casebook.core.db import SqliteDB
from tests.drive import USER
from tests.test_git_changes import _commit
from tests.test_threads import _git_repo
from tests.test_utterances import _drained

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "hooks" / "casebook_hook.py"
INSTALLER = ROOT / "tools" / "hooks" / "install_gemini_hooks.sh"
CONV = "8c1f0e2a-4b7d-4e9a-a1c3-5d6e7f8091ab"


@pytest.fixture
def cap_dir(tmp_path, monkeypatch):
    d = tmp_path / "capture"
    monkeypatch.setenv("CASEBOOK_CAPTURE_DIR", str(d))
    return d


def _env(tmp_path, cap_dir, email="me@local.test", db="local.db"):
    env = dict(os.environ, CASEBOOK_DB=str(tmp_path / db), CASEBOOK_MCP_EMAIL=email,
               CASEBOOK_MODE="local", CASEBOOK_CAPTURE_DIR=str(cap_dir))
    for k in ("CASEBOOK_REMOTE_URL", "CLAUDE_PROJECT_DIR", "CASEBOOK_WORKTREE", "WORKTRAIL_PLUGIN"):
        env.pop(k, None)
    return env


def _hook(args: list[str], payload: dict, env: dict) -> dict:
    p = subprocess.run([sys.executable, str(SCRIPT), *args], input=json.dumps(payload), capture_output=True,
                       text=True, env=env, cwd=ROOT, timeout=30)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def _inv(text: str, n: int, wt: str = "/tmp", conv: str = CONV) -> dict:
    """Antigravity PreInvocation 입력 — 문서의 공통 칸 + invocationNum·initialNumSteps."""
    return {"conversationId": conv, "workspacePaths": [wt], "modelName": "gemini-3-pro",
            "transcriptPath": f"/x/brain/{conv}/.system_generated/logs/transcript.jsonl",
            "artifactDirectoryPath": f"/x/brain/{conv}", "lastUserInput": text,
            "invocationNum": n, "initialNumSteps": 10 + 3 * n}


def _ref(out: dict) -> str:
    text = out["injectSteps"][0]["systemMessage"]["systemMessage"]
    return text.splitlines()[0].split(": ", 1)[1]


def _spooled(cap_dir) -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted((cap_dir / "spool").glob("*.json"))]


# ── (1) Antigravity: 한 턴에 한 번 ────────────────────────────────────────────────

def test_Antigravity_는_모델을_여러_번_불러도_한_턴에_한_번만_남기고_알린다(cap_dir):
    said = "커밋 훅도 붙여 줘.\n줄바꿈도 그대로."
    first = capture.capture_invocation(_inv(said, 0, "/w"))
    assert set(first) == {"injectSteps"}                                         # 사람용 안내 칸은 쓰지 않는다
    assert "casebook source_ref:" in first["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert capture.capture_invocation(_inv(said, 1, "/w")) == {}                   # 도구 뒤 다시 부른 것 — 같은 턴
    assert capture.capture_invocation(_inv(said, 2, "/w")) == {}
    items = _spooled(cap_dir)
    assert [(i["prompt_id"], i["content"], i["client"], i["session_id"], i["worktree"]) for i in items] == [
        (_ref(first), said, "antigravity", CONV, "/w")]
    assert capture.active("antigravity") and capture.client_active("antigravity-client")
    assert not capture.active("claude-code")
    assert not (cap_dir / "notice").exists()                                    # 안내는 다음 호스트를 위해 남겨 둔다


def test_Antigravity_는_Stop_뒤의_같은_말과_바뀐_말을_새_턴으로_본다(cap_dir):
    """invocationNum 이 대화 전체로 늘어나도(문서가 밝히지 않는다) 턴을 놓치지 않는다."""
    a = capture.capture_invocation(_inv("계속", 4))
    assert capture.capture_invocation(_inv("계속", 5)) == {}
    assert capture.end_turn({"conversationId": CONV}) == {}
    b = capture.capture_invocation(_inv("계속", 6))                                # Stop 뒤 같은 말 — 새 턴
    c = capture.capture_invocation(_inv("다른 말", 7))                             # Stop 을 못 받아도 문장이 바뀌면 새 턴
    d = capture.capture_invocation(_inv("다른 말", 0))                             # 0 은 언제나 새 턴
    other = capture.capture_invocation(_inv("계속", 8, conv="other-conversation-0001"))   # 대화마다 따로
    refs = [_ref(x) for x in (a, b, c, d, other)]
    assert len(set(refs)) == 5
    assert sorted(i["prompt_id"] for i in _spooled(cap_dir)) == sorted(refs)
    assert capture.capture_invocation(_inv("   ", 0)) == {}                        # 빈 입력은 남길 것이 없다
    (cap_dir / "off").write_text("")
    assert capture.capture_invocation(_inv("꺼져 있다", 0)) == {}


def test_Antigravity_프롬프트_훅이_원문을_DB_까지_보낸다(tmp_path, cap_dir):
    env = _env(tmp_path, cap_dir)
    wt = str(tmp_path)
    out = _hook(["prompt", "antigravity"], _inv("Antigravity 에서 친 말", 0, wt), env)
    assert _hook(["prompt", "antigravity"], _inv("Antigravity 에서 친 말", 1, wt), env) == {}
    rows = _drained(tmp_path, cap_dir, 1)
    assert rows == [{"prompt_id": _ref(out), "content": "Antigravity 에서 친 말", "session_id": CONV,
                     "worktree": wt, "client": "antigravity", "origin": "hook"}]
    assert _hook(["stop", "antigravity"], {"conversationId": CONV, "terminationReason": "model_stop",
                                          "executionNum": 1, "fullyIdle": True}, env) == {}
    assert not (cap_dir / "turns" / f"{CONV}.json").exists()


# ── (2) Gemini CLI ─────────────────────────────────────────────────────────────

def test_Gemini_CLI_BeforeAgent_는_Claude_Code_와_같은_모양으로_남기고_알린다(tmp_path, cap_dir):
    env = _env(tmp_path, cap_dir)
    probe = {"session_id": "af727979-c79d-430c-8fce-2e1f661d011f", "cwd": str(tmp_path),       # 실측 입력 그대로
             "transcript_path": "/x/chats/session-2026-11-24T00-26-af727979.jsonl",
             "hook_event_name": "BeforeAgent", "timestamp": "2026-11-24T00:26:27.972Z", "prompt": "Reply with pong"}
    out = _hook(["prompt", "gemini-cli"], probe, env)
    assert out["hookSpecificOutput"]["hookEventName"] == "BeforeAgent"
    assert "casebook source_ref:" in out["hookSpecificOutput"]["additionalContext"]
    assert "systemMessage" in out                                               # Gemini CLI 는 사람에게 보여 준다
    rows = _drained(tmp_path, cap_dir, 1)
    assert rows[0]["client"] == "gemini-cli" and rows[0]["content"] == "Reply with pong"
    assert rows[0]["session_id"] == probe["session_id"] and rows[0]["worktree"] == str(tmp_path)
    assert capture.client_active("gemini-cli-mcp-client") and not capture.client_active("antigravity-client")


# ── (3) 프록시 ──────────────────────────────────────────────────────────────────

def test_프록시는_Antigravity_와_Gemini_CLI_를_각자의_MCP_이름으로_안다(cap_dir):
    from casebook.adapters.mcp_proxy import Proxy
    p = Proxy("http://unused/mcp/x", worktree="/tmp")
    assert "capture" not in p.with_client("decide", {}, "antigravity-client")
    capture.capture_invocation(_inv("켠다", 0))
    assert p.with_client("decide", {}, "antigravity-client")["capture"] is True
    assert "capture" not in p.with_client("decide", {}, "gemini-cli-mcp-client")
    capture.capture_prompt({"prompt": "Gemini CLI 도 켠다"}, host="gemini-cli")
    assert p.with_client("note_turn", {}, "gemini-cli-mcp-client")["capture"] is True
    assert p.with_client("note_turn", {}, "gemini-cli-mcp-client")["client"] == "gemini-cli-mcp-client"


# ── (3b) 작업 폴더 없이 뜬 프록시 ──────────────────────────────────────────────────
# Antigravity 는 프록시를 작업 공간마다가 아니라 하나만, cwd "/" 로 띄운다(실측 2026-11-26). 증상: resume 의
# anchor 가 path:/ 로 찍히고, worktree 없이 연 스레드는 path:/ 저장소에 선다.

def test_폴더_없이_뜬_프록시는_Antigravity_훅이_적어_둔_작업_폴더의_git_사실을_싣는다(tmp_path, cap_dir):
    from casebook.adapters.mcp_proxy import Proxy
    wt = _git_repo(tmp_path / "blindspot")
    p = Proxy("http://unused/mcp/x", worktree="/")
    capture.capture_invocation(_inv("이어서 하자", 0, wt=wt))
    for tool in ("resume", "list_threads", "open_thread", "switch_thread"):
        facts = p.with_facts(tool, {}, "antigravity-client")["facts"]
        assert facts["identity"] == "github.com/acme/widgets", tool
        assert os.path.samefile(facts["worktree"], wt), tool
    capture.capture_invocation(_inv("이어서 하자", 1, wt=wt))          # 같은 턴의 둘째 호출 — 원문은 다시 안 남긴다
    assert len(_spooled(cap_dir)) == 1
    assert p.with_facts("resume", {}, "antigravity-client")["facts"]["identity"] == "github.com/acme/widgets"


def test_폴더_없이_뜬_프록시는_서로_다른_폴더의_대화가_함께_열려_있으면_고르지_않는다(tmp_path, cap_dir):
    from casebook.adapters.mcp_proxy import NoWorktree, Proxy
    a = _git_repo(tmp_path / "a", remote="git@github.com:acme/a.git")
    b = _git_repo(tmp_path / "b", remote="git@github.com:acme/b.git")
    p = Proxy("http://unused/mcp/x", worktree="/")
    capture.capture_invocation(_inv("a 에서", 0, wt=a, conv="conv-aaaaaaaa"))
    capture.capture_invocation(_inv("b 에서", 0, wt=b, conv="conv-bbbbbbbb"))
    with pytest.raises(NoWorktree):
        p.with_facts("open_thread", {"focus": "x"}, "antigravity-client")
    # 부른 쪽이 worktree 를 대면 그대로 간다
    assert p.with_facts("open_thread", {"worktree": b}, "antigravity-client")["facts"]["identity"] == "github.com/acme/b"
    capture.end_turn({"conversationId": "conv-aaaaaaaa"})               # a 의 턴이 끝나면 남은 것은 b 하나다
    assert p.with_facts("open_thread", {}, "antigravity-client")["facts"]["identity"] == "github.com/acme/b"
    capture.end_turn({"conversationId": "conv-bbbbbbbb"})
    with pytest.raises(NoWorktree):
        p.with_facts("resume", {}, "antigravity-client")


def test_폴더_없이_뜬_프록시는_묵은_표지와_다른_호스트의_표지를_쓰지_않는다(tmp_path, cap_dir):
    from casebook.adapters.mcp_proxy import NoWorktree, Proxy
    wt = _git_repo(tmp_path / "repo")
    p = Proxy("http://unused/mcp/x", worktree="/")
    capture.capture_invocation(_inv("예전 턴", 0, wt=wt), now=lambda: time.time() - capture.WHERE_FRESH - 5)
    with pytest.raises(NoWorktree):                                     # Stop 없이 죽은 턴
        p.with_facts("resume", {}, "antigravity-client")
    capture.capture_invocation(_inv("지금 턴", 0, wt=wt))
    assert capture.where("antigravity") is not None
    for other in ("codex-mcp-client", None):                            # Antigravity 의 폴더를 남이 가져가지 않는다
        with pytest.raises(NoWorktree):
            p.with_facts("resume", {}, other)
    assert p.with_facts("note_turn", {"case_id": 1}, None) == {"case_id": 1}   # 사실을 안 싣는 도구는 그대로 간다


def test_작업_폴더에서_뜬_프록시는_표지를_보지_않는다(tmp_path, cap_dir):
    from casebook.adapters.mcp_proxy import Proxy
    mine = _git_repo(tmp_path / "mine", remote="git@github.com:acme/mine.git")
    other = _git_repo(tmp_path / "other", remote="git@github.com:acme/other.git")
    capture.capture_invocation(_inv("Antigravity 는 other 에서", 0, wt=other))
    p = Proxy("http://unused/mcp/x", worktree=mine)
    for client in ("claude-code", "antigravity-client"):
        assert p.with_facts("resume", {}, client)["facts"]["identity"] == "github.com/acme/mine"


def test_폴더를_못_정한_호출은_서버에_가지_않고_worktree_를_대라는_오류로_돌아온다(cap_dir):
    import anyio
    from casebook.adapters.mcp_proxy import Proxy
    p = Proxy("http://unused/mcp/x", worktree="/")
    res = anyio.run(p.call, "open_thread", {"focus": "x"}, "antigravity-client")
    assert res.is_error and "worktree" in res.content[0].text
    assert p.session is None                                            # 연결조차 열지 않았다
    assert p.with_facts("list_threads", {"worktree": "chat"}, "antigravity-client")["facts"]["identity"] == "chat"


def test_원문_수집을_꺼도_작업_폴더_표지는_남고_Stop_이_지운다(tmp_path, cap_dir):
    wt = _git_repo(tmp_path / "repo")
    cap_dir.mkdir(parents=True, exist_ok=True)
    (cap_dir / "off").write_text("")
    assert capture.capture_invocation(_inv("끈 채로", 0, wt=wt)) == {}
    assert _spooled(cap_dir) == []
    assert os.path.samefile(capture.where("antigravity"), wt)
    capture.end_turn({"conversationId": CONV})
    assert capture.where("antigravity") is None and list((cap_dir / "where").glob("*.json")) == []


# ── (4) session-start · post-commit · checkpoint ─────────────────────────────────

def _thread_db(tmp_path, wt: str, focus: str) -> tuple[str, object, int]:
    from casebook.core.app import Casebook
    from tests.conftest import FakeLLM, FakeSearch
    path = str(tmp_path / "hook.db")
    db = SqliteDB(path)
    db.add("user", {"name": "tester", "email": "tester@example.test", "password": "x"})
    app = Casebook(db=db, llm=FakeLLM(), search=FakeSearch())
    return path, app, app.open_thread(USER, focus, wt)["case_id"]


def test_Antigravity_session_start_는_작업_공간의_스레드를_injectSteps_로_싣는다(tmp_path, cap_dir):
    wt = _git_repo(tmp_path / "w")
    _commit(wt, "init")
    _path, _app, t = _thread_db(tmp_path, wt, "Antigravity 에서 이어 갈 일")
    env = _env(tmp_path, cap_dir, email="tester@example.test", db="hook.db")
    out = _hook(["session-start", "antigravity"], {"conversationId": CONV, "workspacePaths": [wt]}, env)
    steps = out["injectSteps"]
    assert len(steps) == 1 and set(out) == {"injectSteps"}
    ctx = steps[0]["systemMessage"]["systemMessage"]
    assert f"#{t}" in ctx and "Antigravity 에서 이어 갈 일" in ctx
    gem = _hook(["session-start", "gemini-cli"], {"cwd": wt, "source": "startup", "session_id": "s"}, env)
    assert gem["hookSpecificOutput"]["hookEventName"] == "SessionStart"
    assert f"#{t}" in gem["hookSpecificOutput"]["additionalContext"]


def test_Antigravity_post_commit_은_바로_답하고_명령이_돈_폴더의_스레드에_커밋을_붙인다(tmp_path, cap_dir):
    wt = _git_repo(tmp_path / "w")
    _commit(wt, "init")
    other = _git_repo(tmp_path / "other")                                        # 작업 공간의 첫 폴더는 다른 곳
    _path, app, t = _thread_db(tmp_path, wt, "커밋이 붙는 스레드")
    h = _commit(wt, "made by run_command", "a.py")
    env = _env(tmp_path, cap_dir, email="tester@example.test", db="hook.db")
    payload = {"conversationId": CONV, "workspacePaths": [other, wt], "stepIdx": 4, "error": "",
               "toolCall": {"name": "run_command", "args": {"CommandLine": "git commit -m x", "Cwd": wt}}}
    start = time.time()
    assert _hook(["post-commit", "antigravity"], payload, env) == {}
    assert time.time() - start < 10
    deadline = time.time() + 15                                                  # 떼어 낸 자식이 붙인다
    while time.time() < deadline and not app.resume(USER, t)["anchor"]["commits"]:
        time.sleep(0.2)
    assert [c["head"] for c in app.resume(USER, t)["anchor"]["commits"]] == [h]


def test_Gemini_CLI_checkpoint_는_호스트_인자를_WHY_로_읽지_않는다(tmp_path, cap_dir):
    wt = _git_repo(tmp_path / "w")
    _commit(wt, "init")
    _path, app, t = _thread_db(tmp_path, wt, "체크포인트")
    env = _env(tmp_path, cap_dir, email="tester@example.test", db="hook.db")
    out = _hook(["checkpoint", "session-end", "gemini-cli"], {"cwd": wt, "reason": "exit"}, env)
    assert out.get("suppressOutput") is True
    assert app.resume(USER, t)["anchor"]["last_checkpoint"]["why"] == "session-end"


# ── (5) 설치기 ─────────────────────────────────────────────────────────────────

ORCA_AG = {"orca-status": {"PreInvocation": [{"type": "command", "command": "sh ~/.orca/agent-hooks/antigravity-hook.sh",
                                              "timeout": 10}],
                           "PostToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": "sh orca.sh"}]}]}}
MEM = {"matcher": "*", "hooks": [{"name": "claude-mem", "type": "command", "command": "bun worker-service.cjs hook x",
                                  "timeout": 10000}]}


def _install(tmp_path, *args, ok=True):
    env = dict(os.environ, CASEBOOK_ROOT=str(ROOT), ANTIGRAVITY_HOOKS=str(tmp_path / "config" / "hooks.json"),
               GEMINI_SETTINGS=str(tmp_path / "settings.json"))
    p = subprocess.run(["sh", str(INSTALLER), *args], env=env, capture_output=True, text=True)
    assert (p.returncode == 0) == ok, p.stderr
    return p


def test_설치기는_다른_도구의_훅을_두고_여러_번_돌려도_하나다(tmp_path):
    ag = tmp_path / "config" / "hooks.json"
    gs = tmp_path / "settings.json"
    ag.parent.mkdir()
    ag.write_text(json.dumps(ORCA_AG))
    gs.write_text(json.dumps({"ui": {"theme": "Default"}, "hooks": {"BeforeAgent": [MEM], "AfterTool": [MEM]}}))
    for _ in range(2):
        _install(tmp_path)
    data = json.loads(ag.read_text())
    assert data["orca-status"] == ORCA_AG["orca-status"] and set(data) == {"orca-status", "worktrail"}
    w = data["worktrail"]
    assert set(w) == {"SessionStart", "PreInvocation", "Stop", "PostToolUse"}
    assert w["PreInvocation"][0]["command"].endswith("tools/hooks/casebook_hook.py prompt antigravity")
    assert w["PreInvocation"][0]["timeout"] == 5                                 # 초
    assert w["Stop"][0]["command"].endswith("casebook_hook.py stop antigravity")
    assert w["PostToolUse"] == [{"matcher": "run_command", "hooks": [
        {"type": "command", "command": w["PostToolUse"][0]["hooks"][0]["command"], "timeout": 5}]}]
    assert w["PostToolUse"][0]["hooks"][0]["command"].endswith("casebook_hook.py post-commit antigravity")

    s = json.loads(gs.read_text())
    assert s["ui"] == {"theme": "Default"}
    hooks = s["hooks"]
    assert set(hooks) == {"SessionStart", "BeforeAgent", "AfterTool", "PreCompress", "SessionEnd"}
    assert hooks["BeforeAgent"][0] == MEM and len(hooks["BeforeAgent"]) == 2
    mine = hooks["BeforeAgent"][1]["hooks"][0]
    assert mine["command"].endswith("casebook_hook.py prompt gemini-cli") and mine["timeout"] == 5000   # 밀리초
    assert hooks["AfterTool"][1]["matcher"] == "run_shell_command"
    assert hooks["SessionEnd"][0]["hooks"][0]["command"].endswith("checkpoint session-end gemini-cli")
    assert all(len(v) == (2 if k in ("BeforeAgent", "AfterTool") else 1) for k, v in hooks.items())
    assert len(list(tmp_path.glob("settings.json.bak-*"))) >= 1
    assert len(list((tmp_path / "config").glob("hooks.json.bak-*"))) >= 1


def test_설치기는_고른_쪽만_건드리고_못_읽는_파일은_그대로_둔다(tmp_path):
    _install(tmp_path, "antigravity")
    assert (tmp_path / "config" / "hooks.json").is_file() and not (tmp_path / "settings.json").exists()
    bad = "{ // comment\n}"
    (tmp_path / "settings.json").write_text(bad)
    p = _install(tmp_path, "gemini-cli", ok=False)
    assert "JSON" in p.stderr and (tmp_path / "settings.json").read_text() == bad
    _install(tmp_path, "codex", ok=False)
