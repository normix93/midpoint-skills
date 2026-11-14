---
name: mp-query-rest
description: Evolveum midPoint Query Language (Axiom query filters) and REST API for 4.8 LTS and 4.10 — filter syntax (=, startsWith, matches, exists, inOid, ownedBy, referencedBy, dereferencing with @, matching rules, fuzzy), queries in GUI/config/Groovy/REST, REST endpoints, options (raw, resolveNames, force...), search with paging, PATCH deltas, RPC calls, authentication, impersonation, required REST authorizations and status codes. Use when someone writes or debugs a midPoint query/filter, calls or scripts the midPoint REST API, or asks which endpoint, option or body to use.
---

# midPoint Query Language and REST API

## Query language (MQL / "Axiom query")

Used in: GUI advanced search, `<q:text>` filters in configuration (references, object collections, policy and
authorization selectors, delineation, correlation), Groovy (`midpoint.queryFor`), REST search bodies.

```
givenName = "John" and familyName startsWith "Sm"
name = ("adam", "john")                                    # several values = OR
activation/validTo < "2027-01-01T00:00:00Z"
givenName =[origIgnoreCase] "adam"                        # matching rule
extension/costCenter exists                              # has a value; not (... exists) = empty
assignment/targetRef matches (oid = "..." and relation = org:manager)
assignment/targetRef/@/name = "Superuser"                 # dereference: properties of the referenced object
archetypeRef/@/name = "Person"
assignment matches (validFrom > "2026-01-01" and validTo < "2027-01-01")   # same assignment value
. inOid ("00000000-0000-0000-0000-000000000002")          # "." = the object itself
. inOrg "f9444d2d-..."   /   . inOrg[ONE_LEVEL] "..."   /   . isRoot
. referencedBy (@type = UserType and @path = assignment/targetRef and name = "administrator")
. ownedBy (@type = AbstractRoleType and @path = inducement)   # containers (assignments, inducements...)
. type UserType and ...                                   # restrict polymorphic searches
name levenshtein ("smith", 2, true)   /   name similarity ("smith", 0.5, true)   # native PostgreSQL repo only
name = $focus/name   /   createTimestamp > `basic.fromNow("-P30D")`   # variables / scripts (not in GUI search box)
```

Limits worth stating in answers: dereferencing (`targetRef/@/name`), `ownedBy`, `levenshtein` and `similarity` work
only on the native (PostgreSQL) repository; `ownedBy` is not supported in authorizations, in-memory evaluation or
resource searches; `referencedBy` does not work for references defined in the extension schema. When a filter must
run in memory (authorizations, conditions on objects not in the repository), stick to simple item filters.


- Filters and aliases (generated per version, identical in 4.8 and 4.10): `equal`(=), `notEqual`(!=), `less`(<),
  `lessOrEqual`(<=), `greater`(>), `greaterOrEqual`(>=), `contains`, `startsWith`, `endsWith`, `exists`, `matches`,
  `fullText`, `inOid`, `ownedByOid`, `inOrg`, `isRoot`, `type`, `ownedBy`, `referencedBy`, `anyIn`, `levenshtein`,
  `similarity`; logical `and`/`or`/`not` (upper case accepted too); negation also as `name not startsWith "a"`.
- Strings, dates, OIDs in quotes (single or double); booleans, numbers, `UserType`, QNames (`org:manager`) unquoted.
- PolyStrings (name, fullName...) compare orig and norm; `[origIgnoreCase]`, `[normIgnoreCase]`, `[strictIgnoreCase]`,
  `[polyStringNorm]`... change that. Other matching rules: `stringIgnoreCase`, `distinguishedName`, `uuid`, `xml`.
- Searching resource objects (shadows): `resourceRef matches (oid = "...") and kind = "account" and
  attributes/ri:uid = "jack"` — attribute filters need resourceRef + objectClass/kind.

**Lint before using**: `python3 scripts/lint_query.py 'name == "jack"' --version 4.8` — catches `==`, `LIKE`,
`IS NULL`, `IN (...)`, missing `.` before `inOid`, unknown matching rules, unbalanced brackets, unquoted strings.
It passes all 208 filters found in Evolveum's samples.

## REST API essentials

- Base URL: `https://<host>/midpoint/ws/rest` (aliases `/rest/model`, `/api/model`). Formats: XML, JSON, YAML via
  `Content-Type` / `Accept`.
- Auth: HTTP Basic by default (configured through security policy / flexible authentication; OIDC/JWT and other
  modules can be configured for the REST channel). Impersonation: header `Switch-To-Principal: <user oid>` plus
  `authorization-rest-3#proxy`.
- Authorizations: every endpoint needs its REST action (`authorization-rest-3#getObject`, `#searchObjects`, ...
  or `#all`) **and** model authorizations for the data. The generated table lists the REST action per endpoint.
- Status: `200` with body, `201` + `Location` header for creates, `204` for successful modify/delete without body,
  `240` handled error / `250` partial error (body = OperationResult), `4xx/5xx` errors with OperationResult.

| Task | Call |
|---|---|
| Get object | `GET /{type}/{oid}?options=resolveNames` (`options=raw` for stored form without computing) |
| Search | `POST /{type}/search` with `{"query":{"filter":{"text":"..."},"paging":{"maxSize":100,"offset":0,"orderBy":"name"}}}`; `GET /{type}` lists all |
| Create | `POST /{type}` (body = object, e.g. `{"user":{...}}`) or `PUT /{type}/{oid}` |
| Modify | `PATCH /{type}/{oid}` (or `POST`) with `objectModification`/`itemDelta` (add/replace/delete) |
| Delete | `DELETE /{type}/{oid}` |
| Assign a role | PATCH user: `add` to `assignment` a value with `targetRef` |
| Change password | PATCH user: `replace` `credentials/password/value`; `POST /users/{oid}/credential` runs the *credential reset* flow of the security policy (body `executeCredentialResetRequest`) |
| Test resource / import | `POST /resources/{oid}/test`, `POST /resources/{oid}/import/{objectClass}`, `POST /shadows/{oid}/import` |
| Run/suspend/resume task | `POST /tasks/{oid}/run`, `/suspend`, `/resume` |
| Bulk action | `POST /rpc/executeScript` (`?asynchronous=true` returns a task) |
| Generate / validate password | `POST /rpc/generate`, `POST /rpc/validate`, `POST /{type}/{oid}/generate` |
| Who am I | `GET /self` |
| Approve/reject work item (4.10) | `POST /cases/{oid}/workItems/{id}/complete` with output `{outcome, comment}`; also `delegate`, `claim`, `release`, `POST /cases/{oid}/cancel` |
| Approve on 4.8 | no work-item endpoints: use a bulk action/script or the GUI |

Options (`?options=x&options=y`): read — `raw`, `noFetch`, `noDiscovery`, `resolveNames`, `distinct`; write —
`raw`, `force`, `overwrite`, `reconcile`, `isImport`, `noCrypt`, `pushChanges`, `limitPropagation`,
`executeImmediatelyAfterApproval`, `reevaluateSearchFilters`. Read searches also accept `include`/`exclude` item paths
and, **4.10 only**, `returnTotalCount` on `POST /{type}/search` (the 4.8 controller has no such parameter: on 4.8
count with a separate search, or use `GET /{type}` paging).

Full generated endpoint tables (parameters, REST authorization, collection names):
`references/rest-endpoints-4.8.md`, `references/rest-endpoints-4.10.md`. Request/response bodies and curl
examples: `references/rest-cookbook.md`. Query details and pitfalls: `references/query-language.md`.
