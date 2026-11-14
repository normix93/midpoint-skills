#!/usr/bin/env python3
"""Validate midPoint object XML (resource, role, user, task, system configuration, ...) against the schema
generated from midPoint's own XSDs, for a chosen version. Stdlib only.

  validate_object.py resource.xml [more.xml ...] [--version 4.8|4.10] [--strict] [--quiet]

Checks
  ERROR    unknown element for its parent type (typos, wrong nesting, element from another version)
  ERROR    invalid enumeration value (e.g. <strength>strongest</strength>, <situation>matched</situation>)
  ERROR    element marked removed in the schema
  WARNING  element deprecated in the target version (with the version that deprecated it)
  WARNING  element newer than the target version ("since 4.9" while validating for 4.8)
  INFO     experimental element
It does not evaluate expressions, check OIDs/references, connector configuration properties, resource-specific
attributes (ri:...) or query filter semantics. --strict turns warnings into a non-zero exit code.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
C_NS = "http://midpoint.evolveum.com/xml/ns/public/common/common-3"
XSI_TYPE = "{http://www.w3.org/2001/XMLSchema-instance}type"
# Namespaces whose content is validated with the common schema (scripting and capabilities have their own XSDs,
# included in the generated data under their local names).
CHECKED_NS = {
    C_NS,
    "http://midpoint.evolveum.com/xml/ns/public/resource/capabilities-3",
    "http://midpoint.evolveum.com/xml/ns/public/model/scripting-3",
}
# Types whose content is free-form or defined elsewhere: do not descend.
OPAQUE_TYPES = {"anyType", "any", "ExtensionType", "ShadowAttributesType", "ConfigurationPropertiesType",
                "SearchFilterType", "QueryType", "ItemPathType", "ScriptExpressionEvaluatorType.code", "RawType",
                "ConnectorConfigurationType", "XmlSchemaType", "SchemaDefinitionType", "PolyStringType",
                "ProtectedStringType", "ProtectedByteArrayType", "ObjectDeltaType", "ItemDeltaType",
                "ObjectModificationType", "ShadowAssociationsType", "ShadowReferenceAttributesType",
                "ShadowAssociationValueType", "ObjectReferenceType.filter", "LocalizableMessageType",
                "PolyStringTranslationType", "SimpleCapabilitiesType", "EvaluatedPolicyRuleType"}


def versions() -> list[str]:
    vs = [p.stem.split("schema-", 1)[1] for p in HERE.glob("schema-*.json")]
    return sorted(vs, key=lambda v: tuple(int(x) for x in v.split(".")))


def vt(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v)[:2]) or (0,)


Q_TEXT = "{http://prism.evolveum.com/xml/ns/public/query-3}text"


def load_query_linter():
    """Use mp-query-rest's linter for <q:text> filters when the skill is installed next to this one."""
    lint_dir = HERE.parent.parent / "mp-query-rest" / "scripts"
    if not (lint_dir / "lint_query.py").exists():
        return None
    sys.path.insert(0, str(lint_dir))
    try:
        import lint_query  # type: ignore
        return lint_query
    except Exception:
        return None


