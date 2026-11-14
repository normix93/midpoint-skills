# Entitlements and associations: 4.8 vs 4.9+/4.10

An **entitlement** is a resource object that grants something (a group, a role, a permission). An **association**
is the relation between a subject (usually an account) and objects (usually groups). Group membership is managed
by putting association values on the account; the connector turns them into `member`/`memberOf` changes.

## Which model applies?

| | 4.8 LTS (legacy model) | 4.9+ / 4.10 (new model) |
|---|---|---|
| Where | `schemaHandling/objectType[account]/association` | `schemaHandling/associationType` (resource level) |
| Relation definition | `direction`, `associationAttribute`, `valueAttribute`, optional `shortcut*` | **reference attributes**: native from the connector (LDAP/AD with `managedAssociationPairs`) or simulated in `capabilities/configured/references` |
| Outbound | `outbound` with `associationFromLink` / `associationTargetSearch` expression | `subject/association/outbound` with `associationConstruction` containing `objectRef` mappings (`associationFromLink`, `associationTargetSearch`...) |
| Inbound (groups → roles/assignments) | `inbound` with `assignmentTargetSearch` | `subject/association/inbound` with `associationSynchronization` (correlator + reactions per association value) |
| Complex associations (data on the relation, multiple objects) | not available | experimental (association data objects, kind `association`) |
| Status in 4.10 | parsed, **deprecated since 4.9** | recommended |

Upgrade note: a 4.8 resource keeps working on 4.10 (with deprecation warnings), so migrate deliberately and test
with simulations. Do not mix both models for the same membership.

## 4.8: legacy association on the account type

<!-- validate: ResourceObjectAssociationType 4.8 -->
```xml
<association>
    <ref>ri:group</ref>                         <!-- name of the association item on the shadow -->
    <kind>entitlement</kind>
    <intent>group</intent>                       <!-- the entitlement object type -->
    <direction>objectToSubject</direction>       <!-- objectToSubject: membership stored on the group (LDAP member) -->
                                                 <!-- subjectToObject: stored on the account (e.g. CSV "groups" column) -->
    <associationAttribute>ri:member</associationAttribute> <!-- attribute holding the references -->
    <valueAttribute>ri:dn</valueAttribute>                 <!-- identifier put into associationAttribute -->
    <shortcutAssociationAttribute>ri:memberOf</shortcutAssociationAttribute> <!-- optional fast read path -->
    <shortcutValueAttribute>ri:dn</shortcutValueAttribute>
    <explicitReferentialIntegrity>false</explicitReferentialIntegrity> <!-- false if the server renames/removes refs itself -->
    <outbound>
        <strength>strong</strength>
        <expression>
            <associationFromLink>
                <projectionDiscriminator><kind>entitlement</kind><intent>group</intent></projectionDiscriminator>
            </associationFromLink>
        </expression>
    </outbound>
</association>
```

For `subjectToObject` the `associationAttribute` is on the account and `valueAttribute` on the group.

## 4.10: association type

<!-- validate: ShadowAssociationTypeDefinitionType 4.10 -->
```xml
<associationType>
    <name>ri:groupMembership</name>
    <subject>
        <objectType><kind>account</kind><intent>default</intent></objectType>
        <association>
            <ref>ri:group</ref>                         <!-- association name visible on the account -->
            <sourceAttributeRef>ri:group</sourceAttributeRef> <!-- reference attribute it is built from -->
            <outbound>...</outbound>
            <inbound>...</inbound>
        </association>
    </subject>
    <object>
        <objectType><kind>entitlement</kind><intent>group</intent></objectType>
    </object>
</associationType>
```

**Reference attributes.** The LDAP and AD connectors can expose them natively (`managedAssociationPairs`
connector property, e.g. `"inetOrgPerson"+memberOf -# "groupOfNames"+member`). For connectors that cannot (CSV,
DB, most REST), define a simulated reference in capabilities:

<!-- validate: CapabilitiesType 4.10 -->
```xml
<capabilities><configured><references>
    <type>
        <name>ri:groupMembership</name>
        <subject>
            <delineation><objectClass>ri:AccountObjectClass</objectClass></delineation>
            <primaryBindingAttributeRef>ri:groups</primaryBindingAttributeRef>  <!-- attribute holding the values -->
            <localItemName>ri:group</localItemName>                              <!-- reference attribute name -->
        </subject>
        <object>
            <delineation><objectClass>ri:CustomGroupObjectClass</objectClass></delineation>
            <primaryBindingAttributeRef>ri:name</primaryBindingAttributeRef>     <!-- matched value on the group -->
        </object>
        <direction>subjectToObject</direction>
    </type>
</references></configured></capabilities>
```

**Outbound (roles → group membership).**

<!-- validate: MappingType 4.10 -->
```xml
<outbound>
    <strength>strong</strength>
    <expression>
        <associationConstruction>
            <objectRef>
                <ref>ri:group</ref>
                <mapping><expression><associationFromLink/></expression></mapping>
            </objectRef>
        </associationConstruction>
    </expression>
</outbound>
```

`associationFromLink` takes the group shadow linked to the role that gave the user this account (roles synchronized
from groups). Alternatively a role inducement can carry the association value directly in its construction.

**Inbound (group membership → assignments).**

<!-- validate: InboundMappingType 4.10 -->
```xml
<inbound>
    <strength>strong</strength>
    <expression>
        <associationSynchronization>
            <objectRef>
                <ref>ri:group</ref>
                <correlator/>
                <mapping>
                    <expression><shadowOwnerReferenceSearch/></expression> <!-- the role owning the group shadow -->
                    <target><path>targetRef</path></target>
                </mapping>
            </objectRef>
            <synchronization>
                <reaction><situation>unmatched</situation><actions><addFocusValue/></actions></reaction>
                <reaction><situation>matched</situation><actions><synchronize/></actions></reaction>
            </synchronization>
        </associationSynchronization>
    </expression>
</inbound>
```

Association-value situations: `matched`, `matchedIndirectly`, `unmatched`, `notApplicable`; actions
`synchronize`, `addFocusValue`, `deleteFocusValue`, `inactivateFocusValue`, `deleteResourceObjectValue`,
`inactivateResourceObjectValue`.

## Common problems

- Groups not added: entitlement object type missing/not classified, wrong `intent`, role has no link to the group
  shadow (run import of entitlements first), or `tolerant` left true on the membership attribute in 4.8 and the
  values are only *added*.
- Membership removed unexpectedly: strong outbound + another source of membership; decide which one is
  authoritative, or make the mapping `normal`.
- 4.10 "association not defined" errors: `ref` in `objectRef` must be the reference attribute name, and the
  association type must name existing subject/object object types.
- Renames on LDAP: with native `member` integrity (`explicitReferentialIntegrity false` in 4.8) the server updates
  references; otherwise midPoint must.
