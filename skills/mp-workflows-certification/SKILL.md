---
name: mp-workflows-certification
description: Evolveum midPoint approvals, cases, work items and access certification for 4.8 LTS and 4.10 — approval policy rules and approval schemas (stages, approverRef/approverRelation/approverExpression, firstDecides/allMustApprove, outcome if no approvers, escalation and timed actions), approval by manager or role owner via metaroles, request/approval/manual-provisioning/correlation cases, work item delegation and REST completion, certification campaign definitions (scope, stages, reviewers, outcome strategy, remediation, reiteration). Use when someone configures or debugs midPoint approvals or access reviews, or asks who gets a work item and why.
---

# midPoint approvals, cases and certification

## Approvals = policy rule + `approval` action

There is no separate workflow engine to configure: an operation that triggers a policy rule with an `approval`
action is suspended and a **case** (archetype *Approval case*, under a parent *Request case*) is created with
**work items** for the approvers. When all stages approve, midPoint executes the change; a rejection drops it.

Typical placements (see `mp-roles-policies/references/policy-rules.md`):

| Requirement | Put the rule |
|---|---|
| This role needs approval | `role/assignment/policyRule` with `assignment` constraint + `approval` |
| All roles of a kind need approval (manager + owner) | order-2 inducement in a metarole/archetype: `assets/approval-metarole.xml` |
| Approve SoD exceptions | `exclusion` constraint + `approval` instead of `enforcement` |
| Approve changes of sensitive attributes | `modification` constraint with `item` + `approval` |
| Approve creating objects (e.g. new roles) | global policy rule with `modification` `operation=add` |

### Approval schema

```xml
<approval>
    <approvalSchema>
        <stage>
            <name>Line manager</name>
            <approverExpression><script><code>midpoint.getManagersOidsExceptUser(object)</code></script></approverExpression>
            <evaluationStrategy>firstDecides</evaluationStrategy>   <!-- or allMustApprove -->
            <outcomeIfNoApprovers>reject</outcomeIfNoApprovers>     <!-- approve | reject | skip -->
        </stage>
        <stage>
            <name>Role owner</name>
            <approverRelation>org:owner</approverRelation>          <!-- users with this relation to the target -->
        </stage>
    </approvalSchema>
</approval>
```

Stage elements: `approverRef` (fixed users/roles/orgs; `groupExpansion` turns a role/org into its members),
`approverRelation`, `approverExpression` (returns OIDs or references), `evaluationStrategy`, `outcomeIfNoApprovers`,
`automaticallyCompleted` (expression that auto-approves/rejects), `duration` + `timedActions` (notify, delegate,
escalate, complete after a time; schema marks timed actions experimental), `formRef`, `additionalInformation`.
Several matching approval rules are merged by `compositionStrategy` (`order`, `mergeable`...).

Settings in system configuration: `workflowConfiguration` (`useDefaultApprovalPolicyRules` — built-in approval by
role approvers when no rule exists, `useLegacyApproversSpecification`, `executionTasks`, `approverCommentsFormatting`)
and `roleManagement/defaultExecuteAfterAllApprovals` (execute the whole request only after all its parts are approved).

## Cases and work items

- Case archetypes: request, approval, manual provisioning (manual resources), correlation (uncertain owners),
  operation request. GUI: *Cases* and *My work items*.
- A work item has assignees, candidate assignees (claim/release), deadline, escalation level. Delegation adds or
  replaces assignees (`delegationMethod`: `addAssignees` / `replaceAssignees`).
- Outcomes are URIs: `http://midpoint.evolveum.com/xml/ns/public/model/approval/outcome#approve` / `#reject`.
- REST (4.10 only): `POST /cases/{oid}/workItems/{id}/complete|delegate|claim|release`, `POST /cases/{oid}/cancel`
  (see `mp-query-rest`). On 4.8 complete work items in the GUI or via scripting.
- Notifications to approvers/requesters: `simpleWorkflowNotifier` (`mp-notifications`).

## Access certification

A **campaign definition** (`accessCertificationDefinition`) describes what is reviewed, by whom and what happens;
each run is a **campaign** with **cases** (one per reviewed item) and **work items** (one per reviewer).

| Part | Elements |
|---|---|
| What | `handlerUri` (`.../certification/handlers-3#direct-assignment` for assignments, `#exclusion` for SoD violations) + `scopeDefinition` (`xsi:type="AccessCertificationAssignmentReviewScopeType"`: `objectType`, `searchFilter`, `includeRoles`/`includeOrgs`/`includeResources`/`includeServices`/`includeInducements`, `enabledItemsOnly`, `relation`, `itemSelectionExpression`) |
| Who | `stageDefinition/reviewerSpecification`: `useObjectManager`, `useTargetOwner`, `useTargetApprover`, `useObjectOwner`, `reviewerExpression`, `defaultReviewerRef`, `additionalReviewerRef` |
| When | `duration`, `deadlineRounding`, `notifyBeforeDeadline`, `timedActions`; several `stageDefinition`s for multi-stage reviews |
| Decision logic | responses `accept`, `revoke`, `reduce`, `notDecided`, `delegate`, `noResponse`; `outcomeStrategy` (`oneAcceptAccepts`, `oneDenyDenies`, `acceptedIfNotDenied`, `allMustAccept`), `outcomeIfNoReviewers`, `stopReviewOn`, `advanceToNextStageOn` |
| Result | `remediationDefinition/style`: `automated` (revoked assignments removed at close) or `reportOnly`; `reiterationDefinition` re-opens undecided cases |

Example: `assets/certification-manager-review.xml` (valid for both versions).

Version notes: 4.9+/4.10 adds certification activities usable in tasks (`certificationStartCampaign`,
`certificationOpenNextStage`, `certificationCloseCurrentStage`, `certificationRemediation`,
`certificationReiterateCampaign`), configurable campaign views (`view`) and `includePolicies` in assignment scope;
4.8 drives campaigns from the GUI (or certification actions in policy rules).

Validate everything you write: `python3 ../mp-schema/scripts/validate_object.py file.xml --version 4.8`.
Official pages: grep "Approval", "Case", "Certification" in `../mp-schema/references/docs-map-<v>.md`.
