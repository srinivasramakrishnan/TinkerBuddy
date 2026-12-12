# TinkerBuddy — Personal 3D Print Learnings Log

> Copy this file to `config/print_learnings.md` in your workspace. TinkerBuddy's skills and lifecycle hook will read from it before new builds and append new lessons after print failures or corrections.

---

## Learnings Ledger

### L-001 | Multi-Part Plate Collision Risk on Tall Mechanical Parts
- **Date**: 2026-01-01
- **Project**: `example-mechanical-assembly`
- **Tags**: `x2d`, `slicing`, `multi-plate`, `hardware`
- **What Happened**: Packing multiple tall overhang-heavy mechanical parts on one plate caused a mid-print collision.
- **Root Cause**: High failure blast radius when tall parts share a single plate.
- **Prevention Rule**: Default to risk-isolated or color-separated multi-plate layouts for tall/complex mechanical parts and present single-plate vs. multi-plate tradeoffs before slicing.
- **Target Skill/Rule**: `x2d-print-planner`, `print-concept-designer`

### L-002 | Always Use Build-Plate-Only Supports to Protect Cavities
- **Date**: 2026-01-01
- **Project**: `example-figurine`
- **Tags**: `supports`, `quality`, `x2d`
- **What Happened**: Auto-generated tree supports sprouted inside recessed cavities and were impossible to remove cleanly.
- **Root Cause**: `support_on_build_plate_only` was left disabled (`0`).
- **Prevention Rule**: Always set `support_on_build_plate_only = 1` whenever supports are enabled (and audit per-object overrides in `Metadata/model_settings.config`).
- **Target Skill/Rule**: `x2d-print-planner`, `rules/support_placement.md`

### L-003 | Speaker Openings Must Be Open Through-Cut Grilles
- **Date**: 2026-01-01
- **Project**: `example-audio-enclosure`
- **Tags**: `electronics`, `cad`, `enclosure`
- **What Happened**: A recessed speaker groove muffled audio because no through-holes were cut through the wall.
- **Root Cause**: Blind recess instead of open acoustic grille slots.
- **Prevention Rule**: Every speaker bay MUST have through-cut acoustic grille slots/holes (`>= 30-50%` open area) plus a front/back baffle seal.
- **Target Skill/Rule**: `electronics-enclosure-architect`, `cad-model-builder`
