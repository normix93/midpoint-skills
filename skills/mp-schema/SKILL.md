---
name: mp-schema
description: Evolveum midPoint schema and configuration-object reference for 4.8 LTS and 4.10, generated from midPoint's own XSDs and Java sources. Use when someone asks which elements a midPoint object or container accepts (resource, role, user, task, object template, system configuration, security policy...), whether an element is deprecated/experimental/new in a version, what changed between 4.8 and 4.10, which expression functions (midpoint.*, basic.*, log.*) exist, wants midPoint XML validated, or needs the right docs.evolveum.com page.
---

# midPoint schema, functions and validation

midPoint is configured through XML (or JSON/YAML) objects whose structure is defined by XSD files in the midPoint
source tree. The official documentation is large, version-split and partly out of date. This skill answers
structure questions from the schema itself, so the answer matches the version the user runs.

All data here is **generated**; never guess an element name. Look it up.

## Which version?

Bundled: **4.8** (LTS) and **4.10**. Ask which one the user runs if it matters and they did not say; default to
4.10 for new work and call out anything that does not exist in 4.8. The other skills in this set follow the same
convention.

The data comes from the head of the `support-4.8` and `support-4.10` branches: the latest patch release of
each line plus fixes not released yet. Backports exist (some 4.10-era elements are already in support-4.8; one element in support-4.10 is
marked "since 4.11"), so an older patch release may lack an element shown here: when that matters, say so and
suggest validating on a test node. Element flags give exact versions (`since 4.9`); the function lists and the
4.8→4.10 diff only tell "present in 4.8" vs "added after 4.8" (4.9 or 4.10).

## Tools (run them; they are stdlib Python)

```bash
S=skills/mp-schema/scripts           # adjust to where the skill is installed
python3 $S/schema_lookup.py type ResourceObjectTypeDefinitionType          # own + inherited elements, flags
python3 $S/schema_lookup.py type MappingType --full --version 4.8         # with element descriptions
python3 $S/schema_lookup.py element correlation                           # which types declare <correlation>
python3 $S/schema_lookup.py enum SynchronizationSituationType             # allowed values
python3 $S/schema_lookup.py object role                                   # <role> -> RoleType
python3 $S/schema_lookup.py group expressionEvaluator                     # <script>, <path>, <const>, ...
python3 $S/schema_lookup.py function getLinkedShadow                      # midpoint./basic./log. functions
python3 $S/schema_lookup.py diff ResourceObjectTypeDefinitionType         # 4.8 -> 4.10 differences
python3 $S/schema_lookup.py search Correlat                               # type names containing text
python3 $S/validate_object.py my-resource.xml --version 4.8 --quiet       # validate objects
```

`validate_object.py` walks the XML against the schema of the chosen version and reports unknown elements (with
"did you mean" and "it exists in 4.10" hints), invalid enumeration values, removed, deprecated, experimental and
too-new elements. It does not check connector configuration properties, `ri:` attributes, OIDs or expression
logic. Run it on every object you write before handing it over, and mention residual warnings.

## References (open only what you need)

| File | Use for |
|---|---|
| `references/schema/<v>/index.md` | object elements → type → file; substitution groups; types per file |
| `references/schema/<v>/<file>.md` | full element tables of every complex type in one XSD (large: grep, do not read whole) |
| `references/schema/changes-4.8-to-4.10.md` | new/removed types, added/removed/deprecated elements, new functions |
| `references/functions-<v>.md` | signatures + Javadoc summary of `midpoint.*`, `basic.*`, `log.*` |
| `references/docs-map-<v>.md` | every official reference page title → URL, with experimental/deprecated/outdated markers |
| `references/xml-conventions.md` | namespaces, prefixes, OIDs, references, polystrings, deltas, file formats |

Grep pattern: `grep -n "^## ResourceObjectTypeDefinitionType" -A60 references/schema/4.10/common_common-provisioning.md`.

## How to answer

1. Identify the object/container type (`object` / `element` commands), then list elements with `type`.
2. Check flags: `DEPRECATED since X` → give the replacement (the description usually names it) and say whether the
   user's version is affected; `since X` newer than the user's version → do not suggest it; `experimental` → say so.
3. For behaviour (what a setting *does*), combine the schema description with the topic skill
   (`mp-resources`, `mp-mappings`, `mp-roles-policies`, `mp-query-rest`, `mp-tasks`, `mp-workflows-certification`,
   `mp-notifications`, `mp-gui-auth`) and link the official page from the docs map.
4. Write XML in the 4.x style (see `references/xml-conventions.md`), then validate it.

## Licensing note (why there is no copied documentation)

The schema and Java sources are Apache-2.0/EUPL-1.2, so their annotations are reproduced here with attribution.
The prose documentation on docs.evolveum.com is CC BY-NC-ND 4.0: the skills summarize in their own words and link
to it instead of copying it. When quoting, keep it to a short phrase and link the page.
