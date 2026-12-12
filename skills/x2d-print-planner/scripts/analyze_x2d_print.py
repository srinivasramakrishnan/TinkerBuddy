#!/usr/bin/env python3
"""Bambu Lab X2D (1 AMS 2 Pro + 1 External Spool) Print Feasibility & Slicing Analyzer.

FAIL-CLOSED validator & slicer analyzer:
- Audits project_settings.config AND per-object/per-plate overrides in model_settings.config.
- Computes real transformed 3MF vertex bounds per plate (applying component & build item matrices)
  and asserts X2D dual-nozzle bounds (X >= 25 mm) + prime tower non-overlap.
- Runs headless Bambu Studio CLI (--slice 0) and FAILS CLOSED (exit code 2) if slicing crashes
  or returns non-zero.
- Compares expected plate extruders against actual sliced filaments (catching silent color drops).
- Parses real G-code `; FEATURE: Prime tower` / `; FEATURE: Support` blocks (not config comments).
- Cross-references config/filament_inventory.json (including est_remaining_g & refill-only warnings).

Usage:
  python3 analyze_x2d_print.py <file.3mf> [--no-slice] [--cost-per-kg 20] [--json]
"""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np

BAMBU_BIN = "/Applications/BambuStudio.app/Contents/MacOS/BambuStudio"
PLATE_STRIDE = 307.2


def resolve_inventory() -> dict | None:
    for p in (
        Path.cwd() / "config" / "filament_inventory.json",
        Path(__file__).resolve().parents[4] / "config" / "filament_inventory.json",
    ):
        if p.exists():
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                return None
    return None


def parse_3mf_matrix(s: str | None) -> np.ndarray:
    """Parse 3MF 12-float affine transform string into 4x4 row-vector transform matrix."""
    M = np.eye(4, dtype=np.float64)
    if not s:
        return M
    vals = [float(x) for x in s.strip().split()]
    if len(vals) != 12:
        return M
    # 3MF spec: [m00 m01 m02  m10 m11 m12  m20 m21 m22  m30 m31 m32] applied as [x y z 1] @ M
    M[0, :3] = vals[0:3]
    M[1, :3] = vals[3:6]
    M[2, :3] = vals[6:9]
    M[3, :3] = vals[9:12]
    return M


def apply_matrix(verts: np.ndarray, M: np.ndarray) -> np.ndarray:
    with np.errstate(all="ignore"):
        return verts @ M[:3, :3] + M[3, :3]


