#!/usr/bin/env python3
"""Check the connector configuration of midPoint resource XML files (stdlib only).

  check_connector_config.py resource.xml [more.xml ...] [--connector com.evolveum.polygon.connector.csv.CsvConnector]

What it checks, for the Evolveum connectors in connector-properties.json (LDAP, Active Directory, CSV, MS Graph):
  * the connector is identified (from connectorRef's filter `connectorType = "..."`, or --connector);
  * every element under icfc:configurationProperties is a real property of that connector
    (typos and properties of another connector are errors, with "did you mean");
  * required properties are present;
  * the configurationProperties namespace ends with the connector class name;
  * secrets (GuardedString) are not written as plain text (warning: use <t:clearValue> or a secret provider).
Unknown connectors are reported and skipped. Exit code 1 if any error.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
C_NS = "http://midpoint.evolveum.com/xml/ns/public/common/common-3"
ICFC = "http://midpoint.evolveum.com/xml/ns/public/connector/icf-1/connector-schema-3"
T_NS = "http://prism.evolveum.com/xml/ns/public/types-3"
Q_NS = "http://prism.evolveum.com/xml/ns/public/query-3"


def local(tag: str) -> str:
    return tag.split("}", 1)[-1]


def ns(tag: str) -> str:
    return tag[1:].split("}", 1)[0] if tag.startswith("{") else ""


def connector_type(resource) -> str | None:
    ref = resource.find(f"{{{C_NS}}}connectorRef")
    if ref is None:
        return None
    text = " ".join(t.text or "" for t in ref.iter(f"{{{Q_NS}}}text"))
    m = re.search(r"connectorType\s*=\s*['\"]([\w.$]+)['\"]", text)
    if m:
        return m.group(1)
    for eq in ref.iter(f"{{{Q_NS}}}equal"):  # legacy XML filter
        path = eq.find(f"{{{Q_NS}}}path")
        val = eq.find(f"{{{Q_NS}}}value")
        if path is not None and val is not None and "connectorType" in (path.text or ""):
            return (val.text or "").strip()
    return None


def check(path: Path, forced: str | None, catalog: dict) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    root = ET.parse(path).getroot()
    resources = [root] if local(root.tag) == "resource" else list(root.iter(f"{{{C_NS}}}resource"))
    if not resources:
        return [("ERROR", "no <resource> element found")]
    for res in resources:
        name = (res.findtext(f"{{{C_NS}}}name") or "?").strip()
        props = res.find(f"{{{C_NS}}}connectorConfiguration/{{{ICFC}}}configurationProperties")
        if props is None:
            if res.findtext(f"{{{C_NS}}}abstract") != "true" and res.find(f"{{{C_NS}}}super") is None:
                out.append(("WARNING", f"[{name}] no icfc:configurationProperties (fine only for templates/inheriting resources)"))
            continue
        ctype = forced or connector_type(res)
        if not ctype:
            out.append(("WARNING", f"[{name}] cannot tell the connector (connectorRef by OID?); use --connector"))
            continue
        spec = catalog.get(ctype)
        if not spec:
            known = ", ".join(sorted(c.rsplit(".", 1)[-1] for c in catalog))
            out.append(("INFO", f"[{name}] {ctype}: no bundled property list (known: {known}); not checked"))
            continue
        cls = ctype.rsplit(".", 1)[-1]
        names = set(spec["properties"])
        seen = set()
        for child in props:
            if not isinstance(child.tag, str):
                continue
            pname, pns = local(child.tag), ns(child.tag)
            if not pns.endswith("/" + ctype) and not pns.endswith("/" + cls):
                out.append(("WARNING", f"[{name}] <{pname}> namespace '{pns}' does not end with '{ctype}'"))
            if pname not in names:
                hint = difflib.get_close_matches(pname, names, n=1)
                elsewhere = [c.rsplit('.', 1)[-1] for c, s in catalog.items() if c != ctype and pname in s["properties"]]
                msg = f"[{name}] '{pname}' is not a property of {cls} ({spec['release']})"
                if hint:
                    msg += f"; did you mean '{hint[0]}'?"
                if elsewhere:
                    msg += f" (it exists in {', '.join(elsewhere)})"
                elif not hint:
                    msg += "; it may belong to an older connector release or a different connector"
                out.append(("ERROR", msg))
                continue
            seen.add(pname)
            if spec["properties"][pname]["type"] == "GuardedString" and child.find(f"{{{T_NS}}}clearValue") is None \
                    and child.find(f"{{{T_NS}}}encryptedData") is None and child.find(f"{{{T_NS}}}externalData") is None \
                    and (child.text or "").strip():
                out.append(("WARNING", f"[{name}] '{pname}' is a secret: wrap it as <t:clearValue> (midPoint encrypts it on import)"))
        is_template = (res.findtext(f"{{{C_NS}}}abstract") or "").strip() == "true"
        for pname, p in sorted(spec["properties"].items()):
            if p["required"] and pname not in seen and not is_template:
                out.append(("ERROR", f"[{name}] required property '{pname}' is missing for {cls}"))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--connector", help="fully qualified connectorType, when connectorRef uses an OID")
    a = ap.parse_args()
    catalog = json.loads((HERE / "connector-properties.json").read_text(encoding="utf-8"))
    failed = False
    for f in a.files:
        try:
            findings = check(Path(f), a.connector, catalog)
        except ET.ParseError as e:
            findings = [("ERROR", f"XML parse error: {e}")]
        errors = sum(1 for lvl, _ in findings if lvl == "ERROR")
        failed |= errors > 0
        for lvl, msg in findings:
            print(f"  {lvl} {msg}")
        print(f"{f}: {'FAIL' if errors else 'OK'} ({errors} error(s), "
              f"{sum(1 for l, _ in findings if l == 'WARNING')} warning(s))")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
