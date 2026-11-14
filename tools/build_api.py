#!/usr/bin/env python3
"""Generate the midPoint REST endpoint reference and the query-language vocabulary from source code.

  python3 tools/build_api.py --version 4.8 --midpoint /tmp/mp48 --prism /tmp/prism48 \
                             --version 4.10 --midpoint /tmp/mp410 --prism /tmp/prism410

Sources (4.8: Apache-2.0/EUPL-1.2 dual, 4.10: EUPL-1.2; generated files keep the upstream license):
  midpoint  model/rest-impl/.../ModelRestController.java, ClusterRestController.java (Spring mappings)
  midpoint  infra/schema/.../constants/ObjectTypes.java (REST path segment per object type)
  prism     infra/prism-impl/.../query/lang/{Filter,FilterNames}.java (query filter names and aliases)
  prism     infra/axiom/.../query/AxiomQueryLexer.g4 (keywords)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
from pathlib import Path

from upstream_license import combined

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "mp-query-rest"
REST_DIR = "model/rest-impl/src/main/java/com/evolveum/midpoint/rest/impl"
OBJECT_TYPES = "infra/schema/src/main/java/com/evolveum/midpoint/schema/constants/ObjectTypes.java"
QUERY_DIR = "infra/prism-impl/src/main/java/com/evolveum/midpoint/prism/impl/query/lang"

MAPPING = re.compile(r"@(Get|Post|Put|Patch|Delete)Mapping\(\s*(?:value\s*=\s*)?(\"[^\"]*\"|[A-Z_]+)")
PARAM = re.compile(r"@(RequestParam|PathVariable|RequestBody|RequestHeader)(\(([^)]*)\))?\s+(?:final\s+)?(?:@\w+\s+)*([\w<>?, .\[\]]+?)\s+(\w+)\s*[,)]")


def sha(path: Path) -> str:
    try:
        return subprocess.check_output(["git", "-C", str(path), "log", "-1", "--format=%h %cs"], text=True).strip()
    except Exception:
        return "unknown"


def constants(src: str) -> dict:
    return dict(re.findall(r"static final String (\w+)\s*=\s*\"([^\"]*)\"", src))


def parse_controller(path: Path) -> list:
    src = path.read_text(encoding="utf-8")
    consts = constants(src)
    base = re.search(r"@RequestMapping\(\{?([^)}]*)\}?\)", src)
    bases = re.findall(r"\"([^\"]+)\"", base.group(1)) if base else [""]
    out = []
    for m in MAPPING.finditer(src):
        verb, raw = m.group(1).upper(), m.group(2)
        p = raw.strip('"') if raw.startswith('"') else consts.get(raw, raw)
        if not p.startswith("/"):
            p = "/" + p
        # method signature follows the annotation
        rest = src[m.end():]
        sig_m = re.search(r"public\s+(?:<[^>]*>\s+)?[\w<>?,\s]+?\s+(\w+)\s*\((.*?)\)\s*(throws[^{]*)?\{", rest, re.S)
        if not sig_m:
            continue
        name, params_src = sig_m.group(1), sig_m.group(2)
        auth = re.search(r"@RestHandlerMethod\(authorization\s*=\s*(\w+)", src[max(0, m.start() - 300):m.start()])
        params = []
        for pm in PARAM.finditer(params_src + ","):
            kind, args, ptype, pname = pm.group(1), pm.group(3) or "", pm.group(4), pm.group(5)
            nm = re.search(r"(?:value|name)\s*=\s*\"([^\"]+)\"", args) or re.match(r"\s*\"([^\"]+)\"", args)
            req = not re.search(r"required\s*=\s*false", args)
            default = re.search(r"defaultValue\s*=\s*\"([^\"]*)\"", args)
            params.append({"in": {"RequestParam": "query", "PathVariable": "path", "RequestBody": "body",
                                  "RequestHeader": "header"}[kind],
                           "name": nm.group(1) if nm else pname, "type": re.sub(r"\s+", "", ptype),
                           "required": (req and not default) or kind == "PathVariable",
                           "default": default.group(1) if default else None})
        produces = re.search(r"produces\s*=\s*\{?([^})]*)", src[m.start():m.start() + 300].split("\n")[0])
        out.append({"verb": verb, "path": p, "method": name, "params": params,
                    "authorization": auth.group(1) if auth else None,
                    "produces": re.findall(r"[\w./+-]+/[\w.+-]+|TEXT_PLAIN_VALUE|APPLICATION_\w+", produces.group(1)) if produces else []})
    return [{"bases": bases, "endpoints": out}]


def rest_types(mp: Path) -> list:
    src = (mp / OBJECT_TYPES).read_text(encoding="utf-8")
    rows = []
    for m in re.finditer(r"^\s{4}([A-Z_]+)\(([^;]*?)\"(\w+)\"\s*\)\s*[,;]", src, re.M | re.S):
        cls = re.search(r"(\w+Type)\.class", m.group(2))
        if cls:
            rows.append({"constant": m.group(1), "type": cls.group(1), "rest": m.group(3)})
    return rows


GET_OPTS = "infra/schema/src/main/java/com/evolveum/midpoint/schema/GetOperationOptions.java"
EXEC_OPTS = "model/model-api/src/main/java/com/evolveum/midpoint/model/api/ModelExecuteOptions.java"


def camel(const: str) -> str:
    parts = const.lower().split("_")
    return parts[0] + "".join(p.capitalize() for p in parts[1:])


def rest_options(mp: Path, rel: str) -> list:
    f = mp / rel
    if not f.exists():
        return []
    src = f.read_text(encoding="utf-8")
    body = src
    return list(dict.fromkeys(camel(c) for c in re.findall(r"F_([A-Z_]+)\.getLocalPart\(\)\.equals\(option\)", body)))


def query_vocab(prism: Path) -> dict:
    d = prism / QUERY_DIR
    names, aliases = [], {}
    f = d / "Filter.java"
    if f.exists():  # 4.9+: enums
        src = f.read_text(encoding="utf-8")
        block = re.search(r"enum Name \{(.*?);", src, re.S).group(1)
        names = re.findall(r"\(\"(\w+)\"\)", block)
        ab = re.search(r"enum Alias \{(.*?);", src, re.S).group(1)
        al = dict(re.findall(r"(\w+)\(\"([^\"]+)\"\)", ab))
        nm = dict(re.findall(r"(\w+)\(\"(\w+)\"\)", block))
        for a, n in re.findall(r"\.put\(Alias\.(\w+), Name\.(\w+)\)", src):
            aliases[al[a]] = nm[n]
        kw = re.search(r"enum ReferencedKeyword \{(.*?);", src, re.S)
        ref_keywords = re.findall(r"\(\"(\w+)\"\)", kw.group(1)) if kw else []
        mr = re.search(r"enum MatchingRule \{(.*?);", src, re.S)
        matching = re.findall(r"\(\"(\w+)\"\)", mr.group(1)) if mr else []
        infra = re.findall(r"\(\"(@\w+)\"\)", re.search(r"enum Infra \{(.*?);", src, re.S).group(1))
    else:  # 4.8: FilterNames constants
        src = (d / "FilterNames.java").read_text(encoding="utf-8")
        names = [n for n in re.findall(r"queryName\(\"(\w+)\"\)", src) if n not in ("and", "or", "not")]
        consts = dict(re.findall(r"QName (\w+) = queryName\(\"(\w+)\"\)", src))
        for a, c in re.findall(r"\.put\(\"([^\"]+)\", (\w+)\)", src):
            aliases[a] = consts[c]
        ref_keywords, matching, infra = ["oid", "targetType", "relation"], [], []
    return {"filters": sorted(names), "aliases": aliases, "referenceKeywords": ref_keywords,
            "polyStringMatchingKeywords": matching, "infraPaths": infra, "logical": ["and", "or", "not"]}


def banner(v: str, shas: str) -> str:
    shas, _, lic = shas.partition(" | ")
    return (f"<!-- GENERATED by tools/build_api.py from Evolveum/midpoint + Evolveum/prism support-{v} ({shas}), "
            f"{dt.date.today().isoformat()}. Derived from source code (c) Evolveum, {lic}. Do not edit by hand. -->\n\n")


def render(v: str, ctrls: dict, types: list, vocab: dict, shas: str, opts: dict) -> str:
    L = [banner(v, shas), f"# midPoint {v} REST API endpoints", "",
         "Extracted from the Spring controllers. Base paths are interchangeable aliases; `/ws/rest` is the one used "
         "in Evolveum examples. `{type}` is the REST collection name of an object type (table at the end).",
         "Each call needs the listed REST action (or `authorization-rest-3#all`) **and** model authorizations for the "
         "objects touched (`authorization-model-3#read`, `#modify`, ...).", ""]
    for cname, groups in ctrls.items():
        for g in groups:
            L += [f"## {cname} — base {' , '.join('`' + b + '`' for b in g['bases'])}", "",
                  "| Verb | Path | Java method | Parameters | REST authorization (`authorization-rest-3`) |", "|---|---|---|---|---|"]
            for e in sorted(g["endpoints"], key=lambda e: (e["path"], e["verb"])):
                ps = "; ".join(
                    f"{p['in']} `{p['name']}`{'' if p['required'] else '?'}"
                    + (f"={p['default']}" if p.get("default") is not None else "") + f" ({p['type']})"
                    for p in e["params"])
                L.append(f"| {e['verb']} | `{e['path']}` | {e['method']} | {ps} | {e['authorization'] or ''} |")
            L.append("")
    L += ["## `options` query parameter values", "",
          "Repeat the parameter for several options (`?options=raw&options=force`). Unknown values are silently ignored.", "",
          f"- read operations (GET, search): {', '.join('`' + o + '`' for o in opts['get'])}",
          f"- write operations (POST/PUT/PATCH/DELETE): {', '.join('`' + o + '`' for o in opts['execute'])}", ""]
    L += ["## REST collection names (`{type}`)", "", "| `{type}` | Object type |", "|---|---|"]
    L += [f"| `{t['rest']}` | {t['type']} |" for t in sorted(types, key=lambda t: t["rest"])]
    L += ["", "## Query language vocabulary (midPoint Query Language / Axiom query)", "",
          f"- Filters: {', '.join('`' + f + '`' for f in vocab['filters'])}",
          f"- Aliases: {', '.join(f'`{a}` = {n}' for a, n in vocab['aliases'].items())}",
          f"- Logical: {', '.join(vocab['logical'])}",
          f"- Reference keywords inside `matches (...)`: {', '.join(vocab['referenceKeywords'])}"]
    if vocab["polyStringMatchingKeywords"]:
        L.append(f"- PolyString/string matching keywords: {', '.join(vocab['polyStringMatchingKeywords'])}")
    if vocab["infraPaths"]:
        L.append(f"- Special paths: {', '.join(vocab['infraPaths'])}")
    return "\n".join(L) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", action="append", required=True)
    ap.add_argument("--midpoint", action="append", required=True)
    ap.add_argument("--prism", action="append", required=True)
    a = ap.parse_args()
    (SKILL / "references").mkdir(parents=True, exist_ok=True)
    (SKILL / "scripts").mkdir(parents=True, exist_ok=True)
    allv = {}
    for v, mp, pr in zip(a.version, map(Path, a.midpoint), map(Path, a.prism)):
        rest_enum = mp / "repo/security-api/src/main/java/com/evolveum/midpoint/security/api/RestAuthorizationAction.java"
        rest_map = dict(re.findall(r"^\s+([A-Z_]+)\(\"(\w+)\"", rest_enum.read_text(encoding="utf-8"), re.M)) \
            if rest_enum.exists() else {}
        ctrls = {}
        for c in ("ModelRestController", "ClusterRestController"):
            f = mp / REST_DIR / f"{c}.java"
            if f.exists():
                ctrls[c] = parse_controller(f)
        for groups in ctrls.values():
            for g in groups:
                for e in g["endpoints"]:
                    if e["authorization"] in rest_map:
                        e["authorization"] = "#" + rest_map[e["authorization"]]
        types = rest_types(mp)
        vocab = query_vocab(pr)
        opts = {"get": rest_options(mp, GET_OPTS), "execute": rest_options(mp, EXEC_OPTS)}
        shas = f"midpoint {sha(mp)}, prism {sha(pr)} | {combined(mp, pr)}"
        (SKILL / "references" / f"rest-endpoints-{v}.md").write_text(render(v, ctrls, types, vocab, shas, opts), encoding="utf-8")
        allv[v] = {"_generated": f"tools/build_api.py ({shas.replace(' | ', '; license ')})", "restTypes": {t["rest"]: t["type"] for t in types},
                   "query": vocab, "options": opts,
                   "endpoints": [[e["verb"], e["path"]] for g in ctrls.get("ModelRestController", []) for e in g["endpoints"]]}
        n = sum(len(g["endpoints"]) for gs in ctrls.values() for g in gs)
        print(f"{v}: {n} endpoints, {len(types)} REST types, {len(vocab['filters'])} filters")
    (SKILL / "scripts" / "api-data.json").write_text(json.dumps(allv, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
