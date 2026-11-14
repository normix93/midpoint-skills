# Policy rules

A policy rule = **constraints** (when does it trigger) + **actions** (what happens) + optional `condition` and
`evaluationTarget`. Constraints that trigger record a **policy situation** on the object/assignment, which reports,
certification and other rules can use.

## Where to put a rule

| Location | Applies to |
|---|---|
| `role/assignment/policyRule` (a rule "assigned" to the role itself) | assignments of *this* role (e.g. SoD for this role, approval of this role) |
| `role/inducement/policyRule` in a metarole / archetype | assignments of every role that has the metarole/archetype |
| `systemConfiguration/globalPolicyRule` with `focusSelector` / `targetSelector` | everything matching the selectors (e.g. all roles with riskLevel high) |
| `user/assignment/policyRule` | rare: rule on one object |

## Constraints (`policyConstraints`)

| Constraint | Triggers when |
|---|---|
| `exclusion` | the user has this role together with `targetRef` / `targetArchetypeRef` (SoD; bidirectional) |
| `requirement` (4.9+) | the user has this role *without* the required one |
| `minAssignees` / `maxAssignees` | a role would have too few/many members (e.g. at least 2 owners) |
| `assignment` | an assignment of this role is added/modified/deleted (operation in `operation`) |
| `modification` | the object is modified (optionally specific `item`s, operation add/modify/delete) |
| `hasAssignment` / `hasNoAssignment` | the object has / lacks an assignment |
| `objectState` / `assignmentState` | a filter or expression on object/assignment state is true |
| `objectTimeValidity` / `assignmentTimeValidity` | validity approaching/expired (`item`, `activateOn` duration) |
| `situation` | another rule already triggered (`situation` URI) |
| `transition` | state changed between old and new (before/after) |
| `collectionStats` | an object collection count is out of bounds (dashboards/compliance) |
| `custom` | expression |
| `alwaysTrue` | always (useful with `condition` or to attach actions) |
| `orphaned` (experimental) | object without owner |
| `and` / `or` / `not` / `ref` | combinations and reuse |

## Actions (`policyActions`)

| Action | Effect |
|---|---|
| `enforcement` | stop the operation with an error |
| `approval` | suspend and create an approval case (approvers, stages: `mp-workflows-certification`) |
| `notification` | send a policy-rule notification (needs a notifier, see `mp-notifications`) |
| `record` | only record the situation (default if no action) |
| `certification` | start an ad-hoc certification |
| `prune` | remove the conflicting assignment instead of failing |
| `scriptExecution` | run a bulk action |
| `suspendTask` | suspend the running task (thresholds: stop a reconciliation that would delete too much) |
| `remediation` (experimental) | create a remediation case |

## Examples

SoD with approval instead of hard stop (put on role "Accounts Payable"):

<!-- validate: PolicyRuleType 4.8 -->
```xml
<policyRule>
    <name>sod-ap-vs-ar-approval</name>
    <policyConstraints>
        <exclusion>
            <targetRef oid="..." type="RoleType"/>   <!-- Accounts Receivable -->
        </exclusion>
    </policyConstraints>
    <policyActions>
        <approval>
            <approverRelation>org:owner</approverRelation>  <!-- owners of the role approve the exception -->
        </approval>
    </policyActions>
</policyRule>
```

Reconciliation safety threshold ("stop if HR suddenly disables thousands of users"):

- **4.8 and 4.10**: a role whose order-2 inducement holds a policy rule with `policyThreshold` and `suspendTask`,
  assigned to the task (rule counts matching changes during the run):

<!-- validate: RoleType 4.8 -->
```xml
<role oid="f0e1d2c3-b4a5-4697-8879-6a5b4c3d2e1f">
    <name>Threshold: max 50 disabled users per run</name>
    <inducement>
        <order>2</order>
        <policyRule>
            <name>too-many-disables</name>
            <policyConstraints>
                <modification>
                    <item>activation/administrativeStatus</item>
                </modification>
            </policyConstraints>
            <policyThreshold>
                <lowWaterMark><count>50</count></lowWaterMark>
            </policyThreshold>
            <policyActions><suspendTask/></policyActions>
        </policyRule>
    </inducement>
</role>
```

  Then add `<assignment><targetRef oid="f0e1d2c3-..." type="RoleType"/></assignment>` to the reconciliation task.
- **4.10 only**: activity policies (`activity/policies/policy` with `executionTime`, `executionAttempts` or
  `itemProcessingResult` constraints and `suspendTask`/`notification`/`restartActivity`/`skipActivity` actions).

Role must have at least one owner (global rule for all roles):

<!-- validate: GlobalPolicyRuleType 4.8 -->
```xml
<globalPolicyRule>
    <name>role-needs-owner</name>
    <focusSelector><type>RoleType</type></focusSelector>
    <policyConstraints>
        <minAssignees>
            <multiplicity>1</multiplicity>
            <relation>org:owner</relation>
        </minAssignees>
    </policyConstraints>
    <policyActions><record/></policyActions>
</globalPolicyRule>
```

## Debugging

- *Preview changes* on the user shows triggered rules and situations.
- Assignment detail shows `policySituation` / triggered rules after recompute.
- If a rule never triggers: wrong location (assignment vs inducement), `evaluationTarget` (object vs assignment),
  the role in `targetRef` resolved to a different OID, or the rule is in a `proposed` lifecycle state.
