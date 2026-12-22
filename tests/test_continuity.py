"""확장 16호 — durable continuity. 보장할 것:
(1) decide/constrain 의 scope 기본은 thread 이고 repo scope 는 스레드가 아닌 케이스에서는 거부된다
(2) repo scope 항목은 같은 저장소의 다른 스레드 resume 에 repo_state 로 보이고, 다른 저장소에는 안 보인다
(3) 같은 저장소에서는 scope 와 관계없이 다른 스레드의 기록을 대체할 수 있다
(4) thread 와 repo 가 충돌해도 둘 다 그대로 보인다 — 우선순위를 정해 주지 않는다
(5) open · next 선언이 resume 에 provenance 와 함께 실린다
(6) anchor 는 live git 이고, 다른 저장소의 worktree 를 주면 mismatch 로 표시된다
(7) evidence_refs 는 결정·배제가 가리키는 evidence 만."""
from __future__ import annotations

import subprocess

import pytest

from casebook.adapters.mcp_server import Tools
from casebook.core import handoff, hookctx
from casebook.core.errors import InputError, NotFoundError
from tests.conftest import PLACEHOLDER_INPUT
from tests.drive import USER, CASE
from tests.test_threads import _git_repo


def test_scope_기본은_thread_이고_repo_는_스레드에서만(app, tmp_path):
    d = app.decide(USER, CASE, "x")
    assert d["scope"] == "thread"
    with pytest.raises(InputError, match="scope=repo needs a thread"):
        app.constrain(USER, CASE, "y", scope="repo")
    with pytest.raises(InputError, match="scope must be"):
        app.decide(USER, CASE, "z", scope="global")
    wt = _git_repo(tmp_path / "w")
    t = app.open_thread(USER, "t", wt)["case_id"]
    assert app.constrain(USER, t, "y", scope="repo")["scope"] == "repo"


def test_repo_scope_는_저장소의_모든_스레드에_보인다(app, tmp_path):
    a = _git_repo(tmp_path / "a"); other = _git_repo(tmp_path / "o", remote="git@github.com:acme/other.git")
    t1 = app.open_thread(USER, "first", a)["case_id"]
    t2 = app.open_thread(USER, "second", a)["case_id"]
    t3 = app.open_thread(USER, "elsewhere", other)["case_id"]
    c = app.constrain(USER, t1, "public API keeps offset pagination", authority="user", scope="repo")["constraint_id"]
    app.decide(USER, t1, "this screen uses cursor pagination", scope="thread")
    r2 = app.resume(USER, t2)
    assert [x["constraint_id"] for x in r2["repo_state"]["constraints"]] == [c]
    assert r2["repo_state"]["constraints"][0]["case_id"] == t1 and r2["repo_state"]["threads"] == sorted({t1, t2})
    assert r2["constraints"] == [] and r2["decisions"] == []                    # thread scope 는 t1 의 것
    r1 = app.resume(USER, t1)
    assert [x["statement"] for x in r1["decisions"]] == ["this screen uses cursor pagination"]
    assert [x["constraint_id"] for x in r1["repo_state"]["constraints"]] == [c] and r1["constraints"] == []
    assert app.resume(USER, t3)["repo_state"]["constraints"] == []
    assert "repo_state" not in app.resume(USER, CASE)                            # 스레드가 아닌 케이스


def test_repo_scope_의_supersede_는_스레드를_넘는다(app, tmp_path):
    a = _git_repo(tmp_path / "a")
    t1 = app.open_thread(USER, "first", a)["case_id"]
    t2 = app.open_thread(USER, "second", a)["case_id"]
    c1 = app.constrain(USER, t1, "no schema migrations", scope="repo")["constraint_id"]
    c2 = app.constrain(USER, t2, "schema migrations must be backwards compatible", scope="repo", supersedes=c1)["constraint_id"]
    assert [x["constraint_id"] for x in app.resume(USER, t1)["repo_state"]["constraints"]] == [c2]
    d1 = app.decide(USER, t1, "thread-local choice")["decision_id"]
    d2 = app.decide(USER, t2, "override from elsewhere", supersedes=d1)["decision_id"]
    assert app.resume(USER, t1)["decisions"] == []
    assert [d["decision_id"] for d in app.resume(USER, t2)["decisions"]] == [d2]


