#!/bin/sh
# casebook — Gemini 계열 훅 설치. 둘은 훅 파일도 모양도 다르다(2026-11-24 실측·공식 문서).
#   sh tools/hooks/install_gemini_hooks.sh               # 둘 다
#   sh tools/hooks/install_gemini_hooks.sh antigravity   # Antigravity 만 — Gemini 앱의 agy, Antigravity 앱, agy CLI
#   sh tools/hooks/install_gemini_hooks.sh gemini-cli    # Gemini CLI 만
#
# Antigravity → ~/.gemini/config/hooks.json 에 이름 붙은 묶음 "worktrail" 하나 (ANTIGRAVITY_HOOKS 로 바꾼다)
#   SessionStart              열린 스레드를 보여 준다(injectSteps)
#   PreInvocation             사람이 친 원문을 맥에 남기고 source_ref 를 알린다 — 한 턴에 한 번(네트워크 없음, 상한 5초)
#   Stop                      그 턴을 닫는다(같은 말을 연달아 쳐도 둘째가 남는다)
#   PostToolUse(run_command)  HEAD 가 움직였으면 커밋을 붙인다(떼어 돌린다 — 명령을 막지 않는다)
#   Antigravity 는 ~/.gemini/settings.json 의 훅을 읽지 않는다. 훅 파일은 켤 때 읽으므로 앱·CLI 를 다시 켜야 걸린다.
# Gemini CLI → ~/.gemini/settings.json 의 hooks (GEMINI_SETTINGS 로 바꾼다). Claude Code 와 같은 뜻의 다섯:
#   SessionStart · BeforeAgent(원문) · AfterTool(run_shell_command, 떼어 돌린다) · PreCompress · SessionEnd(체크포인트)
# 기존 파일은 병합한다(덮어쓰지 않는다 — 다른 도구의 훅은 그대로 둔다). 고치기 전에 백업을 남긴다.
# 같은 훅이 이미 있으면 갈아 끼운다 — 여러 번 돌려도 안전하다.
set -e

CASEBOOK="${CASEBOOK_ROOT:-$(cd "$(dirname "$0")/../.." && pwd)}"
PY="$CASEBOOK/.venv/bin/python"
[ -x "$PY" ] || { echo "no venv at $PY" >&2; exit 1; }

WHICH="${1:-all}"
case "$WHICH" in
  all|antigravity|gemini-cli) ;;
  *) echo "usage: sh $0 [antigravity|gemini-cli]" >&2; exit 2 ;;
esac
AG="${ANTIGRAVITY_HOOKS:-$HOME/.gemini/config/hooks.json}"
GS="${GEMINI_SETTINGS:-$HOME/.gemini/settings.json}"

"$PY" - "$WHICH" "$AG" "$GS" "$CASEBOOK" <<'PYEOF'
import json, pathlib, shutil, sys, time

which, ag, gs, casebook = sys.argv[1], pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3]), sys.argv[4]
hook = f"{casebook}/.venv/bin/python {casebook}/tools/hooks/casebook_hook.py"
NAME = "worktrail"


def load(target):
    if not (target.is_file() and target.read_text().strip()):
        return {}
    try:
        data = json.loads(target.read_text())
    except json.JSONDecodeError as e:
        raise SystemExit(f"{target} 를 읽을 수 없다 (JSON 오류: {e}) — 고친 뒤 다시 실행한다.")
    if not isinstance(data, dict):
        raise SystemExit(f"{target} 의 맨 위가 객체가 아니다 — 고친 뒤 다시 실행한다.")
    backup = target.with_name(f"{target.name}.bak-{time.strftime('%Y%m%d-%H%M%S')}")
    shutil.copy2(target, backup)
    print(f"backup: {backup}")
    return data


def save(target, data):
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def mentions_me(node):
    """이 훅을 부르는 명령이 들어 있나 — Gemini CLI 의 이벤트 목록에서 옛 것을 걷어 낼 때 쓴다."""
    if isinstance(node, dict):
        return any(mentions_me(v) for v in node.values())
    if isinstance(node, list):
        return any(mentions_me(v) for v in node)
    return isinstance(node, str) and "casebook_hook.py" in node


def antigravity():
    # 문서와 orca 가 넣은 실제 파일의 모양: 도구 이벤트만 matcher+hooks, 나머지는 처리기 목록이 바로 온다. timeout 은 초.
    def one(arg, timeout):
        return {"type": "command", "command": f"{hook} {arg} antigravity", "timeout": timeout}
    data = load(ag)
    data[NAME] = {                                         # 다른 묶음(orca-status 등)은 건드리지 않는다
        "SessionStart": [one("session-start", 15)],
        "PreInvocation": [one("prompt", 5)],
        "Stop": [one("stop", 5)],
        "PostToolUse": [{"matcher": "run_command", "hooks": [one("post-commit", 5)]}],
    }
    save(ag, data)
    print(f"installed: {ag} — {NAME}: SessionStart PreInvocation Stop PostToolUse(run_command) (casebook @ {casebook})")


def gemini_cli():
    # timeout 은 밀리초(Gemini CLI 문서). matcher 가 없으면 그 이벤트 전부에 건다.
    spec = [("SessionStart", None, "session-start", 15000),
            ("BeforeAgent", None, "prompt", 5000),
            ("AfterTool", "run_shell_command", "post-commit", 5000),
            ("PreCompress", None, "checkpoint pre-compact", 15000),
            ("SessionEnd", None, "checkpoint session-end", 15000)]
    data = load(gs)
    hooks = data.setdefault("hooks", {})
    for ev, matcher, arg, timeout in spec:
        kept = [e for e in hooks.get(ev, []) if not mentions_me(e)]
        entry = {"hooks": [{"name": NAME, "type": "command", "command": f"{hook} {arg} gemini-cli", "timeout": timeout}]}
        if matcher:
            entry = {"matcher": matcher, **entry}
        hooks[ev] = kept + [entry]
    save(gs, data)
    print(f"installed: {gs} — hooks {len(spec)} (casebook @ {casebook})")


if which in ("all", "antigravity"):
    antigravity()
if which in ("all", "gemini-cli"):
    gemini_cli()
PYEOF
