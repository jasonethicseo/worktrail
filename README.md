# Worktrail

**“Why didn’t we use that idea?” “We did.”**

I remembered a forum comment from two months ago. I’d forgotten the name of the idea and that I’d already used it. Claude found the original comment and two decisions in Worktrail.

[**Read the story →**](https://casebook-api.syncflo.cloud/demo/en/handoff.html) · [Watch the 30-second video](https://casebook-api.syncflo.cloud/demo/en/worktrail-62-days-en.mp4)

[Engineering blog · I forgot I’d already built it (with a Python test)](https://casebook-api.syncflo.cloud/demo/en/blog/two-decisions.html)

Ask Claude Code or Codex to check Worktrail. This Python MCP server lets the agent find a thread by topic, trace a decision to its source, and tell you what’s still open.

[**Replay the missing button →**](https://casebook-api.syncflo.cloud/demo/en/) · [Search the evidence](https://casebook-api.syncflo.cloud/demo/en/workspace.html#/find/Postpone) · [Try without hooks](#isolated-trial) · [Install](#install) · [한국어](README.ko.md)

I built Worktrail for my own work. From Sep 4 to Dec 20, 2026 (KST), my account recorded **312 threads**. I went back to **78** of them at least a week after creation, including **33** after 30 days. Of 704 decisions recorded as mine, 92 explicitly replaced an earlier decision. These counts include agent calls. [How I counted](https://casebook-api.syncflo.cloud/demo/en/guide.html#usage) · [Handoff experiments and limits](https://casebook-api.syncflo.cloud/demo/en/guide.html#measure)

## The missing button

I built a scheduling app that could recommend postponing a campaign. The first screen had two buttons. **Confirm. Cancel.** No Postpone.

Three days after signing off on the design, I asked my agent to look up what I'd actually approved.

| What it found | Where it came from |
| --- | --- |
| I had approved the two-button flow. Changing the date belonged to a later review. | My decision in the design thread |
| The first recommendation could already be to postpone. There was no way to pick it. | The agent’s observation in a review thread |
| Had I agreed to live with that limitation? | No decision found at that point |

<details>
<summary><strong>What changed 29 minutes later?</strong></summary>

I decided to keep the feature freeze and document the limitation. The UI stayed exactly the same. The answer to “Did I approve that?” changed.

This is an edited account of the maintainer’s work on a simulated scheduling problem. The [interactive replay](https://casebook-api.syncflo.cloud/demo/en/) shows both moments without exposing private project data.

</details>

[Search **Postpone** in the read-only workspace](https://casebook-api.syncflo.cloud/demo/en/workspace.html#/find/Postpone). Compare the earlier screen design, the agent’s finding and the later decision. Use **View evidence** to open the sample wording behind each record. The scheduling records are edited reconstructions.

## Isolated trial

Try the real MCP server without configuring a coding agent. Review [the script](tools/try_worktrail.py) and dependencies first. Use a new folder on macOS, Linux or WSL with Git and Python 3.11+. Cloning and installing require network access.

```bash
git clone https://github.com/jasonethicseo/worktrail.git && cd worktrail &&
python3 -m venv .venv &&
.venv/bin/python -m pip install -e ".[mcp]" &&
.venv/bin/python tools/try_worktrail.py
```

One process saves a synthetic instruction and changes topics. A fresh process searches for delivery failures without a thread ID. Look for **PASS**, the logging decision, its exact source and the open retry policy. The script chooses the tools. It registers no server or hooks and calls no model. On normal exit it removes the temporary SQLite store. To clean up, leave the checkout and discard only the practice clone and its virtual environment.

[Inspect the same scenario online](https://casebook-api.syncflo.cloud/demo/en/workspace.html#/find/delivery%20failures) · [Guide to everyday prompts](https://casebook-api.syncflo.cloud/demo/en/guide.html#daily)

## Try two sessions

After [setup](#install), start in a scratch repository. Use a new session for the second prompt. Give it the same repository and no thread ID.

**1 · Record a decision**

```text
Record my decision to log failed deliveries.
Suggest a retry policy and record it as a proposal.
Leave retries undecided.
```

**2 · Ask what you decided**

```text
Check Worktrail. What did we decide about delivery failures?
Show me the source and what’s still open.
```

**Check the answer.** Logging failures was your decision. The retry policy should still be open. If the agent describes a specific retry interval as approved, ask it to show the approval.

[Inspect a sample answer](https://casebook-api.syncflo.cloud/demo/en/#retry) · [Browse a fictional team's workspace](https://casebook-api.syncflo.cloud/demo/en/#/threads) · [Korean demo](https://casebook-api.syncflo.cloud/demo/)

## What gets recorded

A thread follows one question across sessions. It keeps the goal, decisions and constraints, evidence, the agent's notes, open questions, and who acts next. A replacement decision can supersede the original while keeping it available for review.

| Ask your agent | What to inspect |
| --- | --- |
| “What were we working on?” | Search by topic with `find`, then load the thread with `resume`. |
| “Was that my call?” | Use `trail` and `inspect` to check the recorded decision maker, the source, and any later change. |
| “Did we verify it?” | Compare the agent's conclusion with the saved output or original words it cites. |

Worktrail relies on what gets recorded. An agent can miss a thread or misinterpret a message. A missing approval means you still need to check. Prompt hooks can save your words verbatim. Use sample data first, review the hooks, and check the storage mode before connecting a work project.

## Hosts

- **Claude Code** can show open threads at session start with hooks.
- **Codex CLI** can list the open threads when asked.
- **claude.ai** connects over OAuth to the hosted server.

Use macOS, Linux, or WSL for local setup. On native Windows, see the instructions after [requesting hosted access](https://casebook-api.syncflo.cloud/join).

## Install

The MCP server is registered as **`casebook`**, its original name. A fresh local setup uses SQLite and needs no Worktrail account. Existing configuration can point to a hosted server. Check `CASEBOOK_MODE`, `~/.casebook/mode`, and any configured remote URL before switching.

**Before connecting a work project**, review [storage, hook scope and removal](https://casebook-api.syncflo.cloud/demo/en/guide.html#remove). A scratch repo alone does not limit user-level hooks. Where enabled, the prompt hook can save prompts across projects. A fresh local installation defaults to `~/.casebook/casebook.db` and stages prompts under `~/.casebook/capture/spool`. Removing a registration leaves records in place.

### Claude Code plugin

Run one command at a time in Claude Code. You'll need Python 3.11+ or uv.

```text
/plugin marketplace add jasonethicseo/worktrail
/plugin install worktrail@worktrail
```

Open a new session and [try the prompts](#try-two-sessions). The plugin includes hooks. If you previously used the install line, installing the plugin cleans up the old registration and hooks. Enable auto-update if you want future releases automatically.

### Codex CLI

You'll need [uv](https://docs.astral.sh/uv/). Run both lines in a terminal.

```bash
uv tool install worktrail
codex mcp add casebook -- "$(uv tool dir --bin)/worktrail"
```

Open a new session and [try the prompts](#try-two-sessions). Records stay on your machine and you don't need an account. This registers the MCP server only. For prompt hooks or the local window, use the source install below. To update, run `uv tool upgrade worktrail`.

For another MCP client, install the same package and set its command to the full path printed by `echo "$(uv tool dir --bin)/worktrail"`.

### From source (hooks and the local window)

For a fresh local install with Git and Python 3.11+, run the following in a terminal. If you already use hosted Worktrail, check the storage settings above first.

```bash
git clone https://github.com/jasonethicseo/worktrail.git && cd worktrail
python3 -m venv .venv && .venv/bin/pip install -e ".[mcp]"
```

**Codex CLI**

```bash
codex mcp add casebook -- "$PWD/.venv/bin/python" -m casebook.adapters.mcp_proxy
```

To keep original prompts, review [the Codex hook installer](tools/hooks/install_codex_hooks.sh), run `sh tools/hooks/install_codex_hooks.sh` and approve the hook in Codex.

**Claude Code from source**

```bash
claude mcp add casebook -s user -- "$PWD/.venv/bin/python" -m casebook.adapters.mcp_proxy
```

Review [the Claude Code hook installer](tools/hooks/install_claude_hooks.sh) before optionally running `sh tools/hooks/install_claude_hooks.sh`.

**Open the local window**

```bash
.venv/bin/python -m casebook.adapters.ui_server
```

### Disconnect a test installation

Close active sessions. Use only the command matching the registration you created and confirm its scope first.

- Codex CLI · `codex mcp remove casebook`
- Claude Code plugin (user scope) · `claude plugin uninstall worktrail@worktrail`
- Claude Code from source (user scope) · `claude mcp remove casebook -s user`

For separately installed hooks, back up the settings and remove only the entries pointing to this checkout’s `tools/hooks/casebook_hook.py` in `~/.codex/hooks.json` or `~/.claude/settings.json`. Restart the client and verify. [Pause capture and clean up test data](https://casebook-api.syncflo.cloud/demo/en/guide.html#remove).

### Install line

[Request hosted access](https://casebook-api.syncflo.cloud/join) with Google sign-in. Read the data notice for storage, access and deletion details before running the provided installer. Choose where to keep the records during setup.

[GitHub Issues](https://github.com/jasonethicseo/worktrail/issues) · Please leave private prompts, code, and logs out of public issues.

## Layout

- `casebook/core` — the record: threads, turns, evidence, decisions, the first-line rules.
- `casebook/adapters` — the doors: `mcp_server` (stdio and HTTP), `mcp_proxy` (thin client), `http_api`, `ui_server` (the window), `device_login`, `client_dist` (what the install line delivers).
- `web/worktrail` — the screen. `web/join` — the sign-up page.
- `tools/hooks` — Claude Code and git hooks. `tools/demo_*` — the demo's fictional records.
- `tests` — run with `.venv/bin/python -m pytest -q`.

## License

[Functional Source License 1.1, Apache 2.0 Future License](LICENSE) (FSL-1.1-ALv2). Worktrail is source-available. Review the license for the restriction on competing uses and the change to Apache 2.0 two years after each version is released.

[![jasonethicseo/worktrail MCP server](https://glama.ai/mcp/servers/jasonethicseo/worktrail/badges/score.svg)](https://glama.ai/mcp/servers/jasonethicseo/worktrail)

<!-- mcp-name: io.github.jasonethicseo/worktrail -->
