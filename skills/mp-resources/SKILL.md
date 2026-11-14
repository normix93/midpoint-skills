---
name: mp-resources
description: Evolveum midPoint resources (connected systems) for 4.8 LTS and 4.10 — connector configuration, schemaHandling object types (kind/intent, delineation, focus), attribute inbound/outbound mappings, synchronization situations and reactions, correlation, activation and credentials, entitlements and associations (legacy 4.8 vs 4.9+ associationType), protected/marked accounts, capabilities, shadows, simulations and resource troubleshooting. Use whenever someone configures, reviews or debugs a midPoint resource (AD, LDAP, CSV, DB, HR source, target system) or asks why an account was not created, linked, updated or correlated.
---

# midPoint resources

A **resource** object describes one connected system: which ConnId connector talks to it, how its object classes
map to midPoint object types, how data flows in (inbound) and out (outbound), and how midPoint reacts when it finds
changes there. In SailPoint terms it is the "source"; in midPoint the same resource can be both authoritative and
target.

Versions: 4.8 LTS and 4.10. Configuration written for 4.8 mostly works on 4.10 with deprecation warnings; the
reverse is not true (associations, marks, caching are 4.9+). Ask for the version when it changes the answer.

## Anatomy (what goes where)

```
resource
├── connectorRef / connectorConfiguration      which connector + its properties (icfc:configurationProperties)
├── schema                                      generated from the connector (do not hand-write)
├── schemaHandling
│   ├── objectType  (kind + intent)             one per kind of object you manage: account/default, entitlement/group ...
│   │   ├── delineation                         objectClass, baseContext, filter, classificationCondition
│   │   ├── focus                               type (UserType, RoleType, OrgType...), archetypeRef
│   │   ├── attribute[ref]                      inbound / outbound mappings, limitations, matchingRule, tolerant
│   │   ├── activation, credentials             administrativeStatus, existence, password mappings
│   │   ├── correlation                         how to find the owner of a new object (4.6+)
│   │   ├── synchronization/reaction            situation → actions (4.6+)
│   │   ├── marking (4.9+) / protected (≤4.8)   accounts midPoint must not touch
│   │   └── association (≤4.8, deprecated 4.9)  group membership the old way
│   └── associationType (4.9+)                  group membership / relations the new way
├── capabilities/configured                     switch off or simulate connector capabilities
└── consistency, business, lifecycleState ...
```

Verify any element with `python3 ../mp-schema/scripts/schema_lookup.py type ResourceObjectTypeDefinitionType`.

## Decision guide

| The user wants... | Do this | Read |
|---|---|---|
| HR / authoritative source creating users | inbound mappings + `unmatched → addFocus`, `unlinked → link`, `linked → synchronize`, `deleted` → `inactivateFocus`/`deleteFocus`; disable create/update/delete capabilities | `assets/hr-csv-authoritative.xml`, `references/synchronization-correlation.md` |
| Target system receiving accounts | outbound mappings; accounts appear through assignments/inducements with a construction (see `mp-roles-policies`) | `assets/ldap-target-groups-4.10.xml` |
| Group membership | entitlement object type + association; 4.8: `objectType/association`; 4.10: `associationType` | `references/associations.md` |
| Find the owner of existing accounts | `correlation/correlators/items` (or `filter`, `expression`, `idMatch`) then import or reconcile | `references/synchronization-correlation.md` |
| Never touch admin/service accounts | 4.10: `marking` with the Protected mark; 4.8: `protected` | `references/schema-handling.md` |
| Enable/disable accounts | `activation/administrativeStatus` outbound; if the system has no native status, simulate it with the `activation` capability (attribute + enable/disable values) | `references/connectors-capabilities.md` |
| Test without breaking production | `lifecycleState` `proposed` on the resource/object type/mapping + simulation tasks (preview) | `references/testing-troubleshooting.md` |
| Copy the same config to many resources | resource templates: `abstract`, `super` (resource inheritance) and object type inheritance | `references/schema-handling.md` |

