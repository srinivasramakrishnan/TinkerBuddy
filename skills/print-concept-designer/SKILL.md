---
name: print-concept-designer
description: >-
  Guides Stage 1 of the personal 3D-print workflow: turning an idea into iterated visual
  concept images (via NanoBanana / image-generator or Gemini), aligning colors with the
  user's filament inventory (config/filament_inventory.json), and designing upfront for
  multi-part assembly, support-free FDM printability, toddler safety, and optional electronics
  on the Bambu Lab X2D (1 AMS 2 Pro + 1 External Spool). Use whenever the user wants to
  ideate, visualize, iterate on, or plan a new toy, functional object, or smart-toy project
  before jumping into OpenSCAD/Blender.
---

# Print Concept Designer (Stage 1: Ideation → Visual Concept → Multi-Part DFM Spec)

Turn an idea into a **settled, print-smart visual design** before writing a single line of OpenSCAD or Blender code. Fast image iterations save hours of CAD rework and wasted filament.

## Prerequisites & Context Files
Always check these first:
1. **Personal Filament Inventory**: `config/filament_inventory.json` (note what is **currently loaded** in `ams_1..4` + `aux_nozzle`, plus all owned spools).
2. **Personal Learnings Log**: `config/print_learnings.md` — run:
   ```bash
   python3 .agents/skills/print-learnings-loop/scripts/log_learning.py query --tags concept,dfm,multi-part
   ```
3. **Hardware Envelope**: Bambu Lab X2D (`256 × 256 × 261 mm`, 0.4 mm default nozzle, **4 AMS 2 Pro slots on Main + 1 External Spool on Aux = max 5 colors per plate**, dual-nozzle usable `X >= 25 mm`).

## Step-by-Step Workflow

### 1. Clarify the Brief + Early Blind-Spot & Improvement Pass (Right at Turn 1!)
Before generating the very first concept image, ask concise high-signal questions AND proactively suggest improvements or catch blind spots the user may not have mentioned yet:
- **Purpose & User**: Toddler toy (age? rough play? choking-hazard check `< 31.7 mm`?), display figurine, functional household fix, or smart electronics toy?
- **Target Size & Real-World Fits**: Overall footprint/height, and **exact caliper dimensions** of anything it must mate with (crayons, TP core, magnets, PCB/speaker/battery, wall mount). *Never guess real-world mating dimensions (Learning L-002).*
- **Lifecycle & Maintenance Blind Spots**: Ask/flag early — *How does it install AND uninstall without damage? How do you charge/replace batteries, wipe it clean, or swap audio?*
- **Color Palette & Zero-Purge Thinking**: Suggest 2–3 palettes using **currently loaded spools** first (zero spool-swap friction), or owned spools from `config/filament_inventory.json` — and immediately suggest **multi-part color splits** if they eliminate purge waste or supports!
- **Quantity / Bulk Intent**: One-off prototype or bulk run (e.g., 5–12 party favors)? Bulk intent heavily favors low-profile, support-free, minimal-purge designs (Learning L-010).
- **Proactive Improvement Suggestions**: Always offer 1–2 concrete upgrades ("If we make the handle a flat-top cylinder instead of a sphere, it prints 100% support-free and saves 45 min" or "Splitting the lid and base into 2 plates eliminates the prime tower completely") *before* locking the visual concept!

### 2. Envelope-First (For Functional/Electronics) → Then Generate & Iterate Concept Images (NanoBanana / Gemini)
- **Envelope-First Rule**: For **electronics enclosures and mechanical/functional builds**, lock the calipered internal hardware skeleton (PCB, speaker, battery, captive fasteners, mating dimensions) *before* generating NanoBanana concept art — style the shell *around* real dimensions instead of trying to stuff electronics into an AI hallucination!
- Use the **`image-generator`** subagent (NanoBanana) to generate clean 3D-print-oriented concept renders — or `gemini-api` CLI if the user prefers.
- **Prompting rules for printable concepts**:
  - Request a **clean 3D product render** on a plain neutral background, studio lighting, **3/4 perspective** (and an optional **3-panel / exploded view** for multi-part toys showing base, lid/accents, and assembled state).
  - Specify **matte/satin 3D-printed PLA look** with crisp, chunky, FDM-friendly geometry (avoid paper-thin floating spikes, tiny painted-only decals, or impossible overhangs).
  - Name the exact filament colors (e.g., *Bambu PLA Basic Magenta `#EC008C`, Jade White `#FFFFFF`, Bambu Green `#00AE42`, Purple `#5E43B7`*).
  - For **organic figurines** intended for image-to-3D (Meshy / TRELLIS), prompt for **sculpted 3D relief** on eyes, collars, buttons, and hairlines (not flat painted textures) so crease-locked multi-color segmentation works cleanly later (Learning L-014).
