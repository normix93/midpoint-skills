# midPoint Query Language: details and pitfalls

Vocabulary is generated from the prism source for each version (see `rest-endpoints-<v>.md`, last section). The
grammar (AxiomQueryLexer/Parser) is the same in 4.8 and 4.10.

## Where the filter goes

| Context | Form |
|---|---|
| GUI advanced search | plain text; object type comes from the page; no scripts/variables |
| XML configuration | `<filter><q:text>...</q:text></filter>` (`q` = `http://prism.evolveum.com/xml/ns/public/query-3`) |
| JSON/YAML | `"filter": { "text": "..." }` |
| Groovy | `midpoint.queryFor(UserType.class, '...')`, `midpoint.preparedQueryFor(..., 'name = ?')` then `.bind(...)` / named `:param` |
| REST search | body `query/filter/text` + `query/paging` |
| Delineation / correlation / references | same `<q:text>`; references with `<resolutionTime>run</resolutionTime>` to resolve at runtime |

## Pitfalls

1. **Two conditions on one container value need `matches`.** `assignment/targetRef = ... and assignment/validTo < ...`
   can match two different assignments; `assignment matches (targetRef matches (oid = "...") and validTo < "...")`
   cannot.
2. **References compare OIDs.** `assignment/targetRef = "oid"` is shorthand; use
   `targetRef matches (oid = "..." and relation = org:manager)` for relation/type, or dereference
   `targetRef/@/name = "..."` to filter by the target's properties (works on the native repository).
3. **Empty values**: there is no `= null`; use `not (item exists)`.
4. **Case-insensitive search**: polystrings with `[origIgnoreCase]`/`[normIgnoreCase]`; plain strings with
   `[stringIgnoreCase]`.
5. **Dates** are ISO-8601 strings: `"2026-11-14"` or `"2026-11-14T00:00:00Z"`.
6. **Extension items** must be defined in the schema extension to be searchable; items marked not indexed
   (`a:indexed` false) cannot be used in filters.
7. **Shadows**: always include `resourceRef` and `objectClass` (or kind/intent) when filtering on `attributes/...`;
   such searches may go to the resource unless `noFetch` is used.
8. **Fuzzy filters** (`levenshtein`, `similarity`) and dereferencing work only with the native PostgreSQL repository
   (the default since 4.4); the legacy generic repository is deprecated — check the repository page of your version.
9. **Scripts in filters** (`` `...` ``) run with the caller's expression profile and are refused in GUI search.
10. Upper-case `AND`/`OR`/`NOT` are accepted; mixing `and`/`or` without parentheses relies on precedence
    (`and` binds tighter) — add parentheses.

## Legacy XML filters (still parsed, deprecated)

| Legacy | Query language |
|---|---|
| `<q:equal><q:path>name</q:path><q:value>jack</q:value></q:equal>` | `name = "jack"` |
| `<q:substring>` with `anchorStart` | `startsWith` |
| `<q:ref><q:path>assignment/targetRef</q:path><q:value oid="..."/></q:ref>` | `assignment/targetRef matches (oid = "...")` |
| `<q:org><q:orgRef oid="..."/></q:org>` | `. inOrg "..."` |
| `<q:inOid><q:value>...</q:value></q:inOid>` | `. inOid ("...")` |
| `<q:type><q:type>UserType</q:type>...` | `. type UserType and ...` |

## Paging (REST / Groovy)

`paging`: `orderBy` (item path), `orderDirection` (`ascending`/`descending`), `offset`, `maxSize`. Sort on an
indexed, unique-ish item for stable pages.
