---
name: x2d-print-planner
description: >-
  Guides Stage 3 of the personal 3D-print workflow for the Bambu Lab X2D with 1 AMS 2 Pro
  (4 Main Nozzle slots) + 1 External Spool (1 Auxiliary Nozzle slot). Analyzes multi-part
  and multi-color models, recommends the optimal print strategy (single plate vs.
  color-separated multi-plate vs. risk-isolated multi-plate), optimizes AMS + Aux nozzle
  grouping, runs headless Bambu Studio CLI slicing to verify print feasibility, time,
  filament usage/waste, cost, and strict X2D plate/prime-tower/support compliance. Use
  whenever planning how to print a newly modeled object, evaluating single vs. multi-plate
  layouts, or checking slicing feasibility before printing on the X2D.
---

# Bambu Lab X2D Print Planner & Slicing Feasibility (Stage 3)

Turn verified 3D parts into an **optimal, collision-safe, low-waste Bambu Lab X2D `.3mf`** — backed by real headless Bambu Studio CLI slicing metrics.

> **Relationship with `bambu-3mf-prep`**: Use `bambu-3mf-prep` for quickly re-targeting *downloaded* MakerWorld/Printables `.3mf` files. Use **`x2d-print-planner`** for custom multi-part/multi-color print planning, single-vs-multi-plate strategy, and full G-code feasibility audits.

## Hardware & Rule Anchors
- **Printer**: Bambu Lab X2D (`256 × 256 × 261 mm`, 0.4 mm default nozzle, `Textured PEI Plate`).
- **Spool Hardware**: **Main Nozzle = 1 × AMS 2 Pro (4 slots)** + **Auxiliary Nozzle = 1 × External Spool (1 slot)** → **max 5 colors per plate, NEVER > 1 filament on Aux!** (Learning L-015).
- **Mandatory Rules**: `.agents/rules/plate_layout.md` + `.agents/rules/support_placement.md`.
- **Inventory**: `config/filament_inventory.json`.
- **Analyzer CLI**: [analyze_x2d_print.py](./scripts/analyze_x2d_print.py).

## Step 1: Single-Plate vs. Multi-Plate Strategy Analysis
Before packaging a `.3mf`, evaluate the parts and explicitly recommend the best layout with a side-by-side tradeoff summary:

| Strategy | When to Recommend | Tradeoff |
|---|---|---|
| **Option A: Single Plate** | Low-profile parts (`H < 60 mm`), ≤ 2 colors, low tip-over risk, or user wants a fast overnight prototype. | Fewest plate swaps; higher failure blast radius if one part detaches. |
| **Option B: Color-Separated Multi-Plate** *(Default winner for multi-part toys!)* | Multi-part assemblies where parts are different colors (e.g., locomotive body, black wheels, white accents, pink lids). | **Zero purge waste, zero prime tower, zero prime-tower stringing, dramatically faster print time!** (Learning L-020). |
| **Option C: Risk-Isolated Multi-Plate** | Tall/narrow mechanical parts, complex overhangs, or first-run precision prototypes. | Prevents a single knock-over from **bending the X2D nozzle blocker** or ruining other parts (Learning L-001). |
| **Option D: Bulk Batch Plates** | Once a prototype/test coupon succeeds and the user wants 5–12 copies (e.g., party-favor boxes). | Pack one part type per plate (e.g., 12 bases on Plate 1, 12 lids on Plate 2) for max throughput and minimal color swaps (Learning L-010). |

## Step 2: Enforce X2D Packaging Invariants
When assembling/updating the `.3mf`:
1. **Plate Bounds & Centering**:
   - Dual-nozzle plates: all parts at `X >= 25 mm` (clear of `X < 20.5 mm` left-nozzle-only strip), `12–15 mm` edge margins, centered around `X ≈ 136–138 mm, Y = 128 mm`.
   - Single-color / left-nozzle plates: centered around `X = 128 mm, Y = 128 mm`, with **ZERO prime tower** and **ZERO stray unused filaments** (Learning L-020).
