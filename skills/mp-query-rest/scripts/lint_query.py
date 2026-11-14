#!/usr/bin/env python3
"""Lint a midPoint Query Language (Axiom query) filter. Stdlib only.

  lint_query.py 'name = "jack" and assignment/targetRef matches (oid = "..." )' [--version 4.8|4.10]
  echo 'givenName == "John"' | lint_query.py -

It catches the mistakes that make midPoint reject a filter or silently match nothing: unknown filter names,
SQL/Java operators (==, &&, LIKE, IN, IS NULL; note that and/or/not may be written in either case), unbalanced brackets/quotes, missing "." before
inOid/inOrg/isRoot/ownedBy/referencedBy/type, unknown matching rules, unquoted string values and prefixes
such as c: in item paths. It is a syntax/vocabulary check: it does not know your extension schema, so it cannot
tell whether an item path exists. Filter names and aliases come from api-data.json (generated from prism code).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MATCHING_RULES = {"default", "stringIgnoreCase", "distinguishedName", "exchangeEmailAddresses", "uuid", "xml",
                  "polyStringStrict", "polyStringOrig", "polyStringNorm",
                  "strictIgnoreCase", "origIgnoreCase", "normIgnoreCase"}
SELF_FILTERS = {"inOid", "inOrg", "isRoot", "ownedBy", "ownedByOid", "referencedBy", "type", "fullText"}
VALUE_FREE = {"exists", "isRoot"}
SQLISH = [
    (r"==", "use '=' (equal), not '=='"),
    (r"&&|\|\|", "use 'and' / 'or', not && / ||"),
    (r"(?<![!<>=])<>", "use '!=' (notEqual), not '<>'"),
    (r"\bLIKE\b|\blike\b", "there is no LIKE: use contains / startsWith / endsWith (optionally [origIgnoreCase])"),
    (r"\bIS\s+(NOT\s+)?NULL\b|\bis\s+(not\s+)?null\b|=\s*null\b", "no NULL comparison: use 'item exists' or 'not (item exists)'"),
    (r"\bIN\s*\(", "no IN: use 'item = (\"a\", \"b\")' for several values, or '. inOid (...)' for OIDs"),
]
TOKEN = re.compile(r'''
    (?P<str>"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')
  | (?P<op><=|>=|!=|=|<|>)
  | (?P<lpar>\() | (?P<rpar>\)) | (?P<lbr>\[) | (?P<rbr>\]) | (?P<comma>,)
  | (?P<word>[@.$#]?[A-Za-z_][\w:.\-/@#]*|\.\.|\.)
  | (?P<num>-?\d+(?:\.\d+)?)
  | (?P<ws>\s+)
  | (?P<other>.)
''', re.X)


def load_vocab(version: str | None) -> tuple[str, dict]:
    data = json.loads((HERE / "api-data.json").read_text(encoding="utf-8"))
    vs = sorted(data, key=lambda v: tuple(int(x) for x in v.split(".")))
    v = version or vs[-1]
    if v not in data:
        sys.exit(f"Version {v} not bundled. Available: {', '.join(vs)}")
    return v, data[v]["query"]


def lint(q: str, vocab: dict) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    # embedded expressions (`...` or ```...```, optionally prefixed with a language) are opaque: replace by a token
    q = re.sub(r"(\w+)?```.*?```", '"__expr__"', q, flags=re.S)
    q = re.sub(r"(\w+)?`[^`]*`", '"__expr__"', q)
    filters = set(vocab["filters"])
    aliases = set(vocab["aliases"])
    logical = set(vocab["logical"]) | {"AND", "OR", "NOT"}  # the lexer accepts both cases
    # strip string literals before regex-based SQL checks
    bare = re.sub(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'', '""', q)
    for pat, msg in SQLISH:
        if re.search(pat, bare):
            out.append(("ERROR", msg))
    if bare.count('"') % 2 or re.search(r'"[^"]*$', re.sub(r'"(?:[^"\\]|\\.)*"', "", q)):
        out.append(("ERROR", "unbalanced double quote"))
    toks = [(m.lastgroup, m.group()) for m in TOKEN.finditer(q) if m.lastgroup != "ws"]
    depth = 0
    for kind, val in toks:
        depth += kind == "lpar"
        depth -= kind == "rpar"
        if depth < 0:
            out.append(("ERROR", "closing ')' without matching '('"))
            depth = 0
    if depth > 0:
        out.append(("ERROR", f"{depth} unclosed '('"))
    # filter position analysis: path FILTER[rule] value
    for i, (kind, val) in enumerate(toks):
        prev = toks[i - 1] if i else (None, None)
        nxt = toks[i + 1] if i + 1 < len(toks) else (None, None)
        if kind == "op" and nxt[0] == "lbr":
            rule = toks[i + 2][1] if i + 2 < len(toks) else ""
            if rule not in MATCHING_RULES:
                out.append(("ERROR", f"unknown matching rule [{rule}]; known: {', '.join(sorted(MATCHING_RULES))}"))
        if kind == "word" and val in filters | logical:
            if val in SELF_FILTERS and val not in ("type",) and prev[1] not in (".", None) and prev[0] == "word" \
                    and prev[1] not in logical and prev[1] not in ("and", "or", "not"):
                if val in ("inOid", "inOrg", "isRoot", "ownedBy", "referencedBy"):
                    out.append(("WARNING", f"'{val}' applies to the object itself: write '. {val} ...'"))
            if val in ("inOid", "inOrg", "isRoot", "ownedBy", "referencedBy", "ownedByOid") and prev[1] != ".":
                out.append(("ERROR", f"'{val}' must follow '.' (the object itself), e.g. '. {val} ...'"))
            if nxt[0] == "lbr":
                j = i + 2
                rule = toks[j][1] if j < len(toks) else ""
                base = rule.split("_")[0]
                if val == "inOrg" and rule in ("ONE_LEVEL", "SUBTREE"):
                    pass
                elif rule not in MATCHING_RULES:
                    out.append(("ERROR", f"unknown matching rule [{rule}]; known: {', '.join(sorted(MATCHING_RULES))}"))
            continue
        if kind == "word" and prev[0] == "word" and prev[1] not in logical and prev[1] not in filters \
                and val not in logical and prev[1] != "." and not prev[1].endswith("/"):
            # two bare words in a row: likely an unknown filter name ("name like x", "name eq x")
            sqlish = {"like", "LIKE", "IS", "is", "NULL", "null", "IN", "in"}
            if val not in filters and prev[1] not in ("@type", "@path", "@relation") \
                    and val not in sqlish and prev[1] not in sqlish:
                out.append(("ERROR", f"'{val}' is not a filter name (after path '{prev[1]}'); use one of "
                                     f"{', '.join(sorted(aliases))} or a named filter (lint_query.py --help)"))
        if kind in ("op",) and nxt[0] == "word" and nxt[1] not in logical and not nxt[1].startswith(("$", "@", ".")) \
                and not re.match(r"^[A-Z]\w*Type$|^(true|false)$|^\w+:\w+$", nxt[1]) \
                and prev[1] not in ("relation", "@path", "@type", "@relation", "targetType"):
            out.append(("WARNING", f"value '{nxt[1]}' is not quoted; strings, dates and OIDs need quotes "
                                   f"(booleans, numbers, type names like UserType and QNames like org:manager do not)"))
    if not toks:
        out.append(("ERROR", "empty query"))
    # dedupe preserving order
    seen, res = set(), []
    for f in out:
        if f not in seen:
            seen.add(f)
            res.append(f)
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("query", help="filter text, or - to read stdin")
    ap.add_argument("--version")
    a = ap.parse_args()
    q = sys.stdin.read() if a.query == "-" else a.query
    v, vocab = load_vocab(a.version)
    res = lint(q.strip(), vocab)
    if not res:
        print(f"OK (midPoint {v} query language)")
        return 0
    for level, msg in res:
        print(f"{level}: {msg}")
    return 1 if any(l == "ERROR" for l, _ in res) else 0


if __name__ == "__main__":
    sys.exit(main())
