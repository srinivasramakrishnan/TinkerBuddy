# Multi-Color 3D Mesh Painting & Self-Serve QA Rules

Whenever painting an untextured/clay 3D sculpt (e.g., Meshy, SculptGL, ZBrush `.3mf`/`.stl`) into multi-color Bambu Studio `paint_color` triangles for the **Bambu Lab X2D**:

## 1. Always Use Geometry-Locked Segmentation (Never Flat Coordinate Planes)
- **Do NOT approximate organic boundaries with flat `(X, Y, Z)` planes, boxes, or hand-tuned 2D ovals** — curved and asymmetric sculpts will always spill color onto adjacent skin or clothing.
- Instead, build a **multi-scale Laplacian bulge-valley graph** on the triangle adjacency mesh:
  - Compute smooth surface displacement `bulge = (v - v_smooth) · n_smooth` at two scales:
    - **Fine (~12 Laplacian iterations, ~0.45 mm)**: crisp micro-creases (eyelids, moustache tube, shirt buttons, collar folds, sandal straps, toes, finger-to-shirt contact).
    - **Medium (~35 Laplacian iterations, ~1.25 mm)**: broader organic ridges (hairline, sideburns, ears, eyebrows, shoulder towel, rolled sleeve cuffs, veshti hem).
  - Run **pinpoint-seeded triangle-adjacency flood-fill** (`scipy.sparse.csgraph.connected_components`) stopped at the exact concave crease (`bulge < valley_threshold`) or positive bulge edge (`bulge < +0.004` for tapering ridges like eyebrows and moustache tubes).
  - Use `fill_enclosed_holes` (and `morph_close` **only** when closing narrow interior grooves like hair partings or inter-finger creases, followed by `fill_enclosed_holes`) without dilating past outer creases.
- **Apply crease-locked segmentation to the ENTIRE model** — head (hair, sideburns, ears, eyebrows, eyeballs corner-to-corner, moustache, teeth strictly in front of tongue) **AND** body/footwear (collar top & folded underside, buttons, towel, sleeve cuffs, fists front & back including thumbs, veshti vertical pleats, sandal straps, and all 10 toes including outer pinky toes).

## 2. Mandatory Self-Serve Visual & Programmatic QA Before Handoff
- **Never rely on the user to spot paint bleed in Bambu Studio.** Before presenting any painted `.3mf`:
  1. Render **solid-triangle (`cv2.fillConvexPoly`) ultra-close-up macro sheets** covering every boundary from multiple angles:
     - **Head**: front, left/right 3/4, under-chin upward, left/right ears & sideburns, eyes outer corners & lower eyelids, moustache underside & mouth/teeth.
     - **Body**: front/back/side collar (top rim + underside fold), 4 buttons & embroidery, towel 360° & armpit, rolled sleeve cuffs, fists-on-hips (BOTH front knuckles AND back curled fingers/thumbs), front/back waist hem & veshti pleats.
     - **Footwear**: front, top-down left/right toes, outer left/right sandal sides (checking pinky toes!), and back heels.
  2. **Visually inspect every rendered macro sheet** using `read_file` and fix any visible bleed, speck, halo, or cutoff before replying.
  3. Run an **automated `.3mf` read-back QA suite** that parses `paint_color` directly out of the packaged `.3mf` and verifies zero bleed and 100% pass across all anatomical & packaging checks.

## 3. Bambu Studio X2D 3MF Schema Invariants
- Use valid X2D process presets (e.g., `"0.16mm High Quality @BBL X2D"`, never `"Optimal"`).
- Give every `<component>` in `3D/3dmodel.model` a unique `objectid` matching `<part id="...">` in `Metadata/model_settings.config`.
- For dual-nozzle X2D with `N` filaments: `"flush_multiplier": ["1", "1"]`, `"flush_volumes_matrix"` length `2 * N * N` (50 entries for 5 filaments), `"nozzle_diameter": ["0.4"]`, `"wipe_tower_x"` `>= 25 mm` and full tower + brim strictly inside `[22..250] × [10..248]` (safe default `wipe_tower_x: ["35"]`, `wipe_tower_y: ["165"]` per `plate_layout.md`), `"filament_map_mode": "Manual"`, and at most one `"1"` in `"filament_nozzle_map"` (4 AMS + 1 External Spool).
