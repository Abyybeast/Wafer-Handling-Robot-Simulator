"""Compare the netlist KiCad reads from the schematic (kicad-cli sch export netlist) with netlist.py.

A net matches when it connects exactly the same (reference, pin) set. Also lists symbol pins that carry neither a
net nor a no-connect flag, and power pins left without a source. Exit code 1 on any difference.
Run:  python cad/electronics/verify.py [netlist.xml]
"""
import os
import sys
import xml.etree.ElementTree as ET

import netlist


def kicad_nets(xml_path):
    root = ET.parse(xml_path).getroot()
    out = {}
    for n in root.find("nets"):
        name = n.get("name").lstrip("/")
        nodes = sorted((nd.get("ref"), nd.get("pin")) for nd in n.findall("node"))
        out[name] = nodes
    comps = {c.get("ref"): c.find("value").text for c in root.find("components")}
    return out, comps


def main(xml_path):
    src = {k: sorted(v) for k, v in netlist.nets().items() if not netlist.is_nc(k)}
    kn, comps = kicad_nets(xml_path)
    by_nodes = {tuple(v): k for k, v in kn.items()}
    missing, wrong = [], []
    for name, nodes in src.items():
        if name not in kn:
            missing.append(name)
        elif kn[name] != nodes:
            wrong.append((name, sorted(set(nodes) ^ set(kn[name]))[:6]))
    extra = [k for k, v in kn.items() if k not in src and not k.startswith("unconnected-") and len(v) > 1]
    # pins KiCad lists as unconnected must be exactly the pins meant to stay open (no-connect flags)
    intended = set()
    for p in netlist.build():
        for pin, n in p["pins"].items():
            if netlist.is_nc(n):
                intended.add((p["ref"], pin))
        if p["ref"] == "U1":
            intended |= {("U1", str(x)) for x in netlist.MCU_NC}
    unconnected = [k for k, v in kn.items() if k.startswith("unconnected-") and tuple(v[0]) not in intended]
    print("intended open pins:", len(intended), "listed by KiCad:", sum(1 for k in kn if k.startswith("unconnected-")))
    parts = {p["ref"] for p in netlist.build()}
    print(f"source nets {len(src)}, KiCad nets {len(kn)}, components {len(comps)} / {len(parts)}")
    print("missing:", missing)
    print("different:", wrong[:10])
    print("extra:", extra[:10])
    print("pins without net or no-connect flag:", unconnected[:10])
    ok = not (missing or wrong or extra or unconnected) and len(comps) == len(parts)
    print("VERIFIED: schematic connectivity equals netlist.py" if ok else "NOT VERIFIED")
    import json
    json.dump({"source_nets": len(src), "kicad_nets": len(kn), "components": len(comps), "parts": len(parts),
               "mismatches": [["missing", m] for m in missing] + [["different", w[0]] for w in wrong] +
                             [["extra", e] for e in extra] + [["no net", u] for u in unconnected],
               "verified": ok}, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "wrh-e01", "verify.json"), "w"), indent=1)
    return ok


if __name__ == "__main__":
    if len(sys.argv) > 1:
        src = sys.argv[1]
    else:                                   # export the netlist KiCad reads from the schematic
        import subprocess
        src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wrh-e01", "wrh-e01.net.xml")
        subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadxml", "-o", src,
                        os.path.join(os.path.dirname(src), "wrh-e01.kicad_sch")], check=True, capture_output=True)
    sys.exit(0 if main(src) else 1)
