"""Reproduce the delivery-failures exercise with two local MCP processes.

Run from a source checkout with the [mcp] extra. Uses synthetic input, no model,
no hooks and no agent registration. Each run creates a fresh temporary store.
"""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


INSTRUCTION = ("Record my decision to log failed deliveries. Suggest a retry policy "
               "and record it as a proposal. Leave retries undecided.")


def check(ok: bool, message: str) -> None:
    if not ok:
        raise RuntimeError(message)


async def call(session, tool, **params):
    response = await session.call_tool(tool, params)
    text = response.content[0].text
    check(not response.is_error and not text.startswith("casebook error:"), f"{tool}: {text}")
    return text


async def write(session, home):
    opened = await call(session, "open_thread", topic="Messaging", worktree=home,
                        focus="Review delivery failures")
    cid = json.loads(opened)["case_id"]
    saved = await call(session, "add_utterance", text=INSTRUCTION)
    match = re.search(r"Utterance (\S+) stored", saved)
    check(match is not None, "Could not save the sample instruction")
    refs = [match.group(1)]
    await call(session, "decide", case_id=cid, authority="user", source_refs=refs,
               statement="Log delivery failures", next="Suggest a retry policy", owner="codex")
    await call(session, "note_turn", case_id=cid, observed=INSTRUCTION, observed_from="user",
               source_refs=refs, kind="thought",
               conclusion="Proposal for delivery failures: retry once after a minute",
               next="Decide whether to retry at all", owner="user")
    await call(session, "declare", case_id=cid, kind="open", statement="Retry policy is undecided")
    # Leave the workspace on another topic. Reading the last thread alone would fail.
    await call(session, "open_thread", topic="Formatting", new_topic=True, worktree=home,
               focus="Format timestamps in UTC")
    print("1. Saved a decision, a proposal and an open question. Switched to another topic.")


async def read(session, home):
    result = json.loads(await call(session, "find", query="delivery failures"))
    matches = {hit["case_id"] for hit in result["records"]}
    check(len(matches) == 1, "Expected one matching thread")
    cid = matches.pop()
    state = json.loads(await call(session, "resume", case_id=cid, worktree=home))
    trail = json.loads(await call(session, "trail", case_id=cid))
    decisions = state["decisions"]
    check(len(decisions) == 1, "Expected one decision")
    decision = decisions[0]
    check(decision["authority"] == "user" and decision["statement"] == "Log delivery failures",
          "User decision missing or changed")
    source = json.loads(await call(session, "inspect", ref=f"D{decision['decision_id']}"))
    check(source["sources"][0]["content"] == INSTRUCTION, "Original wording changed")
    entry = next(e for e in trail["events"] if e["kind"] == "note")
    note = json.loads(await call(session, "inspect", ref=entry["ref"]))
    check(note["interpretation"] and "retry once after a minute" in note["conclusion"],
          "Expected an agent note for the retry proposal")
    check(state["open"]["statement"] == "Retry policy is undecided"
          and state["next"]["owner"] == "user", "Unexpected retry approval or owner")
    print("2. Found the thread by topic in a fresh process.")
    print("   User decision:", decision["statement"])
    print("   Source:", source["sources"][0]["content"])
    print("   Agent note:", note["conclusion"])
    print("   Open:", state["open"]["statement"], "| Next:", state["next"]["owner"])


async def main():
    root = Path(__file__).resolve().parents[1]
    check((root / "casebook/adapters/mcp_proxy.py").is_file(), "Use the Worktrail checkout")
    with TemporaryDirectory(prefix="worktrail-practice-") as home:
        db = Path(home) / "practice.db"
        server = StdioServerParameters(
            command=sys.executable, args=["-B", "-m", "casebook.adapters.mcp_proxy"], cwd=home,
            env={"HOME": home, "CASEBOOK_MODE": "local", "CASEBOOK_DB": str(db),
                 "CASEBOOK_CAPTURE_DIR": str(Path(home) / "capture"),
                 "CASEBOOK_MCP_EMAIL": "sample@local", "PYTHONPATH": str(root),
                 "PATH": os.environ["PATH"], "GIT_CEILING_DIRECTORIES": home},
        )
        for step in (write, read):
            async with stdio_client(server) as streams, ClientSession(*streams) as session:
                await session.initialize()
                await step(session, home)
            check(db.is_file(), "Temporary database missing")
    check(not db.exists(), "Temporary database still exists")
    print("PASS · Temporary store removed. No client settings changed.")


if __name__ == "__main__":
    asyncio.run(main())