- Save every iteration in `output/<project>/concepts/v1.png`, `v2.png`, etc.
- Present the image to the user and iterate until they explicitly settle on the look, proportions, and colors.

### 3. Multi-Part & DFM Architecture Review (Before CAD!)
Once the visual concept is close, **actively challenge anything that will hurt printability, speed, or filament cost**, and propose a concrete part breakdown:

| Question | Default Print-Smart Decision |
|---|---|
| **Should this be 1 solid or multi-part?** | Split into parts when: (a) splitting by color lets each plate print in **1 color with ZERO purge waste**, (b) overhangs/spheres can be avoided by printing parts flat or inverted, (c) tall/complex parts risk knocking over and bending the X2D nozzle blocker (Learning L-001), or (d) parts exceed `215 × 215 mm` usable zone. |
| **How do parts join?** | Rank in order of reliability in PLA: (1) **Integrated support-free geometry** (e.g., flat-top cylinders instead of glued spheres — L-010), (2) **Coarse printed threads** with 5-min test ring (L-011), (3) **Chamfered snap-fit / dovetail / press-fit pegs** (`0.20 mm` clearance), (4) **Recessed glue pockets**, (5) **Hidden bottom-entry screws / heat-set inserts**. |
| **Support-free check** | Replace downward fillets with **45° chamfers**; avoid spherical overhangs on bases/handles; check if lids/caps can print **inverted** (L-010). |
| **Toddler safety (ASTM F963 reality)** | Wall thickness **2.8–3.5 mm**; **PLA is brittle along Z layers** — small glued trims, badges, or thin vertical pins (`< 31.7 mm`) shear off on a 1 m drop onto tile/wood! Integrate small details as multi-color/recessed/dovetail-locked geometry, orient shear-loaded pins in XY, and **NEVER put a LiPo battery behind a tool-free pry-notch lid** (require captive bottom-entry M3 screws + heat-set inserts). |
| **Material selection** | Default **PLA** for indoor toys/figurines; recommend **PETG** for warm electronics/LiPo enclosures (`> 50 °C`) or flexing snap-fit arms; **TPU** for bumpers/gaskets. |
| **Electronics inside?** | If the design houses a PCB, ESP32, NFC tag/reader, speaker, battery, or USB-C port, immediately read `electronics-enclosure-architect` and incorporate hardware bays, open acoustic grilles, and port cutouts into the spec! |

### 4. Proactive Blind-Spot Check ("What You Might Have Missed")
Before locking the spec, briefly run a **Devil's Advocate pass** and proactively flag any unspoken edge cases the user hasn't mentioned yet (only surface the ones that actually apply — keep it to 3–5 crisp bullets):
- **Lifecycle & Maintenance**: How does it install AND **uninstall** without damage? How do you replace/charge a battery, wipe it clean, or re-flash audio?
- **Real-World Fit & Environment**: Are there off-the-shelf items it mates with (paper cores, crayons, USB-C cable overmold, NTAG215 stickers, magnets)? Flag which ones need a 10-second caliper check or a **5-minute test coupon** first.
- **Hidden Print Cost / Time Trap**: Is a purely decorative detail (e.g., 3rd/4th color accent, spherical knob, tall narrow tower) secretly tripling print time, adding purge waste, or risking a nozzle-blocker knock-over? Offer a cleaner alternative upfront.
- **User / Toddler Ergonomics**: Sharp edges, choking-size detachable parts (`< 31.7 mm`), frustration risk (too tight/too loose for 3-year-old hands), or unintended rolling/tipping.
- **Scale / Future-Proofing**: Will you want to print 5–12 of these later (bulk batch) or add more waves/figurines to the same system? If yes, lock shared dimensions into a single canonical spec now.

### 5. Write `output/<project>/DESIGN_SPEC.md`
Before handing off to `cad-model-builder`, write a concise `DESIGN_SPEC.md` containing:
1. **Settled Concept**: path to final concept image + target overall dimensions (`W × D × H mm`).
2. **Part Breakdown & Assembly Table**: Part name, color (mapped to `filament_inventory.json` ID), print orientation, joinery/clearance (`mm`), support needed (`none` / `build-plate-only`), and target plate strategy (`single-plate` vs `color-separated multi-plate` vs `risk-isolated multi-plate`).
3. **Real-World Mating Dimensions**: Caliper-verified measurements (or explicitly flagged `TBD — measure before final print`) + whether a **5-minute test coupon** should be printed first.
4. **CAD Tool Choice**:
   - **OpenSCAD** → parametric boxes, trays, threads, interlocking tiles, electronics enclosures.
   - **Blender (Python)** → stylized multi-part toys, curved/sculpted characters, organic-mechanical hybrids.
   - **AI Image-to-3D + Blender/Python cleanup** → organic figurines/dogs/busts.
5. **Handoff**: Confirm the spec with the user, then proceed to `cad-model-builder`.
