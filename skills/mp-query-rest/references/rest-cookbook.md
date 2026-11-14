# midPoint REST cookbook (curl, JSON)

Set `MP=https://idm.example.com/midpoint/ws/rest` and authenticate with a dedicated integration user (never the
administrator in scripts). Replace OIDs. More Apache-licensed request bodies:
https://github.com/Evolveum/midpoint-samples/tree/master/samples/rest

```bash
H='-H Content-Type:application/json -H Accept:application/json'
CRED="--user integration:${MP_PASSWORD}"
```

## Read

```bash
curl -s $CRED $H "$MP/self"
curl -s $CRED $H "$MP/users/00000000-0000-0000-0000-000000000002?options=resolveNames"
curl -s $CRED $H "$MP/users/<oid>?include=assignment&exclude=jpegPhoto"
```

## Search with paging

```bash
curl -s $CRED $H -X POST "$MP/users/search?returnTotalCount=true" -d '{
  "query": {
    "filter": { "text": "costCenter = \"CC-100\" and activation/effectiveStatus = \"enabled\"" },
    "paging": { "orderBy": "name", "offset": 0, "maxSize": 100 }
  }
}'
```

Loop over `offset` += `maxSize` until fewer than `maxSize` objects come back. Always sort (`orderBy`) when paging.
Large result sets: prefer a report or a bulk action task over thousands of REST pages.

## Create

```bash
curl -s $CRED $H -X POST "$MP/users" -d '{
  "user": { "name": "jdoe", "givenName": "John", "familyName": "Doe",
            "emailAddress": "john.doe@example.com",
            "credentials": { "password": { "value": { "clearValue": "Initial-Pass-123" } } } } }' -i
# 201 Created, Location: .../users/<new oid>
```

## Modify (PATCH with item deltas)

```bash
# replace a property
curl -s $CRED $H -X PATCH "$MP/users/<oid>" -d '{
  "objectModification": { "itemDelta": { "modificationType": "replace", "path": "telephoneNumber", "value": "+39 02 1234" } } }'

# assign a role (add to assignment); several deltas = list
curl -s $CRED $H -X PATCH "$MP/users/<oid>" -d '{
  "objectModification": { "itemDelta": [
    { "modificationType": "add", "path": "assignment",
      "value": { "targetRef": { "oid": "<role oid>", "type": "c:RoleType" } } } ] } }'

# unassign: delete the assignment value by its container id
curl -s $CRED $H -X PATCH "$MP/users/<oid>" -d '{
  "objectModification": { "itemDelta": { "modificationType": "delete", "path": "assignment",
    "value": { "@id": 12 } } } }'

# disable a user
curl -s $CRED $H -X PATCH "$MP/users/<oid>" -d '{
  "objectModification": { "itemDelta": { "modificationType": "replace",
    "path": "activation/administrativeStatus", "value": "disabled" } } }'
```

Read the user with `include=assignment` first to find the assignment `@id` (container id) for deletes.
Add `?options=reconcile` to force full reconciliation of the user's accounts with the change.

## Resources, shadows, tasks

```bash
curl -s $CRED $H -X POST "$MP/resources/<resource oid>/test"
curl -s $CRED $H -X POST "$MP/shadows/<shadow oid>/import"          # import one account now
curl -s $CRED $H "$MP/shadows/<shadow oid>/owner"                    # who owns this account
curl -s $CRED $H -X POST "$MP/tasks/<task oid>/run"                  # also /suspend, /resume
```

## Bulk action (scripting) via REST

```bash
curl -s $CRED $H -X POST "$MP/rpc/executeScript" -d '{
  "@ns": "http://midpoint.evolveum.com/xml/ns/public/model/scripting-3",
  "executeScript": {
    "pipeline": [
      { "@element": "search", "type": "UserType",
        "searchFilter": { "text": "costCenter = \"CC-100\"" } },
      { "@element": "action", "type": "recompute" }
    ],
    "options": { "continueOnAnyError": "true" }
  }
}'
```

Same shape as Evolveum's `samples/rest/rpc-recompute-input-filter.json` (which passes explicit `input` references
instead of a search).

`?asynchronous=true` runs it as a background task and returns its location. The bulk action language is described
in `mp-tasks`. Requires `authorization-rest-3#executeScript` and `authorization-bulk-3#...` (or `#all`).

## Work items (4.10)

```bash
curl -s $CRED $H -X POST "$MP/cases/search" -d '{"query":{"filter":{"text":"state = \"open\""}}}'
curl -s $CRED $H -X POST "$MP/cases/<case oid>/workItems/<id>/complete" -d '{
  "output": { "@type": "c:AbstractWorkItemOutputType", "comment": "ok",
              "outcome": "http://midpoint.evolveum.com/xml/ns/public/model/approval/outcome#approve" } }'
```

Reject outcome: `...approval/outcome#reject`. These endpoints do not exist in 4.8.

## Errors

- `401`: authentication (check the REST channel's authentication sequence in the security policy).
- `403`: missing REST action or model authorization (see `authorization-actions-<v>.md`).
- `400` with schema error: wrong item path or wrong JSON shape (`@type` missing for polymorphic values).
- `240`/`250`: operation partly done; read the OperationResult in the body.
