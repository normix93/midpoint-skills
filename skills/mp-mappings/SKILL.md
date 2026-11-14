---
name: mp-mappings
description: Evolveum midPoint mappings and expressions for 4.8 LTS and 4.10 — inbound/outbound/template mappings, strength (strong/normal/weak), sources and targets, conditions, ranges, relativity, time constraints, expression evaluators (script, path, const, generate, assignmentTargetSearch...), Groovy/Velocity scripts and their variables (focus, projection, input, actor, iteration...), midpoint.* and basic.* functions, object templates, function libraries and sequences. Use when someone writes, reviews or debugs any midPoint mapping or expression, asks why a value is not set/removed, or needs a Groovy snippet for midPoint.
---

# midPoint mappings and expressions

A **mapping** moves values from sources to a target through an **expression**. The same structure appears in
resource attributes (inbound/outbound), object templates, role constructions and inducements (focus mappings),
assignments, notifications, reports and policies. Learn it once:

```xml
<mapping>                                   <!-- or <outbound>, <inbound>, <mapping> in a template -->
    <name>full-name</name>                  <!-- always name mappings: traces and errors become readable -->
    <strength>strong</strength>             <!-- strong | normal (default) | weak -->
    <source><path>givenName</path></source>
    <source><path>familyName</path></source>
    <expression>
        <script><code>basic.concatName(givenName, familyName)</code></script>
    </expression>
    <target><path>fullName</path></target>
    <condition><script><code>givenName != null || familyName != null</code></script></condition>
</mapping>
```

## Strength — the first thing to decide

| Strength | Applies when | Use for |
|---|---|---|
| `strong` | always (every recompute/reconcile enforces the value; overrides other changes) | data owned by the source/policy: HR attributes, computed IDs, group membership you own |
| `normal` (default) | when one of its sources changes; a later manual change of the target survives until the source changes again | "propagate changes" behaviour, attributes users may edit afterwards |
| `weak` | only when the target has no value (from any mapping or user) | initial values: username, initial password, default department |

Consequences people trip over: a `strong` outbound value comes back after an admin edits it on the resource; a
`weak` value never updates; a `normal` mapping without sources only applies on creation.

## Mapping types and their implicit parts

| Where | Source(s) | Target | Notes |
|---|---|---|---|
| Resource **outbound** (`attribute/outbound`) | focus items (`$focus/...`, short `givenName`) | the attribute (implicit) | runs when the user has (or gets) the account |
| Resource **inbound** (`attribute/inbound`) | the attribute (implicit, variable `input`) | focus item (`<target><path>`) | runs on synchronization; `use`: synchronization / correlation / all |
| **Object template** (`objectTemplate/mapping` or `item/mapping`) | focus items | focus item | user "business rules": fullName, username, org from department; `evaluationPhase` |
| Role **inducement/construction** attribute mapping | focus, assignment variables | account attribute | per-role attribute values (e.g. AD group, department code) |
| **focusMappings** in inducement | focus | focus | role-driven user changes |
| **Assignment/inducement condition** | focus | boolean | dynamic role membership |

## Expression evaluators (pick the simplest)

| Evaluator | Example | Use |
|---|---|---|
| `asIs` (default when no expression) | `<expression><asIs/></expression>` | copy the value |
| `path` | `<path>$focus/extension/costCenter</path>` | copy from another path |
| `const` | `<const>ldapHost</const>` | environment constant from `config.xml` `<constants>` or `MP_SET_midpoint_constants_<name>` env var (same config across dev/test/prod) |
| `value` | `<value>Employee</value>` | literal (several `<value>` = multi-valued) |
| `script` | `<script><code>input?.toLowerCase()</code></script>` | anything else (Groovy by default) |
| `generate` | `<generate><valuePolicyRef oid="..."/></generate>` | passwords, random IDs |
| `assignmentTargetSearch` | find a role/org by name and produce an assignment | inbound → assignments, auto-assignment |
| `referenceSearch` | find an object and produce a reference | e.g. manager or org reference |
| `associationFromLink` / `associationTargetSearch` | association values | group membership (see mp-resources) |
| `function` | call a custom function library | shared logic |
| `sequentialValue` | next value of a SequenceType object | employee numbers, UIDs |

List for your version: `python3 ../mp-schema/scripts/schema_lookup.py group expressionEvaluator`.

## Scripts

- Groovy is the default and recommended language. Velocity (`<language>velocity</language>` or the full URI
  `http://midpoint.evolveum.com/xml/ns/public/expression/language#velocity`) is fine for text templates.
  JavaScript (Nashorn) and Python are optional add-ons on current JDKs.
- Sources are variables by their last path segment (`givenName`), also available under explicit `<name>`.
- Main variables: `input` (inbound value / transform input), `focus` (`user` is a deprecated alias), `projection`
  (`account`/`shadow` deprecated aliases), `resource`, `operation` (`add`/`modify`/`delete`), `actor`,
  `configuration` (system configuration), `iteration`/`iterationToken`, `legal`, `assigned`, `focusExists`,
  `administrativeStatus`, `entitlement`, plus mapping-specific ones (assignment path in roles, `event` in
  notifications, `object` in policies). Function libraries: `midpoint.*`, `basic.*`, `log.*`.
- Scripts may run **several times** per operation (old and new state, preview, retries): no side effects.
- `relativityMode`: `relative` (default, evaluated per value) vs `absolute` (gets whole collections — use for
  multi-valued logic). `includeNullInputs` (default true) means the script also runs with null inputs:
  always null-check.
- Return `null` to produce no value. Return a list for multi-valued targets.

Function signatures with descriptions: `../mp-schema/references/functions-<version>.md`.
Snippets for common tasks: `references/groovy-cookbook.md`.

## Conditions, ranges, time

- **Condition false does not mean "skip"**: if a mapping produced a value before and its condition becomes false,
  the value is *removed* (as the mapping no longer gives it). That is how conditional group membership works.
- **Range** (`<target><set>...`): which existing target values the mapping is authoritative for, so it can remove
  values it no longer produces: `predefined` `all` / `none` / `matchingProvenance` (4.x, with value metadata) or a
  `condition` expression on each value. Ranges are evaluated even when the condition is false.
- **timeFrom/timeTo**: activate a mapping relative to a date (`referenceTime` + `offset`, e.g. disable account
  30 days after `activation/validTo`). midPoint creates triggers to re-evaluate at that time.
- **Channels**: `channel` / `exceptChannel` limit a mapping to e.g. import only.

## Object templates

Referenced from system configuration (`defaultObjectPolicyConfiguration` per type/archetype) or an archetype
(`archetypePolicy/objectTemplateRef`). Contain `mapping` (evaluationPhase `beforeAssignments` default,
`afterAssignments`, `afterProjections`), `item` definitions (display, limitations, item-level mappings, indexing
for correlation), `includeRef` (compose templates), `iterationSpecification` (unique names). Details:
`references/object-templates.md`.

## Before handing over a mapping

1. Name it; choose strength deliberately; null-check inputs.
2. Validate the containing object: `python3 ../mp-schema/scripts/validate_object.py file.xml --version 4.10`.
3. Test with *Preview changes* on one user or a preview task; read the trace if the value is wrong.
4. Mention version-specific parts (e.g. `use`, metadata ranges, `assignmentSubtype` are newer than 4.8).