class Validator:
    def __init__(self, data: dict, version: str, others: dict | None = None):
        self.d = data
        self.others = {v: Validator(d, v) for v, d in (others or {}).items()}
        self.version = version
        self.findings: list[tuple[str, str, str]] = []
        self.groups: dict[str, list[str]] = {}
        for n, e in data["elements"].items():
            if e.get("g"):
                self.groups.setdefault(e["g"], []).append(n)
        self.by_local: dict[str, list[str]] = {}
        for n in data["elements"]:
            self.by_local.setdefault(n.split(":")[-1], []).append(n)
        self._cache: dict[str, dict] = {}
        self.qlint = load_query_linter()
        self.qvocab = None
        if self.qlint:
            try:
                self.qvocab = self.qlint.load_vocab(version if (self.qlint.HERE / "api-data.json").exists() else None)[1]
            except SystemExit:
                self.qvocab = self.qlint.load_vocab(None)[1]
        authz_file = HERE / "authz-data.json"
        self.authz_all = json.loads(authz_file.read_text(encoding="utf-8")) if authz_file.exists() else {}
        self.authz = self.authz_all.get(version, {})

    # element name -> (type, flags) for a complex type, including inherited elements and substitution groups
    def children(self, tname: str) -> dict:
        if tname in self._cache:
            return self._cache[tname]
        out: dict = {}
        cur, seen, has_any = tname, set(), False
        while cur and cur in self.d["types"] and cur not in seen:
            seen.add(cur)
            for name, typ, mn, mx, flags, _doc in self.d["types"][cur]["e"]:
                if name == "(any)":
                    has_any = True
                    continue
                if typ.startswith("ref:"):  # element declared as ref="tns:x": take the global element's type
                    ref = typ[4:]
                    keys = self.by_local.get(ref, [])
                    typ = self.d["elements"][ref]["t"] if ref in self.d["elements"] else (
                        self.d["elements"][keys[0]]["t"] if keys else "(ref)")
                elif typ == "(ref)":
                    keys = self.by_local.get(name, [])
                    if keys:
                        typ = self.d["elements"][keys[0] if name in keys else keys[0]]["t"]
                        if name in self.d["elements"]:
                            typ = self.d["elements"][name]["t"]
                out.setdefault(name, (typ, flags))
                for member in self.groups.get(name, []):  # substitution group head
                    e = self.d["elements"][member]
                    out.setdefault(member.split(":")[-1], (e["t"], e["x"]))
            cur = self.d["types"][cur]["b"]
        out["__any__"] = has_any
        self._cache[tname] = out
        return out

    def add(self, level: str, path: str, msg: str) -> None:
        self.findings.append((level, path, msg))

    def check_flags(self, path: str, name: str, flags: str) -> None:
        if not flags:
            return
        if "REMOVED" in flags:
            self.add("ERROR", path, f"<{name}> is {flags.lower()} in the schema")
            return
        m = re.search(r"since (\d+\.\d+)", flags)
        if m and "DEPRECATED since" not in flags[: m.start() + 20] and vt(m.group(1)) > vt(self.version):
            self.add("WARNING", path, f"<{name}> exists only since {m.group(1)} (validating for {self.version})")
        dm = re.search(r"DEPRECATED(?: since (\d+\.\d+))?", flags)
        if dm and (not dm.group(1) or vt(dm.group(1)) <= vt(self.version)):
            removal = re.search(r"planned removal (\S+)", flags)
            self.add("WARNING", path, f"<{name}> is deprecated" + (f" since {dm.group(1)}" if dm.group(1) else "")
                     + (f", planned removal in {removal.group(1)}" if removal else ""))
        if "experimental" in flags:
            self.add("INFO", path, f"<{name}> is experimental")

    AUTHZ_NS = {"authorization-model-3": "model", "authorization-rest-3": "rest", "authorization-ui-3": "ui"}

    def check_authz_action(self, path: str, el: ET.Element) -> None:
        uri = (el.text or "").strip()
        m = re.match(r"http://midpoint\.evolveum\.com/xml/ns/public/security/([\w-]+)#(\w+)$", uri)
        if not m or not self.authz:
            return
        kind = self.AUTHZ_NS.get(m.group(1))
        if not kind or m.group(2) == "all" or (kind == "rest" and m.group(2) == "proxy"):
            return
        known = self.authz.get(kind, [])
        if m.group(2) not in known:
            hint = close_match(m.group(2), known)
            elsewhere = [v for v, d in self.authz_all.items() if m.group(2) in d.get(kind, [])]
            self.add("ERROR", path, f"unknown {m.group(1)} action '#{m.group(2)}' in midPoint {self.version}"
                     + (f" (exists in {', '.join(elsewhere)})" if elsewhere else "")
                     + (f" (did you mean #{hint}?)" if hint and not elsewhere else ""))

    def check_enum(self, path: str, el: ET.Element, typ: str) -> None:
        vals = self.d["simple"].get(typ)
        if vals is None or len(el) or el.text is None:
            return
        text = el.text.strip()
        if text and text not in vals and not text.startswith("http"):
            self.add("ERROR", path, f"'{text}' is not a valid {typ}; allowed: {', '.join(vals)}")

    def lint_filters(self, el: ET.Element, path: str) -> None:
        if not (self.qlint and self.qvocab):
            return
        for t in el.iter(Q_TEXT):
            if t.text and t.text.strip():
                for level, msg in self.qlint.lint(t.text.strip(), self.qvocab):
                    self.add("ERROR" if level == "ERROR" else "WARNING", path, f"filter: {msg}")

    def walk(self, el: ET.Element, tname: str, path: str, quiet_deprecation: bool = False) -> None:
        if tname in ("SearchFilterType", "QueryType"):
            self.lint_filters(el, path)
            return
        if tname in OPAQUE_TYPES or tname not in self.d["types"]:
            return
        kids = self.children(tname)
        for child in el:
            if not isinstance(child.tag, str):
                continue  # comments / processing instructions
            ns, _, local = child.tag[1:].partition("}") if child.tag.startswith("{") else (C_NS, "", child.tag)
            cpath = f"{path}/{local}"
            if child.tag == Q_TEXT and self.qlint and self.qvocab and child.text and child.text.strip():
                for level, msg in self.qlint.lint(child.text.strip(), self.qvocab):
                    self.add("ERROR" if level == "ERROR" else "WARNING", cpath, f"filter: {msg}")
                continue
            if ns and ns not in CHECKED_NS:
                continue  # ri:, icfs:, q:, extension namespaces, ...
            if local in ("_metadata", "_value"):
                continue  # prism value metadata (4.9+ serialization), not part of the type
            xsi = child.get(XSI_TYPE)
            if local not in kids:
                if kids["__any__"]:
                    continue
                elsewhere = [v for v, o in self.others.items() if tname in o.d["types"] and local in o.children(tname)]
                hint = None if elsewhere else close_match(local, [k for k in kids if k != "__any__"])
                self.add("ERROR", cpath, f"<{local}> is not allowed in {tname} in midPoint {self.version}"
                         + (f" (it exists in {', '.join(elsewhere)})" if elsewhere else "")
                         + (f" (did you mean <{hint}>?)" if hint else ""))
                continue
            ctype, flags = kids[local]
            deprecated = "DEPRECATED" in flags
            # report a deprecated subtree once, at its root
            self.check_flags(cpath, local, re.sub(r"DEPRECATED[^,]*,?\s*", "", flags) if quiet_deprecation else flags)
            if xsi:
                ctype = xsi.split(":")[-1]
            self.check_enum(cpath, child, ctype)
            if local == "action" and tname == "AuthorizationType":
                self.check_authz_action(cpath, child)
            self.walk(child, ctype, cpath, quiet_deprecation or deprecated)

    def validate_root(self, root: ET.Element, label: str) -> None:
        local = root.tag.split("}")[-1]
        ns = root.tag[1:].split("}")[0] if root.tag.startswith("{") else ""
        if local == "objects":
            for i, child in enumerate(c for c in root if isinstance(c.tag, str)):
                self.validate_root(child, f"{label}#{i + 1}")
            return
        if ns != C_NS:
            self.add("ERROR", f"/{local}", f"root element must be in namespace {C_NS} (found '{ns or 'none'}')."
                     " Add xmlns=\"" + C_NS + "\"")
            return
        el = self.d["elements"].get(local)
        if not el:
            self.add("ERROR", f"/{local}", f"<{local}> is not a midPoint object element")
            return
        tname = root.get(XSI_TYPE, el["t"]).split(":")[-1]
        if el.get("x"):
            self.check_flags(f"/{local}", local, el["x"])
        if not root.get("oid"):
            self.add("INFO", f"/{local}", "no oid attribute: midPoint will generate one (fixed OIDs are easier to reference)")
        self.walk(root, tname, f"/{local}")