def compute_plate_bounds_from_3mf(zf: zipfile.ZipFile, names: set[str]) -> dict[int, dict]:
    """Compute real transformed XY/Z bounds per plate from 3D/3dmodel.model + 3D/Objects/*.model."""
    if "3D/3dmodel.model" not in names:
        return {}

    # Cache vertices by (file_path, object_id)
    mesh_cache: dict[tuple[str, str], np.ndarray] = {}
    comp_cache: dict[tuple[str, str], list[tuple[str, str, np.ndarray]]] = {}

    def load_model_file(mpath: str) -> None:
        norm = mpath.lstrip("/")
        if norm not in names:
            return
        root = ET.fromstring(zf.read(norm))
        for obj in root.iter():
            if not (obj.tag.endswith("}object") or obj.tag == "object"):
                continue
            oid = obj.attrib.get("id", "")
            for child in obj:
                ctag = child.tag.split("}")[-1]
                if ctag == "mesh":
                    verts = []
                    for mc in child:
                        if mc.tag.split("}")[-1] == "vertices":
                            for v in mc:
                                verts.append(
                                    (float(v.attrib["x"]), float(v.attrib["y"]), float(v.attrib["z"]))
                                )
                    if verts:
                        mesh_cache[(norm, oid)] = np.array(verts, dtype=np.float64)
                elif ctag == "components":
                    comps = []
                    for comp in child:
                        if comp.tag.split("}")[-1] != "component":
                            continue
                        c_oid = comp.attrib.get("objectid", "")
                        # p:path attribute for external .model reference
                        c_path = norm
                        for k, v in comp.attrib.items():
                            if k.endswith("}path") or k == "path":
                                c_path = v.lstrip("/")
                        comps.append((c_path, c_oid, parse_3mf_matrix(comp.attrib.get("transform"))))
                    comp_cache[(norm, oid)] = comps

    for mf in names:
        if mf.startswith("3D/") and mf.lower().endswith(".model"):
            load_model_file(mf)

    def resolve_verts(mpath: str, oid: str) -> list[np.ndarray]:
        out: list[np.ndarray] = []
        if (mpath, oid) in mesh_cache:
            out.append(mesh_cache[(mpath, oid)])
        for c_path, c_oid, c_mat in comp_cache.get((mpath, oid), []):
            for v in resolve_verts(c_path, c_oid):
                out.append(apply_matrix(v, c_mat))
        return out

    # Map build items to world coordinates
    root = ET.fromstring(zf.read("3D/3dmodel.model"))
    item_bounds: list[tuple[str, np.ndarray, np.ndarray]] = []
    for item in root.iter():
        if not (item.tag.endswith("}item") or item.tag == "item"):
            continue
        oid = item.attrib.get("objectid", "")
        imat = parse_3mf_matrix(item.attrib.get("transform"))
        vlist = resolve_verts("3D/3dmodel.model", oid)
        if not vlist:
            continue
        all_v = np.concatenate([apply_matrix(v, imat) for v in vlist], axis=0)
        item_bounds.append((oid, all_v.min(axis=0), all_v.max(axis=0)))

    if not item_bounds:
        return {}

    # Assign each item to a plate using Bambu Studio's 307.2 mm grid (or single plate if 1)
    plate_objs: dict[int, list[tuple[np.ndarray, np.ndarray]]] = {}
    plate_origins: dict[int, tuple[float, float]] = {}

    # Determine plate grid mapping from model_settings.config if available
    obj_to_plate: dict[str, int] = {}
    num_plates = 1
    if "Metadata/model_settings.config" in names:
        mroot = ET.fromstring(zf.read("Metadata/model_settings.config"))
        plates = mroot.findall(".//plate")
        num_plates = max(len(plates), 1)
        for pi, pl in enumerate(plates, 1):
            pmeta = {m.attrib.get("key"): m.attrib.get("value") for m in pl.findall("metadata")}
            pid = int(pmeta.get("plater_id", pi) or pi)
            for mi in pl.findall("model_instance"):
                mmeta = {m.attrib.get("key"): m.attrib.get("value") for m in mi.findall("metadata")}
                if "object_id" in mmeta:
                    obj_to_plate[mmeta["object_id"]] = pid

    cols = max(1, math.ceil(math.sqrt(num_plates)))
    for pid in range(1, num_plates + 1):
        idx = pid - 1
        r, c = divmod(idx, cols)
        plate_origins[pid] = (c * PLATE_STRIDE, -r * PLATE_STRIDE)

    for oid, vmin, vmax in item_bounds:
        pid = obj_to_plate.get(oid, 1)
        ox, oy = plate_origins.get(pid, (0.0, 0.0))
        lmin = np.array([vmin[0] - ox, vmin[1] - oy, vmin[2]])
        lmax = np.array([vmax[0] - ox, vmax[1] - oy, vmax[2]])
        plate_objs.setdefault(pid, []).append((lmin, lmax))

    result: dict[int, dict] = {}
    for pid, boxes in plate_objs.items():
        gmin = np.min([b[0] for b in boxes], axis=0)
        gmax = np.max([b[1] for b in boxes], axis=0)
        result[pid] = {
            "x_min": round(float(gmin[0]), 2),
            "x_max": round(float(gmax[0]), 2),
            "y_min": round(float(gmin[1]), 2),
            "y_max": round(float(gmax[1]), 2),
            "z_min": round(float(gmin[2]), 2),
            "z_max": round(float(gmax[2]), 2),
            "boxes": [(b[0].tolist(), b[1].tolist()) for b in boxes],
        }
    return result


