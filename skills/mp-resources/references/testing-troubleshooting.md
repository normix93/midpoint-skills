# Testing resources safely and troubleshooting

## Simulations (4.7+; both bundled versions)

Two independent switches:

- **Execution mode** of an activity: `full` (writes to repository/resources) or `preview` (computes the changes and
  stores them in a SimulationResult object). Also `shadowManagementPreview`, `dryRun`, `none`, `bucketAnalysis`.
- **Configuration to use**: `production` (objects/items in lifecycle `active` or `deprecated`) or `development`
  (`active` + `proposed`). Development configuration can only run in preview.

Lifecycle states therefore decide what is "in": put a new resource, object type, attribute mapping or reaction in
`<lifecycleState>proposed</lifecycleState>`, simulate, then switch to `active`. Set the old one `deprecated` →
`archived` to replace it. `draft`/`archived` items are ignored by every mode.

<!-- validate: ActivityDefinitionType 4.10 -->
```xml
<activity>
    <work>
        <import>
            <resourceObjects>
                <resourceRef oid="5e7c4b3a-1d0f-4e8a-9b6c-2a1f3e4d5c60"/>
                <kind>account</kind>
                <intent>default</intent>
            </resourceObjects>
        </import>
    </work>
    <execution>
        <mode>preview</mode>
        <configurationToUse><predefined>development</predefined></configurationToUse>
    </execution>
</activity>
```

The GUI offers the same through *Resource → Accounts → Simulate / Preview* and *Simulations* menu. Single changes can
be previewed in the user form with *Preview changes*.

## First connection checklist

1. *Test connection* on the resource (connector initialization, configuration validation, schema fetch).
2. Check the schema: the object class and attribute names you referenced exist (case-sensitive `ri:` names).
3. List accounts from the resource page (uses `read` + search; paging problems show here).
4. Run a preview import of a few accounts (`<execution><mode>preview</mode>` + a bucket or a filter).
5. Check classification and correlation in the simulation result, then fix mappings, then activate.

## Shadows

A shadow is midPoint's local record of a resource object (identifiers, kind/intent, situation, pending
operations; in 4.10 optionally cached attributes). Lifecycle (`ShadowLifecycleStateType`): `proposed`, `conceived`,
`gestating`, `live`, `reaping`, `corpse`, `tombstone`. "Dead" shadows (corpse/tombstone) keep history of deleted
accounts until `deadShadowRetentionPeriod` expires.

## Typical symptoms

| Symptom | Likely cause / fix |
|---|---|
| Account not created after role assignment | role has no inducement with `construction` for this resource/kind/intent; resource or object type not `active`; `create` capability disabled; policy rule/approval pending (check Cases) |
| Account created but attribute empty | no outbound mapping, condition false, `weak` mapping while target already had a value, wrong source path (`$focus/extension/x`) |
| Value keeps coming back after manual change on the resource | `strong` outbound mapping (expected) — make it `normal`/`weak` if the resource may own it; reconciliation enforces strong values |
| Value never removed | attribute `tolerant` is true (default); set `tolerant=false` or use patterns |
| Import creates duplicates | correlation missing or using a non-unique item; inbound mapping to the correlation item missing |
| Accounts stay `unmatched` | no correlator matches, correlation item values differ (case/format): add matching rule or normalization |
| Everything `disputed` | correlation too loose (names); add thresholds/weights, correlation cases |
| `deleted` users still active | no reaction for `deleted` on the authoritative resource |
| Live sync does nothing | no `liveSync` capability or token not initialized (first run only records the token) |
| "Object class not found" / schema errors | connector upgraded or schema not refreshed; check `connectorRef` version |
| Pending operations pile up | resource unreachable; see `consistency` (retry period, grace period) and the shadow's pending operations |

## Diagnostics

- Operation result in the GUI (expand the error) and the task's *Operation statistics*/*Errors* tabs.
- Shadow detail: *Situation*, *Correlation*, *Pending operations*.
- Logging: `com.evolveum.midpoint.provisioning` (resource communication), `com.evolveum.midpoint.model.impl.lens`
  (clockwork and mappings), `org.identityconnectors` / `com.evolveum.polygon` (connector) at DEBUG/TRACE, briefly.
- Tracing (operation trace) for one user recompute gives the full mapping evaluation (Performance & tracing
  section of the docs map).