## Rules that prevent most resource bugs

1. **Situations are about links, not legality.** `unmatched`/`unlinked`/`linked`/`deleted`/`disputed` only say
   whether the shadow has an owner. Whether the user *should* have the account is decided by assignments and policy.
2. **Nothing happens by default.** A situation without a reaction is only recorded. Give each situation an action
   on purpose, and leave `unmatched` empty on targets unless you want orphans created or deleted.
3. **Mapping strength matters**: `strong` always enforces, `normal` (default) applies changes of its sources, `weak`
   only fills an empty target. Use `weak` for usernames and initial values; `strong` for data the source owns.
   Details in `mp-mappings`.
4. **Correlation must be unique.** Correlate on an immutable identifier (employee number), not on names. If several
   candidates match the shadow becomes `disputed`; use `createCorrelationCase` to let a human decide.
5. **`deleted` → `synchronize`** (it unlinks automatically). `unlink` still parses but is deprecated since 4.9.
6. **Do not hand-write `<schema>`**: run *Test connection* / refresh schema; reference attributes by `ri:` names
   exactly as the schema shows them (case matters: `ri:sAMAccountName`).
7. **Validate** every resource you produce: `python3 ../mp-schema/scripts/validate_object.py file.xml --version 4.8`
   (or 4.10), then `python3 scripts/check_connector_config.py file.xml` for the connector properties (LDAP, AD,
   CSV, MS Graph: unknown/misspelled/missing-required properties, plain-text secrets). For other connectors copy
   property names from the ConnectorType object or an Evolveum sample.

## Version differences that bite

| Topic | 4.8 LTS | 4.10 |
|---|---|---|
| Group membership | `objectType/association` (direction, associationAttribute, valueAttribute) | `schemaHandling/associationType` with subject/object, native or simulated *reference attributes* (`capabilities/configured/references`); old syntax deprecated |
| Protected accounts | `objectType/protected` | `objectType/marking` + Protected mark (`...000800`); also policy marks per shadow |
| Shadow caching | limited | `caching` per object type (`cachingStrategy passive`, scope, TTL) |
| Operation policy | — | `defaultOperationPolicy` (marks controlling add/modify/delete/sync per object type) |
| `unlink` action | normal | deprecated |
| Work items via REST, cases | — | new endpoints (see `mp-query-rest`) |

Full list: `../mp-schema/references/schema/changes-4.8-to-4.10.md` (search "Resource", "Shadow", "Association").

## Connector properties (generated)

`references/connectors/ldap.md` (LDAP + Active Directory), `csv.md`, `msgraph.md` list every configuration property
of the current Evolveum connector releases, generated from their source: name, type, required, secret, default and
help text. Grep them before writing `icfc:configurationProperties`; e.g.
`grep -n "^| \`pagingStrategy\`" references/connectors/ldap.md`. The header of each file says which connector
release it was built from; properties of older releases can differ.

## Bundled examples (validated)

| File | What |
|---|---|
| `assets/hr-csv-authoritative.xml` | CSV HR source → users, correlation on personal number, lifecycle from status (4.8 + 4.10) |
| `assets/ldap-target-groups-4.10.xml` | LDAP target, groups as entitlements linked to roles, `associationType`, Protected mark |
| `assets/ldap-target-groups-4.8.xml` | same in 4.8 syntax (legacy association, `protected`) |

More Apache-licensed, version-tagged samples: https://github.com/Evolveum/midpoint-samples/tree/master/samples/resources

## Official pages

Find exact URLs with `grep -i "<keyword>" ../mp-schema/references/docs-map-4.10.md` (or `-4.8.md`): "Resource
Schema Handling", "Synchronization", "Correlation", "Entitlements and Associations", "Capabilities",
"Resource wizard", "Simulations".