@pytest.mark.parametrize("method,prefix,key,extra", [
    ("decide", "D", "decisions", ()), ("constrain", "C", "constraints", ()), ("define", "T", "terms", ("meaning",)),
])
def test_cross_thread_replacement(app, tmp_path, method, prefix, key, extra):
    wt = _git_repo(tmp_path / "w")
    a, b, c = [app.open_thread(USER, title, wt)["case_id"] for title in ("first", "second", "third")]
    tools = Tools(app, USER)
    app.declare(USER, a, "open", "pending")
    app.declare(USER, a, "next", "continue", owner="user")
    app.decide(USER, a, "keep this")
    before = app.resume(USER, a)
    write = getattr(app, method)
    ident = key[:-1] + "_id"
    old = write(USER, a, "old pagination" + ("" if extra else "\n\nbody"), *extra)[ident]
    opts = {"next": "verify", "owner": "user"} if method == "decide" else {}
    msg = getattr(tools, method)(b, "new pagination", *extra, supersedes=old, **opts)
    assert f"case {a}" in msg and "old pagination" in msg and "body" not in msg
    new = app.resume(USER, b)[key][0][ident]
    r = tools.resume(a, worktree=wt)
    assert r["replaced_elsewhere"] == [{"old_ref": f"{prefix}{old}", "old_title": "old pagination",
                                        "new_ref": f"{prefix}{new}", "new_title": "new pagination", "case_id": b}]
    for field in ("decisions", "constraints", "terms", "focus", "open", "next"):
        assert r[field] == before[field]
    assert "replaced_elsewhere" not in app.resume(USER, a, "fresh")
    assert "replaced_elsewhere" not in app.resume(USER, b)
    assert tools.inspect(ref=f"{prefix}{old}")["superseded_by"]["ref"] == f"{prefix}{new}"
    assert tools.inspect(ref=f"{prefix}{new}")["status"] == "in force"
    if method == "decide":
        hits = {x["ref"]: x for x in tools.find("pagination")["records"]}
        assert hits[f"D{old}"]["superseded_by"] == f"D{new}"
        assert "old pagination" not in handoff.build(app.db, USER, a, "first", app.resume(USER, a), "en")
        assert "new pagination" in handoff.build(app.db, USER, b, "second", app.resume(USER, b), "en")
        assert not hits[f"D{new}"].get("superseded_by")
        assert hookctx._thread_block(app, USER, a, wt)[1]["decisions"] == before["decisions"]
        assert hookctx._thread_block(app, USER, b, wt)[1]["decisions"][0]["decision_id"] == new
    last = write(USER, c, "final pagination", *extra, scope="repo", supersedes=new)[ident]
    assert "replaced_elsewhere" not in app.resume(USER, b)
    for cid in (a, b, c):
        state = app.resume(USER, cid)
        assert state[key] == (before[key] if cid == a else [])
        assert [x[ident] for x in state["repo_state"][key]] == [last]
    if method == "decide":
        app.switch_thread(USER, a, wt)
        ctx = hookctx.session_start(app, USER, wt)["hookSpecificOutput"]["additionalContext"]
        assert "final pagination" in ctx and "old pagination" not in ctx and "new pagination" not in ctx


@pytest.mark.parametrize("path, pointed", [
    ("bC", None),       # 저장소 공통으로 끝나면 repo_state 에 보인다
    ("bc", "c"),        # 중간 b 가 아니라 마지막 c 를 가리킨다
    ("ba", None),       # 되돌아왔으면 이 스레드의 decisions 에 보인다
    ("Bc", "c"),        # 저장소 공통을 거쳐 다른 스레드로 갔다
])
def test_replaced_elsewhere_는_사슬의_마지막을_가리킨다(app, tmp_path, path, pointed):
    """소문자는 thread scope, 대문자는 repo scope."""
    wt = _git_repo(tmp_path / "w")
    ids = {k: app.open_thread(USER, k, wt)["case_id"] for k in "abc"}
    old = last = app.decide(USER, ids["a"], "step 0")["decision_id"]
    for i, k in enumerate(path, 1):
        last = app.decide(USER, ids[k.lower()], f"step {i}", supersedes=last,
                          scope="repo" if k.isupper() else "thread")["decision_id"]
    r = app.resume(USER, ids["a"])
    want = pointed and [{"old_ref": f"D{old}", "old_title": "step 0", "new_ref": f"D{last}",
                         "new_title": "step 2", "case_id": ids[pointed]}]
    assert r.get("replaced_elsewhere") == want


def test_repo_to_thread_replacement(app, tmp_path):
    wt = _git_repo(tmp_path / "w")
    a, b = [app.open_thread(USER, title, wt)["case_id"] for title in ("first", "second")]
    old = app.decide(USER, a, "shared", scope="repo")["decision_id"]
    app.decide(USER, b, "local", supersedes=old)
    r = app.resume(USER, a)
    assert not r["repo_state"]["decisions"]
    assert r["replaced_elsewhere"][0]["new_title"] == "local"


