# schemaHandling — object types, attributes, activation, protection

Hand-written summary for 4.8 / 4.10. Element names verified against the generated schema; check flags with
`schema_lookup.py type <Type>`.

## Object type identity: kind + intent

- `kind`: `account`, `entitlement`, `generic` (and `association` for 4.9+ association data objects; `unknown` is
  internal). `intent` is your free label (`default`, `admin`, `group`, `ou`...).
- One object type per kind should be `<default>true</default>` (or `defaultForKind`/`defaultForObjectClass`, 4.5+).
  Assignments and constructions that do not name an intent use the default one.
- Shadows store their kind/intent after classification. If you change delineation later, run a
  *shadow reclassification* activity (`shadowReclassification` work definition, 4.10 only) or the shadows keep the
  old type; on 4.8 re-run import/reconciliation with reclassification options as described in the docs.

## Delineation and classification (4.6+)

`delineation` says which resource objects belong to the type:

| Element | Meaning |
|---|---|
| `objectClass` | `ri:inetOrgPerson`, `ri:AccountObjectClass` (CSV/DB), `ri:user` (AD/LDAP flavours) |
| `auxiliaryObjectClass` | extra classes the objects have/should get |
| `baseContext` | container (e.g. an OU) searched; `objectClass` + `filter` pointing to the container object |
| `searchHierarchyScope` | `one` or `sub` |
| `filter` | resource-side filter, e.g. `attributes/ri:employeeType = "staff"` |
| `classificationCondition` | expression evaluated in midPoint when the filter cannot express it |
| `classificationOrder` | order of evaluation when several types could match |

Before 4.6 the same things were `objectClass`, `baseContext`, `searchHierarchyScope` directly under the object type
(still accepted, deprecated since 4.6).

## Focus

`focus/type` (default `UserType`) and optional `focus/archetypeRef`: newly created owners get that archetype and
correlation only considers owners of that type/archetype. 4.9+ adds `assignmentSubtype`.

## Attributes

<!-- validate: ResourceAttributeDefinitionType 4.10 -->
```xml
<attribute>
    <ref>ri:mail</ref>                     <!-- attribute name from the resource schema -->
    <displayName>E-mail</displayName>
    <limitations><minOccurs>0</minOccurs><maxOccurs>1</maxOccurs></limitations>  <!-- override schema -->
    <matchingRule>mr:stringIgnoreCase</matchingRule>   <!-- compare values case-insensitively -->
    <tolerant>true</tolerant>              <!-- keep values not produced by midPoint (default true) -->
    <fetchStrategy>implicit</fetchStrategy> <!-- implicit | explicit | minimal -->
    <outbound>...</outbound>               <!-- 0..1 midPoint -> resource -->
    <inbound>...</inbound>                 <!-- 0..* resource -> midPoint -->
</attribute>
```

- **tolerant=false** makes midPoint remove values it did not compute (useful for group membership attributes and
  strict targets). `tolerantValuePattern` / `intolerantValuePattern` refine it with regexes.
- **exclusiveStrong**: when several strong mappings produce values, only strong ones win.
- **volatility** on an attribute (4.10; replaces `volatilityTrigger`, deprecated since 4.9.1): declare attributes the resource changes by itself (e.g. AD
  computes `userPrincipalName`) so midPoint re-reads after provisioning.
- **secondaryIdentifier**, **displayNameAttribute**: mark identifiers / the attribute shown in the GUI.
- Inbound mappings have `use` (4.8+): `synchronization` (default), `correlation`, `all`; and `evaluationPhases`
  (e.g. `beforeCorrelation` for mappings that compute correlation values).

## Outbound and inbound mappings in short

```xml
<outbound>
    <strength>strong</strength>                     <!-- strong | normal (default) | weak -->
    <source><path>givenName</path></source>
    <source><path>familyName</path></source>
    <expression><script><code>givenName + ' ' + familyName</code></script></expression>
    <condition><script><code>familyName != null</code></script></condition>
</outbound>

<inbound>
    <strength>strong</strength>
    <expression><script><code>input?.trim()</code></script></expression>  <!-- `input` = attribute value -->
    <target><path>extension/hrCostCenter</path></target>
</inbound>
```

Outbound: target is the attribute (implicit), sources are focus items. Inbound: source is the attribute (variable
`input`), target is a focus item. `asIs` is the default expression. Full mapping semantics (ranges, relativity,
time constraints, variables) are in `mp-mappings`.

## Activation

`activation` maps midPoint activation to the account:

| Element | Typical use |
|---|---|
| `administrativeStatus` | `outbound` with `<expression><asIs/></expression>` to push enable/disable; `inbound` on a source |
| `existence` | outbound mapping deciding whether the account should exist (e.g. keep disabled accounts for 30 days) |
| `disableInsteadOfDelete` | when the account is unassigned, disable instead of deleting |
| `delayedDelete` | delete some time after disabling (`<deleteAfter>P30D</deleteAfter>`) |
| `preProvision` | create accounts N days before validFrom |
| `validFrom`, `validTo`, `lockoutStatus` | when the connector supports them |

If the system has no native enable/disable, configure a simulated `activation` capability (see
`connectors-capabilities.md`).

## Credentials

`credentials/password` with outbound (`asIs` copies the user password; `generate` creates one) and optional
`passwordPolicyRef`. Inbound password mappings are possible only when the resource can return passwords (rare).

## Protection and marks

- **4.8**: `<protected><filter><q:text>attributes/ri:dn = "cn=admin,o=example"</q:text></filter></protected>`
  (filter on identifiers only). Protected accounts are visible but midPoint never modifies them.
- **4.10**: `<marking><markRef oid="00000000-0000-0000-0000-000000000800"/><pattern><filter>...</filter></pattern></marking>`
  (Protected mark). Marks can also be put on individual shadows from the GUI; other built-in shadow policy marks
  control which operations are allowed. `protected` still works but is deprecated.

## Iteration (unique usernames)

`iteration/maxIterations` + an outbound expression using `iteration`/`iterationToken` variables generates
`jsmith`, `jsmith1`, `jsmith2` until a free value is found. Optional `postIterationCondition` checks uniqueness
elsewhere.

## Dependencies and ordering

`dependency` (resourceRef, kind, intent, strictness `strict`|`relaxed`|`lax`, order) makes provisioning wait for
another resource (e.g. create the AD account before Exchange mailbox).

## Multiple accounts on one resource (multiaccounts)

Use several intents and `multiplicity` (`maxOccurs`) or tags; see the "Multiaccounts" page in the docs map.

## Resource templates and inheritance

- A resource with `<abstract>true</abstract>` (4.6+) is a template that cannot be used directly; concrete
  resources point to it with `<super><resourceRef oid="..."/></super>`. (`<template>true</template>` is different: it
  only offers the resource as a starting point in the resource wizard.) Merging happens per item (object types identified by kind+intent, attributes by ref).
- Object types can inherit from another type in the same resource with `objectType/super` (kind+intent).
- Verify the effective result in the GUI (resource → schema handling) or with a preview/simulation.