def parse_3mf_audit(path: Path) -> dict:
    issues: list[str] = []
    warnings: list[str] = []
    info: dict = {
        "file": str(path),
        "plates": [],
        "filaments": [],
        "printer_preset": "",
        "process_preset": "",
        "bed_type": "",
        "enable_support": "0",
        "support_on_build_plate_only": "0",
        "filament_map_mode": "",
        "filament_nozzle_map": [],
        "plate_bounds": {},
        "object_overrides": [],
    }

    with zipfile.ZipFile(path, "r") as zf:
        names = set(zf.namelist())
        cfg: dict = {}
        if "Metadata/project_settings.config" in names:
            cfg = json.loads(zf.read("Metadata/project_settings.config"))
            info["printer_preset"] = str(cfg.get("printer_settings_id", ""))
            info["process_preset"] = str(cfg.get("print_settings_id", ""))
            info["bed_type"] = str(cfg.get("curr_bed_type", ""))
            info["enable_support"] = str(cfg.get("enable_support", "0"))
            info["support_on_build_plate_only"] = str(cfg.get("support_on_build_plate_only", "0"))
            info["filament_map_mode"] = str(cfg.get("filament_map_mode", ""))
            info["filament_nozzle_map"] = cfg.get("filament_nozzle_map", [])
            colors = cfg.get("filament_colour", [])
            presets = cfg.get("filament_settings_id", [])
            for i, col in enumerate(colors):
                info["filaments"].append(
                    {
                        "slot_1based": i + 1,
                        "hex": col,
                        "preset": presets[i] if i < len(presets) else "",
                    }
                )

            # 1. X2D machine & process preset checks
            if "X2D" not in info["printer_preset"]:
                issues.append(f"Printer preset is '{info['printer_preset']}', expected Bambu Lab X2D.")
            if "Optimal" in info["process_preset"]:
                issues.append(f"Invalid X2D process preset '{info['process_preset']}' (never use 'Optimal').")

            # 2. Spool limit (4 AMS + 1 Aux)
            n_fils = len(colors)
            if n_fils > 5:
                issues.append(f"Uses {n_fils} filaments — exceeds X2D hardware limit (4 AMS + 1 External Spool = 5 max).")
            nmap = [str(x) for x in info["filament_nozzle_map"]]
            aux_count = sum(1 for x in nmap if x == "1")
            if aux_count > 1:
                issues.append(
                    f"filament_nozzle_map assigns {aux_count} filaments to Auxiliary Nozzle — hardware only has 1 External Spool!"
                )
            if n_fils > 1 and info["filament_map_mode"] != "Manual":
                warnings.append(
                    f"filament_map_mode is '{info['filament_map_mode'] or 'unset'}' (expected 'Manual' so Bambu Studio won't auto-assign >1 filament to Aux)."
                )

            # 3. Project-level support cavity rule
            if info["enable_support"] == "1" and info["support_on_build_plate_only"] != "1":
                issues.append(
                    "Project enable_support=1 without support_on_build_plate_only=1 (risk of trapped supports inside cavities/mouths)."
                )

        # Compute real transformed plate bounds
        plate_bounds = compute_plate_bounds_from_3mf(zf, names)
        info["plate_bounds"] = {
            str(k): {kk: vv for kk, vv in v.items() if kk != "boxes"} for k, v in plate_bounds.items()
        }

        # 4. Parse model_settings.config for plates, per-object overrides, expected extruders & non-ASCII names
        obj_extruders: dict[str, set[int]] = {}
        if "Metadata/model_settings.config" in names:
            root = ET.fromstring(zf.read("Metadata/model_settings.config"))
            non_ascii = []
            for obj in root.findall(".//object"):
                oid = obj.attrib.get("id", "?")
                ometa = {m.attrib.get("key"): m.attrib.get("value") for m in obj.findall("metadata")}
                oname = ometa.get("name", f"object_{oid}")
                if any(ord(ch) > 127 for ch in oname):
                    non_ascii.append(oname)

                # Check per-object support overrides!
                obj_sup = ometa.get("enable_support", info["enable_support"])
                obj_bpo = ometa.get("support_on_build_plate_only", info["support_on_build_plate_only"])
                if str(obj_sup) == "1" and str(obj_bpo) != "1":
                    issues.append(
                        f"Object '{oname}' (id={oid}) overrides enable_support=1 without support_on_build_plate_only=1!"
                    )
                    info["object_overrides"].append(
                        {"object_id": oid, "name": oname, "enable_support": obj_sup, "support_on_build_plate_only": obj_bpo}
                    )

                exts: set[int] = set()
                if "extruder" in ometa and str(ometa["extruder"]).isdigit():
                    exts.add(int(ometa["extruder"]))
                for part in obj.findall("part"):
                    pmeta = {m.attrib.get("key"): m.attrib.get("value") for m in part.findall("metadata")}
                    if "extruder" in pmeta and str(pmeta["extruder"]).isdigit():
                        exts.add(int(pmeta["extruder"]))
                obj_extruders[oid] = exts or {1}

            if non_ascii:
                warnings.append(f"Non-ASCII object name(s) will show as '???' in Bambu Studio: {non_ascii[:5]}")

            for plate in root.findall(".//plate"):
                pmeta = {m.attrib.get("key"): m.attrib.get("value") for m in plate.findall("metadata")}
                pid = int(pmeta.get("plater_id", len(info["plates"]) + 1) or (len(info["plates"]) + 1))
                instances = plate.findall("model_instance")
                expected_exts: set[int] = set()
                for mi in instances:
                    mmeta = {m.attrib.get("key"): m.attrib.get("value") for m in mi.findall("metadata")}
                    oid = mmeta.get("object_id", "")
                    expected_exts |= obj_extruders.get(oid, {1})

                # Check plate-level filament_maps for >1 Aux (value "2")
                fmaps = pmeta.get("filament_maps", "").split()
                if sum(1 for v in fmaps if v == "2") > 1:
                    issues.append(f"Plate {pid} filament_maps assigns >1 filament to Aux nozzle ('{pmeta.get('filament_maps')}').")

                info["plates"].append(
                    {
                        "plater_id": pid,
                        "plater_name": pmeta.get("plater_name", ""),
                        "instances": len(instances),
                        "expected_extruders": sorted(expected_exts),
                        "filament_map_mode": pmeta.get("filament_map_mode", ""),
                        "filament_maps": pmeta.get("filament_maps", ""),
                    }
                )

        # 5. Check real object bounds per plate & prime tower bounds + collision
        n_fils = len(info["filaments"])
        for pid, pb in plate_bounds.items():
            if pb["x_min"] < 0 or pb["x_max"] > 256 or pb["y_min"] < 0 or pb["y_max"] > 256:
                issues.append(
                    f"Plate {pid} objects extend outside 256×256 mm bed: X=[{pb['x_min']}..{pb['x_max']}], Y=[{pb['y_min']}..{pb['y_max']}]."
                )
            elif n_fils > 1 and pb["x_min"] < 20.5:
                issues.append(
                    f"Plate {pid} objects enter Left-Nozzle-Only strip (X_min={pb['x_min']} mm < 20.5 mm)."
                )
            elif n_fils > 1 and pb["x_min"] < 25.0:
                warnings.append(
                    f"Plate {pid} objects are close to Left-Nozzle-Only strip (X_min={pb['x_min']} mm; rule prefers >= 25 mm)."
                )

        if cfg and str(cfg.get("enable_prime_tower", "0")) == "1":
            wtx = cfg.get("wipe_tower_x", [])
            wty = cfg.get("wipe_tower_y", [])
            brim = float(cfg.get("prime_tower_brim_width", 3) or 3)
            w_tower = 48.0 if n_fils >= 4 else 30.0
            d_tower = 68.0 if n_fils >= 4 else 36.0
            if isinstance(wtx, (int, float, str)):
                wtx = [wtx]
            if isinstance(wty, (int, float, str)):
                wty = [wty]
            for pi, (xs, ys) in enumerate(zip(wtx, wty), 1):
                try:
                    x0, y0 = float(xs), float(ys)
                except (ValueError, TypeError):
                    continue
                if x0 < 25.0:
                    issues.append(
                        f"Plate {pi} prime tower wipe_tower_x={x0} mm encroaches on X<20.5mm Aux exclusion strip (must be >=25mm)."
                    )
                if x0 + w_tower + brim > 250.0 or y0 + d_tower + brim > 248.0 or y0 - brim < 10.0:
                    issues.append(
                        f"Plate {pi} prime tower origin ({x0},{y0}) + footprint ({w_tower}×{d_tower}) + brim ({brim}) exceeds safe plate bounds [22..250]×[10..248]."
                    )
                # Check tower overlap against actual object boxes on that plate
                pb = plate_bounds.get(pi)
                if pb:
                    tx0, tx1 = x0 - brim, x0 + w_tower + brim
                    ty0, ty1 = y0 - brim, y0 + d_tower + brim
                    for bmin, bmax in pb["boxes"]:
                        if not (tx1 < bmin[0] or tx0 > bmax[0] or ty1 < bmin[1] or ty0 > bmax[1]):
                            issues.append(
                                f"Plate {pi} prime tower footprint [{tx0:.1f}..{tx1:.1f}]×[{ty0:.1f}..{ty1:.1f}] overlaps an object box!"
                            )
                            break

    info["issues"] = issues
    info["warnings"] = warnings
    return info


