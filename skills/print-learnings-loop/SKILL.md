---
name: print-learnings-loop
description: >-
  Maintains the personal 3D print learnings log (config/print_learnings.md) and sharpens
  workspace 3D-printing skills and rules after every print failure, fit issue, slicer error,
  or design correction. Use whenever the user reports a print result/failure, asks to log a
  lesson, wants to review past failures before starting a new print, or wants to upgrade the
  3D-print skill suite from new experience.
---

# Print Learnings Loop & Continuous Skill Sharpening

This skill closes the feedback loop between physical prints on your **Bambu Lab X2D** and our skill suite so we **never make the same mistake twice**.

## Canonical Log Location
- Personal learnings ledger (kept outside `.agents/skills/`): `config/print_learnings.md`
- Helper CLI: [log_learning.py](./scripts/log_learning.py)
- Lifecycle hook: `.agents/hooks/print_learnings_hook.py` (registered in `.agents/hooks.json`)

## Workflow 1: Query Relevant Learnings Before Starting a Job
Before designing, modeling, or slicing a new project, pull the relevant past lessons for the domain:

```bash
python3 .agents/skills/print-learnings-loop/scripts/log_learning.py query --tags x2d,slicing,supports
python3 .agents/skills/print-learnings-loop/scripts/log_learning.py query --tags electronics,enclosure
python3 .agents/skills/print-learnings-loop/scripts/log_learning.py query --tags cad,tolerances
```

## Workflow 2: Log a New Learning After a Print Result or Correction
Whenever a print fails, fits poorly, has support/stringing/bleed issues, or reveals a better print strategy:

1. **Resolve the user's immediate problem first** (fix the CAD/3MF/slicer setting).
2. **Distill the root cause and a concrete, testable prevention rule** (not vague advice like "be careful").
3. **Append to `config/print_learnings.md`** using `log_learning.py`:
   ```bash
   python3 .agents/skills/print-learnings-loop/scripts/log_learning.py add \
     --title "Short descriptive title" \
     --project "<project-folder>" \
     --tags "x2d,slicing,..." \
     --what "Exact symptom observed" \
     --cause "Underlying geometry/slicer/hardware cause" \
     --rule "Actionable prevention rule to enforce next time" \
     --target "<skill-name or .agents/rules/file.md>"
   ```
4. **Sharpen the target skill or rule** if the learning is a repeatable constraint:
   - **Hard invariant** (e.g., X2D plate bounds, support cavity block, nozzle map) → update `.agents/rules/*.md` AND the QA check script (`analyze_x2d_print.py` or `mesh_qa_and_render.py`).
   - **Workflow or design heuristic** (e.g., concept decomposition, joinery, electronics checklist) → update the corresponding skill's `SKILL.md` checklist.
   - Keep skills generic and reusable; keep personal spool/project logs in `config/`.
5. **Confirm briefly to the user**: state the new learning ID (`L-XXX`) and whether any skill/rule/script was sharpened.

## Workflow 3: Periodic Retro Audit ("What Did We Miss?")
Whenever the user asks to review recent projects for missed improvements (or every few prints), run the retro auditor across recent workspace chats:

```bash
python3 .agents/skills/print-learnings-loop/scripts/retro_audit.py --days 14
```

Then:
1. Compare the flagged correction/friction turns against `config/print_learnings.md`.
2. Surface any **unlogged patterns or recurring blind spots**.
3. Propose concrete, minimal edits to the affected skill (`print-concept-designer`, `cad-model-builder`, `electronics-enclosure-architect`, `x2d-print-planner`) or rule (`.agents/rules/*.md`) for the user to approve.

## Guardrails
- **Never** auto-commit or push to public skill repos (any public skill repos) unless the user explicitly asks.
- **Deduplicate** before adding — if an existing learning covers the same root cause, refine its Prevention Rule instead of adding a duplicate entry.
