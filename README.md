# TinkerBuddy

An end-to-end AI agent skill suite for going from **idea → concept render → multi-part CAD / electronics enclosure → Bambu Lab X2D slicing & plate strategy → continuous print learnings**.

Built around local free tools (**OpenSCAD**, **Blender**, **Bambu Studio CLI**, **Python**) and designed for dual-nozzle **Bambu Lab X2D** workflows (1 × AMS 2 Pro [4 Main slots] + 1 × External Spool [1 Aux slot]). All personal data (your filament spools, calibration offsets, and print learnings log) stays outside the skills in your workspace `config/` folder.

---

## The 6-Skill Pipeline

| Stage | Skill | What It Does | Local Tools |
|---|---|---|---|
| **1. Ideate & DFM** | [`print-concept-designer`](skills/print-concept-designer/SKILL.md) | Brainstorms and iterates concept images (NanoBanana / Gemini), runs an upfront **"What You Might Have Missed"** blind-spot pass (caliper fits, toddler safety, uninstall/charging, zero-purge multi-part splits), locks envelopes before styling, and writes `DESIGN_SPEC.md`. | Image generation (`image-generator` / Gemini) |
| **2. 3D CAD & QA** | [`cad-model-builder`](skills/cad-model-builder/SKILL.md) | Builds watertight, support-free multi-part models in **OpenSCAD** or **Blender Python**, applies calibrated anisotropic clearances (`calibration.json`), generates 5-minute fit test coupons, and runs mandatory self-serve mesh + BVH clearance + 6-view studio render QA. | [`mesh_qa_and_render.py`](skills/cad-model-builder/scripts/mesh_qa_and_render.py), OpenSCAD, Blender |
| **2b. Smart Toys & Electronics** | [`electronics-enclosure-architect`](skills/electronics-enclosure-architect/SKILL.md) | Specialist for ESP32, NFC/PN532, speakers, LiPo batteries, switches, and USB-C enclosures. Enforces dual-side PCB height audits, open through-cut acoustic grilles + baffle seals, captive M3 fasteners for LiPo toddler safety, NFC coil clearance, plus `BOM_AND_WIRING.md` and `ASSEMBLY_GUIDE.md`. | OpenSCAD |
| **3. X2D Plate Strategy & Slice** | [`x2d-print-planner`](skills/x2d-print-planner/SKILL.md) | Recommends **Single Plate vs. Color-Separated Multi-Plate vs. Risk-Isolated Multi-Plate vs. Bulk Batch**, optimizes 4 AMS + 1 Aux grouping, and runs **fail-closed headless Bambu Studio CLI slicing** (per-object override audits, transformed plate bounds, prime-tower safety, expected vs. sliced color verification, time/grams/cost). | [`analyze_x2d_print.py`](skills/x2d-print-planner/scripts/analyze_x2d_print.py), Bambu Studio CLI |
| **3b. Downloaded 3MF Prep** | [`bambu-3mf-prep`](skills/bambu-3mf-prep/SKILL.md) | Cleans and re-targets downloaded MakerWorld/Printables `.3mf` files to X2D presets (`Textured PEI Plate`, `0.4 nozzle`), sanitizes non-ASCII object names, maps colors to your spool inventory, and manages filament inventory. | [`prep_3mf.py`](skills/bambu-3mf-prep/scripts/prep_3mf.py), Bambu Studio CLI |
| **4. Continuous Learnings** | [`print-learnings-loop`](skills/print-learnings-loop/SKILL.md) | Captures print failures, fit corrections, and slicer fixes into `config/print_learnings.md`, runs periodic retrospective audits across past chats, and sharpens skills/rules so mistakes never repeat. | [`log_learning.py`](skills/print-learnings-loop/scripts/log_learning.py), [`retro_audit.py`](skills/print-learnings-loop/scripts/retro_audit.py) |

---

## Rules & Lifecycle Hooks

- **Rules (`rules/`)**:
  - [`plate_layout.md`](rules/plate_layout.md) — X2D dual-nozzle bounds (`X >= 25 mm`), centering, prime-tower full-footprint bounds, and `Manual` 4-AMS + 1-Aux spool mapping.
  - [`support_placement.md`](rules/support_placement.md) — `support_on_build_plate_only=1` default and facial/cavity protection.
  - [`mesh_painting_qa.md`](rules/mesh_painting_qa.md) — Crease-locked multi-color painting and macro visual QA invariants.
- **Lifecycle Hooks (`hooks/`)**:
  - [`print_learnings_hook.py`](hooks/print_learnings_hook.py) — Injects relevant learnings + the **Ideation Blind-Spot Gate** at Turn 1, and prompts to log new lessons when print failures or corrections occur.
  - [`eval_figurine_quality.py`](hooks/eval_figurine_quality.py) — Confirms figurine quality targets (nozzle, layer height, build-plate-only supports, back seam) and audits recently modified `.3mf` files (including per-object overrides).

---

## Quick Setup (in your workspace)

1. Copy `skills/`, `rules/`, and `hooks/` into your workspace `.agents/` directory (and copy `hooks/hooks.json` to `.agents/hooks.json`).
2. Copy the example configs into your workspace `config/` folder (kept out of `.agents/skills/` so your personal setup stays private):
   ```bash
   mkdir -p config
   cp config/filament_inventory.example.json config/filament_inventory.json
   cp config/calibration.example.json config/calibration.json
   cp config/print_learnings.example.md config/print_learnings.md
   ```
3. Make sure **OpenSCAD**, **Blender**, and **Bambu Studio** are installed locally (macOS paths are pre-configured; adjust binary constants at the top of the scripts for Linux/Windows).

---

## License

This project is licensed under the [MIT License](LICENSE).
