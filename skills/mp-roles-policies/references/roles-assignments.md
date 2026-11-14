# Assignments, inducements, archetypes, orgs

## Assignment vs inducement vs link

- **Assignment** (on any focus): "this object should have X". Stored on the user/role/org.
- **Inducement** (on abstract roles: role, org, archetype, service): "whoever has me should get X".
- **Link** (`linkRef`): the actual account (shadow) the user has. Assignments justify links; reconciliation
  compares them.

## Order (metaroles)

Inducement `order` counts assignment steps from the object that receives the effect:

| order | Applies to | Typical use |
|---|---|---|
| 1 (default) | holders of this role | role gives an account/group/other role |
| 2 | holders of roles that have this role assigned | metarole "Application role" gives every application role's members an LDAP group named after the role |
| higher | further up | rare (org hierarchies with archetypes and metaroles) |

`focusType` on an inducement limits it to e.g. `UserType` members. `orderConstraint` (`orderMin`/`orderMax`,
`relation`) gives finer control. `assignmentPathIndex` in expressions picks which object in the chain provides
values (e.g. the immediately assigned org).

## Relations

`org:default` (member), `org:manager`, `org:approver`, `org:owner`, `org:deputy` (delegation), `org:meta`
(metarole/archetype assignment), `org:consent`. Relation *kinds* (`RelationKindType`): member, manager, meta,
delegation, approver, owner, consent, related. Custom relations are defined in system configuration
`roleManagement/relations`. By default only `org:default` (and other member-kind relations) induces the role's
content; manager/approver/owner relations express responsibility, not privileges.

## Constructions

```xml
<construction>
    <resourceRef oid="..." type="ResourceType"/>
    <kind>account</kind>
    <intent>default</intent>                 <!-- omit = default intent -->
    <strength>strong</strength>              <!-- weak construction: only applies if another one creates the account -->
    <attribute>
        <ref>ri:departmentNumber</ref>
        <outbound>
            <expression><value>SALES</value></expression>
        </outbound>
    </attribute>
    <association>...</association>           <!-- group membership, see mp-resources/references/associations.md -->
</construction>
```

Attribute mappings in constructions combine with resource outbound mappings (multi-valued attributes get the union;
single-valued conflicts need strengths/conditions). A **weak construction** is the standard way to add a group or
attribute only for users who already have the account for another reason.

## Conditions

`assignment/condition` / `inducement/condition` are mappings returning boolean; when the result changes the
assignment becomes active/inactive and its effects are added/removed. Sources usually `$focus/...`.

## Validity and lifecycle

`assignment/activation` (`validFrom`, `validTo`, `administrativeStatus`) makes time-limited access; midPoint
schedules triggers to recompute at those times. `lifecycleState` (`proposed` for simulations, `draft` disabled,
`active`, `archived`) works on assignments, roles and inducements.

## Autoassign

```xml
<autoassign>
    <enabled>true</enabled>
    <focus>
        <selector><type>UserType</type></selector>
        <mapping>...</mapping>   <!-- assignmentTargetSearch to this role + condition -->
    </focus>
</autoassign>
```

Requires `systemConfiguration/roleManagement/autoassignEnabled = true`. Alternative with full control: object
template mapping with `assignmentTargetSearch` (see `mp-mappings/references/object-templates.md`).

## Archetypes

An archetype is an abstract role assigned with relation `org:default` (the GUI uses `archetypeRef`):

- `archetypePolicy`: display (icon, label, colour), `objectTemplateRef`, `itemConstraint`,
  `lifecycleStateModel`, `adminGuiConfiguration` (forms, panels), `applicablePolicies`, `expressionProfile`.
- Inducements on the archetype apply to all its objects (e.g. every Employee gets the basic role and an LDAP
  account; every Application role gets an LDAP group via an order-2 inducement).
- `archetypeType` `structural` (exactly one; defines what the object is) or `auxiliary` (additional behaviours).
- `superArchetypeRef` builds archetype hierarchies.

## Orgs

- Membership: assignment to an org (`org:default`) → `parentOrgRef` on the member. Managers: `org:manager`.
- Hierarchy: orgs assigned to parent orgs. Several independent trees are normal (functional, projects, locations).
- `midpoint.getManagers(user)` follows `org:manager` relations up the tree; approval and certification reviewers
  often use it.
- Tenants (`tenant=true` orgs, `tenantRef`) partition data for multi-tenant deployments.

## Deputies and delegation

A **deputy** assignment (`org:deputy` to another user) gives the deputy the delegator's roles and/or work items for
the validity period, restricted by `limitTargetContent` (which roles) and `limitOtherPrivileges` (work items,
certification).
