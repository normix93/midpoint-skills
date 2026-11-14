#!/usr/bin/env python3
"""Validate the XML snippets embedded in the skills' Markdown files.

A snippet is checked when the line before its ```xml fence is a marker:
    <!-- validate: CorrelationDefinitionType 4.10 -->
The snippet's root element is validated as that complex type, for that midPoint version, with the same engine
as skills/mp-schema/scripts/validate_object.py. Usual prefixes (q, t, ri, mr, icfc, c, org, s) are pre-declared.
Exit code 1 if any snippet has errors (warnings are printed but allowed).
"""
from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills" / "mp-schema" / "scripts"))
import validate_object as vo  # noqa: E402

NS = {
    "": vo.C_NS, "c": vo.C_NS,
    "q": "http://prism.evolveum.com/xml/ns/public/query-3",
    "t": "http://prism.evolveum.com/xml/ns/public/types-3",
    "ri": "http://midpoint.evolveum.com/xml/ns/public/resource/instance-3",
    "mr": "http://prism.evolveum.com/xml/ns/public/matching-rule-3",
    "icfc": "http://midpoint.evolveum.com/xml/ns/public/connector/icf-1/connector-schema-3",
    "org": "http://midpoint.evolveum.com/xml/ns/public/common/org-3",
    "s": "http://midpoint.evolveum.com/xml/ns/public/model/scripting-3",
    "xsi": "http://www.w3.org/2001/XMLSchema-instance",
}
MARKER = re.compile(r"<!-- validate: (\w+) ([\d.]+) -->\n```xml\n(.*?)```", re.S)


def declare(snippet: str) -> str:
    decl = " ".join(f'xmlns{":" + p if p else ""}="{u}"' for p, u in NS.items())
    m = re.search(r"<([\w:]+)", snippet)
    if not m:
        return snippet
    head = snippet[: m.end()]
    rest = snippet[m.end():]
    # keep namespaces the snippet declares itself
    for p in list(NS):
        if re.search(rf'xmlns{":" + p if p else ""}=', rest.split(">", 1)[0]):
            decl = re.sub(rf'xmlns{":" + p if p else ""}="[^"]*" ?', "", decl)
    return head + " " + decl + rest


def run() -> int:
    data = {}
    for f in (ROOT / "skills" / "mp-schema" / "scripts").glob("schema-*.json"):
        data[f.stem.split("schema-", 1)[1]] = json.loads(f.read_text(encoding="utf-8"))
    failures = checked = 0
    for md in sorted((ROOT / "skills").rglob("*.md")):
        text = md.read_text(encoding="utf-8")
        for m in MARKER.finditer(text):
            tname, version, snippet = m.groups()
            line = text[: m.start()].count("\n") + 1
            checked += 1
            label = f"{md.relative_to(ROOT)}:{line} ({tname}, {version})"
            if version not in data:
                print(f"FAIL {label}: version not bundled")
                failures += 1
                continue
            try:
                root = ET.fromstring(declare(snippet.strip()))
            except ET.ParseError as e:
                print(f"FAIL {label}: not well-formed: {e}")
                failures += 1
                continue
            others = {v: d for v, d in data.items() if v != version}
            val = vo.Validator(data[version], version, others)
            if tname not in data[version]["types"]:
                print(f"FAIL {label}: unknown type")
                failures += 1
                continue
            val.walk(root, tname, "/" + root.tag.split("}")[-1])
            errs = [x for x in val.findings if x[0] == "ERROR"]
            warns = [x for x in val.findings if x[0] == "WARNING"]
            if errs:
                failures += 1
                print(f"FAIL {label}")
                for lvl, path, msg in errs + warns:
                    print(f"     {lvl} {path}: {msg}")
            elif warns:
                print(f"WARN {label}: " + "; ".join(msg for _, _, msg in warns))
    print(f"{checked} snippet(s) checked, {failures} failing")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(run())
