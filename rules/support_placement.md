# Support Placement & Cavity Protection Rules

Whenever configuring supports in `.3mf` files for figurines, busts, or detailed multi-color prints on the **Bambu Lab X2D**:

1. **Default to Build-Plate-Only Supports (`support_on_build_plate_only`)**:
   - Always set `"support_on_build_plate_only": "1"` (or `1`) whenever supports are enabled (`enable_support` / `tree(auto)`), unless an overhang is genuinely unreachable from the build plate.
   - Never allow auto-generated tree supports to sprout *from* model surfaces into small recessed cavities (open mouths, teeth, nostrils, eye sockets, ear folds, or tight cloth crevices), where they become trapped and risk snapping delicate details during removal.

2. **Block Supports in Small Facial & Enclosed Cavities**:
   - If `"support_on_build_plate_only"` must be disabled for a specific print, explicitly add **support blockers** inside open mouths, between teeth, and inside small crevices—small mouth roofs and overhangs (< 6–8 mm) bridge cleanly without internal supports.

3. **Verify Support Placement & Color Before Slicing/Handoff**:
   - Check `support_filament` and `support_interface_filament` in `Metadata/project_settings.config` so a bright/contrasting filament (e.g., White) is never unnecessarily routed into dark cavities or visible skin interfaces.
   - Inspect the sliced preview (or verify `support_on_build_plate_only` in QA checks) to confirm zero support structures are generated inside the mouth or facial features.
