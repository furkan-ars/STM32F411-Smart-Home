#!/usr/bin/env python3
"""
KiCad 10 Project Generator for:
STM32F411CEU6 BlackPill Smart Home Climate & Curtain Control System
Generates the KiCad project and schematic. Run ERC after regeneration.
"""

import json
import math
import os
import uuid

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJ_NAME = "SmartHome_Final2"
ROOT_UUID = "11111111-2222-4333-8444-555555555555"


def uid():
    return str(uuid.uuid4())


def write_project_file():
    pro = {
        "board": {
            "3dviewports": [],
            "design_settings": {
                "defaults": {
                    "board_outline_line_width": 0.1,
                    "copper_line_width": 0.25,
                    "copper_text_size_h": 1.5,
                    "copper_text_size_v": 1.5,
                    "copper_text_thickness": 0.3,
                    "other_line_width": 0.15,
                    "silk_line_width": 0.15,
                    "silk_text_size_h": 1.0,
                    "silk_text_size_v": 1.0,
                    "silk_text_thickness": 0.15,
                },
                "rules": {
                    "min_clearance": 0.2,
                    "min_copper_edge_clearance": 0.3,
                    "min_hole_clearance": 0.25,
                    "min_hole_to_hole": 0.25,
                    "min_microvia_diameter": 0.2,
                    "min_microvia_drill": 0.1,
                    "min_silk_clearance": 0.1,
                    "min_through_hole_diameter": 0.3,
                    "min_track_width": 0.2,
                    "min_via_annular_width": 0.15,
                    "min_via_diameter": 0.6,
                    "solder_mask_clearance": 0.05,
                    "solder_mask_min_width": 0.1,
                },
                "rule_severities": {
                    "footprint_link_issues": "ignore",
                    "lib_footprint_issues": "ignore",
                    "lib_footprint_mismatch": "ignore",
                },
            },
            "layer_presets": [],
            "viewports": [],
        },
        "boards": [],
        "cvpcb": {"equivalence_files": []},
        "erc": {
            "erc_exclusions": [],
            "meta": {"version": 0},
            "pin_map": [
                [0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 2],
                [0, 2, 0, 1, 0, 0, 1, 0, 2, 0, 1, 2],
                [0, 0, 0, 0, 0, 0, 1, 0, 1, 0, 1, 2],
                [0, 1, 0, 2, 0, 0, 1, 1, 2, 0, 1, 2],
                [0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 2],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2],
                [1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 2],
                [0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 2],
                [0, 2, 1, 2, 0, 0, 1, 0, 2, 0, 1, 2],
                [0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 2],
                [0, 1, 1, 1, 0, 0, 1, 0, 1, 0, 1, 2],
                [2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2],
            ],
            "rule_severities": {
                "bus_definition_conflict": "error",
                "bus_entry_needed": "error",
                "bus_to_bus_conflict": "error",
                "bus_to_net_conflict": "error",
                "conflicting_netclass": "error",
                "different_unit_footprint": "error",
                "different_unit_net": "error",
                "duplicate_reference": "error",
                "duplicate_sheet_names": "error",
                "endpoint_off_grid": "warning",
                "extra_units": "error",
                "footprint_link_issues": "ignore",
                "global_label_dangling": "warning",
                "hier_label_mismatch": "error",
                "label_dangling": "error",
                "lib_symbol_issues": "ignore",
                "missing_bidi_pin": "warning",
                "missing_input_pin": "warning",
                "missing_power_pin": "error",
                "missing_unit": "warning",
                "multiple_net_names": "warning",
                "net_not_bus_member": "error",
                "no_connect_connected": "warning",
                "no_connect_dangling": "warning",
                "pin_not_connected": "error",
                "pin_not_driven": "error",
                "pin_to_pin": "warning",
                "power_pin_not_driven": "error",
                "similar_labels": "warning",
                "simulation_model_issue": "ignore",
                "single_global_label": "ignore",
                "unannotated": "error",
                "unit_value_mismatch": "error",
                "unresolved_variable": "error",
                "wire_dangling": "error",
            },
        },
        "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},
        "meta": {"filename": f"{PROJ_NAME}.kicad_pro", "version": 1},
        "net_settings": {
            "classes": [
                {
                    "bus_width": 12,
                    "clearance": 0.2,
                    "diff_pair_gap": 0.25,
                    "diff_pair_via_gap": 0.25,
                    "diff_pair_width": 0.2,
                    "line_style": 0,
                    "microvia_diameter": 0.3,
                    "microvia_drill": 0.1,
                    "name": "Default",
                    "pcb_color": "rgba(0, 0, 0, 0.000)",
                    "schematic_color": "rgba(0, 0, 0, 0.000)",
                    "track_width": 0.25,
                    "via_diameter": 0.6,
                    "via_drill": 0.3,
                    "wire_width": 6,
                }
            ],
            "meta": {"version": 3},
            "net_colors": None,
            "netclass_assignments": None,
            "netclass_patterns": [],
        },
        "pcbnew": {"last_paths": {}, "page_layout_descr_file": ""},
        "schematic": {
            "annotate_start_num": 0,
            "drawing": {
                "dashed_lines_dash_length_ratio": 12.0,
                "dashed_lines_gap_length_ratio": 3.0,
                "default_line_thickness": 6.0,
                "default_text_size": 50.0,
                "field_names": [],
                "intersheets_ref_own_page": False,
                "intersheets_ref_prefix": "",
                "intersheets_ref_short": False,
                "intersheets_ref_show": False,
                "intersheets_ref_suffix": "",
                "junction_size_choice": 3,
                "label_size_ratio": 0.375,
                "pin_symbol_size": 25.0,
                "text_offset_ratio": 0.15,
            },
            "legacy_lib_dir": "",
            "legacy_lib_list": [],
            "meta": {"version": 1},
            "net_format_name": "",
            "page_layout_descr_file": "",
            "plot_directory": "",
            "spice_current_sheet_as_root": False,
            "spice_external_command": 'spice "%I"',
            "spice_model_current_sheet_as_root": True,
            "spice_save_all_currents": False,
            "spice_save_all_voltages": False,
            "subpart_first_id": 65,
            "subpart_id_separator": 0,
        },
        "sheets": [[ROOT_UUID, "Root"]],
        "text_variables": {},
    }
    path = os.path.join(OUT_DIR, f"{PROJ_NAME}.kicad_pro")
    with open(path, "w") as f:
        json.dump(pro, f, indent=2)
    print(f"Wrote {path}")


# =============================================================================
# SCHEMATIC GENERATOR
# =============================================================================

def sym_pin(ptype, x, y, angle, length, name, num):
    return (
        f'        (pin {ptype} line (at {x:.2f} {y:.2f} {angle}) (length {length:.2f})\n'
        f'          (name "{name}" (effects (font (size 1.27 1.27))))\n'
        f'          (number "{num}" (effects (font (size 1.27 1.27))))\n'
        f'        )\n'
    )


