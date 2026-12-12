---
trigger: always_on
description: Always position 3D-printed parts cleanly, evenly spaced, and centered on the Bambu Lab X2D build plate while respecting dual-nozzle exclusion zones.
---

# Bambu Lab X2D Build Plate Positioning Rules

Whenever generating or packaging `.3mf` files for the **Bambu Lab X2D** (`256 × 256 mm` build plate), always position parts cleanly and verify coordinates from actual transformed STL vertices:

1. **Respect Dual-Nozzle Printable Zones**:
   - `X < 20.5 mm` is the **Left nozzle only area** (unreachable by the Right/Auxiliary Nozzle).
   - Keep all parts using the Auxiliary Nozzle (and by default, all dual-nozzle plate layouts) at **`X >= 25 mm`** so nothing encroaches on the left exclusion strip.
   - Keep all parts at least **`12–15 mm`** inside the top (`Y <= 241 mm`), bottom (`Y >= 15 mm`), and right (`X <= 241 mm`) edges so parts do not crowd the top plate text (`Bambu Textured PEI Plate`) or bed perimeter.

2. **Center the Whole Layout on the Plate**:
   - After placing parts relative to each other, compute the combined XY bounding box of all transformed meshes on the plate and shift the entire group so it is **centered in the usable area**:
     - Dual-nozzle plates (`[25..244]`): target center **`X ≈ 136–138 mm`**, **`Y = 128 mm`**.
     - Single left-nozzle plates (`[12..244]`): target center **`X = 128 mm`**, **`Y = 128 mm`**.

3. **Even, Tidy Spacing & Alignment**:
   - Keep consistent **`8–14 mm`** gaps between neighboring parts (minimum `6 mm` when tightly packed).
   - Align rows, columns, and matching geometric sets cleanly (e.g., nested triangles, aligned baselines) so the layout looks balanced and intentional in Bambu Studio.
   - Place every object flat on the build plate (`Z_min = 0.0`).

4. **Multi-Plate Grid Coordinates**:
   - For multi-plate 3MFs, offset each plate's origin using Bambu Studio's grid formula: `stride = 307.2 mm`, `cols = ceil(sqrt(num_plates))`, `ox = col * stride`, `oy = -row * stride`.

5. **Programmatic Bounds & Slicer Verification**:
   - Always print each plate's combined `[X_min..X_max] × [Y_min..Y_max]` bounds and edge margins when packaging, and run headless Bambu Studio CLI (`--slice 0`) to confirm zero path conflicts and zero out-of-bounds objects.

6. **Prime / Wipe Tower Placement & Full In-Plate Bounds (Objects + Tower + Brim)**:
   - **Everything that prints MUST sit strictly inside the `256 × 256 mm` plate AND the dual-nozzle reachable zone (`X ∈ [22..250]`, `Y ∈ [10..248]`)** — including all models, tree support brims, AND the full **Prime / Wipe Tower + brim footprint**.
   - In Bambu Studio, `(wipe_tower_x, wipe_tower_y)` is the **bottom-left origin** of the prime tower (NOT its center!). Always account for its full footprint `(W_tower, D_tower)` + `prime_tower_brim_width` (`~3 mm`):
     - For 2-color plates: reserve at least **`30 × 36 mm`** (plus `3 mm` brim each side).
     - For 4–5-color plates: reserve at least **`48 × 68 mm`** (plus `3 mm` brim each side).
   - Therefore, on a `256 × 256 mm` X2D plate:
     - **NEVER** set `wipe_tower_x < 25 mm` (violates the `X < 20.5 mm` Auxiliary Nozzle exclusion strip).
     - **NEVER** set `wipe_tower_x + W_tower + brim > 250 mm` or `wipe_tower_y + D_tower + brim > 248 mm` (causes the prime tower to hang outside the right or top edge of the build plate!).
     - Safe default for a centered single figurine: `wipe_tower_x = 35 mm`, `wipe_tower_y = 165 mm` (spans `X ∈ [32..86]`, `Y ∈ [162..236]`, well inside the plate and clear of a centered model).
   - Always assert in the packaging/QA script that **every plate's `wipe_tower_x`/`wipe_tower_y` + full tower footprint + brim** is strictly inside `[22..250] × [10..248]` and does not overlap any object's XY bounding box.

7. **X2D Hardware Spool Constraint (4 AMS + 1 External Spool)**:
   - The user has **1 AMS (4 slots) on the Main Nozzle** and **1 External Spool on the Auxiliary Nozzle** — **never assign more than 1 filament to the Auxiliary Nozzle**.
   - To make Bambu Studio 2.9 actually honor Manual grouping on open (instead of running Auto Filament Grouping), ALWAYS write **both**:
     1. Inside every `<plate>` in `Metadata/model_settings.config`:
        `<metadata key="filament_map_mode" value="Manual"/>`, `<metadata key="filament_maps" value="1 1 1 1 2"/>` (where `1` = Main Nozzle AMS and `2` = Auxiliary Nozzle External Spool, with at most one `2`), and `<metadata key="filament_volume_maps" value="0 0 0 0 0"/>`.
     2. Inside `Metadata/project_settings.config`:
        `"filament_map_mode": "Manual"`, `"filament_map": ["1", "1", "1", "1", "2"]`, `"filament_nozzle_map": ["0", "0", "0", "0", "1"]`, `"physical_extruder_map": ["0", "1"]`.
