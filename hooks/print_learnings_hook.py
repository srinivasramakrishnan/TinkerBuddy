#!/usr/bin/env python3
"""Antigravity lifecycle hook for the Personal 3D Print Learnings Loop.

Events handled:
- PreInvocation (invocationNum == 0):
  1. On a new 3D-print / CAD / electronics / slicing request, injects a compact
     digest of the most relevant personal learnings from config/print_learnings.md
     (debounced once per conversation per domain via scratch/.learnings_hook_state.json).
  2. When the user reports a print failure, fit problem, support issue, stringing,
     paint bleed, or explicit correction, reminds the agent to log the learning
     via log_learning.py and sharpen the relevant skill/rule after fixing it.
- Stop (terminationReason == "NO_TOOL_CALL", not continuationActive):
  If the user reported a print failure/correction in this turn AND
  config/print_learnings.md was not updated in the last 180 seconds, prompts the
  agent once to record the learning before finishing.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

DOMAIN_TAGS = {
    "concept": re.compile(
        r"\b(idea|ideat(e|ion)|brainstorm|concept|sketch|nanobanana|visualize|imagine|new toy|new project|"
        r"want to (make|build|print|create)|toddler toy|gift|party favor|prototype)\b",
        re.IGNORECASE,
    ),
    "electronics": re.compile(
        r"\b(pcb|esp32|nfc|pn532|speaker|audio|battery|lipo|usb-?c|enclosure|solder|wiring|sensor|led|switch)\b",
        re.IGNORECASE,
    ),
    "cad": re.compile(
        r"\b(openscad|blender|cad|stl|model|design|toy|thread|snap-?fit|tolerance|clearance|multi-?part|assembly|scale|base)\b",
        re.IGNORECASE,
    ),
    "slicing": re.compile(
        r"\b(3mf|slice|slicer|bambu|x2d|ams|plate|support|overhang|purge|prime tower|wipe tower|filament|ironing|layer height|print)\b",
        re.IGNORECASE,
    ),
}

FAILURE_FEEDBACK_RE = re.compile(
    r"\b(print failed|failed to print|didn'?t fit|does not fit|doesn'?t fit|too tight|too loose|"
    r"too big|too small|won'?t fit|not fitting|supports? (stuck|refuse|inside|won'?t come off|bad)|"
    r"stringing|bleed|bleeding|bent|nozzle blocker|collapsed|warped|warping|delaminated|"
    r"broke|broken|mistake|missed it|you missed|we forgot|forgot to|should have been|"
    r"why is there|why did you miss|reprint|log this learning|add (this )?learning)\b",
    re.IGNORECASE,
)

ENTRY_RE = re.compile(
    r"^###\s+(L-\d+)\s*\|\s*(.+?)\n(.*?)(?=^###\s+L-\d+\s*\||\Z)",
    re.MULTILINE | re.DOTALL,
)


def workspace_root(payload: dict) -> Path:
    # Always anchor on the repository root (two levels above .agents/hooks/),
    # independent of whether the hook runner sets cwd to .agents/ or repo root.
    return Path(__file__).resolve().parents[2]


def state_file_path(payload: dict) -> Path | None:
    art = payload.get("artifactDirectoryPath")
    if not art:
        return None
    p = Path(art) / "scratch" / ".print_learnings_hook_state.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def load_state(p: Path | None) -> dict:
    if not p or not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_state(p: Path | None, data: dict) -> None:
    if not p:
        return
    try:
        p.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass


def load_digest(learnings_path: Path, tags: set[str], limit: int = 6) -> list[str]:
    if not learnings_path.exists():
        return []
    text = learnings_path.read_text(encoding="utf-8", errors="ignore")
    scored = []
    for m in ENTRY_RE.finditer(text):
        lid, title, body = m.group(1), m.group(2).strip(), m.group(3)
        tm = re.search(r"^\-\s*\*\*Tags\*\*:\s*(.+)$", body, re.MULTILINE)
        rm = re.search(r"^\-\s*\*\*Prevention Rule\*\*:\s*(.+)$", body, re.MULTILINE)
        entry_tags = {
            t.strip(" `").lower()
            for t in (tm.group(1) if tm else "").split(",")
            if t.strip(" `")
        }
        overlap = len(tags.intersection(entry_tags))
        if overlap > 0 and rm:
            rule = rm.group(1).strip()
            if len(rule) > 150:
                rule = rule[:147] + "..."
            scored.append((overlap, int(lid.split("-")[1]), f"- {lid} ({title}): {rule}"))
    scored.sort(key=lambda x: (-x[0], -x[1]))
    return [x[2] for x in scored[:limit]]


def handle_pre_invocation(payload: dict) -> dict:
    # Fire only once at the start of a user turn (invocationNum == 0)
    if payload.get("invocationNum", 0) != 0:
        return {}

    user_input = (payload.get("lastUserInput") or "").strip()
    if not user_input:
        return {}

    conv_id = payload.get("conversationId", "default")
    st_path = state_file_path(payload)
    state = load_state(st_path)
    conv_state = state.setdefault(conv_id, {"injected_domains": [], "prompted_turns": []})

    matched_tags: set[str] = set()
    is_ideation = False
    for domain, rx in DOMAIN_TAGS.items():
        if rx.search(user_input):
            matched_tags.add(domain)
            if domain == "concept":
                is_ideation = True
                matched_tags.update({"dfm", "multi-part", "tolerances", "supports"})
            elif domain == "slicing":
                matched_tags.update({"x2d", "supports", "plate-layout", "multicolor"})
            elif domain == "cad":
                matched_tags.update({"tolerances", "multi-part", "visual-qa"})
            elif domain == "electronics":
                matched_tags.add("enclosure")

    is_failure = bool(FAILURE_FEEDBACK_RE.search(user_input))
    messages: list[str] = []

    if is_ideation and "ideation_gate" not in conv_state.get("injected_domains", []):
        messages.append(
            "[Ideation Blind-Spot & Improvement Gate] You are at the start of an idea → image → 3D model session. "
            "Follow `print-concept-designer`: before generating images or CAD, proactively flag what the user might "
            "have missed (real-world caliper fits, install/uninstall & charging/maintenance, toddler safety, "
            "support-free & zero-purge multi-part splits, bulk intent, and currently loaded X2D AMS + Aux spools) "
            "and suggest smarter design improvements upfront."
        )
        conv_state["injected_domains"] = sorted(
            set(conv_state.get("injected_domains", [])) | {"ideation_gate"}
        )

    if matched_tags:
        new_domains = sorted(matched_tags - set(conv_state.get("injected_domains", [])))
        if new_domains:
            learnings_path = workspace_root(payload) / "config" / "print_learnings.md"
            lines = load_digest(learnings_path, set(new_domains), limit=6)
            if lines:
                messages.append(
                    "[Print Learnings Digest — from config/print_learnings.md]\n"
                    + "\n".join(lines)
                    + "\n(Run `log_learning.py query --tags ...` for the full list.)"
                )
                conv_state["injected_domains"] = sorted(
                    set(conv_state.get("injected_domains", [])) | matched_tags
                )

    if is_failure:
        messages.append(
            "[Print Learnings Loop] The user appears to be reporting a print failure, fit issue, "
            "or correction. After diagnosing and fixing the issue, append a concise entry to "
            "`config/print_learnings.md` using `.agents/skills/print-learnings-loop/scripts/log_learning.py add ...` "
            "and sharpen the relevant skill or `.agents/rules/*.md` if this is a repeatable rule."
        )

    save_state(st_path, state)
    if not messages:
        return {}

    return {
        "injectSteps": [
            {"systemMessage": {"systemMessage": "\n\n".join(messages)}}
        ]
    }


def handle_stop(payload: dict) -> dict:
    if payload.get("continuationActive"):
        return {"decision": "allow"}
    if payload.get("terminationReason") != "NO_TOOL_CALL":
        return {"decision": "allow"}

    user_input = (payload.get("lastUserInput") or "").strip()
    if not user_input or not FAILURE_FEEDBACK_RE.search(user_input):
        return {"decision": "allow"}

    # Skip if this conversation is explicitly about building/editing hooks or skills themselves
    if re.search(r"\b(suite of skills|create a skill|hooks\.json)\b", user_input, re.IGNORECASE):
        return {"decision": "allow"}

    conv_id = payload.get("conversationId", "default")
    turn_key = f"{hash(user_input)}"
    st_path = state_file_path(payload)
    state = load_state(st_path)
    conv_state = state.setdefault(conv_id, {"injected_domains": [], "prompted_turns": []})
    if turn_key in conv_state.get("prompted_turns", []):
        return {"decision": "allow"}

    learnings_path = workspace_root(payload) / "config" / "print_learnings.md"
    if learnings_path.exists():
        try:
            if time.time() - learnings_path.stat().st_mtime <= 180:
                return {"decision": "allow"}
        except OSError:
            pass

    conv_state.setdefault("prompted_turns", []).append(turn_key)
    save_state(st_path, state)

    return {
        "decision": "continue",
        "reason": (
            "[Print Learnings Loop] This turn addressed a print failure/correction, but "
            "`config/print_learnings.md` was not updated yet. If a reusable lesson emerged, "
            "log it with `python3 .agents/skills/print-learnings-loop/scripts/log_learning.py add ...` "
            "and note whether any skill/rule should be sharpened; otherwise briefly confirm no new rule was needed."
        ),
    }


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        print(json.dumps({}))
        return

    event = payload.get("hookEventName", "")
    if event == "PreInvocation":
        out = handle_pre_invocation(payload)
    elif event == "Stop":
        out = handle_stop(payload)
    else:
        out = {}

    print(json.dumps(out))


if __name__ == "__main__":
    main()
