# Synchronization and correlation

Hand-written summary (4.8 / 4.10). The 4.6+ syntax lives inside each `schemaHandling/objectType`; the pre-4.6
`synchronization/objectSynchronization` section is deprecated (since 4.6, its `reaction` since 4.8) but still parsed.

## How a change is processed

1. A change is detected by a **flavor**: import, reconciliation, live synchronization, asynchronous update, or
   "discovery" (midPoint stumbles on an unexpected object while provisioning). The **channel** records which one.
2. The shadow is **classified** (kind/intent) if it is new.
3. midPoint determines the **situation** (correlating if the shadow has no owner yet).
4. The matching **reaction** runs its **actions**; `synchronize`, `link`, `addFocus` start the normal clockwork,
   so inbound mappings, object template, assignments and outbound mappings to *other* resources all run.

All flavors share the same reactions; restrict a reaction with `<channel>` (e.g. only during import) or a
`<condition>` when you really need different behaviour.

## Situations (`SynchronizationSituationType`)

| Situation | Meaning | Typical action on a source (HR) | Typical action on a target |
|---|---|---|---|
| `linked` | shadow has an owner | `synchronize` | `synchronize` |
| `unlinked` | correlation found exactly one owner, not linked yet | `link` | `link` |
| `unmatched` | no owner found | `addFocus` | none (report), or `inactivateResourceObject` / `deleteResourceObject` to clean orphans |
| `disputed` | several possible owners / uncertain | `createCorrelationCase` | `createCorrelationCase` |
| `deleted` | object vanished from the resource | `inactivateFocus` or `deleteFocus` (or `synchronize`) | `synchronize` (unlinks automatically) |

Actions (`SynchronizationActionsType`, 4.6+): `synchronize`, `link`, `unlink` (deprecated 4.9), `addFocus`,
`deleteFocus`, `inactivateFocus`, `deleteResourceObject`, `inactivateResourceObject`, `createCorrelationCase`.
Action options: `reconcile`, `reconcileAll`, `limitPropagation` (do not push to other resources), `objectTemplateRef`;
`synchronization/defaultSettings` sets them for all reactions. `synchronization/opportunistic` (default true) lets
midPoint link a conflicting existing account when it correlates.

<!-- validate: SynchronizationReactionsType 4.10 -->
```xml
<synchronization>
    <defaultSettings><limitPropagation>true</limitPropagation></defaultSettings>
    <reaction>
        <name>new-hr-record</name>
        <situation>unmatched</situation>
        <channel>http://midpoint.evolveum.com/xml/ns/public/common/channels-3#import</channel>
        <actions><addFocus/></actions>
    </reaction>
</synchronization>
```

Channel URIs: `...channels-3#import`, `#reconciliation`, `#liveSync`, `#asyncUpdate`, `#discovery`, `#user` (GUI),
`#rest`. Prefix: `http://midpoint.evolveum.com/xml/ns/public/common/channels-3`.

## Correlation (4.6+)

Defined per object type in `correlation`:

<!-- validate: CorrelationDefinitionType 4.10 -->
```xml
<correlation>
    <correlators>
        <items>                                   <!-- items correlator: compare focus items -->
            <name>by-employee-number</name>
            <item><ref>employeeNumber</ref></item> <!-- focus item; value comes from the inbound mapping to it -->
        </items>
        <items>                                   <!-- second rule, lower confidence -->
            <name>by-name-and-birthdate</name>
            <item><ref>familyName</ref></item>
            <item><ref>extension/dateOfBirth</ref></item>
            <composition><weight>0.6</weight></composition> <!-- confidence of this rule (default 1.0) -->
        </items>
    </correlators>
    <thresholds>
        <definite>1.0</definite>                  <!-- >= definite: owner is certain -->
        <candidate>0.5</candidate>                <!-- between candidate and definite: disputed / case -->
    </thresholds>
</correlation>
```

- Correlation values come from **inbound mappings** targeting the correlated focus items. If a source attribute is
  needed only for correlation, give its inbound mapping `<use>correlation</use>` (4.8+); if it must be computed
  before correlation, add `<evaluationPhases><include>beforeCorrelation</include></evaluationPhases>`.
- Correlator types: `items`, `filter` (`ownerFilter` with a query + optional `confirmation` expression; this is
  where the pre-4.6 `correlation` filter moved), `expression`, `idMatch` (external ID Match service), `composite`,
  `none`.
- Rule composition: `composition` with `weight` (resulting confidence), `tier`, `order` and `ignoreIfMatchedBy`
  (rule A implies rule B). Confidence can also be computed by `confidence/expression`.
- Item search tuning: `item/search` with `matchingRule`, `fuzzy` (levenshtein/similarity on the native PostgreSQL
  repository) and `index` (custom normalization defined in the object template item `indexing`).
- Correlation can be defined on the resource object type or in the **object template** (`objectTemplate/correlation`),
  which is shared by all sources feeding the same users (marked experimental in the 4.10 schema).
- An attribute-level shortcut also exists: `<attribute><ref>ri:empNo</ref><correlator/>...` uses that attribute's
  inbound target as the correlation item (keep a single inbound target when you use it).
- Uncertain results become **correlation cases** (`createCorrelationCase` action); operators resolve them in
  *Cases → Correlation*. The resolution links or creates the owner.

## Pre-4.6 syntax (what to migrate when you see it)

| Old (`synchronization/objectSynchronization`) | New (`schemaHandling/objectType`) |
|---|---|
| `kind`, `intent`, `objectClass` | object type identity, `delineation/objectClass` |
| `focusType` | `focus/type` |
| `condition` | `delineation/classificationCondition` |
| `correlation` (filter) + `confirmation` | `correlation/correlators/filter/ownerFilter` + `.../confirmation` |
| `reaction/situation` + `action/handlerUri` (`#link`, `#addFocus`, `#deleteShadow`...) | `synchronization/reaction` + `actions/<link/>`... |
| `objectTemplateRef`, `reconcile`, `limitPropagation` | `synchronization/defaultSettings/...` |

`synchronizationSorter` (custom classification/situation expression) stays at the resource level.

## Tasks that drive synchronization

| Need | Work definition (`activity/work`) | Notes |
|---|---|---|
| First load / one-off | `import` | processes all objects of the object type; respects reactions |
| Periodic full comparison | `reconciliation` | also detects deleted objects and fixes attribute drift (outbound strong/normal) |
| Near-real-time changes | `liveSynchronization` | needs the `liveSync` capability (DB tables with timestamp, LDAP changelog, AD uSNChanged...) |
| Message-based changes | `asynchronousUpdate` | JMS/AMQP sources |
| Re-apply policy without reading the resource | `recomputation` (focus side) | |

`resourceObjects` in the work definition selects `resourceRef` + `kind`/`intent` (or `objectclass`). Add
`<execution><mode>preview</mode></execution>` (or `shadowManagement`/`simulate` variants) to simulate. See `mp-tasks`.

## Debugging checklist

1. Shadow → *Synchronization situation* and *Correlation* tabs: what did midPoint decide and why?
2. Was the shadow classified to the expected kind/intent (delineation/filter/condition)?
3. Do the correlated focus items actually receive values (inbound mapping to that item exists, `use` ≠ only
   synchronization when needed for correlation, phase `beforeCorrelation` when computed)?
4. Is there a reaction for the situation *and* channel? No reaction → nothing happens.
5. Check the task's operation result / simulation result, then trace (logging `com.evolveum.midpoint.model.impl.sync`
   and `...model.impl.correlation` at DEBUG) if still unclear.