def run_bambu_slice(path: Path, audit: dict, cost_per_kg: float) -> dict:
    result: dict = {
        "sliced": False,
        "returncode": None,
        "total_time_str": "",
        "total_grams": 0.0,
        "est_cost_usd": 0.0,
        "floating_warnings": [],
        "plate_summaries": [],
        "slicer_errors": [],
        "raw_warnings": [],
    }
    if not Path(BAMBU_BIN).exists():
        result["slicer_errors"].append(f"BambuStudio CLI not found at {BAMBU_BIN}")
        return result

    with tempfile.TemporaryDirectory() as tmp:
        out_3mf = Path(tmp) / "sliced_check.3mf"
        cmd = [
            BAMBU_BIN,
            "--slice",
            "0",
            "--debug",
            "2",
            "--outputdir",
            tmp,
            "--export-3mf",
            "sliced_check.3mf",
            str(path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        result["returncode"] = proc.returncode
        combined = (proc.stdout or "") + "\n" + (proc.stderr or "")

        for line in combined.splitlines():
            low = line.lower()
            if "slicing warnings:" in low or "floating" in low or "conflict" in low or "out of" in low:
                clean = line.strip()
                if clean and clean not in result["raw_warnings"]:
                    result["raw_warnings"].append(clean)
                if "floating" in low:
                    result["floating_warnings"].append(clean)
            elif "[error]" in low and "the parent path" not in low:
                clean = line.strip()
                if clean and clean not in result["slicer_errors"]:
                    result["slicer_errors"].append(clean)

        if proc.returncode != 0 or not out_3mf.exists():
            result["slicer_errors"].append(
                f"Bambu Studio CLI failed to slice (exit code {proc.returncode}, sliced_check.3mf exists={out_3mf.exists()})."
            )
            return result

        result["sliced"] = True
        with zipfile.ZipFile(out_3mf, "r") as zf:
            if "Metadata/slice_info.config" in zf.namelist():
                sroot = ET.fromstring(zf.read("Metadata/slice_info.config"))
                total_sec = 0
                total_g = 0.0
                for pl in sroot.findall(".//plate"):
                    pinfo = {m.attrib.get("key"): m.attrib.get("value") for m in pl.findall("metadata")}
                    sec = int(float(pinfo.get("prediction", 0) or 0))
                    total_sec += sec
                    fils = []
                    plate_g = 0.0
                    active_ids = []
                    for f in pl.findall("filament"):
                        fg = float(f.attrib.get("used_g", 0) or 0)
                        plate_g += fg
                        fid = int(f.attrib.get("id", "0") or 0)
                        if fg > 0:
                            active_ids.append(fid)
                        fils.append(
                            {
                                "id": fid,
                                "type": f.attrib.get("type"),
                                "color": f.attrib.get("color"),
                                "used_g": round(fg, 2),
                            }
                        )
                    total_g += plate_g
                    h, rem = divmod(sec, 3600)
                    m = rem // 60
                    result["plate_summaries"].append(
                        {
                            "plate_index": int(pinfo.get("index", len(result["plate_summaries"]) + 1) or 1),
                            "time_str": f"{h}h {m:02d}m",
                            "time_sec": sec,
                            "used_g": round(plate_g, 2),
                            "outside": pinfo.get("outside", "false") == "true",
                            "support_used": pinfo.get("support_used", "false") == "true",
                            "active_filament_ids": sorted(active_ids),
                            "filaments": fils,
                            "prime_tower_moves": 0,
                            "support_moves": 0,
                        }
                    )
                h, rem = divmod(total_sec, 3600)
                m = rem // 60
                result["total_time_str"] = f"{h}h {m:02d}m"
                result["total_grams"] = round(total_g, 2)
                result["est_cost_usd"] = round((total_g / 1000.0) * cost_per_kg, 2)

            # Parse real G-code `; FEATURE:` blocks (not config footer comments!)
            gcode_files = sorted(n for n in zf.namelist() if n.endswith(".gcode"))
            for idx, gf in enumerate(gcode_files):
                if idx >= len(result["plate_summaries"]):
                    break
                gtxt = zf.read(gf).decode("utf-8", errors="ignore")
                ps = result["plate_summaries"][idx]
                ps["prime_tower_moves"] = len(re.findall(r"^; FEATURE:\s*Prime tower", gtxt, re.M | re.I))
                ps["support_moves"] = len(re.findall(r"^; FEATURE:\s*Support", gtxt, re.M | re.I))

    # Cross-check expected plate extruders vs actual sliced filaments + outside + phantom prime tower
    plate_by_id = {p["plater_id"]: p for p in audit.get("plates", [])}
    for ps in result["plate_summaries"]:
        pid = ps["plate_index"]
        if ps["outside"]:
            audit["issues"].append(f"Plate {pid}: Bambu Studio reported outside=true (geometry/tower outside build plate!).")
        if len(ps["active_filament_ids"]) <= 1 and ps["prime_tower_moves"] > 0:
            audit["warnings"].append(
                f"Plate {pid}: Single-color plate generated a prime tower ({ps['prime_tower_moves']} feature blocks) — disable prime tower or split plate to eliminate waste & stringing."
            )
        exp_plate = plate_by_id.get(pid)
        if exp_plate and exp_plate.get("expected_extruders"):
            exp = exp_plate["expected_extruders"]
            act = ps["active_filament_ids"]
            if exp != act and len(exp) > 0 and len(act) > 0:
                audit["issues"].append(
                    f"Plate {pid}: Silent color mismatch! Expected extruders {exp}, but Bambu Studio sliced {act}."
                )

    if result["slicer_errors"]:
        for err in result["slicer_errors"][:5]:
            audit["issues"].append(f"Slicer error: {err}")

    return result


def build_recommendations(audit: dict, slice_res: dict, inv: dict | None) -> list[str]:
    recs: list[str] = []
    n_plates = len(audit["plates"])
    n_fils = len(audit["filaments"])

    if n_fils >= 3:
        recs.append(
            "Dual-Nozzle Optimization: Put the single heaviest-usage / most-swapped color on the "
            "Auxiliary Nozzle (External Spool) and the remaining <=4 colors in AMS 2 Pro slots 1-4."
        )
    if n_plates == 1 and n_fils >= 3:
        recs.append(
            "Consider Color-Separated Multi-Plate: Splitting parts by color into 1-color plates "
            "eliminates prime towers, slashes print time, and prevents prime-tower stringing."
        )
    if slice_res.get("floating_warnings"):
        recs.append(
            "Floating regions detected: For articulated/print-in-place models, NEVER enable global auto-supports "
            "(joints will fuse); use critical-regions-only or paint-on supports. For static models, enable tree(auto) + build-plate-only."
        )
    if inv:
        spools_by_id = {s["id"]: s for s in inv.get("spools", [])}
        loaded = inv.get("loaded", {})
        if loaded:
            loaded_summary = ", ".join(
                f"{slot}={spools_by_id.get(sid, {}).get('color_name', sid)}"
                for slot, sid in loaded.items()
                if sid
            )
            recs.append(f"Currently loaded on X2D: {loaded_summary}")
        # Warn about refill-only spools (qty_spool == 0) or low est_remaining_g
        refill_only = [s["color_name"] for s in inv.get("spools", []) if s.get("qty_spool", 0) == 0 and s.get("qty_refill", 0) > 0]
        if refill_only:
            recs.append(
                f"Refill-only spools (need reusable Bambu spool, watch for tangle/snag): {', '.join(refill_only)}"
            )
        # Check remaining grams if tracked
        total_g = slice_res.get("total_grams", 0.0)
        for s in inv.get("spools", []):
            rem = s.get("est_remaining_g")
            if rem is not None and total_g > 0 and rem < total_g:
                recs.append(f"Low spool warning: {s['color_name']} has est_remaining_g={rem}g (< total print {total_g}g).")

    return recs


def main() -> int:
    parser = argparse.ArgumentParser(description="Bambu Lab X2D Print Feasibility & Slicing Analyzer (Fail-Closed).")
    parser.add_argument("path", help="Path to .3mf file")
    parser.add_argument("--no-slice", action="store_true", help="Skip headless Bambu Studio CLI slicing")
    parser.add_argument("--cost-per-kg", type=float, default=20.0, help="Filament cost USD/kg (default 20)")
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    args = parser.parse_args()

    p = Path(args.path).expanduser().resolve()
    if not p.exists():
        print(f"File not found: {p}", file=sys.stderr)
        return 1

    audit = parse_3mf_audit(p)
    slice_res = {"sliced": False} if args.no_slice else run_bambu_slice(p, audit, args.cost_per_kg)
    inv = resolve_inventory()
    recs = build_recommendations(audit, slice_res, inv)

    failed = bool(audit["issues"]) or (not args.no_slice and not slice_res.get("sliced"))
    report = {
        "status": "BLOCKED" if failed else ("WARNINGS" if audit["warnings"] else "READY"),
        "audit": audit,
        "slice": slice_res,
        "recommendations": recs,
    }

    if args.json:
        print(json.dumps(report, indent=2))
        return 2 if failed else 0

    print(f"=== Bambu Lab X2D Print Feasibility Report: {p.name} [{report['status']}] ===")
    print(f"  Printer  : {audit['printer_preset']}")
    print(f"  Process  : {audit['process_preset']}")
    print(f"  Bed      : {audit['bed_type']}")
    print(f"  Supports : enable={audit['enable_support']}, build_plate_only={audit['support_on_build_plate_only']}")
    print(f"  Plates   : {len(audit['plates'])} | Filaments: {len(audit['filaments'])} (map_mode={audit['filament_map_mode'] or 'unset'})")
    for pid_s, pb in sorted(audit["plate_bounds"].items(), key=lambda kv: int(kv[0])):
        print(
            f"  Plate {pid_s} bounds: X=[{pb['x_min']}..{pb['x_max']}], Y=[{pb['y_min']}..{pb['y_max']}], Z=[{pb['z_min']}..{pb['z_max']}] mm"
        )

    if audit["issues"]:
        print("\n  [BLOCKING X2D ISSUES]")
        for i in audit["issues"]:
            print(f"    - {i}")
    if audit["warnings"]:
        print("\n  [WARNINGS]")
        for w in audit["warnings"]:
            print(f"    - {w}")

    if not args.no_slice:
        print("\n  [HEADLESS BAMBU STUDIO SLICE]")
        if slice_res.get("sliced"):
            print(f"    Total Time     : {slice_res['total_time_str']}")
            print(f"    Total Filament : {slice_res['total_grams']} g (~${slice_res['est_cost_usd']:.2f} @ ${args.cost_per_kg:.0f}/kg)")
            for ps in slice_res["plate_summaries"]:
                fil_str = ", ".join(f"#{f['id']}({f['color']})={f['used_g']}g" for f in ps["filaments"] if f["used_g"] > 0)
                flags = []
                if ps["support_used"] or ps["support_moves"] > 0:
                    flags.append(f"supports=YES({ps['support_moves']} blocks)")
                if ps["prime_tower_moves"] > 0:
                    flags.append(f"prime_tower=YES({ps['prime_tower_moves']} blocks)")
                if ps["outside"]:
                    flags.append("OUTSIDE_PLATE!")
                flag_str = f" | {', '.join(flags)}" if flags else ""
                print(f"    Plate {ps['plate_index']}: {ps['time_str']} | {ps['used_g']} g | {fil_str}{flag_str}")
            if slice_res["raw_warnings"]:
                print("    Slicer warnings:")
                for rw in slice_res["raw_warnings"][:8]:
                    print(f"      * {rw}")
        else:
            print(f"    SLICE FAILED (returncode={slice_res.get('returncode')})")
            for se in slice_res.get("slicer_errors", [])[:6]:
                print(f"      * {se}")

    if recs:
        print("\n  [RECOMMENDATIONS]")
        for r in recs:
            print(f"    - {r}")

    return 2 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
