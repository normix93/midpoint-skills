# Authorizations

Authorizations live in roles (`role/authorization`) and apply to users who have the role (directly or induced).
midPoint denies by default; `allow` authorizations add rights, `deny` authorizations remove them and win.

## Structure

| Element | Meaning |
|---|---|
| `action` (1..n) | URI: model (`authorization-model-3#read`...), GUI (`authorization-ui-3#usersAll`...), REST (`authorization-rest-3#...`), bulk, actuator. Full lists: `authorization-actions-<v>.md` |
| `decision` | `allow` (default) or `deny` |
| `phase` | `request` (may the user ask for this change?) / `execution` (may midPoint execute it, including consequences) / empty = both |
| `object` | which objects: `type`, `filter`, `archetypeRef`, `orgRef`/`orgRelation`, `roleRelation`, `owner`, `requester`, `assignee`, `delegator`, `special` (`self`), `parent` (for sub-objects such as cases, work items, certifications) |
| `item` / `exceptItem` | limit to items (`credentials/password/value`, `assignment`, `extension/x`); without it all items |
| `target` | for `#assign`/`#unassign`/`#delegate`: which roles/orgs may be assigned |
| `relation` | for assign: which relations (`org:default`, `org:manager`...) |
| `orderConstraints`, `zoneOfControl`, `limitations`, `enforcementStrategy` | advanced |

## Recipes

**End user self-service** (what the built-in *End user* role does): GUI `#selfAll`, model `#read` with
`<object><special>self</special></object>`, `#modify` on own selected items, `#assign` of requestable roles in
request phase.

**Read-only auditor**: GUI pages (`#usersView`, `#rolesView`, `#auditLogViewer`, `#reportsView`...), model `#read`
on the types, `#auditRead` for audit, `#runReport` if needed.

**Org manager sees their people**:

<!-- validate: AuthorizationType 4.8 -->
```xml
<authorization>
    <name>manager-reads-members</name>
    <action>http://midpoint.evolveum.com/xml/ns/public/security/authorization-model-3#read</action>
    <object>
        <type>UserType</type>
        <orgRelation>
            <subjectRelation>org:manager</subjectRelation>
            <scope>allDescendants</scope>
        </orgRelation>
    </object>
</authorization>
```

**REST integration user**: the REST action(s) it calls (or `authorization-rest-3#all`) **plus** model
authorizations for the objects (e.g. `#read` + `#search` on UserType). For impersonation add
`authorization-rest-3#proxy` with an `object` selector limiting whom it may impersonate.

**Full administrator**: `http://midpoint.evolveum.com/xml/ns/public/security/authorization-3#all` (Superuser role).
Use sparingly; prefer scoped roles.

## Request vs execution

With `phase` empty an authorization covers both. When you separate them, remember that execution also covers
everything midPoint does as a consequence (creating accounts = `#add`/`#modify` on ShadowType, recomputing
computed attributes, adding `roleMembershipRef`). Missing execution authorizations show up as "not authorized"
errors on shadows or on items the user never touched.

## Troubleshooting

- *Authorization playground* (Configuration menu): evaluate a user against an object/operation.
- Enable logging `com.evolveum.midpoint.security` at TRACE briefly to see each authorization decision.
- GUI page visible but empty lists: GUI authorization present, model `#read`/`#search` missing.
- 4.10 introduces a `#searchBy` model action (its code still carries a "to be decided" note); if searches filtered
  by an item fail with authorization errors on 4.10, check whether `#searchBy` for that item is required.
- Validate role XML: unknown or version-specific action URIs are reported by `validate_object.py`.
