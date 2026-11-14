---
name: mp-roles-policies
description: Evolveum midPoint roles, archetypes, orgs, assignments and policies for 4.8 LTS and 4.10 — assignments vs inducements, constructions (accounts, attributes, groups), order and metaroles, relations (default, manager, approver, owner), conditional and automatic assignment (autoassign), archetypes and object templates, org structure, policy rules (SoD exclusion, min/max assignees, modification, time validity, situations) with enforcement/approval/notification actions, and authorizations (model/GUI/REST action URIs, request vs execution phase). Use when someone designs RBAC in midPoint, writes a role or authorization, or debugs why a user got or did not get access.
---

# midPoint roles, archetypes and policies

## Core model in one paragraph

A **focus** (user, role, org, service) holds **assignments**. An assignment points to a target (role, org,
archetype, service) with a **relation** (`org:default` = member, `org:manager`, `org:approver`, `org:owner`,
`org:deputy`, `org:meta`...), or directly contains a **construction** (an account on a resource). Roles pass
things on through **inducements**: an inducement in role R applies to whoever has R assigned (order 1), or with
`<order>2</order>` to whoever has a role that has R assigned (metarole pattern). Everything a user ends up with is
recomputed by the clockwork from assignments; accounts that are linked but not justified by any assignment are
"illegal" and handled by the projection policy (`assignmentPolicyEnforcement`: `relative` default, `positive`, `full`,
`none`).

| You want | Mechanism | Example |
|---|---|---|
| Role gives an account (+ attributes, groups) | `inducement/construction` | `assets/roles-rbac-example.xml` (application role) |
| Business role bundles application roles | `inducement/targetRef` to other roles | same file ("Sales Staff") |
| Same behaviour for a class of roles (all "application roles" create a group) | metarole: role assigned to roles, with order-2 inducements; or an archetype with inducements | `references/roles-assignments.md` |
| Role only while a condition holds | `assignment/condition` or `inducement/condition` (mapping returning boolean) | |
| Role assigned automatically by attribute | `autoassign` on the role (enable it in system configuration `roleManagement/autoassignEnabled`) or an object template mapping with `assignmentTargetSearch` | |
| Type of object with its own GUI, template, policies (Employee, Contractor, Application) | **archetype** (structural; auxiliary since 4.x for extra behaviour) | `references/roles-assignments.md` |
| Organizational structure, managers | orgs: `assignment` to org = membership (parentOrgRef); `org:manager` relation = manager | |
| Forbid toxic combinations | policy rule with `exclusion` + `enforcement` (or `approval`) | same file (SoD) |
| Approvals | policy rule with `approval` action (see `mp-workflows-certification`) | |
| Who may do what in GUI/REST | `authorization` in roles (`assets/role-helpdesk-authorizations.xml`) | `references/authorizations.md` |

## Rules of thumb

1. Prefer **inducements** in roles and keep user assignments to business roles/orgs; accounts then follow.
2. Use **archetypes** instead of `subtype` (deprecated since 4.2) for kinds of users/roles/orgs.
3. Built-in archetype for persons: `00000000-0000-0000-0000-000000000702` (Person); check other built-in
   archetypes in your instance (Archetypes menu) before referencing OIDs.
4. Policy rules attached by `assignment/policyRule` in a role apply to that role's assignment; attached by
   `inducement/policyRule` they apply to the roles that have this (meta)role; `globalPolicyRule` in system
   configuration applies by selectors (`focusSelector`, `targetSelector`).
5. Authorizations: the GUI URI only opens the page; data access needs **model** authorizations; REST calls need
   the **REST** action as well. Use `request` phase for what users may ask, `execution` for what midPoint may then
   do (or leave phase empty for both). Test in *Authorization playground*.
6. Validate: `python3 ../mp-schema/scripts/validate_object.py role.xml --version 4.8` — it also rejects unknown
   authorization action URIs for that version.

## References

| File | Content |
|---|---|
| `references/roles-assignments.md` | assignments, inducements, order, relations, constructions, conditions, autoassign, archetypes, orgs, deputies |
| `references/policy-rules.md` | constraints, actions, where rules live, situations, SoD patterns, examples |
| `references/authorizations.md` | authorization structure, selectors, phases, items, common recipes, troubleshooting |
| `references/authorization-actions-<v>.md` | **generated** list of every model, REST and GUI action URI for the version |

Version notes: 4.9+ adds `requirement` policy constraint, `effectiveMarkRef` on assignments, `exceptMetadata` in
authorizations and new GUI action URIs (`diff` the generated action files). Core RBAC is the same in both versions.
