---
name: electronics-enclosure-architect
description: >-
  Specialist skill for designing 3D-printable smart-toy and electronics enclosures (ESP32,
  NFC/PN532 Tonie-style bases, audio players/speakers, LiPo batteries, switches, USB-C ports)
  for the Bambu Lab X2D. Enforces dual-side PCB clearance audits, open acoustic speaker grilles
  (never blind grooves), hidden fasteners, NFC coil-to-tag spacing, macOS USB-MSC warnings,
  and complete BOM + Wiring + Visual Assembly deliverables. Use whenever a 3D print includes
  any electronics, PCBs, speakers, batteries, LEDs, switches, or NFC tags.
---

# Electronics & Smart-Toy Enclosure Architect

Use this skill alongside `print-concept-designer` and `cad-model-builder` whenever a project combines **3D printing + electronics** (e.g., ESP32 NFC audio boxes, talking figurine stages, LED nightlights, or sensor toys).

## Mandatory Pre-Design Checklist (From Real Past Failures)

Before writing enclosure CAD, verify EVERY item below — do not guess:

1. **Dual-Side PCB & Hardware Envelope (Learning L-019)**
   - Measure or confirm from datasheets/photos:
     - Exact PCB `L × W × thickness` and mounting hole positions/diameters.
     - Component clearance height on **BOTH top AND bottom sides** (solder joints, JST headers, SMD caps, battery connectors!).
     - Leave **`+0.4–0.6 mm`** per-side PCB drop-in clearance and **`+2–3 mm`** vertical headroom for wire bends.
2. **External Port, Cable Reach & Mechanical Stop Audit (Learning L-019)**
   - List every port/button (USB-C charging, microSD, power switch, volume/play/record buttons, status LED) and confirm:
     - External wall cutouts must check **BOTH overmold clearance (`>= 12 × 7 mm`) AND wall thickness vs. USB-C connector barrel reach** (recess the outer wall locally if wall `> 2.5 mm` so plugs seat fully!).
     - No oversized open rear slots where a toddler finger or paperclip can reach a live PCB.
     - Add **positive mechanical travel stops** on toddler plunger buttons so hard presses hit the enclosure shoulder, NEVER crushing the tactile switch!
3. **Acoustic Openings MUST Be Through-Holes + Sealed Baffle — NEVER Blind Grooves! (Learning L-018)**
   - Every speaker bay MUST have **through-cut grille slots or perforations** all the way through the wall/lid (`>= 30–50%` open area over the speaker cone).
   - Provide a **front/back acoustic baffle seal** (recessed lip or TPU/foam gasket ring + positive screw/clip clamp, not loose double-sided tape) so the speaker doesn't rattle PLA panels or lose bass.
   - Verify no lid has BOTH a deep top pocket (`> 10 mm`) AND protruding underside ribs that make it unprintable support-free in both orientations — split into 2 flat-bottomed plates if needed!
4. **Hidden Captive Fasteners & LiPo Toddler Safety (Learning L-019)**
   - **Never put visible screw heads on the top display surface** of a toy or figurine stage.
   - **CRITICAL SAFETY RULE**: For ANY toddler toy housing a **LiPo battery**, **NEVER use a tool-free fingernail pry-notch PLA lid**! Require **bottom-entry captive M3 screws + heat-set inserts**, a **positive battery retention strap/rib**, and consider **PETG** if charging heat approaches PLA's `55–60 °C` softening point.
   - Add **wire strain relief** (zip-tie posts or labyrinth ribs) on soldered/JST leads.
5. **NFC / RFID Smart-Figurine Rules (Tonie-Style Bases)**
   - Keep the **PN532 / RC522 antenna coil within `3–5 mm`** of the top figurine socket surface (lid top wall `<= 2.0–2.5 mm` directly over the coil).
   - **Zero metal, speakers, or LiPo batteries** between the NFC coil and the figurine tag!
   - For **universal NFC figurine pucks**, cut a **`0.5–0.8 mm` recessed pocket** underneath the puck (`Ø26–27 mm` for standard 25 mm NTAG215 stickers) so the sticker sits flush and never scrapes on tables.
6. **Battery Safety & Wire Routing**
   - Isolate LiPo pouch cells (e.g., 103450 / 2000 mAh) in a **dedicated smooth-walled bay** with ZERO sharp standoffs or screw tips pointing at the pouch!
   - Add dedicated **wire routing channels (`>= 4 × 4 mm`)** between bays so lids close cleanly without pinching wires.
7. **Known Hardware Warning (macOS Apple Silicon)**
   - **Avoid flaky cheap USB-MSC sound boards** (such as generic `B0C491SSSK` USB-C sound modules) when loading audio from a Mac — their buggy USB mass-storage firmware can trigger **macOS Apple Silicon kernel panics** (Learning L-019). Prefer **ESP32-S3 (WiFi / SPIFFS / local server)** or a **microSD card module** loaded via a standard SD reader!

## CAD Pattern (OpenSCAD Multi-Part `-D part="..."`)
Follow the proven workspace pattern (single parametric `<project>_enclosure.scad`):
- Put all caliper-verified hardware dimensions at the top of the `.scad` file as named constants so tweaking a real delivered module takes one line.
- Support `-D part="..."` modes for:
  - Each printable shell/lid/accent/button/puck part (oriented flat on `Z = 0`, 100% support-free).
  - `"preview"` (full assembled / exploded cutaway), `"preview_shell"` (top-down interior bays), and `"preview_lid"` (lid underside showing NFC/button cradles).
- Print **wall thickness `>= 2.8–3.2 mm`** for toddler durability; chamfer bottom edges `0.4 mm` to prevent elephant's foot on snap-fit seams.

## Mandatory Deliverables for Every Electronics Project
Create these in `output/<project>/`:
1. **`<project>_enclosure.scad`** (+ exported `.stl` parts & X2D `.3mf` via `x2d-print-planner`).
2. **`BOM_AND_WIRING.md`**:
   - Complete parts list with exact model numbers, dimensions, and shopping links/search terms.
   - Pin-to-pin wiring table (Power, GND, I2C/I2S/GPIO).
   - Explicit **Solder vs. No-Solder** note (which connections can use pre-crimped JST/DuPont jumpers vs. which require soldering).
3. **`ASSEMBLY_GUIDE.md`** + **Visual Assembly Diagram** (`<project>_assembly_guide.png`):
   - Step-by-step order of assembly (dry-fit electronics first → route wires → test power/audio/NFC → snap/close enclosure).
   - Rendered exploded + interior bay preview showing exactly where each board, speaker, battery, and button sits.
4. **Caliper Verification Note**: Clearly list which dimensions should be double-checked with calipers once ordered modules arrive before committing to the final print.
