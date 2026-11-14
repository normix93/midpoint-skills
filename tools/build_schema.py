#!/usr/bin/env python3
"""Generate the midPoint schema references and lookup data from midPoint's XSD files.

Usage:
    python3 tools/build_schema.py --midpoint 4.8=/tmp/mp48 --midpoint 4.10=/tmp/mp410
Each path is a checkout of github.com/Evolveum/midpoint (branch support-4.8 / support-4.10); only
infra/schema/src/main/resources/xml/ns/public and the expression-function sources are read.

midPoint code (XSD files, Java sources) is open source: support-4.8 is dual-licensed Apache-2.0 / EUPL-1.2,
newer branches are EUPL-1.2. The generated files keep the license of the branch they come from (see NOTICE). midPoint's prose documentation is
CC BY-NC-ND 4.0 and is NOT copied into this repository.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

from upstream_license import spdx

LICENSES: dict[str, str] = {}

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_SKILL = ROOT / "skills" / "mp-schema"
XSD = "{http://www.w3.org/2001/XMLSchema}"
A = "{http://prism.evolveum.com/xml/ns/public/annotation-3}"
FLAGS = ("since", "experimental", "deprecated", "deprecatedSince", "removed", "removedSince", "plannedRemoval",
         "operational", "container", "object")
SCHEMA_DIRS = ["common", "resource", "connector/icf-1", "model/scripting"]


def git_sha(path: Path) -> str:
    try:
        return subprocess.check_output(["git", "-C", str(path), "log", "-1", "--format=%h %cs"], text=True).strip()
    except Exception:
        return "unknown"


def norm(text: str | None, limit: int | None = None) -> str:
    t = re.sub(r"\s+", " ", text or "").strip()
    if limit and len(t) > limit:
        t = t[: limit - 1].rsplit(" ", 1)[0] + "…"
    return t


def local(qname: str | None) -> str:
    return (qname or "").split(":")[-1]


def annotations(node) -> dict:
    out: dict = {}
    ann = node.find(f"{XSD}annotation")
    if ann is None:
        return out
    docs = [d.text or "" for d in ann.findall(f"{XSD}documentation")]
    if docs:
        out["doc"] = norm(" ".join(docs))
    app = ann.find(f"{XSD}appinfo")
    if app is not None:
        for child in app:
            tag = child.tag.replace(A, "") if child.tag.startswith(A) else None
            if tag in FLAGS:
                out[tag] = norm(child.text) or "true"
            if tag == "objectReferenceTargetType":
                out["targetType"] = local(child.text)
    return out


def walk_particles(node, out: list, choice: bool = False) -> None:
    for child in node:
        tag = child.tag.replace(XSD, "")
        if tag == "element":
            name = child.get("name") or local(child.get("ref"))
            e = {"name": name, "type": local(child.get("type")) or ("(ref)" if child.get("ref") else "(inline)"),
                 "min": child.get("minOccurs", "1"), "max": child.get("maxOccurs", "1")}
            if child.get("ref"):
                e["ref"] = local(child.get("ref"))
            if choice:
                e["choice"] = True
            e.update(annotations(child))
            out.append(e)
        elif tag in ("sequence", "all"):
            walk_particles(child, out, choice)
        elif tag == "choice":
            walk_particles(child, out, True)
        elif tag == "any":
            out.append({"name": "(any)", "type": "any", "min": child.get("minOccurs", "1"),
                        "max": child.get("maxOccurs", "1"), "namespace": child.get("namespace", "")})


C_NS = "http://midpoint.evolveum.com/xml/ns/public/common/common-3"
NS_PREFIX = {
    "http://midpoint.evolveum.com/xml/ns/public/resource/capabilities-3": "cap",
    "http://midpoint.evolveum.com/xml/ns/public/model/scripting-3": "s",
    "http://midpoint.evolveum.com/xml/ns/public/connector/icf-1/connector-schema-3": "icfc",
}


def element_key(ns: str, name: str) -> str:
    """Global elements of the common namespace keep their local name; others get a prefix (cap:, s:, ...)."""
    if ns == C_NS or not ns:
        return name
    return f"{NS_PREFIX.get(ns, ns.rsplit('/', 1)[-1])}:{name}"


def parse_xsd(path: Path, rel: str, data: dict) -> None:
    root = ET.parse(path).getroot()
    ns = root.get("targetNamespace", "")
    tns = root.get("targetNamespace", "")
    for node in root:
        tag = node.tag.replace(XSD, "")
        name = node.get("name")
        if tag == "complexType" and name:
            t = {"file": rel, "base": None, "elements": [], "attributes": []}
            t.update(annotations(node))
            cc = node.find(f"{XSD}complexContent")
            if cc is None:
                cc = node.find(f"{XSD}simpleContent")
            body = node
            if cc is not None:
                ext = cc.find(f"{XSD}extension")
                if ext is None:
                    ext = cc.find(f"{XSD}restriction")
                if ext is not None:
                    t["base"] = local(ext.get("base"))
                    body = ext
            walk_particles(body, t["elements"])
            for at in body.findall(f"{XSD}attribute"):
                t["attributes"].append({"name": at.get("name") or local(at.get("ref")), "type": local(at.get("type")),
                                        "use": at.get("use", "optional")})
            data["types"][name] = t
        elif tag == "simpleType" and name:
            vals = []
            for en in node.iter(f"{XSD}enumeration"):
                v = {"value": en.get("value")}
                ad = annotations(en)
                if "doc" in ad:
                    v["doc"] = norm(ad["doc"], 220)
                vals.append(v)
            st = {"file": rel, "enum": vals}
            st.update({k: v for k, v in annotations(node).items()})
            data["simple"][name] = st
        elif tag == "element" and name:
            el = {"file": rel, "type": local(node.get("type")), "ns": ns}
            if node.get("substitutionGroup"):
                el["substitutionGroup"] = local(node.get("substitutionGroup"))
            if node.get("abstract") == "true":
                el["abstract"] = True
            el.update({k: v for k, v in annotations(node).items() if k != "doc"})
            data["elements"][element_key(tns, name)] = el


def load_version(mp: Path) -> dict:
    base = mp / "infra/schema/src/main/resources/xml/ns/public"
    data = {"types": {}, "simple": {}, "elements": {}}
    for d in SCHEMA_DIRS:
        for f in sorted((base / d).glob("*.xsd")):
            parse_xsd(f, f"{d}/{f.name}", data)
    data["functions"] = parse_functions(mp)
    return data


# ------------------------------------------------------------------ expression functions (Java)

DECL = re.compile(r"^ {4}(?! )(?:@\w+(?:\([^)]*\))?\s+)*((?:public|default|static|final|synchronized|\s)*)"
                  r"(<[^()]*?>\s+)?([\w.<>\[\], ?]+?)\s+(\w+)\s*\(")
SKIP = {"return", "throw", "if", "for", "while", "switch", "catch", "return", "new", "super", "this"}


def _clean_doc(doc: str) -> str:
    text = re.sub(r"^\s*/?\*+/?\s?", "", doc, flags=re.M)
    text = re.sub(r"\{@\w+\s+([^}]+)\}", r"\1", text)
    text = re.sub(r"</?\w+[^>]*>", " ", text).replace("&lt;", "<").replace("&gt;", ">")
    return norm(re.split(r"\n\s*@\w", text.strip())[0], 300).strip(" /")


def parse_java_methods(src: str, interface: bool) -> list:
    """Line-based scan of top-level (4-space indented) method declarations with the Javadoc right above them."""
    lines = src.splitlines()
    methods, doc, i = [], "", 0
    while i < len(lines):
        line = lines[i]
        st = line.strip()
        if st.startswith("/**"):
            buf = [line]
            while "*/" not in lines[i] and i + 1 < len(lines):
                i += 1
                buf.append(lines[i])
            doc = "\n".join(buf)
            i += 1
            continue
        m = DECL.match(line)
        if m and m.group(4) not in SKIP and "=" not in line.split("(")[0]:
            mods = m.group(1) or ""
            if ("private" in line.split("(")[0] or "protected" in line.split("(")[0]
                    or (not interface and "public" not in mods)):
                doc = ""
                i += 1
                continue
            # collect full parameter list across lines
            sig = line
            while sig.count("(") > sig.count(")") and i + 1 < len(lines):
                i += 1
                sig += " " + lines[i].strip()
            params = sig[sig.index("(") + 1: sig.rindex(")")] if ")" in sig else ""
            params = norm(re.sub(r"@\w+(\([^)]*\))?\s*", "", params))
            params = re.sub(r"\bfinal\s+", "", params)
            ret = norm(m.group(3))
            if m.group(4)[0].isupper() or ret in ("class", "interface", "enum"):
                doc = ""
                i += 1
                continue
            methods.append({"name": m.group(4), "params": params, "returns": ret,
                            "doc": _clean_doc(doc) if doc else ""})
            doc = ""
        elif st and not st.startswith("@") and not st.startswith("*"):
            doc = ""
        i += 1
    return methods


def parse_functions(mp: Path) -> dict:
    files = {
        "midpoint": (mp / "model/model-api/src/main/java/com/evolveum/midpoint/model/api/expr/MidpointFunctions.java", True),
        "basic": (mp / "model/model-common/src/main/java/com/evolveum/midpoint/model/common/expression/functions/BasicExpressionFunctions.java", False),
        "log": (mp / "model/model-common/src/main/java/com/evolveum/midpoint/model/common/expression/functions/LogExpressionFunctions.java", False),
    }
    out = {}
    for lib, (f, interface) in files.items():
        if f.exists():
            out[lib] = parse_java_methods(f.read_text(encoding="utf-8"), interface)
    return out


# ------------------------------------------------------------------ rendering

def flags_text(x: dict) -> str:
    bits = []
    if x.get("since"):
        bits.append(f"since {x['since']}")
    if x.get("experimental") == "true":
        bits.append("experimental")
    if x.get("deprecated") == "true" or x.get("deprecatedSince"):
        bits.append("DEPRECATED" + (f" since {x['deprecatedSince']}" if x.get("deprecatedSince") else ""))
    if x.get("removed") == "true" or x.get("removedSince"):
        bits.append("REMOVED" + (f" in {x['removedSince']}" if x.get("removedSince") else ""))
    if x.get("plannedRemoval"):
        bits.append(f"planned removal {x['plannedRemoval']}")
    if x.get("operational") == "true":
        bits.append("operational (set by midPoint)")
    return ", ".join(bits)


def card(e: dict) -> str:
    mx = "*" if e.get("max") == "unbounded" else e.get("max", "1")
    return f"{e.get('min', '1')}..{mx}"


def esc(s: str) -> str:
    return s.replace("|", "\\|")


def render_type(name: str, t: dict, data: dict) -> str:
    lines = [f"## {name}", ""]
    meta = []
    if t.get("base"):
        meta.append(f"extends `{t['base']}`")
    ft = flags_text(t)
    if ft:
        meta.append(ft)
    if meta:
        lines.append("*" + "; ".join(meta) + "*")
        lines.append("")
    if t.get("doc"):
        lines += [norm(t["doc"], 900), ""]
    if t["elements"]:
        lines += ["| Element | Type | Card. | Notes | Description |", "|---|---|---|---|---|"]
        for e in t["elements"]:
            notes = flags_text(e)
            if e.get("choice"):
                notes = ("choice; " + notes).strip("; ")
            if e.get("targetType"):
                notes = (notes + f"; refers to {e['targetType']}").strip("; ")
            lines.append(f"| `{e['name']}` | {esc(e['type'])} | {card(e)} | {esc(notes)} | {esc(norm(e.get('doc'), 320))} |")
        lines.append("")
    if t["attributes"]:
        lines.append("Attributes: " + ", ".join(f"`{a['name']}` ({a['type'] or 'string'}, {a['use']})" for a in t["attributes"]))
        lines.append("")
    inh = inherited_names(name, data)
    if inh:
        lines.append(f"Inherited elements (from {', '.join(inh['chain'])}): " + ", ".join(f"`{n}`" for n in inh["names"]))
        lines.append("")
    return "\n".join(lines)


def inherited_names(name: str, data: dict) -> dict:
    chain, names, cur, seen = [], [], data["types"].get(name, {}).get("base"), set()
    while cur and cur in data["types"] and cur not in seen:
        seen.add(cur)
        chain.append(cur)
        names += [e["name"] for e in data["types"][cur]["elements"] if e["name"] not in names]
        cur = data["types"][cur].get("base")
    return {"chain": chain, "names": names} if chain else {}


def render_simple(name: str, s: dict) -> str:
    vals = ", ".join(f"`{v['value']}`" for v in s["enum"])
    lines = [f"### {name} (enumeration)", "", norm(s.get("doc"), 500), "", f"Values: {vals}", ""]
    documented = [v for v in s["enum"] if v.get("doc")]
    if documented:
        lines += [f"- `{v['value']}` — {esc(v['doc'])}" for v in documented]
        lines.append("")
    return "\n".join(lines)


def banner(version: str, sha: str) -> str:
    return (f"<!-- GENERATED by tools/build_schema.py from Evolveum/midpoint support-{version} ({sha}), "
            f"{dt.date.today().isoformat()}. Schema documentation (c) Evolveum and contributors, "
            f"{LICENSES.get(version, 'see upstream LICENSE')}. Do not edit by hand. -->\n\n")


def write_version(version: str, data: dict, sha: str) -> None:
    out = SCHEMA_SKILL / "references" / "schema" / version
    out.mkdir(parents=True, exist_ok=True)
    by_file: dict[str, list[str]] = {}
    for name in sorted(data["types"]):
        by_file.setdefault(data["types"][name]["file"], []).append(name)
    simple_by_file: dict[str, list[str]] = {}
    for name in sorted(data["simple"]):
        if data["simple"][name]["enum"]:
            simple_by_file.setdefault(data["simple"][name]["file"], []).append(name)
    file_slug = lambda rel: rel.replace("/", "_").replace("-3.xsd", "").replace(".xsd", "")
    for rel in sorted(set(by_file) | set(simple_by_file)):
        parts = [banner(version, sha), f"# midPoint {version} schema — `{rel}`", ""]
        parts += [render_type(n, data["types"][n], data) for n in by_file.get(rel, [])]
        if simple_by_file.get(rel):
            parts += ["## Enumerations", ""] + [render_simple(n, data["simple"][n]) for n in simple_by_file[rel]]
        (out / f"{file_slug(rel)}.md").write_text("\n".join(parts), encoding="utf-8")
    # index
    objects = {n: e for n, e in data["elements"].items() if e.get("substitutionGroup") == "object"}
    groups: dict[str, list[str]] = {}
    for n, e in data["elements"].items():
        if e.get("substitutionGroup") and e["substitutionGroup"] != "object":
            groups.setdefault(e["substitutionGroup"], []).append(n)
    idx = [banner(version, sha), f"# midPoint {version} schema index", "",
           "Object types (top-level XML elements) → type → file in this folder. Use `scripts/schema_lookup.py` "
           "for fast queries (type, element, enum, diff).", "", "| XML element | Type | File |", "|---|---|---|"]
    for n in sorted(objects):
        t = objects[n]["type"]
        f = data["types"].get(t, {}).get("file", "?")
        idx.append(f"| `<{n}>` | `{t}` | `{file_slug(f)}.md` |")
    idx += ["", "## Substitution groups (elements that can stand in for another)", ""]
    for g in sorted(groups):
        idx.append(f"- `{g}`: " + ", ".join(f"`{x}`" for x in sorted(groups[g])))
    idx += ["", "## All complex types by file", ""]
    for rel in sorted(by_file):
        idx.append(f"- `{file_slug(rel)}.md` ({len(by_file[rel])}): " + ", ".join(by_file[rel]))
    (out / "index.md").write_text("\n".join(idx) + "\n", encoding="utf-8")
    # functions
    fn = [banner(version, sha), f"# Expression functions — midPoint {version}", "",
          "Available in Groovy/JavaScript/Velocity expressions as `midpoint.*` (MidpointFunctions), `basic.*` "
          "(BasicExpressionFunctions) and `log.*`. Generated from the Java sources' signatures and Javadoc.", ""]
    for lib, prefix in (("midpoint", "midpoint"), ("basic", "basic"), ("log", "log")):
        ms = data["functions"].get(lib, [])
        if not ms:
            continue
        fn += [f"## `{prefix}.*` ({len(ms)} methods)", "", "| Method | Returns | Description |", "|---|---|---|"]
        for m in sorted(ms, key=lambda m: m["name"]):
            fn.append(f"| `{prefix}.{m['name']}({esc(m['params'])})` | {esc(m['returns'])} | {esc(m['doc'])} |")
        fn.append("")
    (SCHEMA_SKILL / "references" / f"functions-{version}.md").write_text("\n".join(fn), encoding="utf-8")


def compact(data: dict) -> dict:
    """Small JSON for the validator and the lookup script."""
    out = {"types": {}, "simple": {}, "elements": {}, "functions": {}}
    for n, t in data["types"].items():
        out["types"][n] = {"b": t.get("base"), "f": t["file"],
                           "e": [[e["name"], ("ref:" + e["ref"]) if e.get("ref") else e["type"], e["min"], e["max"],
                                  flags_text(e), norm(e.get("doc"), 200)] for e in t["elements"]],
                           "a": [a["name"] for a in t["attributes"]], "x": flags_text(t), "d": norm(t.get("doc"), 300)}
    for n, s in data["simple"].items():
        if s["enum"]:
            out["simple"][n] = [v["value"] for v in s["enum"]]
    for n, e in data["elements"].items():
        out["elements"][n] = {"t": e["type"], "g": e.get("substitutionGroup"), "x": flags_text(e), "ns": e.get("ns", "")}
    for lib, ms in data["functions"].items():
        out["functions"][lib] = sorted({m["name"] for m in ms})
    return out


def effective(name: str, data: dict) -> dict:
    """Own + inherited elements, so moving an element to a new base type is not reported as a removal."""
    out, cur, seen = {}, name, set()
    while cur and cur in data["types"] and cur not in seen:
        seen.add(cur)
        for e in data["types"][cur]["elements"]:
            out.setdefault(e["name"], e)
        cur = data["types"][cur].get("base")
    return out


def write_diff(old_v: str, new_v: str, old: dict, new: dict) -> None:
    lic = "EUPL-1.2" if "EUPL-1.2" in (LICENSES.get(old_v), LICENSES.get(new_v)) else LICENSES.get(new_v, "")
    lines = [f"<!-- GENERATED by tools/build_schema.py from Evolveum/midpoint support-{old_v} and support-{new_v}, "
             f"{dt.date.today().isoformat()}. Derived from code (c) Evolveum, {lic}. -->", "",
             f"# Schema changes {old_v} → {new_v}", "",
             "Computed from the XSDs of both support branches. Check here before giving configuration that must work "
             f"on both versions.", ""]
    added = sorted(set(new["types"]) - set(old["types"]))
    removed = sorted(set(old["types"]) - set(new["types"]))
    lines += [f"## New types in {new_v} ({len(added)})", "", ", ".join(f"`{t}`" for t in added) or "none", "",
              f"## Types gone in {new_v} ({len(removed)})", "", ", ".join(f"`{t}`" for t in removed) or "none", "",
              "## Changed elements in types present in both", "", "| Type | Added elements | Removed elements | Newly deprecated |",
              "|---|---|---|---|"]
    for t in sorted(set(old["types"]) & set(new["types"])):
        oe = effective(t, old)
        ne = effective(t, new)
        a = sorted(set(ne) - set(oe))
        r = sorted(set(oe) - set(ne))
        dep = sorted(n for n in set(ne) & set(oe)
                     if ("DEPRECATED" in flags_text(ne[n]) or "REMOVED" in flags_text(ne[n]))
                     and not ("DEPRECATED" in flags_text(oe[n]) or "REMOVED" in flags_text(oe[n])))
        if a or r or dep:
            lines.append(f"| `{t}` | {', '.join(a)} | {', '.join(r)} | {', '.join(dep)} |")
    oldf = {lib: {m['name'] for m in ms} for lib, ms in old["functions"].items()}
    newf = {lib: {m['name'] for m in ms} for lib, ms in new["functions"].items()}
    lines += ["", "## Expression functions", ""]
    for lib in sorted(set(oldf) | set(newf)):
        a = sorted(newf.get(lib, set()) - oldf.get(lib, set()))
        r = sorted(oldf.get(lib, set()) - newf.get(lib, set()))
        lines.append(f"- `{lib}.*` added in {new_v}: {', '.join(a) or 'none'}; removed: {', '.join(r) or 'none'}")
    (SCHEMA_SKILL / "references" / "schema" / f"changes-{old_v}-to-{new_v}.md").write_text("\n".join(lines) + "\n",
                                                                                           encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--midpoint", action="append", required=True, help="VERSION=path to a midpoint checkout")
    args = ap.parse_args()
    versions = []
    for spec in args.midpoint:
        v, p = spec.split("=", 1)
        versions.append((v, Path(p)))
    loaded = {}
    for v, p in versions:
        data = load_version(p)
        LICENSES[v] = spdx(p)
        sha = git_sha(p)
        write_version(v, data, sha)
        (SCHEMA_SKILL / "scripts").mkdir(parents=True, exist_ok=True)
        payload = compact(data)
        payload["_generated"] = f"tools/build_schema.py from Evolveum/midpoint support-{v} ({sha}); license {LICENSES[v]}"
        # "_generated" on its own first line, one line per top-level section: keeps diffs readable and lets
        # the refresh workflow tell a banner-only change from a real one
        gen = payload.pop("_generated")
        body = ",\n".join(f"{json.dumps(k)}:{json.dumps(val, separators=(',', ':'))}" for k, val in payload.items())
        (SCHEMA_SKILL / "scripts" / f"schema-{v}.json").write_text(
            "{" + json.dumps("_generated") + ":" + json.dumps(gen) + ",\n" + body + "}\n", encoding="utf-8")
        loaded[v] = data
        print(f"{v}: {len(data['types'])} types, {len(data['simple'])} simple types, {len(data['elements'])} elements, "
              f"functions {', '.join(f'{k}={len(m)}' for k, m in data['functions'].items())}")
    if len(versions) >= 2:
        (v0, _), (v1, _) = versions[0], versions[-1]
        write_diff(v0, v1, loaded[v0], loaded[v1])


if __name__ == "__main__":
    main()
