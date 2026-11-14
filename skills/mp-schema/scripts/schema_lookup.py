#!/usr/bin/env python3
"""Look up midPoint schema facts generated from the official XSDs (stdlib only).

  schema_lookup.py type MappingType [--version 4.8]      # elements (own + inherited), base, flags
  schema_lookup.py element strength                       # which types have an element with this name
  schema_lookup.py enum MappingStrengthType               # enumeration values
  schema_lookup.py object role                            # XML object element -> type
  schema_lookup.py group expressionEvaluator              # substitution group members
  schema_lookup.py function getLinkedShadow               # midpoint.*/basic.*/log.* functions
  schema_lookup.py diff ResourceObjectTypeDefinitionType  # compare the type between versions
  schema_lookup.py search correlat                        # type names containing a substring

Default version is the newest bundled one; --version picks another (4.8, 4.10).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def versions() -> list[str]:
    vs = [p.stem.split("schema-", 1)[1] for p in HERE.glob("schema-*.json")]
    return sorted(vs, key=lambda v: tuple(int(x) for x in v.split(".")))


def load(v: str) -> dict:
    return json.loads((HERE / f"schema-{v}.json").read_text(encoding="utf-8"))


def effective(data: dict, name: str) -> list[tuple[str, list]]:
    out, seen, cur = [], set(), name
    while cur and cur in data["types"] and cur not in seen:
        seen.add(cur)
        out.append((cur, data["types"][cur]["e"]))
        cur = data["types"][cur]["b"]
    return out


def card(mn: str, mx: str) -> str:
    return f"{mn}..{'*' if mx == 'unbounded' else mx}"


def cmd_type(data: dict, name: str, full: bool) -> int:
    t = data["types"].get(name)
    if not t:
        hint = [n for n in data["types"] if n.lower() == name.lower() or n.lower() == name.lower() + "type"]
        print(f"No complex type '{name}'." + (f" Did you mean {', '.join(hint)}?" if hint else " Try: search"))
        return 1
    chain = [c for c, _ in effective(data, name)]
    print(f"{name}  (file {t['f']}; {' -> '.join(chain)})")
    if t["x"]:
        print(f"  flags: {t['x']}")
    if t["d"]:
        print(f"  {t['d']}")
    for owner, elems in effective(data, name):
        if not elems:
            continue
        print(f"\n  from {owner}:" if owner != name else "\n  own elements:")
        for n, typ, mn, mx, flags, doc in elems:
            line = f"    {n:<34} {typ:<36} {card(mn, mx):<6} {flags}"
            print(line.rstrip())
            if full and doc:
                print(f"        {doc}")
    if t["a"]:
        print(f"\n  attributes: {', '.join(t['a'])}")
    return 0


def cmd_element(data: dict, name: str) -> int:
    hits = []
    for tn, t in data["types"].items():
        for n, typ, mn, mx, flags, _ in t["e"]:
            if n == name:
                hits.append((tn, typ, card(mn, mx), flags))
    if name in data["elements"]:
        e = data["elements"][name]
        print(f"global element <{name}> : {e['t']}" + (f" (substitutes {e['g']})" if e["g"] else ""))
    if not hits:
        print(f"No type declares an element '{name}'.")
        return 1 if name not in data["elements"] else 0
    print(f"'{name}' is declared in {len(hits)} type(s) (subtypes inherit it):")
    for tn, typ, c, flags in sorted(hits):
        print(f"  {tn:<48} {typ:<34} {c:<6} {flags}".rstrip())
    return 0


def cmd_enum(data: dict, name: str) -> int:
    vals = data["simple"].get(name)
    if vals is None:
        cands = [n for n in data["simple"] if name.lower() in n.lower()]
        print(f"No enumeration '{name}'." + (f" Candidates: {', '.join(sorted(cands)[:15])}" if cands else ""))
        return 1
    print(f"{name}: {', '.join(vals)}")
    return 0


def cmd_object(data: dict, name: str) -> int:
    objs = {n: e for n, e in data["elements"].items() if e["g"] == "object"}
    if name in objs:
        print(f"<{name}> is a {objs[name]['t']}")
        return 0
    print("Object elements: " + ", ".join(sorted(objs)))
    return 1


def cmd_group(data: dict, name: str) -> int:
    mem = sorted(n for n, e in data["elements"].items() if e["g"] == name)
    if not mem:
        groups = sorted({e["g"] for e in data["elements"].values() if e["g"]})
        print(f"No members for '{name}'. Groups: {', '.join(groups)}")
        return 1
    for n in mem:
        e = data["elements"][n]
        print(f"  <{n}> : {e['t']} {e['x']}".rstrip())
    return 0


def cmd_function(data: dict, name: str) -> int:
    found = 0
    for lib, names in data["functions"].items():
        for n in names:
            if name.lower() in n.lower():
                print(f"  {lib}.{n}")
                found += 1
    if not found:
        print(f"No function matching '{name}'. See references/functions-<version>.md for signatures.")
        return 1
    print("Signatures and docs: references/functions-<version>.md")
    return 0


def cmd_search(data: dict, text: str) -> int:
    hits = sorted(n for n in list(data["types"]) + list(data["simple"]) if text.lower() in n.lower())
    print("\n".join(hits) if hits else "no match")
    return 0 if hits else 1


def cmd_diff(name: str) -> int:
    vs = versions()
    rows = {}
    for v in vs:
        d = load(v)
        if name not in d["types"]:
            rows[v] = None
            continue
        rows[v] = {n: flags for _, elems in effective(d, name) for n, _, _, _, flags, _ in elems}
    for v in vs:
        if rows[v] is None:
            print(f"{v}: type does not exist")
    present = [v for v in vs if rows[v] is not None]
    for a, b in zip(present, present[1:]):
        added = sorted(set(rows[b]) - set(rows[a]))
        removed = sorted(set(rows[a]) - set(rows[b]))
        changed = sorted(n for n in set(rows[a]) & set(rows[b]) if rows[a][n] != rows[b][n])
        print(f"{name} {a} -> {b}")
        print(f"  added:   {', '.join(added) or '-'}")
        print(f"  removed: {', '.join(removed) or '-'}")
        for n in changed:
            print(f"  flags changed: {n}: '{rows[a][n]}' -> '{rows[b][n]}'")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["type", "element", "enum", "object", "group", "function", "diff", "search"])
    ap.add_argument("name")
    ap.add_argument("--version", default=None)
    ap.add_argument("--full", action="store_true", help="type: print element descriptions too")
    a = ap.parse_args()
    vs = versions()
    if not vs:
        print("No schema-*.json found next to this script.")
        return 2
    v = a.version or vs[-1]
    if v not in vs:
        print(f"Version {v} not bundled. Available: {', '.join(vs)}")
        return 2
    if a.command == "diff":
        return cmd_diff(a.name)
    data = load(v)
    print(f"[midPoint {v}]")
    return {"type": lambda: cmd_type(data, a.name, a.full), "element": lambda: cmd_element(data, a.name),
            "enum": lambda: cmd_enum(data, a.name), "object": lambda: cmd_object(data, a.name),
            "group": lambda: cmd_group(data, a.name), "function": lambda: cmd_function(data, a.name),
            "search": lambda: cmd_search(data, a.name)}[a.command]()


if __name__ == "__main__":
    import signal
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)  # allow piping into head
    sys.exit(main())
