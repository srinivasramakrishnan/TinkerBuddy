#!/usr/bin/env python3
"""Antigravity lifecycle hook for figurine & model print quality evaluation.

Supports two events:
- PreInvocation: On the first invocation of a turn that appears to request
  generating, slicing, or preparing a figurine/model print, reminds the agent
  to confirm the user's target quality settings if not already specified.
- Stop: If a .3mf file under output/ was created or modified in the last 120s,
  evaluates its Metadata/project_settings.config against figurine quality rules
  (build-plate-only supports, fine layer height / adaptive layers, back seam).
"""

import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
import zipfile

PRINT_INTENT_RE = re.compile(
    r"\b(figurine|bust|sculpt|chibi|miniature|statue|model|3mf|slice|reprint|print)\b",
    re.IGNORECASE,
)
ACTION_INTENT_RE = re.compile(
    r"\b(create|make|generate|build|prepare|prep|package|slice|paint|reprint|export|update|fix)\b",
    re.IGNORECASE,
)


def handle_pre_invocation(payload: dict) -> dict:
    if payload.get("invocationNum", 0) != 0:
        return {}

    user_input = (payload.get("lastUserInput") or "").strip()
    if not user_input:
        return {}

    if not (PRINT_INTENT_RE.search(user_input) and ACTION_INTENT_RE.search(user_input)):
        return {}

    return {
        "injectSteps": [
            {
                "systemMessage": {
                    "systemMessage": (
                        "[Figurine Quality Gate] Before generating or packaging a figurine/model .3mf, "
                        "confirm the user's quality target if not already specified in their request: "
                        "(1) nozzle size (0.2 mm vs 0.4 mm), "
                        "(2) layer height (0.08mm Extra Fine / 0.12mm Fine + Variable Layer Height vs 0.16mm), "
                        "(3) support_on_build_plate_only=1 (no supports inside mouths/cavities), and "
                        "(4) seam_position=back + Arachne wall generator."
                    )
                }
            }
        ]
    }


def evaluate_3mf(path: str) -> list[str]:
    issues: list[str] = []
    try:
        with zipfile.ZipFile(path) as zf:
            if "Metadata/project_settings.config" not in zf.namelist():
                return issues
            cfg = json.loads(zf.read("Metadata/project_settings.config"))
    except Exception as exc:
        return [f"Could not read project_settings.config: {exc}"]

    enable_support = str(cfg.get("enable_support", "0"))
    on_plate_only = str(cfg.get("support_on_build_plate_only", "0"))
    if enable_support == "1" and on_plate_only != "1":
        issues.append(
            "support_on_build_plate_only is not enabled (risk of supports inside mouths/cavities)."
        )

    # Also check per-object support overrides in Metadata/model_settings.config
    try:
        with zipfile.ZipFile(path) as zf:
            if "Metadata/model_settings.config" in zf.namelist():
                mroot = ET.fromstring(zf.read("Metadata/model_settings.config"))
                for obj in mroot.findall(".//object"):
                    ometa = {m.attrib.get("key"): m.attrib.get("value") for m in obj.findall("metadata")}
                    obj_sup = str(ometa.get("enable_support", enable_support))
                    obj_bpo = str(ometa.get("support_on_build_plate_only", on_plate_only))
                    if obj_sup == "1" and obj_bpo != "1":
                        oname = ometa.get("name", f"id={obj.attrib.get('id', '?')}")
                        issues.append(
                            f"Object '{oname}' overrides enable_support=1 without support_on_build_plate_only=1."
                        )
    except Exception:
        pass

    preset = str(cfg.get("print_settings_id", ""))
    layer_height = cfg.get("layer_height")
    adaptive = str(cfg.get("adaptive_layer_height", "0"))
    coarse_preset = any(tag in preset for tag in ("0.16mm", "0.20mm", "0.24mm", "0.28mm"))
    if coarse_preset and adaptive != "1":
        issues.append(
            f"Preset '{preset}' without adaptive_layer_height=1 may show layer lines on facial curves "
            "(consider 0.08mm Extra Fine, 0.12mm Fine, or adaptive_layer_height=1)."
        )
    elif layer_height is not None:
        try:
            lh = float(layer_height[0] if isinstance(layer_height, list) else layer_height)
            if lh >= 0.16 and adaptive != "1":
                issues.append(
                    f"layer_height={lh}mm without adaptive_layer_height=1 may show stair-stepping on faces."
                )
        except (ValueError, TypeError, IndexError):
            pass

    return issues


def handle_stop(payload: dict) -> dict:
    if payload.get("continuationActive"):
        return {"decision": "allow"}
    if payload.get("terminationReason") != "NO_TOOL_CALL":
        return {"decision": "allow"}

    cwd = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    output_dir = os.path.join(cwd, "output")
    if not os.path.isdir(output_dir):
        return {"decision": "allow"}

    now = time.time()
    recent_3mfs: list[str] = []
    for root, _, files in os.walk(output_dir):
        for fname in files:
            if fname.lower().endswith(".3mf"):
                fpath = os.path.join(root, fname)
                try:
                    if now - os.path.getmtime(fpath) <= 120:
                        recent_3mfs.append(fpath)
                except OSError:
                    continue

    if not recent_3mfs:
        return {"decision": "allow"}

    findings: list[str] = []
    for fpath in sorted(recent_3mfs):
        issues = evaluate_3mf(fpath)
        if issues:
            rel = os.path.relpath(fpath, cwd)
            bullet_list = "\n".join(f"  - {item}" for item in issues)
            findings.append(f"{rel}:\n{bullet_list}")

    if not findings:
        return {"decision": "allow"}

    reason = (
        "Figurine/model quality evaluation flagged the following in recently modified .3mf file(s):\n\n"
        + "\n".join(findings)
        + "\n\nPlease fix these settings or confirm with the user that they want these settings before finishing."
    )
    return {"decision": "continue", "reason": reason}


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