def make_lib_symbols():
    """Create clean self-contained library symbols on a strict 2.54mm grid."""
    # 1. BlackPill Left Header (1x20) & Right Header (1x20) as separate clean symbols
    # Left header J1: pins 1..20 on right side (x=+5.08, angle=180, length=2.54)
    j1_names = [
        "PB12", "PB13", "PB14", "PB15", "PA8", "PA9", "PA10", "PA11", "PA12", "PA15",
        "PB3", "PB4", "PB5", "PB6", "PB7", "PB8", "PB9", "5V_USB", "GND", "3V3"
    ]
    j2_names = [
        "5V_USB", "GND", "3V3", "PB10", "PB2", "PB1", "PB0", "PA7", "PA6", "PA5",
        "PA4", "PA3", "PA2", "PA1", "PA0", "NRST", "PC15", "PC14", "PC13", "VBAT"
    ]

    def make_header_sym(lib_name, ref_prefix, pin_names, pin_side="right"):
        n = len(pin_names)
        top_y = (n - 1) * 1.27
        # Align top pin to multiple of 2.54: make pin 1 at y = (n//2)*2.54, step -2.54
        y0 = (n // 2) * 2.54
        y_top_box = y0 + 2.54
        y_bot_box = y0 - (n - 1) * 2.54 - 2.54
        w = 7.62
        s = f'    (symbol "Custom:{lib_name}" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)\n'
        s += f'      (property "Reference" "{ref_prefix}" (at 0 {y_top_box + 2.54:.2f} 0) (effects (font (size 1.27 1.27))))\n'
        s += f'      (property "Value" "{lib_name}" (at 0 {y_bot_box - 2.54:.2f} 0) (effects (font (size 1.27 1.27))))\n'
        s += f'      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))\n'
        s += f'      (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))\n'
        s += f'      (symbol "{lib_name}_0_1"\n'
        s += f'        (rectangle (start {-w:.2f} {y_top_box:.2f}) (end {w:.2f} {y_bot_box:.2f}) (stroke (width 0.254) (type default)) (fill (type background)))\n'
        s += f'      )\n'
        s += f'      (symbol "{lib_name}_1_1"\n'
        for idx, pname in enumerate(pin_names):
            py = y0 - idx * 2.54
            if pin_side == "right":
                s += sym_pin("passive", w + 2.54, py, 180, 2.54, pname, str(idx + 1))
            else:
                s += sym_pin("passive", -(w + 2.54), py, 0, 2.54, pname, str(idx + 1))
        s += f'      )\n    )\n'
        return s

    # Resistor (vertical: pins at (0, 3.81) down 1.27, (0, -3.81) up 1.27 -> wait, 3.81 is 1.5*2.54!
    # To keep pins STRICTLY on 2.54mm grid, put pins at (0, 5.08) and (0, -5.08) with length 2.54!
    r_sym = '''    (symbol "Custom:R" (pin_numbers hide) (pin_names (offset 0)) (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "R" (at 2.54 1.27 0) (effects (font (size 1.27 1.27)) (justify left)))
      (property "Value" "R" (at 2.54 -1.27 0) (effects (font (size 1.27 1.27)) (justify left)))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "R_0_1"
        (rectangle (start -1.016 2.54) (end 1.016 -2.54) (stroke (width 0.254) (type default)) (fill (type none)))
      )
      (symbol "R_1_1"
        (pin passive line (at 0 5.08 270) (length 2.54) (name "~" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))
        (pin passive line (at 0 -5.08 90) (length 2.54) (name "~" (effects (font (size 1.27 1.27)))) (number "2" (effects (font (size 1.27 1.27)))))
      )
    )
'''

    # Capacitor (vertical: pins at (0, 5.08) and (0, -5.08))
    c_sym = '''    (symbol "Custom:C" (pin_numbers hide) (pin_names (offset 0.254)) (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "C" (at 2.54 1.27 0) (effects (font (size 1.27 1.27)) (justify left)))
      (property "Value" "C" (at 2.54 -1.27 0) (effects (font (size 1.27 1.27)) (justify left)))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "C_0_1"
        (polyline (pts (xy -2.032 0.762) (xy 2.032 0.762)) (stroke (width 0.508) (type default)) (fill (type none)))
        (polyline (pts (xy -2.032 -0.762) (xy 2.032 -0.762)) (stroke (width 0.508) (type default)) (fill (type none)))
      )
      (symbol "C_1_1"
        (pin passive line (at 0 5.08 270) (length 4.318) (name "~" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))
        (pin passive line (at 0 -5.08 90) (length 4.318) (name "~" (effects (font (size 1.27 1.27)))) (number "2" (effects (font (size 1.27 1.27)))))
      )
    )
'''

    # Polarized Capacitor (vertical: pin 1 (+) at (0, 5.08), pin 2 (-) at (0, -5.08))
    cp_sym = '''    (symbol "Custom:CP" (pin_numbers hide) (pin_names (offset 0.254)) (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "C" (at 2.54 1.27 0) (effects (font (size 1.27 1.27)) (justify left)))
      (property "Value" "CP" (at 2.54 -1.27 0) (effects (font (size 1.27 1.27)) (justify left)))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "CP_0_1"
        (rectangle (start -2.032 1.27) (end 2.032 0.508) (stroke (width 0.254) (type default)) (fill (type none)))
        (rectangle (start -2.032 -0.508) (end 2.032 -1.27) (stroke (width 0.254) (type default)) (fill (type outline)))
        (polyline (pts (xy -1.778 2.286) (xy -1.016 2.286)) (stroke (width 0.254) (type default)) (fill (type none)))
        (polyline (pts (xy -1.397 2.667) (xy -1.397 1.905)) (stroke (width 0.254) (type default)) (fill (type none)))
      )
      (symbol "CP_1_1"
        (pin passive line (at 0 5.08 270) (length 3.81) (name "+" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))
        (pin passive line (at 0 -5.08 90) (length 3.81) (name "-" (effects (font (size 1.27 1.27)))) (number "2" (effects (font (size 1.27 1.27)))))
      )
    )
'''

    # LED (vertical: pin 2 Anode at (0, 5.08), pin 1 Cathode at (0, -5.08))
    led_sym = '''    (symbol "Custom:LED" (pin_numbers hide) (pin_names (offset 1.016) hide) (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "D" (at 2.54 1.27 0) (effects (font (size 1.27 1.27)) (justify left)))
      (property "Value" "LED" (at 2.54 -1.27 0) (effects (font (size 1.27 1.27)) (justify left)))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "LED_0_1"
        (polyline (pts (xy -1.27 1.27) (xy 1.27 1.27) (xy 0 -1.27) (xy -1.27 1.27)) (stroke (width 0.254) (type default)) (fill (type none)))
        (polyline (pts (xy -1.27 -1.27) (xy 1.27 -1.27)) (stroke (width 0.254) (type default)) (fill (type none)))
      )
      (symbol "LED_1_1"
        (pin passive line (at 0 5.08 270) (length 3.81) (name "A" (effects (font (size 1.27 1.27)))) (number "2" (effects (font (size 1.27 1.27)))))
        (pin passive line (at 0 -5.08 90) (length 3.81) (name "K" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))
      )
    )
'''

    # Push Button (vertical: pin 1 at (0, 5.08), pin 2 at (0, -5.08))
    sw_sym = '''    (symbol "Custom:SW_Push" (pin_numbers hide) (pin_names (offset 1.016) hide) (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "SW" (at 2.54 1.27 0) (effects (font (size 1.27 1.27)) (justify left)))
      (property "Value" "SW_Push" (at 2.54 -1.27 0) (effects (font (size 1.27 1.27)) (justify left)))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "SW_Push_0_1"
        (circle (center 0 2.032) (radius 0.508) (stroke (width 0.254) (type default)) (fill (type none)))
        (circle (center 0 -2.032) (radius 0.508) (stroke (width 0.254) (type default)) (fill (type none)))
        (polyline (pts (xy -1.524 2.032) (xy -1.524 -2.032)) (stroke (width 0.254) (type default)) (fill (type none)))
      )
      (symbol "SW_Push_1_1"
        (pin passive line (at 0 5.08 270) (length 2.54) (name "1" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))
        (pin passive line (at 0 -5.08 90) (length 2.54) (name "2" (effects (font (size 1.27 1.27)))) (number "2" (effects (font (size 1.27 1.27)))))
      )
    )
'''

    # Power symbols (+3V3, +5V_SERVO, GND)
    def make_pwr_sym(name, up=True):
        if up:
            draw = '''        (polyline (pts (xy -0.762 1.27) (xy 0 2.54) (xy 0.762 1.27)) (stroke (width 0.254) (type default)) (fill (type none)))
        (polyline (pts (xy 0 0) (xy 0 2.54)) (stroke (width 0.254) (type default)) (fill (type none)))'''
            val_y = 3.81
        else:
            draw = '''        (polyline (pts (xy 0 0) (xy 0 -1.27) (xy 1.27 -1.27) (xy 0 -2.54) (xy -1.27 -1.27) (xy 0 -1.27)) (stroke (width 0.254) (type default)) (fill (type none)))'''
            val_y = -3.81
        return f'''    (symbol "CustomPwr:{name}" (power) (pin_numbers hide) (pin_names (offset 0) hide) (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "#PWR" (at 0 {val_y * -1:.2f} 0) (effects (font (size 1.27 1.27)) hide))
      (property "Value" "{name}" (at 0 {val_y:.2f} 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "{name}_0_1"
{draw}
      )
      (symbol "{name}_1_1"
        (pin power_in line (at 0 0 90) (length 0) (name "{name}" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))
      )
    )
'''

    pwr_flag_sym = '''    (symbol "CustomPwr:PWR_FLAG" (power) (pin_numbers hide) (pin_names (offset 0) hide) (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "#FLG" (at 0 1.905 0) (effects (font (size 1.27 1.27)) hide))
      (property "Value" "PWR_FLAG" (at 0 3.81 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "PWR_FLAG_0_1"
        (polyline (pts (xy 0 0) (xy 0 1.27) (xy -1.016 1.905) (xy 0 2.54) (xy 1.016 1.905) (xy 0 1.27)) (stroke (width 0.254) (type default)) (fill (type none)))
      )
      (symbol "PWR_FLAG_1_1"
        (pin power_out line (at 0 0 90) (length 0) (name "pwr" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))
      )
    )
'''

    # Unified 40-pin STM32F411CEU6 BlackPill Symbol (Pins 1-20 on Left, 21-40 on Right)
    def make_blackpill_sym():
        y0 = 10 * 2.54  # 25.4
        y_top_box = y0 + 2.54
        y_bot_box = y0 - 19 * 2.54 - 2.54
        w = 12.70
        s = '    (symbol "Custom:STM32F411CEU6_BlackPill" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)\n'
        s += f'      (property "Reference" "U" (at 0 {y_top_box + 2.54:.2f} 0) (effects (font (size 1.524 1.524) bold)))\n'
        s += f'      (property "Value" "STM32F411CEU6_BlackPill" (at 0 {y_bot_box - 2.54:.2f} 0) (effects (font (size 1.27 1.27) bold)))\n'
        s += '      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))\n'
        s += '      (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))\n'
        s += '      (symbol "STM32F411CEU6_BlackPill_0_1"\n'
        s += f'        (rectangle (start {-w:.2f} {y_top_box:.2f}) (end {w:.2f} {y_bot_box:.2f}) (stroke (width 0.35) (type default)) (fill (type background)))\n'
        s += f'        (rectangle (start -3.81 {y_top_box:.2f}) (end 3.81 {y_top_box - 3.81:.2f}) (stroke (width 0.20) (type default)) (fill (type none)))\n'
        s += f'        (text "USB-C" (at 0 {y_top_box - 1.905:.2f} 0) (effects (font (size 1.0 1.0))))\n'
        s += '        (text "STM32F411\\nBlackPill" (at 0 2.54 0) (effects (font (size 1.524 1.524) bold)))\n'
        s += '      )\n'
        s += '      (symbol "STM32F411CEU6_BlackPill_1_1"\n'
        for idx, pname in enumerate(j1_names):
            py = y0 - idx * 2.54
            s += sym_pin("passive", -(w + 2.54), py, 0, 2.54, pname, str(idx + 1))
        for idx, pname in enumerate(j2_names):
            py = y0 - idx * 2.54
            s += sym_pin("passive", w + 2.54, py, 180, 2.54, pname, str(idx + 21))
        s += '      )\n    )\n'
        return s

    bme_sym = make_header_sym("BME280_MOD", "J", ["VCC", "GND", "SCL", "SDA", "CSB", "SDO"], pin_side="left")
    servo_sym = make_header_sym("SG90_SERVO", "J", ["GND", "5V", "SIG"], pin_side="left")
    pwr5v_sym = make_header_sym("EXT_5V_2A", "J", ["+5V_IN", "GND"], pin_side="right")
    scope_sym = make_header_sym("SCOPE_TP", "J", ["PA8_PWM", "GND"], pin_side="left")

    return (
        "  (lib_symbols\n"
        + make_blackpill_sym() + bme_sym + servo_sym + pwr5v_sym + scope_sym
        + r_sym + c_sym + cp_sym + led_sym + sw_sym
        + make_pwr_sym("+3V3", True)
        + make_pwr_sym("+5V_SERVO", True)
        + make_pwr_sym("GND", False)
        + pwr_flag_sym
        + "  )\n"
    )


def write_schematic():
    items = []
    pwr_counter = [1]
    flg_counter = [1]

    def add_sym(lib_id, ref, val, x, y, angle=0, fp="", pin_count=2, ref_off=(3.81, -1.27), val_off=(3.81, 1.27)):
        u = uid()
        is_pwr = lib_id.startswith("CustomPwr:")
        if is_pwr:
            if lib_id == "CustomPwr:PWR_FLAG":
                ref = f"#FLG{flg_counter[0]:02d}"
                flg_counter[0] += 1
            else:
                ref = f"#PWR{pwr_counter[0]:02d}"
                pwr_counter[0] += 1
        rx, ry = x + ref_off[0], y + ref_off[1]
        vx, vy = x + val_off[0], y + val_off[1]
        ref_hide = " hide" if is_pwr else ""
        ref_just = " (justify left)" if (not is_pwr and ref_off[0] > 0) else (" (justify right)" if (not is_pwr and ref_off[0] < 0) else "")
        val_just = " (justify left)" if (not is_pwr and val_off[0] > 0) else (" (justify right)" if (not is_pwr and val_off[0] < 0) else "")
        f_sz = "1.05 1.05" if (not is_pwr and ref_off[0] != 0) else "1.27 1.27"
        s = f'  (symbol (lib_id "{lib_id}") (at {x:.2f} {y:.2f} {angle}) (unit 1)\n'
        s += f'    (exclude_from_sim no) (in_bom {"no" if is_pwr else "yes"}) (on_board {"no" if is_pwr else "yes"}) (dnp no)\n'
        s += f'    (uuid "{u}")\n'
        s += f'    (property "Reference" "{ref}" (at {rx:.2f} {ry:.2f} 0) (effects (font (size {f_sz})){ref_just}{ref_hide}))\n'
        s += f'    (property "Value" "{val}" (at {vx:.2f} {vy:.2f} 0) (effects (font (size {f_sz})){val_just}))\n'
        s += f'    (property "Footprint" "{fp}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) hide))\n'
        s += f'    (property "Datasheet" "" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) hide))\n'
        for p in range(1, pin_count + 1):
            s += f'    (pin "{p}" (uuid "{uid()}"))\n'
        s += f'    (instances (project "{PROJ_NAME}" (path "/{ROOT_UUID}" (reference "{ref}") (unit 1))))\n'
        s += '  )\n'
        items.append(s)

    def add_wire(x1, y1, x2, y2):
        items.append(
            f'  (wire (pts (xy {x1:.2f} {y1:.2f}) (xy {x2:.2f} {y2:.2f}))\n'
            f'    (stroke (width 0) (type default)) (uuid "{uid()}")\n'
            f'  )\n'
        )

    def add_junction(x, y):
        items.append(f'  (junction (at {x:.2f} {y:.2f}) (diameter 0) (color 0 0 0 0) (uuid "{uid()}"))\n')

    def add_nc(x, y):
        items.append(f'  (no_connect (at {x:.2f} {y:.2f}) (uuid "{uid()}"))\n')

    def add_label(text, x, y, angle=0):
        items.append(
            f'  (global_label "{text}" (shape bidirectional) (at {x:.2f} {y:.2f} {angle})\n'
            f'    (effects (font (size 0.95 0.95)) (justify {"left" if angle == 0 else "right"}))\n'
            f'    (uuid "{uid()}")\n'
            f'    (property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.0 1.0)) hide))\n'
            f'  )\n'
        )

    def add_text(text, x, y, size=2.0):
        items.append(
            f'  (text "{text}" (exclude_from_sim no) (at {x:.2f} {y:.2f} 0)\n'
            f'    (effects (font (size {size:.2f} {size:.2f}) bold) (justify left))\n'
            f'    (uuid "{uid()}")\n'
            f'  )\n'
        )

    # Title banner
    add_text("STM32F411CEU6 BlackPill - Akilli Ev Kontrol Sistemi", 25.4, 17.78, 2.54)

    # -------------------------------------------------------------------------
    # BLOCK 1: Unified STM32F411CEU6 BlackPill Module (U1 — 40 Pins)
    # -------------------------------------------------------------------------
    add_text("1. STM32F411CEU6 BLACKPILL (U1)", 45.72, 27.94, 1.778)
    u1_x, u1_y = 76.20, 68.58
    add_sym("Custom:STM32F411CEU6_BlackPill", "U1", "STM32F411CEU6_BlackPill", u1_x, u1_y, 0,
            "CustomFP:STM32F411_BlackPill_40P", 40,
            ref_off=(0, -30.48), val_off=(0, 27.94))

    # Left side pins (1..20): x = u1_x - 15.24 = 60.96, y = 43.18 + idx*2.54
    left_net_map = {
        0: ("BTN_STOP", "label"),          # PB12 (Pin 1)
        1: ("BTN_MOD", "label"),           # PB13 (Pin 2)
        2: ("LED_GREEN_PB14", "label"),    # PB14 (Pin 3)
        3: ("LED_RED_PB15", "label"),      # PB15 (Pin 4)
        4: ("PWM_PA8", "label"),           # PA8  (Pin 5)
        13: ("I2C1_SCL", "label"),         # PB6  (Pin 14)
        14: ("I2C1_SDA", "label"),         # PB7  (Pin 15)
        15: ("PWM_SERVO_50HZ", "label"),   # PB8  (Pin 16)
        18: ("GND", "gnd"),                # GND  (Pin 19)
        19: ("+3V3", "3v3"),               # 3V3  (Pin 20)
    }
    for idx in range(20):
        px = u1_x - 15.24
        py = 43.18 + idx * 2.54
        if idx in left_net_map:
            name, kind = left_net_map[idx]
            if kind == "label":
                add_wire(px, py, px - 10.16, py)
                add_label(name, px - 10.16, py, 180)
            elif kind == "gnd":
                add_wire(px, py, px - 20.32, py)
                add_sym("CustomPwr:GND", "#PWR", "GND", px - 20.32, py, 0, "", 1, (0, 2.54), (0, 5.08))
            elif kind == "3v3":
                add_wire(px, py, px - 7.62, py)
                add_wire(px - 7.62, py, px - 7.62, py + 10.16)
                add_wire(px - 7.62, py + 10.16, px - 10.16, py + 10.16)
                add_sym("CustomPwr:+3V3", "#PWR", "+3V3", px - 10.16, py + 10.16, 0, "", 1, (0, -2.54), (0, -5.08))
        else:
            add_nc(px, py)

    # Right side pins (21..40, physical top-to-bottom: 5V, GND, 3V3, PB10, ..., PA1, PA0, NRST, C15, C14, C13, VBAT)
    right_net_map = {
        1: ("GND", "gnd"),                 # GND  (Pin 22)
        2: ("+3V3", "3v3"),                # 3V3  (Pin 23)
        13: ("ADC_LDR", "label"),          # PA1  (Pin 34)
    }
    for idx in range(20):
        px = u1_x + 15.24
        py = 43.18 + idx * 2.54
        if idx in right_net_map:
            name, kind = right_net_map[idx]
            add_wire(px, py, px + 7.62, py)
            if kind == "label":
                add_label(name, px + 7.62, py, 0)
            elif kind == "gnd":
                add_wire(px + 7.62, py, px + 7.62, py - 5.08)
                add_wire(px + 7.62, py - 5.08, px + 15.24, py - 5.08)
                add_sym("CustomPwr:GND", "#PWR", "GND", px + 15.24, py - 5.08, 0, "", 1, (0, 2.54), (0, 5.08))
            elif kind == "3v3":
                add_wire(px + 7.62, py, px + 22.86, py)
                add_sym("CustomPwr:+3V3", "#PWR", "+3V3", px + 22.86, py, 0, "", 1, (0, -2.54), (0, -5.08))
        else:
            add_nc(px, py)

    # -------------------------------------------------------------------------
    # BLOCK 2: BME280 I2C1 Sensor Module (Top Right)
    # -------------------------------------------------------------------------
    add_text("2. BME280 I2C1 SENSOR (ADDR 0x76)", 147.32, 27.94, 1.778)
    bme_x, bme_y = 182.88, 48.26
    # n=6 -> y0 = 3*2.54 = 7.62 -> pin 1 at y = 48.26 - 7.62 = 40.64, pins on left at x = 182.88 - 10.16 = 172.72
    add_sym("Custom:BME280_MOD", "J3", "BME280_MOD", bme_x, bme_y, 0,
            "Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical", 6,
            ref_off=(0, -12.70), val_off=(0, 10.16))
    bpx = bme_x - 10.16
    # Pin 1: VCC (+3V3) at 40.64
    add_wire(bpx, 40.64, bpx - 10.16, 40.64)
    add_wire(bpx - 10.16, 40.64, bpx - 10.16, 35.56)
    add_sym("CustomPwr:+3V3", "#PWR", "+3V3", bpx - 10.16, 35.56, 0, "", 1, (0, -2.54), (0, -5.08))
    # Pin 2: GND at 43.18
    add_wire(bpx, 43.18, bpx - 5.08, 43.18)
    add_wire(bpx - 5.08, 43.18, bpx - 5.08, 60.96)
    add_sym("CustomPwr:GND", "#PWR", "GND", bpx - 5.08, 60.96, 0, "", 1, (0, 2.54), (0, 5.08))
    # Pin 3: SCL at 45.72
    add_wire(bpx, 45.72, bpx - 17.78, 45.72)
    add_label("I2C1_SCL", bpx - 17.78, 45.72, 180)
    # Pin 4: SDA at 48.26
    add_wire(bpx, 48.26, bpx - 17.78, 48.26)
    add_label("I2C1_SDA", bpx - 17.78, 48.26, 180)
    # Pin 5: CSB (+3V3 -> I2C mode) at 50.80
    add_wire(bpx, 50.80, bpx - 10.16, 50.80)
    add_wire(bpx - 10.16, 50.80, bpx - 10.16, 40.64)
    add_junction(bpx - 10.16, 40.64)
    # Pin 6: SDO (GND -> 0x76 address) at 53.34
    add_wire(bpx, 53.34, bpx - 5.08, 53.34)
    add_junction(bpx - 5.08, 53.34)

    # -------------------------------------------------------------------------
    # BLOCK 3: LDR Voltage Divider (PA1 / ADC1_IN1)
    # -------------------------------------------------------------------------
    add_text("3. LDR LIGHT SENSOR (ADC1_IN1)", 147.32, 71.12, 1.778)
    add_sym("Custom:R", "R_LDR", "LDR", 160.02, 83.82, 0, "OptoDevice:R_LDR_5.0x4.1mm_P3mm_Vertical", 2)
    add_sym("CustomPwr:+3V3", "#PWR", "+3V3", 160.02, 78.74, 0, "", 1, (0, -2.54), (0, -5.08))
    add_sym("Custom:R", "R1", "10k", 160.02, 99.06, 0, "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal", 2)
    add_sym("CustomPwr:GND", "#PWR", "GND", 160.02, 104.14, 0, "", 1, (0, 2.54), (0, 5.08))
    add_wire(160.02, 88.90, 160.02, 93.98)
    add_wire(160.02, 91.44, 170.18, 91.44)
    add_junction(160.02, 91.44)
    add_label("ADC_LDR", 170.18, 91.44, 0)

    # -------------------------------------------------------------------------
    # BLOCK 4: PA8 1kHz PWM (<=30C %50, >30C %0) -> Blue LED + RC Filter (4.7k / 10uF)
    # -------------------------------------------------------------------------
    add_text("4. TIM1 PA8 1kHz PWM (BLUE LED & RC FILTER)", 200.66, 71.12, 1.55)
    r2_x, r2_y = 213.36, 86.36
    add_sym("Custom:R", "R2", "1k", r2_x, r2_y, 90, "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal", 2,
            ref_off=(0, -3.81), val_off=(0, 3.81))
    add_wire(r2_x - 10.16, r2_y, r2_x - 5.08, r2_y)
    add_label("PWM_PA8", r2_x - 10.16, r2_y, 180)
    # LED D3 (BLUE_PWM_LED) at (223.52, 96.52): Anode at (223.52, 91.44), Cathode at (223.52, 101.60)
    fan_x = 223.52
    add_wire(r2_x + 5.08, r2_y, fan_x, r2_y)
    add_wire(fan_x, r2_y, fan_x, 91.44)
    add_sym("Custom:LED", "D3", "BLUE_PWM_LED", fan_x, 96.52, 0, "LED_THT:LED_D5.0mm", 2, ref_off=(3.81, -1.27), val_off=(3.81, 1.27))
    add_sym("CustomPwr:GND", "#PWR", "GND", fan_x, 101.60, 0, "", 1, (0, 2.54), (0, 5.08))

    # RC Low-Pass Filter Branch (R5 4.7k + C1 10uF electrolytic -> V_PWM_FILTERED)
    add_label("PWM_PA8", 241.30, 86.36, 180)
    add_wire(241.30, 86.36, 246.38, 86.36)
    add_sym("Custom:R", "R5", "4.7k", 251.46, 86.36, 90, "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal", 2,
            ref_off=(0, -3.81), val_off=(0, 3.81))
    add_wire(256.54, 86.36, 264.16, 86.36)
    add_label("V_PWM_FILTERED", 264.16, 86.36, 0)
    add_wire(264.16, 86.36, 264.16, 91.44)
    add_sym("Custom:CP", "C1", "10uF", 264.16, 96.52, 0, "Capacitor_THT:CP_Radial_D8.0mm_P3.50mm", 2, ref_off=(4.45, -1.27), val_off=(4.45, 1.27))
    add_sym("CustomPwr:GND", "#PWR", "GND", 264.16, 101.60, 0, "", 1, (0, 2.54), (0, 5.08))

    # -------------------------------------------------------------------------
    # BLOCK 5: SG90 Servo & Separate 5V USB Power Bank (Bottom Right)
    # -------------------------------------------------------------------------
    add_text("5. SG90 SERVO & SEPARATE 5V USB POWER BANK", 147.32, 119.38, 1.778)
    # USB Power Bank Header J4 at (154.94, 134.62), pins on right (165.10) at 132.08 (+5V) and 134.62 (GND)
    add_sym("Custom:EXT_5V_2A", "J4", "USB_POWER_BANK", 154.94, 134.62, 0,
            "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical", 2,
            ref_off=(0, -7.62), val_off=(0, 5.08))
    add_wire(165.10, 132.08, 175.26, 132.08)
    add_wire(175.26, 132.08, 175.26, 129.54)
    add_sym("CustomPwr:+5V_SERVO", "#PWR", "+5V_SERVO", 175.26, 129.54, 0, "", 1, (0, -2.54), (0, -5.08))
    add_wire(165.10, 134.62, 172.72, 134.62)
    add_wire(172.72, 134.62, 172.72, 144.78)
    add_sym("CustomPwr:GND", "#PWR", "GND", 172.72, 144.78, 0, "", 1, (0, 2.54), (0, 5.08))

    # SG90 Header J5 (direct PB8 signal connection, no series resistor or external capacitors)
    # J5 at (264.16, 134.62), n=3 -> pins on left (254.00) at 132.08 (GND), 134.62 (5V), 137.16 (SIG)
    add_sym("Custom:SG90_SERVO", "J5", "SG90_SERVO", 264.16, 134.62, 0,
            "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical", 3,
            ref_off=(0, -7.62), val_off=(0, 7.62))
    # GND pin 1
    add_wire(254.00, 132.08, 251.46, 132.08)
    add_wire(251.46, 132.08, 251.46, 152.40)
    add_sym("CustomPwr:GND", "#PWR", "GND", 251.46, 152.40, 0, "", 1, (0, 2.54), (0, 5.08))
    # +5V pin 2
    add_wire(254.00, 134.62, 236.22, 134.62)
    add_wire(236.22, 134.62, 236.22, 129.54)
    add_sym("CustomPwr:+5V_SERVO", "#PWR", "+5V_SERVO", 236.22, 129.54, 0, "", 1, (0, -2.54), (0, -5.08))
    # SIG pin 3 direct from PB8 (PWM_SERVO_50HZ)
    add_wire(254.00, 137.16, 248.92, 137.16)
    add_wire(248.92, 137.16, 248.92, 144.78)
    add_wire(248.92, 144.78, 236.22, 144.78)
    add_label("PWM_SERVO_50HZ", 236.22, 144.78, 180)
    add_text("Power-bank GND tied to BlackPill GND; +5V rails not tied.", 154.94, 152.40, 1.27)

    # -------------------------------------------------------------------------
    # BLOCK 6: Status LEDs (PB14 Green OK, PB15 Red Fault) & Buttons (PB12, PB13)
    # -------------------------------------------------------------------------
    add_text("6. STATUS LEDs (PB14/PB15) & BUTTONS (PB12/PB13)", 25.4, 119.38, 1.778)
    # Green LED (Sensors OK) at x = 40.64
    add_label("LED_GREEN_PB14", 38.10, 127.00, 180)
    add_wire(38.10, 127.00, 40.64, 127.00)
    add_wire(40.64, 127.00, 40.64, 129.54)
    add_sym("Custom:R", "R3", "1k", 40.64, 134.62, 0, "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal", 2)
    add_sym("Custom:LED", "D1", "GREEN_OK", 40.64, 147.32, 0, "LED_THT:LED_D5.0mm", 2)
    add_wire(40.64, 139.70, 40.64, 142.24)
    add_sym("CustomPwr:GND", "#PWR", "GND", 40.64, 152.40, 0, "", 1, (0, 2.54), (0, 5.08))

    # Red LED (Sensor Fault) at x = 71.12
    add_label("LED_RED_PB15", 68.58, 127.00, 180)
    add_wire(68.58, 127.00, 71.12, 127.00)
    add_wire(71.12, 127.00, 71.12, 129.54)
    add_sym("Custom:R", "R4", "1k", 71.12, 134.62, 0, "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal", 2)
    add_sym("Custom:LED", "D2", "RED_FAULT", 71.12, 147.32, 0, "LED_THT:LED_D5.0mm", 2)
    add_wire(71.12, 139.70, 71.12, 142.24)
    add_sym("CustomPwr:GND", "#PWR", "GND", 71.12, 152.40, 0, "", 1, (0, 2.54), (0, 5.08))

    # STOP Button (PB12) at x = 101.60
    add_label("BTN_STOP", 99.06, 127.00, 180)
    add_wire(99.06, 127.00, 101.60, 127.00)
    add_wire(101.60, 127.00, 101.60, 129.54)
    add_sym("Custom:SW_Push", "SW1", "STOP_PB12", 101.60, 134.62, 0, "Button_Switch_THT:SW_PUSH_6mm", 2)
    add_sym("CustomPwr:GND", "#PWR", "GND", 101.60, 139.70, 0, "", 1, (0, 2.54), (0, 5.08))

    # MOD / ARM Button (PB13) at x = 127.00
    add_label("BTN_MOD", 124.46, 127.00, 180)
    add_wire(124.46, 127.00, 127.00, 127.00)
    add_wire(127.00, 127.00, 127.00, 129.54)
    add_sym("Custom:SW_Push", "SW2", "MOD_ARM_PB13", 127.00, 134.62, 0, "Button_Switch_THT:SW_PUSH_6mm", 2)
    add_sym("CustomPwr:GND", "#PWR", "GND", 127.00, 139.70, 0, "", 1, (0, 2.54), (0, 5.08))

    # -------------------------------------------------------------------------
    # BLOCK 7: Power Flags for Clean ERC (0 Errors, 0 Warnings)
    # -------------------------------------------------------------------------
    add_text("7. POWER FLAGS (ERC)", 25.4, 165.10, 1.524)
    # +3V3 PWR_FLAG
    add_sym("CustomPwr:+3V3", "#PWR", "+3V3", 33.02, 172.72, 0, "", 1, (0, -2.54), (0, -5.08))
    add_wire(33.02, 172.72, 33.02, 177.80)
    add_sym("CustomPwr:PWR_FLAG", "#FLG", "PWR_FLAG", 33.02, 177.80, 180, "", 1, (0, 2.54), (0, 5.08))
    # +5V_SERVO PWR_FLAG
    add_sym("CustomPwr:+5V_SERVO", "#PWR", "+5V_SERVO", 53.34, 172.72, 0, "", 1, (0, -2.54), (0, -5.08))
    add_wire(53.34, 172.72, 53.34, 177.80)
    add_sym("CustomPwr:PWR_FLAG", "#FLG", "PWR_FLAG", 53.34, 177.80, 180, "", 1, (0, 2.54), (0, 5.08))
    # GND PWR_FLAG
    add_sym("CustomPwr:GND", "#PWR", "GND", 73.66, 177.80, 0, "", 1, (0, 2.54), (0, 5.08))
    add_wire(73.66, 172.72, 73.66, 177.80)
    add_sym("CustomPwr:PWR_FLAG", "#FLG", "PWR_FLAG", 73.66, 172.72, 0, "", 1, (0, -2.54), (0, -5.08))

    sch = (
        '(kicad_sch\n'
        '  (version 20231120)\n'
        '  (generator "smarthome_gen")\n'
        '  (generator_version "1.0")\n'
        f'  (uuid "{ROOT_UUID}")\n'
        '  (paper "A4")\n'
        '  (title_block\n'
        '    (title "STM32F411 Smart Home Control System")\n'
        '    (date "2026-12-10")\n'
        '    (rev "3.0")\n'
        '  )\n'
        + make_lib_symbols()
        + "".join(items)
        + '  (sheet_instances (path "/" (page "1")))\n'
        ')\n'
    )
    path = os.path.join(OUT_DIR, f"{PROJ_NAME}.kicad_sch")
    with open(path, "w") as f:
        f.write(sch)
    print(f"Wrote {path}")


# =============================================================================
# PCB GENERATOR (85mm x 68mm, 2-Layer, Star Ground, IPC-2221 Track Widths)
# =============================================================================

NETS = {
    0: "",
    1: "GND",
    2: "+3V3",
    3: "+5V_SERVO",
    4: "BTN_STOP",
    5: "BTN_MOD",
    6: "PWM_PA8",
    7: "I2C1_SCL",
    8: "I2C1_SDA",
    9: "ADC_LDR",
    10: "PA8_LED_ANODE",
    11: "PWM_SERVO_50HZ",
    12: "SERVO_SIG",
    13: "LED_GREEN_PB14",
    14: "LED_RED_PB15",
    15: "LED_GREEN_ANODE",
    16: "LED_RED_ANODE",
}
NET_ID = {v: k for k, v in NETS.items()}


def fp_tht_pinheader(ref, val, x, y, n, pad_nets, angle=0, ref_off=(0, -3.0), val_off=(0, 3.0)):
    """1xN vertical 2.54mm pin header, Pin 1 at (0,0), Pin k at (0, (k-1)*2.54)."""
    s = f'  (footprint "CustomFP:PinHeader_1x{n:02d}_P2.54mm_Vertical" (layer "F.Cu") (at {x:.3f} {y:.3f} {angle})\n'
    s += f'    (property "Reference" "{ref}" (at {ref_off[0]:.2f} {ref_off[1]:.2f} 0) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 1 1) (thickness 0.15))))\n'
    s += f'    (property "Value" "{val}" (at {val_off[0]:.2f} {val_off[1]:.2f} 0) (layer "F.Fab") (uuid "{uid()}") (effects (font (size 1 1) (thickness 0.15))))\n'
    # Silkscreen outline
    y_end = (n - 1) * 2.54 + 1.27
    s += f'    (fp_rect (start -1.33 -1.33) (end 1.33 {y_end:.3f}) (stroke (width 0.12) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid()}"))\n'
    for i in range(n):
        py = i * 2.54
        net_name = pad_nets.get(i + 1, "")
        nid = NET_ID.get(net_name, 0)
        shape = "rect" if i == 0 else "oval"
        net_str = f'(net {nid} "{net_name}")' if nid > 0 else ""
        s += f'    (pad "{i+1}" thru_hole {shape} (at 0 {py:.3f}) (size 1.7 1.7) (drill 1.0) (layers "*.Cu" "*.Mask") {net_str} (uuid "{uid()}"))\n'
    s += '  )\n'
    return s


def fp_2pin(fp_name, ref, val, x, y, pitch, net1, net2, angle=0, drill=0.8, pad_size=1.6, box=(1.5, 1.5), polarized=False, ref_off=None):
    """Generic 2-pin THT component: pin 1 at (0,0), pin 2 at (pitch, 0) in local coords."""
    short_fp = fp_name.split(":")[-1]
    rx, ry = ref_off if ref_off is not None else (pitch / 2, -box[1] - 2.4)
    s = f'  (footprint "CustomFP:{short_fp}" (layer "F.Cu") (at {x:.3f} {y:.3f} {angle})\n'
    s += f'    (property "Reference" "{ref}" (at {rx:.2f} {ry:.2f} 0) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 0.9 0.9) (thickness 0.15))))\n'
    s += f'    (property "Value" "{val}" (at {pitch/2:.2f} {box[1]+1.6:.2f} 0) (layer "F.Fab") (uuid "{uid()}") (effects (font (size 0.9 0.9) (thickness 0.15))))\n'
    s += f'    (fp_rect (start {-box[0]:.2f} {-box[1]:.2f}) (end {pitch + box[0]:.2f} {box[1]:.2f}) (stroke (width 0.12) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid()}"))\n'
    n1 = NET_ID.get(net1, 0)
    n2 = NET_ID.get(net2, 0)
    sh1 = "rect" if polarized else "circle"
    s += f'    (pad "1" thru_hole {sh1} (at 0 0) (size {pad_size:.2f} {pad_size:.2f}) (drill {drill:.2f}) (layers "*.Cu" "*.Mask") (net {n1} "{net1}") (uuid "{uid()}"))\n'
    s += f'    (pad "2" thru_hole circle (at {pitch:.3f} 0) (size {pad_size:.2f} {pad_size:.2f}) (drill {drill:.2f}) (layers "*.Cu" "*.Mask") (net {n2} "{net2}") (uuid "{uid()}"))\n'
    s += '  )\n'
    return s


def fp_mounting_hole(ref, x, y):
    return (
        f'  (footprint "CustomFP:MountingHole_3.2mm_M3" (layer "F.Cu") (at {x:.3f} {y:.3f})\n'
        f'    (property "Reference" "{ref}" (at 0 -3.0 0) (layer "F.Fab") (uuid "{uid()}") (effects (font (size 1 1) (thickness 0.15))))\n'
        f'    (property "Value" "M3" (at 0 3.0 0) (layer "F.Fab") (uuid "{uid()}") (effects (font (size 1 1) (thickness 0.15))))\n'
        f'    (pad "" np_thru_hole circle (at 0 0) (size 3.2 3.2) (drill 3.2) (layers "*.Cu" "*.Mask") (uuid "{uid()}"))\n'
        f'  )\n'
    )


def write_pcb():
    # Board outline: (100, 50) to (192, 122) -> 92 mm x 72 mm
    bx0, by0, bx1, by1 = 100.0, 50.0, 192.0, 122.0

    fps = []
    segs = []
    vias = []

    def seg(x1, y1, x2, y2, width, layer, net_name):
        nid = NET_ID[net_name]
        segs.append(
            f'  (segment (start {x1:.3f} {y1:.3f}) (end {x2:.3f} {y2:.3f}) '
            f'(width {width:.2f}) (layer "{layer}") (net {nid}) (uuid "{uid()}"))\n'
        )

    def via(x, y, net_name):
        nid = NET_ID[net_name]
        vias.append(
            f'  (via (at {x:.3f} {y:.3f}) (size 0.6) (drill 0.3) (layers "F.Cu" "B.Cu") (net {nid}) (uuid "{uid()}"))\n'
        )

    def poly_route(pts, width, layer, net_name):
        for i in range(len(pts) - 1):
            seg(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], width, layer, net_name)

    # Mounting holes at 4 corners (inset 4mm)
    for idx, (mx, my) in enumerate([(bx0 + 4, by0 + 4), (bx1 - 4, by0 + 4), (bx0 + 4, by1 - 4), (bx1 - 4, by1 - 4)], 1):
        fps.append(fp_mounting_hole(f"H{idx}", mx, my))

    # -------------------------------------------------------------------------
    # BlackPill Headers: J1 (Left) at x=136.0, J2 (Right) at x=151.24 (exact 15.24mm spacing!)
    # Pin 1 at y = 60.0 -> Pin 20 at y = 60.0 + 19*2.54 = 108.26
    # -------------------------------------------------------------------------
    j1x, j1y = 136.0, 60.0
    j2x, j2y = 151.24, 60.0

    j1_nets = {
        1: "BTN_STOP",        # PB12 (Pin 1,  y=60.00)
        2: "BTN_MOD",         # PB13 (Pin 2,  y=62.54)
        3: "LED_GREEN_PB14",  # PB14 (Pin 3,  y=65.08)
        4: "LED_RED_PB15",    # PB15 (Pin 4,  y=67.62)
        5: "PWM_PA8",         # PA8  (Pin 5,  y=70.16)
        14: "I2C1_SCL",       # PB6  (Pin 14, y=93.02)
        15: "I2C1_SDA",       # PB7  (Pin 15, y=95.56)
        16: "PWM_SERVO_50HZ", # PB8  (Pin 16, y=98.10)
        19: "GND",            # GND  (Pin 19, y=105.72)
        20: "+3V3",           # 3V3  (Pin 20, y=108.26)
    }
    j2_nets = {
        2: "GND",             # GND  (Pin 22, y=62.54)
        3: "+3V3",            # 3V3  (Pin 23, y=65.08)
        14: "ADC_LDR",        # PA1  (Pin 34, y=93.02)
    }
    # Unified 40-pin STM32F411CEU6 BlackPill Module Footprint (U1)
    def fp_blackpill_u1(x, y, left_nets, right_nets):
        s = f'  (footprint "CustomFP:STM32F411_BlackPill_40P" (layer "F.Cu") (at {x:.3f} {y:.3f} 0)\n'
        s += f'    (property "Reference" "U1" (at 7.62 -4.0 0) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 1.1 1.1) (thickness 0.18))))\n'
        s += f'    (property "Value" "STM32F411CEU6_BlackPill" (at 7.62 53.5 0) (layer "F.Fab") (uuid "{uid()}") (effects (font (size 1.0 1.0) (thickness 0.15))))\n'
        # Full BlackPill board silkscreen contour + USB-C outline
        s += f'    (fp_rect (start -1.6 -2.5) (end 16.84 50.8) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid()}"))\n'
        s += f'    (fp_rect (start 3.12 -2.5) (end 12.12 2.5) (stroke (width 0.12) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid()}"))\n'
        for i in range(20):
            py = i * 2.54
            ln = left_nets.get(i + 1, "")
            lid = NET_ID.get(ln, 0)
            lnet = f'(net {lid} "{ln}")' if lid > 0 else ""
            s += f'    (pad "{i+1}" thru_hole {"rect" if i == 0 else "oval"} (at 0 {py:.3f}) (size 1.7 1.7) (drill 1.0) (layers "*.Cu" "*.Mask") {lnet} (uuid "{uid()}"))\n'
            rn = right_nets.get(i + 1, "")
            rid = NET_ID.get(rn, 0)
            rnet = f'(net {rid} "{rn}")' if rid > 0 else ""
            s += f'    (pad "{i+21}" thru_hole oval (at 15.24 {py:.3f}) (size 1.7 1.7) (drill 1.0) (layers "*.Cu" "*.Mask") {rnet} (uuid "{uid()}"))\n'
        s += '  )\n'
        return s

    fps.append(fp_blackpill_u1(j1x, j1y, j1_nets, j2_nets))

    # -------------------------------------------------------------------------
    # LEFT SIDE OF BOARD (x = 104 .. 132):
    # - SW1 (PB12) & SW2 (PB13) top-left
    # - RC Filter (R2, C1) & Scope Header (J6) mid-left (PA8)
    # - BME280 (J3), Pull-ups (R6, R7), Decoupling (C4) bottom-left (PB6/PB7)
    # -------------------------------------------------------------------------
    # SW1 (STOP): pin 1 at (124, 58.0) -> BTN_STOP, pin 2 at (118, 58.0) -> GND
    fps.append(fp_2pin("Button_Switch_THT:SW_PUSH_6mm", "SW1", "STOP_PB12", 124.0, 58.0, 6.0, "BTN_STOP", "GND", 180, 1.0, 1.8, (1.5, 2.0)))
    poly_route([(j1x, 60.0), (130.0, 60.0), (128.0, 58.0), (124.0, 58.0)], 0.25, "F.Cu", "BTN_STOP")

    # SW2 (MOD/ARM): pin 1 at (124, 66.0) -> BTN_MOD, pin 2 at (118, 66.0) -> GND
    fps.append(fp_2pin("Button_Switch_THT:SW_PUSH_6mm", "SW2", "MOD_ARM_PB13", 124.0, 66.0, 6.0, "BTN_MOD", "GND", 180, 1.0, 1.8, (1.5, 2.0)))
    poly_route([(j1x, 62.54), (128.5, 62.54), (125.04, 66.0), (124.0, 66.0)], 0.25, "F.Cu", "BTN_MOD")

    # PA8 1kHz Ref PWM LED Series Resistor R2 (220 Ohm): pin 1 at (126.0, 75.5) = PWM_PA8, pin 2 at (115.84, 75.5) = PA8_LED_ANODE
    fps.append(fp_2pin("Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal", "R2", "220", 126.0, 75.5, 10.16, "PWM_PA8", "PA8_LED_ANODE", 180, 0.8, 1.6, (1.2, 1.4)))
    poly_route([(j1x, 70.16), (131.34, 70.16), (126.0, 75.5)], 0.25, "F.Cu", "PWM_PA8")

    # D3 (PA8_REF_LED) at (115.84, 84.54), angle=90 -> pin 1 (Cathode, GND) at (115.84, 84.54), pin 2 (Anode, PA8_LED_ANODE) at (115.84, 82.00)
    fps.append(fp_2pin("LED_THT:LED_D5.0mm", "D3", "PA8_REF_LED", 115.84, 84.54, 2.54, "GND", "PA8_LED_ANODE", 90, 0.9, 1.7, (1.8, 2.2), polarized=True))
    poly_route([(115.84, 75.5), (115.84, 82.0)], 0.25, "F.Cu", "PA8_LED_ANODE")

    # J6 (SCOPE_TP: 1=PWM_PA8, 2=GND) at (107.0, 75.5)
    fps.append(fp_tht_pinheader("J6", "SCOPE_TP", 107.0, 75.5, 2, {1: "PWM_PA8", 2: "GND"}, 0, (0, -2.5), (0, 5.5)))
    poly_route([(126.0, 75.5), (126.0, 72.0), (107.0, 72.0), (107.0, 75.5)], 0.25, "F.Cu", "PWM_PA8")

    # BME280 Header J3 (1x6) at (107.0, 93.02):
    fps.append(fp_tht_pinheader("J3", "BME280_MOD", 107.0, 93.02, 6,
                                {1: "+3V3", 2: "GND", 3: "I2C1_SCL", 4: "I2C1_SDA", 5: "+3V3", 6: "GND"},
                                0, (0, -2.5), (0, 15.5)))

    fps.append(fp_2pin("Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal", "R6", "4.7k", 119.5, 98.10, 10.16, "I2C1_SCL", "+3V3", 270, 0.8, 1.6, (1.2, 1.4)))
    fps.append(fp_2pin("Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal", "R7", "4.7k", 127.0, 98.10, 10.16, "I2C1_SDA", "+3V3", 270, 0.8, 1.6, (1.2, 1.4)))
    fps.append(fp_2pin("Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P2.50mm", "C4", "100nF", 114.0, 93.02, 2.54, "+3V3", "GND", 270, 0.8, 1.6, (1.4, 1.4)))

    poly_route([(j1x, 93.02), (124.5, 93.02), (119.5, 98.02), (119.5, 98.10), (107.0, 98.10)], 0.25, "F.Cu", "I2C1_SCL")
    poly_route([(j1x, 95.56), (129.54, 95.56), (127.0, 98.10)], 0.25, "F.Cu", "I2C1_SDA")
    poly_route([(127.0, 98.10), (124.46, 100.64), (107.0, 100.64)], 0.25, "F.Cu", "I2C1_SDA")

    poly_route([(j1x, 108.26), (127.0, 108.26), (119.5, 108.26), (114.0, 108.26), (114.0, 103.18), (107.0, 103.18)], 0.50, "F.Cu", "+3V3")
    poly_route([(107.0, 103.18), (103.5, 103.18), (103.5, 93.02), (107.0, 93.02), (114.0, 93.02)], 0.50, "F.Cu", "+3V3")

    # -------------------------------------------------------------------------
    # CENTER CROSSINGS & RIGHT SIDE OF BOARD (x = 155 .. 188):
    # - D1 (Green OK, PB14) & D2 (Red Fault, PB15) at y=67.5 / 75.5
    # - R_LDR + R1 (10k) on PA1 at y=83.0..93.02
    # - R5 (330) + SG90 Servo (J5) + External 5V/2A (J4) + C2/C3 + Star Ground at y=94..114
    # -------------------------------------------------------------------------
    # +3V3 link between U1 Left Pin 20 (136.0, 108.26) and Right Pin 23 (151.24, 65.08)
    poly_route([(j1x, 108.26), (136.0, 112.0), (143.62, 112.0), (143.62, 65.08), (j2x, 65.08)], 0.50, "F.Cu", "+3V3")

    # PB14 -> LED_GREEN_PB14: cross center on short B.Cu bridge -> pass gap y=68.89 -> R3/D1
    poly_route([(j1x, 65.08), (140.5, 65.08), (140.5, 68.89)], 0.25, "F.Cu", "LED_GREEN_PB14")
    via(140.5, 68.89, "LED_GREEN_PB14")
    poly_route([(140.5, 68.89), (147.5, 68.89)], 0.25, "B.Cu", "LED_GREEN_PB14")
    via(147.5, 68.89, "LED_GREEN_PB14")
    poly_route([(147.5, 68.89), (158.0, 68.89), (160.0, 66.89)], 0.25, "F.Cu", "LED_GREEN_PB14")

    fps.append(fp_2pin("Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal", "R3", "330", 160.0, 66.89, 10.16, "LED_GREEN_PB14", "LED_GREEN_ANODE", 0, 0.8, 1.6, (1.2, 1.4)))
    fps.append(fp_2pin("LED_THT:LED_D5.0mm", "D1", "GREEN_OK", 180.54, 66.89, 2.54, "GND", "LED_GREEN_ANODE", 180, 0.9, 1.7, (1.8, 2.2), polarized=True, ref_off=(1.27, 4.0)))
    poly_route([(170.16, 66.89), (178.0, 66.89)], 0.25, "F.Cu", "LED_GREEN_ANODE")

    # PB15 -> LED_RED_PB15: cross center on short B.Cu bridge -> pass gap y=73.97 -> R4/D2
    poly_route([(j1x, 67.62), (138.5, 67.62), (138.5, 73.97)], 0.25, "F.Cu", "LED_RED_PB15")
    via(138.5, 73.97, "LED_RED_PB15")
    poly_route([(138.5, 73.97), (147.5, 73.97)], 0.25, "B.Cu", "LED_RED_PB15")
    via(147.5, 73.97, "LED_RED_PB15")
    poly_route([(147.5, 73.97), (158.0, 73.97), (160.0, 74.5)], 0.25, "F.Cu", "LED_RED_PB15")

    fps.append(fp_2pin("Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal", "R4", "330", 160.0, 74.5, 10.16, "LED_RED_PB15", "LED_RED_ANODE", 0, 0.8, 1.6, (1.2, 1.4)))
    fps.append(fp_2pin("LED_THT:LED_D5.0mm", "D2", "RED_FAULT", 180.54, 74.5, 2.54, "GND", "LED_RED_ANODE", 180, 0.9, 1.7, (1.8, 2.2), polarized=True, ref_off=(1.27, -4.0)))
    poly_route([(170.16, 74.5), (178.0, 74.5)], 0.25, "F.Cu", "LED_RED_ANODE")

    # LDR Voltage Divider (PA1 = Pin 34 at 151.24, 93.02):
    # Bring +3V3 from Pin 23 (151.24, 65.08) via B.Cu to x=155.5, y=83.0 -> R_LDR
    poly_route([(j2x, 65.08), (155.5, 65.08)], 0.50, "F.Cu", "+3V3")
    via(155.5, 65.08, "+3V3")
    poly_route([(155.5, 65.08), (155.5, 83.0)], 0.50, "B.Cu", "+3V3")
    via(155.5, 83.0, "+3V3")
    poly_route([(155.5, 83.0), (162.0, 83.0)], 0.50, "F.Cu", "+3V3")

    fps.append(fp_2pin("OptoDevice:R_LDR_5.0x4.1mm_P3mm_Vertical", "R_LDR", "LDR", 162.0, 83.0, 3.0, "+3V3", "ADC_LDR", 270, 0.8, 1.6, (1.5, 1.5)))
    fps.append(fp_2pin("Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal", "R1", "10k", 162.0, 91.5, 10.16, "ADC_LDR", "GND", 0, 0.8, 1.6, (1.2, 1.4)))
    poly_route([(j2x, 93.02), (160.48, 93.02), (162.0, 91.5), (162.0, 86.0)], 0.25, "F.Cu", "ADC_LDR")

    # PB8 -> PWM_SERVO_50HZ (Pin 16 at 136.0, 98.10): cross center on short B.Cu bridge -> pass gap y=99.37 -> R5 -> J5
    poly_route([(j1x, 98.10), (139.5, 98.10), (139.5, 99.37)], 0.25, "F.Cu", "PWM_SERVO_50HZ")
    via(139.5, 99.37, "PWM_SERVO_50HZ")
    poly_route([(139.5, 99.37), (147.5, 99.37)], 0.25, "B.Cu", "PWM_SERVO_50HZ")
    via(147.5, 99.37, "PWM_SERVO_50HZ")
    poly_route([(147.5, 99.37), (160.0, 99.37)], 0.25, "F.Cu", "PWM_SERVO_50HZ")

    fps.append(fp_2pin("Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal", "R5", "330", 160.0, 99.37, 10.16, "PWM_SERVO_50HZ", "SERVO_SIG", 0, 0.8, 1.6, (1.2, 1.4)))
    fps.append(fp_tht_pinheader("J5", "SG90_SERVO", 184.0, 94.29, 3, {1: "GND", 2: "+5V_SERVO", 3: "SERVO_SIG"}, 0, (0, -2.5), (0, 8.0)))
    poly_route([(170.16, 99.37), (184.0, 99.37)], 0.25, "F.Cu", "SERVO_SIG")

    # External 5V/2A Header J4 (1x2) at (184.0, 111.5): 1=+5V_SERVO (111.5), 2=GND (114.04)
    fps.append(fp_tht_pinheader("J4", "EXT_5V_2A", 184.0, 111.5, 2, {1: "+5V_SERVO", 2: "GND"}, 0, (-3.2, 1.27), (0, 5.5)))
    # Bulk C2 (470uF) at (172.0, 106.5), angle=270 -> 1:+5V_SERVO (106.5), 2:GND (110.0)
    fps.append(fp_2pin("Capacitor_THT:CP_Radial_D8.0mm_P3.50mm", "C2", "470uF", 172.0, 106.5, 3.5, "+5V_SERVO", "GND", 270, 0.9, 1.8, (2.4, 2.4), polarized=True))
    # Ceramic C3 (100nF) at (184.0, 104.0), angle=270 -> 1:+5V_SERVO (104.0), 2:GND (106.54)
    fps.append(fp_2pin("Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P2.50mm", "C3", "100nF", 184.0, 104.0, 2.54, "+5V_SERVO", "GND", 270, 0.8, 1.6, (1.4, 1.4)))

    # IPC-2221 Heavy +5V_SERVO Power Trace (1.50 mm wide, direct short path above C2!)
    poly_route([(184.0, 111.5), (188.0, 111.5), (188.0, 96.83), (184.0, 96.83)], 1.50, "F.Cu", "+5V_SERVO")
    poly_route([(188.0, 104.0), (179.0, 104.0), (176.5, 106.5), (172.0, 106.5)], 1.50, "F.Cu", "+5V_SERVO")

    # Star-Ground high-current return on F.Cu (1.0 mm) below J4/C2 + 3 parallel GND stitching vias -> unbroken B.Cu GND plane
    poly_route([(184.0, 114.04), (172.0, 114.04), (172.0, 110.0)], 1.00, "F.Cu", "GND")
    via(179.0, 114.04, "GND")
    via(175.0, 114.04, "GND")
    poly_route([(184.0, 106.54), (181.5, 106.54)], 1.00, "F.Cu", "GND")
    via(181.5, 106.54, "GND")
    poly_route([(184.0, 94.29), (179.0, 94.29), (179.0, 91.5)], 1.00, "F.Cu", "GND")
    via(179.0, 91.5, "GND")

    # Board Edge.Cuts rectangle
    edge = (
        f'  (gr_rect (start {bx0:.2f} {by0:.2f}) (end {bx1:.2f} {by1:.2f}) '
        f'(stroke (width 0.15) (type solid)) (fill none) (layer "Edge.Cuts") (uuid "{uid()}"))\n'
    )

    # Silkscreen title & polarity labels
    silks = (
        f'  (gr_text "STM32F411 SMART HOME" (at 146.0 53.0 0) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 1.4 1.4) (thickness 0.22))))\n'
        f'  (gr_text "USB-C" (at 143.62 60.0 0) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 0.9 0.9) (thickness 0.15))))\n'
        f'  (gr_text "STM32F411\\nBlackPill" (at 143.62 86.0 0) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 1.1 1.1) (thickness 0.18))))\n'
        f'  (gr_text "SWD BOTTOM" (at 143.62 115.5 0) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 1.0 1.0) (thickness 0.15))))\n'
        f'  (gr_text "EXT 5V/2A ONLY" (at 177.0 118.5 0) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 0.9 0.9) (thickness 0.15))))\n'
    )

    # Unbroken B.Cu GND Copper Pour (Zone)
    gnd_zone = f'''  (zone (net 1) (net_name "GND") (layer "B.Cu") (uuid "{uid()}") (hatch edge 0.5)
    (connect_pads (clearance 0.3))
    (min_thickness 0.25)
    (filled_areas_thickness no)
    (fill yes (thermal_gap 0.3) (thermal_bridge_width 0.4))
    (polygon
      (pts
        (xy {bx0 + 0.5:.2f} {by0 + 0.5:.2f})
        (xy {bx1 - 0.5:.2f} {by0 + 0.5:.2f})
        (xy {bx1 - 0.5:.2f} {by1 - 0.5:.2f})
        (xy {bx0 + 0.5:.2f} {by1 - 0.5:.2f})
      )
    )
  )
'''

    nets_str = "".join(f'  (net {k} "{v}")\n' for k, v in NETS.items())

    pcb = (
        '(kicad_pcb\n'
        '  (version 20240108)\n'
        '  (generator "smarthome_gen")\n'
        '  (generator_version "1.0")\n'
        '  (general (thickness 1.6) (legacy_teardrops no))\n'
        '  (paper "A4")\n'
        '  (layers\n'
        '    (0 "F.Cu" signal)\n'
        '    (31 "B.Cu" signal)\n'
        '    (32 "B.Adhes" user "B.Adhesive")\n'
        '    (33 "F.Adhes" user "F.Adhesive")\n'
        '    (34 "B.Paste" user)\n'
        '    (35 "F.Paste" user)\n'
        '    (36 "B.SilkS" user "B.Silkscreen")\n'
        '    (37 "F.SilkS" user "F.Silkscreen")\n'
        '    (38 "B.Mask" user)\n'
        '    (39 "F.Mask" user)\n'
        '    (40 "Dwgs.User" user "User.Drawings")\n'
        '    (41 "Cmts.User" user "User.Comments")\n'
        '    (42 "Eco1.User" user "User.Eco1")\n'
        '    (43 "Eco2.User" user "User.Eco2")\n'
        '    (44 "Edge.Cuts" user)\n'
        '    (45 "Margin" user)\n'
        '    (46 "B.CrtYd" user "B.Courtyard")\n'
        '    (47 "F.CrtYd" user "F.Courtyard")\n'
        '    (48 "B.Fab" user)\n'
        '    (49 "F.Fab" user)\n'
        '  )\n'
        '  (setup\n'
        '    (pad_to_mask_clearance 0.05)\n'
        '    (allow_soldermask_bridges_in_footprints no)\n'
        '    (pcbplotparams (layerselection 0x00010fc_ffffffff) (plot_on_all_layers_selection 0x0000000_00000000) (disableapertmacros no) (usegerberextensions no) (usegerberattributes yes) (usegerberadvancedattributes yes) (creategerberjobfile yes) (dashed_line_dash_ratio 12.0) (dashed_line_gap_ratio 3.0) (svgprecision 4) (plotframeref no) (viasonmask no) (mode 1) (useauxorigin no) (hpglpennumber 1) (hpglpenspeed 20) (hpglpendiameter 15.0) (pdf_front_fp_property_popups yes) (pdf_back_fp_property_popups yes) (dxfpolygonmode yes) (dxfimperialunits yes) (dxfusepcbnewfont yes) (psnegative no) (psa4output no) (plotreference yes) (plotvalue yes) (plotfptext yes) (plotinvisibletext no) (sketchpadsonfab no) (subtractmaskfromsilk no) (outputformat 1) (mirror no) (drillshape 1) (scaleselection 1) (outputdirectory ""))\n'
        '  )\n'
        + nets_str
        + edge
        + silks
        + "".join(fps)
        + "".join(segs)
        + "".join(vias)
        + gnd_zone
        + ')\n'
    )
    path = os.path.join(OUT_DIR, f"{PROJ_NAME}.kicad_pcb")
    with open(path, "w") as f:
        f.write(pcb)
    print(f"Wrote {path}")


if __name__ == "__main__":
    os.makedirs(OUT_DIR, exist_ok=True)
    write_project_file()
    write_schematic()
    print("Done!")