def close_match(name: str, options: list[str]) -> str | None:
    import difflib
    m = difflib.get_close_matches(name, options, n=1, cutoff=0.75)
    return m[0] if m else None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--version", default=None)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--quiet", action="store_true", help="hide INFO findings")
    ap.add_argument("--as", dest="as_type", help="validate a fragment whose root element has this complex type, "
                    "e.g. --as CorrelationDefinitionType (namespace may be omitted in fragments)")
    a = ap.parse_args()
    vs = versions()
    v = a.version or vs[-1]
    if v not in vs:
        print(f"Version {v} not bundled. Available: {', '.join(vs)}")
        return 2
    data = json.loads((HERE / f"schema-{v}.json").read_text(encoding="utf-8"))
    others = {o: json.loads((HERE / f"schema-{o}.json").read_text(encoding="utf-8")) for o in vs if o != v}
    errors = warnings = 0
    for f in a.files:
        val = Validator(data, v, others)
        try:
            root = ET.parse(f).getroot()
        except (ET.ParseError, OSError) as e:
            print(f"{f}: ERROR not well-formed XML: {e}")
            errors += 1
            continue
        if a.as_type:
            if a.as_type not in data["types"]:
                print(f"{f}: ERROR unknown type {a.as_type}")
                errors += 1
                continue
            val.walk(root, a.as_type, "/" + root.tag.split("}")[-1])
        else:
            val.validate_root(root, f)
        shown = [x for x in val.findings if not (a.quiet and x[0] == "INFO")]
        e = sum(1 for x in val.findings if x[0] == "ERROR")
        w = sum(1 for x in val.findings if x[0] == "WARNING")
        errors += e
        warnings += w
        status = "OK" if not e and not w else ("FAIL" if e else "WARN")
        print(f"{f}: {status} (midPoint {v}: {e} error(s), {w} warning(s))")
        for level, path, msg in shown:
            print(f"  {level:<7} {path}: {msg}")
    return 1 if errors or (a.strict and warnings) else 0


if __name__ == "__main__":
    import signal
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)  # allow piping into head
    sys.exit(main())
