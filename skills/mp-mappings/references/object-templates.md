# Object templates

An object template holds the "business rules" applied to a focus object (user, role, org, service) on every change:
computed attributes, unique names, automatic assignments, item display and validation. It runs inside the
clockwork, so inbound mappings, template mappings and outbound mappings cooperate in one operation.

## Where a template applies

- **Archetype** (preferred in 4.x): `archetype/archetypePolicy/objectTemplateRef` — applies to objects with that
  archetype (e.g. Person, Contractor).
- **System configuration**: `defaultObjectPolicyConfiguration` with `type` (+ optional `subtype`, deprecated) and
  `objectTemplateRef` — default for a type.
- **Synchronization reaction**: `objectTemplateRef` in reaction actions / `defaultSettings` for objects created by
  that resource.
- **Includes**: `includeRef` composes templates (shared base template + archetype-specific one).

## Evaluation phases (`mapping/evaluationPhase`)

| Phase | Typical use |
|---|---|
| `beforeAssignments` (default) | computed attributes used later by assignment conditions (fullName, department code) |
| `afterAssignments` | values that depend on assigned roles/orgs |
| `afterProjections` | rarely: values that depend on account state |

## Example (valid for 4.8 and 4.10)

<!-- validate: ObjectTemplateType 4.8 -->
```xml
<objectTemplate oid="7f2d1c4e-9a3b-4e8d-b6c1-0a2f3e4d5c6b">
    <name>Person template</name>
    <iterationSpecification>
        <maxIterations>9</maxIterations>          <!-- jsmith, jsmith1 ... jsmith9 -->
    </iterationSpecification>
    <item>
        <ref>name</ref>
        <mapping>
            <name>username</name>
            <strength>weak</strength>                 <!-- never rename an existing user -->
            <source><path>givenName</path></source>
            <source><path>familyName</path></source>
            <expression>
                <script>
                    <code>
                        if (givenName == null || familyName == null) return null
                        basic.norm(basic.stringify(givenName)).take(1) + basic.norm(basic.stringify(familyName)) + iterationToken
                    </code>
                </script>
            </expression>
        </mapping>
    </item>
    <mapping>
        <name>full-name</name>
        <strength>strong</strength>
        <source><path>givenName</path></source>
        <source><path>familyName</path></source>
        <expression><script><code>basic.concatName(givenName, familyName)</code></script></expression>
        <target><path>fullName</path></target>
    </mapping>
    <mapping>
        <name>org-from-department</name>
        <strength>strong</strength>
        <source><path>organizationalUnit</path></source>
        <expression>
            <assignmentTargetSearch>
                <targetType>OrgType</targetType>
                <filter><q:text>name = $organizationalUnit</q:text></filter>
                <createOnDemand>false</createOnDemand>
            </assignmentTargetSearch>
        </expression>
        <target><path>assignment</path></target>
    </mapping>
</objectTemplate>
```

The third mapping gives each user an assignment to the org whose name equals the user's `organizationalUnit`
(strong: it moves the user when the department changes). `$organizationalUnit` in the filter refers to the mapping
source.

## Items

`item` entries refine how a focus item behaves: `displayName`, `displayOrder`, `limitations` (min/max occurs,
read-only), `valueEnumerationRef` (lookup table), `validation`, item-level `mapping`, `tolerant`, and (4.6+,
experimental) `correlator`/`indexing` for correlation.

## Gotchas

- Two strong mappings on the same single-valued target from different places (template and inbound) conflict:
  decide who owns it.
- A template mapping without sources and with `normal` strength only applies on creation.
- Template changes do not apply retroactively: run a recompute task for existing users (preview first).
- Iteration (`iterationToken`) only applies to `name` generated in the template with `iterationSpecification`
  (or to projection names with resource `iteration`).
