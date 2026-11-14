---
name: mp-tasks
description: Evolveum midPoint server tasks and bulk actions for 4.8 LTS and 4.10 — activity-based task definitions (import, reconciliation, live synchronization, recomputation, iterative/non-iterative scripting, cleanup, deletion, reports, shadow refresh/cleanup/reclassification, certification activities), scheduling (cron, interval), execution modes and simulation, multi-threading and buckets, error handling, task states, thresholds, and the bulk action (scripting) language. Use when someone creates, schedules, debugs or speeds up a midPoint task, or writes a bulk action to change many objects.
---

# midPoint tasks and bulk actions

Since 4.4 a task is a container for an **activity**: `task/activity/work/<workDefinition>` says what to do, the rest
of the activity says how (execution mode, distribution, error handling, reporting, policies). Pre-4.4 tasks with
`handlerUri` and extension properties are legacy; rewrite them in activity form when you touch them.

```xml
<task>
    <name>...</name>
    <executionState>runnable</executionState>         <!-- runnable | suspended (import paused) -->
    <schedule>
        <recurrence>recurring</recurrence>             <!-- single | recurring -->
        <cronLikePattern>0 30 2 * * ?</cronLikePattern> <!-- Quartz: sec min hour day month weekday -->
        <!-- or <interval>3600</interval> in seconds -->
    </schedule>
    <activity>
        <work><reconciliation>...</reconciliation></work>
        <execution><mode>preview</mode></execution>    <!-- simulate first -->
        <distribution><workerThreads>4</workerThreads></distribution>
    </activity>
</task>
```

Validated examples: `assets/tasks-examples.xml` (reconciliation, recompute in preview, iterative bulk action).

## Work definitions (pick one)

| Goal | Work | Selects |
|---|---|---|
| Load accounts from a resource | `import` | `resourceObjects` (resourceRef + kind/intent or objectclass) |
| Periodic full sync, detect deletions and drift | `reconciliation` | `resourceObjects` |
| Near-real-time changes | `liveSynchronization` | `resourceObjects` |
| JMS/AMQP change messages | `asynchronousUpdate` | `updatedResourceObjects` |
| Re-apply policies/templates to focus objects | `recomputation` | `objects` (type + query) |
| Bulk change per object | `iterativeScripting` | `objects` + `scriptExecutionRequest` |
| One-off script (no iteration) | `nonIterativeScripting` | `scriptExecutionRequest` |
| Apply explicit deltas to many objects | `iterativeChangeExecution` / `explicitChangeExecution` (4.6+) | `objects` + delta |
| Delete objects matching a query | `deletion` | `objects` |
| Housekeeping (audit, closed tasks/cases, reports) | `cleanup` | cleanup policies in system configuration or inline |
| Retry pending operations / expire dead shadows | `shadowRefresh`, `shadowCleanup` | resource objects |
| Fix shadow kind/intent after delineation changes | `shadowReclassification` (**4.10 only**) | resource objects |
| Validity/trigger processing | `focusValidityScan`, `triggerScan` (built-in tasks exist) | |
| Reports | `reportExport`, `distributedReportExport`, `reportImport` | report reference |
| Certification steps | `certificationStartCampaign`, `...OpenNextStage`, `...CloseCurrentStage`, `...Remediation`, `...ReiterateCampaign` (**4.9+/4.10**) | campaign |
| Role mining / analysis | `roleAnalysisClustering`, `roleAnalysisPatternDetection` (4.8+) | session |

Full list per version: `python3 ../mp-schema/scripts/schema_lookup.py type WorkDefinitionsType --version 4.8`.
Composite tasks: `activity/composition/activity[]` with `order` (e.g. import then recompute), or `tailoring` of
predefined sub-activities (reconciliation has operation-completion, resource-objects, remaining-shadows parts).

## Simulation and safety

- `execution/mode`: `full`, `preview` (SimulationResult object, nothing written), `shadowManagementPreview`,
  `dryRun`, `none`, `bucketAnalysis`. `execution/configurationToUse/predefined`: `production` / `development`
  (uses `proposed` configuration; preview only). See `mp-resources/references/testing-troubleshooting.md`.
- Thresholds: assign the task a role with order-2 policy rules + `policyThreshold` + `suspendTask` (4.8 and 4.10),
  or use activity `policies` (4.10). Example in `mp-roles-policies/references/policy-rules.md`.
- Error handling: `activity/controlFlow/errorHandling` (per error category: `stop`, `ignore`, `retryLater`),
  `stopAfter` (stop after N errors); failed objects can be re-run with `objects/failedObjectsSelector`.

## Performance

- `distribution/workerThreads` (threads in one node), `distribution/buckets` (split the object set by OID or by an
  attribute; required for multi-node `workers`), `distribution/workers/workersPerNode` (cluster).
- Use `useRepositoryDirectly` / `noFetch` style options when the resource does not need to be read.
- Watch *Performance* and *Operation statistics* tabs; huge recomputes are often slowed by expensive searches in
  mappings.

## States

`executionState`: `runnable` (waiting for schedule), `running`, `waiting` (e.g. for subtasks), `suspended`,
`closed`. `schedulingState` (4.3+) adds `ready`/`waiting`/`suspended`/`closed`. A suspended task keeps its progress
(bucket state); *Resume* continues, *Run now* starts a new run.

## Bulk actions (scripting language)

Pipeline of expressions in namespace `s` (`http://midpoint.evolveum.com/xml/ns/public/model/scripting-3`):
`search` → actions. Actions (schema-derived): `add`, `modify`, `delete`, `recompute`, `assign`, `unassign`,
`enable`, `disable`, `execute` (Groovy with `input`), `evaluateExpression`, `generateValue`, `notify`, `log`,
`resolveReference`, `resumeTask`, `testResource`, `applyDefinition`, `purgeSchema`; control: `pipeline`,
`sequence`, `foreach`, `filter`, `filterContent`, `select`. Generic form `<s:action><s:type>recompute</s:type>`
with `<s:parameter>`s also works.

<!-- validate: ExecuteScriptType 4.8 -->
```xml
<s:executeScript xmlns:s="http://midpoint.evolveum.com/xml/ns/public/model/scripting-3">
    <s:pipeline>
        <s:search>
            <s:type>UserType</s:type>
            <s:searchFilter><q:text>costCenter = "CC-100"</q:text></s:searchFilter>
        </s:search>
        <s:assign>
            <s:targetRef oid="3b1f0a2c-5d6e-4f70-8a91-b2c3d4e5f602" type="RoleType"/>
        </s:assign>
    </s:pipeline>
    <s:options><s:continueOnAnyError>true</s:continueOnAnyError></s:options>
</s:executeScript>
```

Run it: GUI *Bulk actions* page (needs `authorization-ui-3#bulkAction` + bulk/model authorizations), REST
`POST /rpc/executeScript`, or as a task (`iterativeScripting` with `scriptExecutionRequest` for big sets — it is
restartable and multi-threaded). Prefer `iterativeScripting` for anything over a few hundred objects.

Docs pages: grep "Bulk actions", "Activities", "Task", "Thresholds", "Buckets" in
`../mp-schema/references/docs-map-<v>.md`.
