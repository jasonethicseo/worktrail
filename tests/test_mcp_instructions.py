"""호스트 안내문 상한 (2026-09-03). Claude Code 는 MCP 서버 instructions 를 2,048자(코드포인트)에서 자른다 —
case 442 Evidence #1170: 원문 2,774자 중 정확히 2,048자까지 전달, 뒤 726자(읽기 층 계약) 탈락.
한 번 측정한 값이지만 정확히 2^11 에서 잘렸다. "guarantees belong in code": 상한은 테스트가 지킨다."""
from casebook.adapters.mcp_server import INSTRUCTIONS

CLAUDE_CODE_INSTRUCTIONS_CAP = 2048


def test_안내문이_claude_code_상한_안이다():
    assert len(INSTRUCTIONS) <= CLAUDE_CODE_INSTRUCTIONS_CAP, len(INSTRUCTIONS)


def test_안내문에_핵심_규칙이_남아_있다():
    # 잘라내며 잃으면 안 되는 문장들 — 캡처 규칙 · 해석/증거 분리 · handoff 조건 · durable state 경계 · 읽기 층 한 줄
    for must in ("there is no turn", "not evidence", "handoff only when the engineer asks",
                 "what could overturn it", "scope where that holds", "retrieval, not conclusion",
                 # 훅 없는 호스트(Codex) 몫 (2026-10-30) — trial-5 에서 고쳐 쓰는 md 를 통째로 17번 넣어 원문 282KB 의 93%였다
                 "No session-start hook", "settled nothing", "only the new part"):
        assert must in INSTRUCTIONS, must


def test_기록은_프롬프트의_언어로_쓰라고_알리되_언어를_못박지_않는다():
    """안내가 전부 영어라 한국어로 말한 사용자의 기록이 영어로 남았다(스레드 787, 영어 프로젝트 지시문이 있는 새 저장소에서
    재현). 훅이 없는 호스트는 안내문만, 훅이 있는 호스트는 세션 시작 규칙도 받으므로 두 자리에 둔다. 문구는 재서 골랐다:
    "이 안내가 다른 언어를 써도" 나 "사용자의 언어" 라고 하면 영어로 요청한 기록이 한국어로 남는 회차가 생겼고, 두 언어의 짝을
    보이면 생기지 않았다. 짝은 예시다 — 특정 언어를 요구하지 않는다는 제약(C15250)은 그대로다."""
    from casebook.core.hookctx import RULES
    for text in (INSTRUCTIONS, RULES):
        flat = " ".join(text.split())
        assert "Match records to the prompt's language" in flat and "even in an English repo" in flat
        assert "English records" in flat and "Spanish records" in flat      # 하나만 남으면 그 언어를 요구하는 말이 된다
        assert "use another" not in flat and "their language" not in flat
    assert "quotes stay verbatim" in " ".join(INSTRUCTIONS.split())


def test_도구_설명에_다른_언어를_끌어들이는_말이_없다(tmp_path):
    """도구 설명에 섞인 한국어 낱말(미분류 · 바꿈 · 확장 122호)이 있으면 영어로 요청한 기록이 한국어로 남는 회차가 있었고,
    next 의 영어 예시('Decide X')는 한국어 기록의 next 를 영어로 끌었다. 규칙을 읽고 처음 쓰는 기록(open_thread · decide)이
    끝까지 새서 제목 규칙 옆에도 적었다(스레드 787). 서버가 실제로 내는 설명을 본다."""
    import asyncio
    import re

    import pytest

    pytest.importorskip("mcp")
    from casebook.adapters import mcp_server
    from casebook.core.db import SqliteDB
    from casebook.core.hookctx import RULES
    from casebook.core.worktrail import Worktrail
    cb = Worktrail(db=SqliteDB(str(tmp_path / "d.db")))
    cb.signup("t", "t@x.test", "pw")
    server = mcp_server.build_server(cb, cb.db.get_by("user", "email", "t@x.test")["id"])
    said = {t.name: t.description for t in asyncio.run(server.list_tools())}
    for text in (*said.values(), INSTRUCTIONS, RULES):
        assert not re.search("[가-힣]", text) and "Decide X" not in text, text[:80]
    titled = {name for name, d in said.items() if "FIRST LINE = TITLE" in d}
    assert titled >= {"open_thread", "close_thread", "declare", "note_turn", "decide", "constrain"}
    assert all("FIRST LINE = TITLE, in the prompt's language" in said[name] for name in titled)


def test_거절문은_쓰던_언어로_다시_쓰라고_말한다():
    """한국어로 쓴 next 가 영어 예시가 든 거절문에 막힌 뒤 영어로 바뀌었다(스레드 787)."""
    import pytest

    from casebook.core import headline
    from casebook.core.errors import InputError
    for refuse in (lambda: headline.check("가" * 61, "next"), lambda: headline.check_addressed("사용자가 정한다", "user")):
        with pytest.raises(InputError, match="in the language you were writing in"):
            refuse()