def test_invalid_supersedes_is_private_and_atomic(app, tmp_path):
    wt = _git_repo(tmp_path / "w")
    other = _git_repo(tmp_path / "o", remote="git@github.com:acme/other.git")
    a = app.open_thread(USER, "first", wt)["case_id"]
    b = app.open_thread(USER, "second", other)["case_id"]
    uid = app.db.add("user", {"name": "other", "email": "other@example.test", "password": "x"})["id"]
    c = app.open_thread(uid, "private", wt)["case_id"]
    targets = [999999, app.decide(uid, c, "secret")["decision_id"], app.decide(USER, b, "other")["decision_id"],
               app.constrain(USER, a, "wrong kind")["constraint_id"]]
    before = app.db.query("ledger")
    errors = []
    for target in targets:
        with pytest.raises(NotFoundError) as exc:
            app.decide(USER, a, "invalid", supersedes=target)
        errors.append(str(exc.value))
        assert app.db.query("ledger") == before
    assert errors[0] == errors[1]
    assert all("Check the ID" in e and "without supersedes" in e for e in errors)


def test_충돌은_그대로_보인다(app, tmp_path):
    a = _git_repo(tmp_path / "a")
    t1 = app.open_thread(USER, "first", a)["case_id"]
    t2 = app.open_thread(USER, "second", a)["case_id"]
    app.decide(USER, t1, "offset pagination everywhere", scope="repo")
    app.decide(USER, t2, "cursor pagination on this screen", scope="thread")
    r = app.resume(USER, t2)
    assert [x["statement"] for x in r["decisions"]] == ["cursor pagination on this screen"]
    assert [x["statement"] for x in r["repo_state"]["decisions"]] == ["offset pagination everywhere"]


def test_open_next_선언이_resume_에_실린다(app, tmp_path):
    wt = _git_repo(tmp_path / "w")
    t = app.open_thread(USER, "goal", wt, authority="user")["case_id"]
    r = app.resume(USER, t)
    assert r["focus"]["statement"] == "goal" and r["focus"]["authority"] == "user" and r["open"] is None and r["next"] is None
    app.declare(USER, t, "open", "does the CSP block the font?")
    n1 = app.declare(USER, t, "next", "1. run the smoke test", owner="user")["declaration_id"]
    n2 = app.declare(USER, t, "next", "1. fix the CSP  2. rerun", owner="user")["declaration_id"]
    r = app.resume(USER, t)
    assert r["open"]["statement"] == "does the CSP block the font?"
    assert r["next"] == {"id": n2, "statement": "1. fix the CSP  2. rerun", "authority": "agent",
                         "declared_at": r["next"]["declared_at"], "supersedes": n1, "owner": "user"}   # owner: 확장 31호(36호에서 필수)


def test_anchor_는_live_git(app, tmp_path):
    wt = _git_repo(tmp_path / "w")
    subprocess.run(["git", "-C", wt, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "init"], check=True)
    t = app.open_thread(USER, "goal", wt)["case_id"]
    a = app.resume(USER, t, worktree=wt)["anchor"]
    assert a["branch"] == "main" and len(a["head"]) == 12 and a["dirty"] == 0 and a["repo"] == "github.com/acme/widgets"
    (tmp_path / "w" / "x.txt").write_text("hi")
    a = app.resume(USER, t, worktree=wt)["anchor"]
    assert a["dirty"] == 1 and a["dirty_files"] == ["x.txt"]
    other = _git_repo(tmp_path / "o", remote="git@github.com:acme/other.git")
    a = app.resume(USER, t, worktree=other)["anchor"]
    assert "mismatch" in a and "acme/other" in a["mismatch"]
    assert app.resume(USER, t)["anchor"] == {"commits": [], "last_checkpoint": None}   # worktree 없이는 과거 관찰만(17호)


def test_evidence_refs_는_결정과_배제가_가리키는_것만(app, tmp_path):
    wt = _git_repo(tmp_path / "w")
    t = app.open_thread(USER, "goal", wt)["case_id"]
    app.submit_turn(USER, t, PLACEHOLDER_INPUT, action_key="a"); app.run_workers()
    e1 = app.db.add("evidence", {"case_id": t, "kind": "user_paste", "content": "ERR 1", "source": {"via": "test"}})["id"]
    e2 = app.db.add("evidence", {"case_id": t, "kind": "user_paste", "content": "ERR 2", "source": {"via": "test"}})["id"]
    app.decide(USER, t, "d", evidence_ids=[e2])
    r = app.resume(USER, t)
    assert r["evidence_refs"] == [e2] and r["evidence_count"] == 3 and e1 not in r["evidence_refs"]