2. **Prime / Wipe Tower Safety (Learning L-016)**:
   - `(wipe_tower_x, wipe_tower_y)` is the **bottom-left origin**, NOT the center.
   - Assert full footprint (`30×36 mm` for 2–3 colors; `48×68 mm` for 4–5 colors) + `3 mm` brim lies strictly inside `[22..250] × [10..248]` and does not overlap any part. Safe default for centered figurine: `(35, 165)`.
3. **Manual Dual-Nozzle Grouping (Learning L-015)**:
   - Put the single highest-usage / most-swapped color on the **Auxiliary Nozzle** (`2` in `filament_maps`, `"1"` in `filament_nozzle_map`) and ≤ 4 colors in AMS 1–4.
   - Write `filament_map_mode: Manual` in BOTH `Metadata/model_settings.config` AND `Metadata/project_settings.config`.
4. **Supports & Quality (Learnings L-003, L-005, L-009, L-012, L-013)**:
   - Static models needing supports → `enable_support=1`, `support_type=tree(auto)`, **`support_on_build_plate_only=1`** (never supports inside mouths/cavities!).
   - Articulated / print-in-place models → NEVER global auto-supports (use `critical` or paint-on supports only).
   - Detailed figurines → confirm `0.08mm` / `0.12mm High Quality @BBL X2D` (or `0.16mm` / `0.20mm High Quality @BBL X2D` + Bambu Studio's per-object Variable Layer Height UI) + `seam_position=back` + Arachne. **NEVER** write `adaptive_layer_height` into `Metadata/project_settings.config` (invalid global key — causes Bambu Studio to reject config and load geometry only; Learning L-025).
   - Dry-erase / smooth flat tracing boards → offer `0.12mm` + **Ironing on all top surfaces**.
5. **Valid Presets & Bambu Studio 2.9 Native Schema (Learning L-025)**:
   - Valid `@BBL X2D` presets only (never `"Optimal"`).
   - When scaling filament count `old_n -> N` in a Bambu Studio 2.9 `project_settings.config`, scale **ALL strided per-filament arrays** (`len == old_n * stride` for `stride in (1, 4, 6, 8)`), rebuild `filament_self_index` (`[1..N]` repeated 6×), set `different_settings_to_system` & `inherits_group` to `N + 2`, and **re-serialize the final `.3mf` via `BambuStudio --export-3mf`** so Bambu Studio GUI opens it with zero `vector` or `invalid config` errors.
   - Sanitize all object/part names to ASCII (Learning L-006).

## Step 3: Run Headless Bambu Studio CLI Feasibility Audit
Always run the analyzer before handing off:
```bash
python3 .agents/skills/x2d-print-planner/scripts/analyze_x2d_print.py "<output.3mf>"
```
Fix **every** `[BLOCKING X2D ISSUE]` before presenting the file!

## Step 4: Present a Decision-Ready Handoff Report
Give the user a concise, actionable summary (and **never** run `open -a BambuStudio` automatically — Learning L-021):
1. **Clickable `.3mf` path** (`file://...`).
2. **Plate Plan Table**: Plate #, parts, colors, print time, filament grams (noting purge/tower waste if multi-color), and estimated filament cost (`$`).
3. **AMS 2 Pro + Aux Spool Map**: Which loaded spools from `config/filament_inventory.json` match directly vs. which slots need swapping (flagging any low/refill spools for **tangle/snag risk** — Learning L-021).
4. **Slicer Feasibility**: Supports yes/no (`build-plate-only`), floating-region warnings, and any special settings (`ironing`, `0.12 mm`, `brim`).
5. **Pre-Print Blind-Spot & Sanity Check**:
   - Confirm bed is clean (`Textured PEI Plate`), spool loading matches AMS 1–4 + Aux, and if printing a new threaded/snap-fit design, remind them to run the 5-minute test coupon first!
   - Flag anything the user may not have noticed: e.g., overnight print risk on a tall un-brimed part, a single stray color adding 2+ hours of purge swaps, low/refill spool tangle risk, or whether `0.12 mm` / ironing / timelapse storage matters for this print.
