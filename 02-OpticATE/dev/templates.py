import copy
import json
from pathlib import Path

import yaml
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

root = Path(__file__).resolve().parents[1]
base = json.loads((root / "plans/SFP-LR.json").read_text(encoding="utf-8"))
sr = copy.deepcopy(base)
sr.update(model="SFP+-SR", revision="SR-01", attenuation=3)
sr["limits"]["tx"].update(min=-7.3, max=-1.0)
sr["limits"]["rx"].update(min=-11.1, max=-1.0)
sr["limits"]["sens"]["max"] = -11.1
(root / "plans/SFP-SR.yaml").write_text(
    yaml.safe_dump(sr, allow_unicode=True, sort_keys=False), encoding="utf-8"
)
p = copy.deepcopy(base)
p.update(model="SFP+", revision="HOT-01", temperature=60)
p["limits"]["sens"]["max"] = -14.4
w = Workbook()
s = w.active
s.title = "settings"
s.append(["key", "value"])
for k, v in p.items():
    if k != "limits":
        s.append([k, v])
t = w.create_sheet("limits")
t.append(["item", "min", "max", "unit"])
for k, v in p["limits"].items():
    t.append([k, v["min"], v["max"], v["unit"]])
for sh in w:
    sh.freeze_panes = "A2"
    for c in sh[1]:
        c.fill = PatternFill("solid", fgColor="12324B")
        c.font = Font(color="FFFFFF", bold=True)
        sh.column_dimensions[c.column_letter].width = 20
w.save(root / "plans/SFP-HOT.xlsx")

devices = {}
resources = {}
for i, (name, channels) in enumerate(
    {
        "OPM": {"TX": "dBm", "RX": "dBm"},
        "VOA": {"ATT": "dB"},
        "PSU": {"VOLT": "V"},
        "TEC": {"TEMP": "C"},
        "DMM": {"VOLT": "V", "BIAS": "mA", "TEMP": "C"},
        "BERT": {"BER": "ratio"},
    }.items(),
    1,
):
    props = {}
    for ch, u in channels.items():
        source = name in ["VOA", "PSU", "TEC"]
        props[ch] = {
            "default": "0",
            "getter": {
                "q": ("SOUR:" if source else "MEAS:") + ch + "?",
                "r": "{} " + u,
            },
            "setter": {"q": ("SOUR:" if source else "SIM:") + ch + " {:s}"},
            "specs": {"type": "str"},
        }
    devices[name] = {
        "eom": {"GPIB INSTR": {"q": "\\n", "r": "\\n"}},
        "error": "ERROR",
        "dialogues": [
            {"q": "*IDN?", "r": f"OpticATE,{name},SIM{i:02},1.0"},
            {"q": "*CLS"},
        ],
        "properties": props,
    }
    resources[f"GPIB0::{i}::INSTR"] = {"device": name}
(root / "ate/devices.yaml").write_text(
    yaml.safe_dump(
        dict(spec="1.0", devices=devices, resources=resources), sort_keys=False
    ),
    encoding="utf-8",
)
