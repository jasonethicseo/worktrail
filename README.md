# Worktrail

Keep the work **you do with AI.**

Worktrail is a Python MCP server that keeps a record of your work with Claude Code or Codex. The agent writes it as it works, in threads grouped by topic. Original wording, evidence and the agent’s own reading stay separate, so a new session or another agent can find what it needs and check the source.

The agent does the recording, so it can miss things. To use the record from another agent, connect it to the same record store.

[Sample workspace](https://casebook-api.syncflo.cloud/demo/en/workspace.html#/threads) · [Try without hooks](#isolated-trial) · [Install](#install) · [Docs in Korean](https://casebook-api.syncflo.cloud/demo/intro/docs/) · [한국어](https://github.com/jasonethicseo/worktrail/blob/master/README.ko.md)

## What stays in a thread

A thread follows one question or change across sessions. It keeps the context around the code.

- **Focus** describes the goal and what would count as done.
- **Decisions and constraints** record a choice or rule, the reason and who the agent says made the call. A later decision can replace an earlier one. You can still read both.
- **Evidence** keeps the text Worktrail receives, such as test output, errors and diffs. An agent’s copy can differ from the original.
- **Notes and next steps** capture what the agent observed and concluded, what’s open and whose turn it is to act.

Every thread needs a topic. Each next step needs an owner. In the local window you can see where things stand, what comes next and why.

## Four ways to use the record

| Example | Ask your agent |
| --- | --- |
| [Pick up](https://casebook-api.syncflo.cloud/demo/en/workspace.html#/threads/6) | “Where did we leave the negative stock issue last week? What’s next, and whose turn is it?” |
| [Past findings](https://casebook-api.syncflo.cloud/demo/en/workspace.html#/threads/4) | “Why did cancellations fail? Show me the timeouts and how we ruled out our network.” |
| [Recheck](https://casebook-api.syncflo.cloud/demo/en/workspace.html#/threads/14) | “Those tests passed, but did we reject invalid input? Compare the saved output before the fix with the retest.” |
| [Decisions](https://casebook-api.syncflo.cloud/demo/en/workspace.html#/find/Postpone) | “Did I agree to leave out Postpone? Who made that call, why, and did it change later?” |

The first two examples come from a fictional shop. The last two are reconstructions. Rechecking compares saved results without running tests again.

The agent can use `find` with words in the record. It doesn’t search topic names or match by meaning. Use `resume` for the current state, `trail` for the sequence of events and `inspect` for a full entry and any linked sources. An agent can misread a message. If approval is missing, check before drawing a conclusion.

## Access

| Where | How to use the same record |
| --- | --- |
| Claude Code and Codex CLI on one computer | The defaults use the same local database for the same OS user. If you change settings, match the storage mode, database and account. |
| Claude Code | With the session start hook, a linked folder shows the current thread title and next step. The plugin includes hooks that save your prompts and answers to multiple-choice questions. |
| Codex CLI | Ask for open threads at the start of a session. The two uv commands install no hooks. The source setup offers a prompt hook. |
| Several computers or claude.ai | Connect to the hosted server with the same account. Use the token-free MCP address and sign in with OAuth in the claude.ai connector. |

An enabled prompt hook saves your original words when capture succeeds. Without it, an agent can paste your words. You can ask it to record something important. Try sample data first and check your hooks and storage settings.

Use macOS, Linux or WSL for the commands below. The [sign-up page](https://casebook-api.syncflo.cloud/join) offers native Windows instructions for local and hosted storage. We haven’t verified the full Windows installation.

## Examples from my work

### 62 days later

**“Why didn’t we use that idea?” “We did.”**

I remembered a forum comment from two months ago. I’d forgotten the name of the idea and that I’d already used it. Claude found the original comment and two decisions in Worktrail.

[**Read the story →**](https://casebook-api.syncflo.cloud/demo/en/handoff.html) · [Watch the 30-second video](https://casebook-api.syncflo.cloud/demo/en/worktrail-62-days-en.mp4)

[Engineering blog · I forgot I’d already built it (with a Python test)](https://casebook-api.syncflo.cloud/demo/en/blog/two-decisions.html)

### 133 tests passed

On a scheduling app, 133 tests passed and five were skipped. The checklist marked a safeguard as passed. The original requirement said to block decisions when the input fails validation. A reviewer compared the instructions saved in Worktrail with the acceptance criteria in Git and the test output, and tried a damaged copy of the input. Two actions still went through. A later check confirmed the fix blocked both.

[Compare the results before and after the fix →](https://casebook-api.syncflo.cloud/demo/en/workspace.html#/threads/14) The sample is a reconstruction.

### The missing button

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

This is an edited account of the maintainer’s work on a simulated scheduling problem. The [interactive replay](https://casebook-api.syncflo.cloud/demo/en/#decisions) shows both moments without exposing private project data.

</details>

[Search **Postpone** in the read-only workspace](https://casebook-api.syncflo.cloud/demo/en/workspace.html#/find/Postpone). Compare the earlier screen design, the agent’s finding and the later decision. Use **View evidence** to open the sample wording behind each record. The scheduling records are edited reconstructions.

## How often I went back

I built Worktrail for my own work. From Sep 4 to Dec 20, 2026 (KST), my account recorded **312 threads**. I went back to **78** of them at least a week after creation, including **33** after 30 days. Of 704 decisions recorded as mine, 92 explicitly replaced an earlier decision. These counts include agent calls. [How I counted](https://casebook-api.syncflo.cloud/demo/en/guide.html#usage) · [Handoff experiments and limits](https://casebook-api.syncflo.cloud/demo/en/guide.html#measure)

## Isolated trial

Try the real MCP server without configuring a coding agent. Review [the script](https://github.com/jasonethicseo/worktrail/blob/master/tools/try_worktrail.py) and dependencies first. Use a new folder on macOS, Linux or WSL with Git and Python 3.11+. Cloning and installing require network access.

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

[Inspect a sample answer](https://casebook-api.syncflo.cloud/demo/en/#retry) · [Browse the sample workspace](https://casebook-api.syncflo.cloud/demo/en/workspace.html#/threads) · [Korean demo](https://casebook-api.syncflo.cloud/demo/)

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

Open a new session and [try the prompts](#try-two-sessions). With fresh defaults, records stay on your machine and you don't need an account. This registers the MCP server only. For prompt hooks or the local window, use the source install below. To update, run `uv tool upgrade worktrail`.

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

To keep original prompts, review [the Codex hook installer](https://github.com/jasonethicseo/worktrail/blob/master/tools/hooks/install_codex_hooks.sh), run `sh tools/hooks/install_codex_hooks.sh` and approve the hook in Codex.

**Claude Code from source**

```bash
claude mcp add casebook -s user -- "$PWD/.venv/bin/python" -m casebook.adapters.mcp_proxy
```

The seven hooks cover session start, compaction, checkpoints, commits, choice replies and original prompts. Review [the Claude Code hook installer](https://github.com/jasonethicseo/worktrail/blob/master/tools/hooks/install_claude_hooks.sh) before optionally running `sh tools/hooks/install_claude_hooks.sh`.

**Open the local window**

```bash
.venv/bin/python -m casebook.adapters.ui_server
```

### Install line

[Request hosted access](https://casebook-api.syncflo.cloud/join) with Google sign-in. Read the data notice for storage, access and deletion details before running the provided installer. Choose local or hosted storage on the sign-up page. Keep the download URL private. For a hosted installation, sign in with `~/.casebook/client/bin/casebook-login` if prompted.

### Disconnect a test installation

Close active sessions. Use only the command matching the registration you created and confirm its scope first.

- Codex CLI · `codex mcp remove casebook`
- Claude Code plugin (user scope) · `claude plugin uninstall worktrail@worktrail`
- Claude Code from source (user scope) · `claude mcp remove casebook -s user`

For separately installed hooks, back up the settings and remove only the entries pointing to this checkout’s `tools/hooks/casebook_hook.py` in `~/.codex/hooks.json` or `~/.claude/settings.json`. Restart the client and verify. [Pause capture and clean up test data](https://casebook-api.syncflo.cloud/demo/en/guide.html#remove).

[GitHub Issues](https://github.com/jasonethicseo/worktrail/issues) · Please leave private prompts, code, and logs out of public issues.

## Layout

- `casebook/core` contains threads, turns, evidence, decisions and the first-line rules.
- `casebook/adapters` contains `mcp_server` (stdio and HTTP), `mcp_proxy` (thin client), `http_api`, `ui_server` (the window), `device_login`, `client_dist` (what the install line delivers).
- `web/worktrail` holds the screen and `web/join` the sign-up page.
- `tools/hooks` holds the hooks. `tools/demo_*` builds the demo records.
- Run `tests` with `.venv/bin/python -m pytest -q`.

## License

[Functional Source License 1.1, Apache 2.0 Future License](https://github.com/jasonethicseo/worktrail/blob/master/LICENSE) (FSL-1.1-ALv2). Worktrail is source-available. Review the license for the restriction on competing uses and the change to Apache 2.0 two years after each version is released.

[![jasonethicseo/worktrail MCP server](https://glama.ai/mcp/servers/jasonethicseo/worktrail/badges/score.svg)](https://glama.ai/mcp/servers/jasonethicseo/worktrail)

<!-- mcp-name: io.github.jasonethicseo/worktrail -->
