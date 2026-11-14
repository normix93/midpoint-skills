# midPoint data conventions (XML / JSON / YAML)

Hand-written summary. Verify element names with `scripts/schema_lookup.py`.

## Namespaces and usual prefixes

| Prefix | Namespace | Used for |
|---|---|---|
| (default) or `c` | `http://midpoint.evolveum.com/xml/ns/public/common/common-3` | every midPoint object and container |
| `t` | `http://prism.evolveum.com/xml/ns/public/types-3` | prism types: `t:PolyStringType`, item deltas, `t:ProtectedStringType` |
| `q` | `http://prism.evolveum.com/xml/ns/public/query-3` | query filters (`<q:text>`, legacy `<q:equal>`), paging |
| `ri` | `http://midpoint.evolveum.com/xml/ns/public/resource/instance-3` | resource-specific object classes and attributes (`ri:inetOrgPerson`, `ri:mail`) |
| `icfs` | `http://midpoint.evolveum.com/xml/ns/public/connector/icf-1/resource-schema-3` | ConnId special attributes `icfs:name`, `icfs:uid` |
| `icfc` | `http://midpoint.evolveum.com/xml/ns/public/connector/icf-1/connector-schema-3` | `<icfc:configurationProperties>` wrapper in connector configuration |
| `cap` | `http://midpoint.evolveum.com/xml/ns/public/resource/capabilities-3` | capabilities (older files; in 4.x they can stay in the common namespace) |
| `s` | `http://midpoint.evolveum.com/xml/ns/public/model/scripting-3` | bulk actions (`s:search`, `s:action`, `s:pipeline`) |
| `org` | `http://midpoint.evolveum.com/xml/ns/public/common/org-3` | relations: `org:default`, `org:manager`, `org:approver`, `org:owner`, `org:deputy`, `org:meta` |
| `apti` | `http://midpoint.evolveum.com/xml/ns/public/common/api-types-3` | REST request bodies such as `objectModification`, `policyItemsDefinition` |
| `mext`/your own | your extension namespace | custom properties under `<extension>` (defined by a schema extension XSD) |
| `matching rules` | `http://prism.evolveum.com/xml/ns/public/matching-rule-3` | `stringIgnoreCase`, `polyStringNorm`, `distinguishedName`, ... |

The connector configuration properties namespace depends on the connector bundle
(`http://midpoint.evolveum.com/xml/ns/public/connector/icf-1/bundle/<bundle>/<connector class>`); copy it from
the connector object or from an Evolveum sample for that connector.

## Objects, OIDs and files

- An object is one top-level element (`<user>`, `<role>`, `<resource>`, `<task>`, ...). Several objects go into
  an `<objects>` wrapper.
- `oid` is optional on import (midPoint generates one), but fixed OIDs make references stable across environments.
  Use random UUIDs, never reuse the built-in `00000000-0000-0000-0000-0000000000xx` range for your own objects.
- Import from the GUI (Import object, with "overwrite" if updating), with `ninja`, or with REST
  (`POST /ws/rest/{type}` or `PUT /ws/rest/{type}/{oid}`).
- Built-in objects worth knowing: administrator user `...0002`, Superuser role `...0004`, End user role `...0008`,
  system configuration `...0001`, default security policy `...0120`, marks start at `...0800` (Protected mark is
  `00000000-0000-0000-0000-000000000800`). Check the object in the target environment before relying on it.

## References

```xml
<targetRef oid="..." type="RoleType"/>                       <!-- direct -->
<targetRef oid="..." type="OrgType" relation="org:manager"/> <!-- with relation -->
<targetRef type="RoleType">                                   <!-- resolved by filter -->
    <filter><q:text>name = "Basic User"</q:text></filter>
    <resolutionTime>run</resolutionTime>                      <!-- import (default) or run -->
</targetRef>
```

Filter references are convenient in samples but resolve at import unless `resolutionTime` is `run`; when the filter
matches nothing the import fails.

## Values

- **PolyString** (`name`, `fullName`, `displayName`...): plain text in XML (`<name>jack</name>`); midPoint keeps
  `orig` and a normalized `norm`. Queries on polystrings compare against both unless a matching rule says otherwise.
- **Protected string** (passwords, connector secrets): `<value><t:clearValue>secret</t:clearValue></value>`;
  midPoint encrypts it on import. In 4.10 (not 4.8) secrets can also come from secrets providers configured in
  system configuration (`secretsProviders`; `basic.resolveSecretString` in expressions).
- **Item paths**: `givenName`, `extension/hrId`, `attributes/ri:mail`, `assignment/targetRef`, `$focus/name` in
  mappings. The `c:` prefix is optional.
- **Expressions**: `<expression>` holds one evaluator: `<script>`, `<path>`, `<const>`, `<value>`, `<asIs/>`,
  `<generate>`, `<assignmentTargetSearch>`, `<referenceSearch>`, `<function>`, `<sequentialValue>`, ...
  (`schema_lookup.py group expressionEvaluator`).

## JSON and YAML

Same model; the top-level key is the object element name. Type hints use `@type`, namespaces `@ns`:

```json
{ "user": { "oid": "...", "name": "jack", "givenName": "Jack",
            "assignment": [ { "targetRef": { "oid": "...", "type": "c:RoleType" } } ] } }
```

REST picks the format from `Content-Type`/`Accept`: `application/xml`, `application/json`, `application/yaml`.

## Deltas (modifications)

Used by REST `PATCH`/`POST /{type}/{oid}`, bulk actions and change execution tasks:

```json
{ "objectModification": { "itemDelta": {
    "modificationType": "add", "path": "assignment",
    "value": { "targetRef": { "oid": "...", "type": "c:RoleType" } } } } }
```

`modificationType` is `add`, `replace` or `delete`. `itemDelta` may be a list. XML form: root
`<objectModification xmlns="http://midpoint.evolveum.com/xml/ns/public/common/api-types-3">` with `<t:itemDelta>`
children (`t:modificationType`, `t:path`, `t:value`). Ready-made Apache-licensed bodies:
https://github.com/Evolveum/midpoint-samples/tree/master/samples/rest

## Version notes

- 4.8 and earlier: value metadata stored under `<metadata>`; 4.9+ serializes value metadata as `_metadata` and
  marks several old metadata items deprecated. Exported 4.10 objects may contain `_metadata`: it is fine to leave
  it out of hand-written configuration.
- XML query language (`<q:equal>`, `<q:and>`...) is deprecated in favour of `<q:text>` (midPoint Query Language)
  in both bundled versions.
