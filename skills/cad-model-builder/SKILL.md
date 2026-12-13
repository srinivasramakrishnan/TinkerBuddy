---
name: cad-model-builder
description: >-
  Guides Stage 2 of the personal 3D-print workflow: building watertight, support-free,
  multi-part 3D models using local free tools (OpenSCAD, Blender headless Python, or AI
  mesh cleanup), enforcing real-world tolerances, generating 5-minute fit test coupons,
  and running mandatory self-serve mesh + mating-clearance + multi-angle visual QA before
  slicing. Use whenever designing or editing a 3D model, converting a concept spec into
  STL/3MF, resizing/splitting parts, or fixing geometry/fit issues.
---

# CAD & Mesh Model Builder (Stage 2: Design Spec → Verified 3D Geometry)

Turn a `DESIGN_SPEC.md` (or direct user request) into **watertight, dimensionally verified, visually inspected 3D parts** ready for `x2d-print-planner`.

## Local Free Tools Installed on This Mac
- **OpenSCAD**: `/opt/homebrew/bin/openscad`
- **Blender (Headless Python)**: `/Applications/Blender.app/Contents/MacOS/Blender --background --python <script.py>`
- **Mesh QA & Multi-Angle Studio Render Script**: [mesh_qa_and_render.py](./scripts/mesh_qa_and_render.py)
- **Learnings Log**: Always query `config/print_learnings.md` first:
  ```bash
  python3 .agents/skills/print-learnings-loop/scripts/log_learning.py query --tags cad,tolerances,visual-qa
  ```

## 1. Choose the Right Modeling Route

| Project Type | Primary Tool | Pattern |
|---|---|---|
| **Parametric / Functional / Mechanical / Enclosures / Trays / Threaded Boxes / Modular Tiles** | **OpenSCAD** (`/opt/homebrew/bin/openscad`) | Single parametric `.scad` with named constants at top + `-D part="<name>"` multi-part export + `"preview"` assembly mode (see `output/mbox/mbox_enclosure.scad`). |
| **Stylized Multi-Part Toys / Curved Hybrids / Cut-and-Pin Assemblies / Studio Renders** | **Blender Python** (`Blender --background --python build.py`) | Clean procedural `bmesh` / modifier script exporting per-part STLs + color-blocked 3MF + assembled studio preview PNGs (see `output/train-for-makenna/build_train_caddy.py`). |
| **Organic Figurines / Pets / Busts (from Meshy or Image-to-3D)** | **Python + Blender Cleanup** | Watertight check, exact height scaling (`--height`), flat base trim (`0.6–0.8 mm`), and **crease-locked multi-color painting** strictly following `.agents/rules/mesh_painting_qa.md`. |

## 2. FDM Design-for-Manufacturability Rules (Bambu Lab X2D, 0.4 mm Nozzle, PLA)
- **Coordinate Convention**: `+Z` up, front facing `-Y`, every printable part sitting **flat on `Z = 0.0`**.
- **Wall Thickness**:
  - Standard functional parts: `>= 1.6–2.4 mm` (`>= 0.8 mm` absolute minimum / 2 perimeters).
  - Toddler toys (drop-proof): **`2.8–3.5 mm`** minimum walls.
- **Calibrated Anisotropic Clearances (Read `config/calibration.json` First!)**:
  - Do NOT treat all fits as one flat number! Load material-specific offsets from `config/calibration.json`:
    - **XY planar fits (PLA Basic)**: press `0.12 mm`, snug `0.20 mm`, sliding `0.30 mm` (add `+0.02–0.05 mm` for **PLA Matte** due to rougher surface/higher friction).
    - **Vertical circular bores**: shrink **`0.18–0.22 mm`** in diameter due to polygon chord error + thermal contraction — compensate explicitly!
    - **Horizontal holes `> 6 mm`**: droop at the crown (`~0.25 mm`) — use a teardrop/flat-top profile.
    - **Snap-fit arms & shear-loaded pins**: **ALWAYS orient snap-arms to flex in the XY plane** (never across weak Z layer lines!). Never press a rigid 4 mm PLA plate past detents inside a thin `1.6 mm` vertical rim — it will crack along Z layers.
    - **Approximate consumer items** (crayons, TP cores, markers): `0.80–1.00 mm` + caliper verify (Learning L-002).
- **Blender 5.x Procedural Booleans & Print-in-Place Flexi Hinges (Learning L-026)**:
  - Use `mod.solver = "MANIFOLD"` with slight non-coplanar overlaps (`0.04–0.05 mm`) and inset clipped pins (`0.96×`) before unioning to guarantee `0` boundary / `0` non-manifold edges.
  - Verified Bambu PLA Basic horizontal-pin clevis hinge (`0.4 mm` nozzle): **`0.42 mm` radial/side clearance**, **`0.44 mm` axial clearance**, **`45°` teardrop-top horizontal bore**, **`2.80 mm` 12-gon horizontal bridge pin** (`<= 4.1 mm` span), plus an explicit outer waist relief cutout on curved bodies so wide links never clip the body rim (always verify with `BVHTree clearance-check` and a 10-min test coupon).
- **Elephant's Foot & Overhangs**:
  - Chamfer bottom mating edges **`0.3–0.5 mm`** (`45°`) so first-layer squish never breaks fits.
  - Use **`45°` chamfers** instead of fillets on downward-facing overhangs so parts print **100% support-free**.
  - Horizontal holes `> 6 mm`: use teardrop/flat-top profile to prevent sagging.
  - Bridges: keep unsupported spans `<= 10 mm`.
- **Shared Dimensions Across Multi-Wave / Multi-Plate Sets (Learning L-008)**:
  - Keep shared mating constants in one canonical block/JSON and never hardcode duplicated dimensions across scripts.
- **5-Minute Fit Test Coupon (Learning L-011)**:
  - Whenever a design relies on **printed threads, snap-fits, or tight sockets**, export a tiny `<project>_test_coupon.stl` (just the mating ring/joint, `< 10 g`, ~5 min print) so the user can test fit before committing to a multi-hour or bulk print!

## 3. Mandatory Self-Serve QA Gate (NEVER Make the User Be QA!)
Before handing off ANY modeled parts to `x2d-print-planner` or the user, run ALL checks below:

1. **Automated Mesh & Printability Audit**:
   ```bash
   python3 .agents/skills/cad-model-builder/scripts/mesh_qa_and_render.py check "<part.stl>"
   ```
   Verifies: watertight/manifold edges (`0` boundary/non-manifold edges), positive volume, exact `W × D × H` dimensions, flat bed contact (`Z_min == 0`), and steep overhang percentage (`> 45°`).
2. **Real BVH Surface Clearance & Collision Check (Especially After Scaling! — Learning L-017)**:
   ```bash
   python3 .agents/skills/cad-model-builder/scripts/mesh_qa_and_render.py clearance-check "<assembled_part_a.stl>" "<assembled_part_b.stl>"
   ```
   Uses headless Blender `BVHTree` on assembled STLs to report **exact triangle overlaps** and **true minimum surface-to-surface gap (`mm`)** — catching zero-clearance collisions and bad socket fits!
3. **Multi-Angle Studio Render + Assembled Preview (Learning L-004, L-014)**:
   ```bash
   python3 .agents/skills/cad-model-builder/scripts/mesh_qa_and_render.py render "<part_or_dir>" "<out_sheet.png>"
   ```
   - **Visually inspect every rendered PNG yourself using `read_file`!**
   - Check for: upside-down orientation, floating/disconnected geometry, blind grooves where through-holes should be (especially speaker grilles! — L-018), text mirroring, uneven character spacing, and mating-part alignment.
   - For multi-part assemblies, ALWAYS produce an **Assembled Preview PNG** (with colors) AND an **Exploded / Assembly Diagram** showing where every piece goes.
   - For painted organic figurines, also follow every macro close-up check in `.agents/rules/mesh_painting_qa.md`.

## 4. Handoff to Stage 3
Once every part passes mesh QA + visual inspection, hand off to **`x2d-print-planner`** for single-vs-multi-plate strategy, Bambu Lab X2D `.3mf` packaging, and headless Bambu Studio CLI slicing verification.
