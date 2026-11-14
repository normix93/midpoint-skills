# Connectors and capabilities

## Connectors

- midPoint uses **ConnId** connectors. Bundled with the distribution: **LDAP**, **Active Directory**
  (`AdLdapConnector`, LDAP-based), **CSV**, **DatabaseTable**. Others (ScriptedSQL, MS Graph API / Entra ID,
  scripted REST/Groovy, SAP, Google Workspace, ...) are downloaded and dropped into `$MIDPOINT_HOME/icf-connectors`,
  then midPoint is restarted. Catalogue: https://docs.evolveum.com/connectors/connectors/
- On start midPoint discovers connectors and creates **ConnectorType** objects automatically. Several versions of
  the same connector can coexist; bundled versions change on upgrade, so after an upgrade check which connector
  version each resource points to (connector upgrade procedure in the docs).
- **Connector servers** (`ConnectorHostType`) run connectors remotely (Java or .NET, e.g. for legacy Windows
  connectors). Discovery on a connector host is triggered explicitly from the GUI/REST.
- Reference the connector by filter, not by OID, so the same resource XML works in every environment:

<!-- validate: ObjectReferenceType 4.10 -->
```xml
<connectorRef type="ConnectorType">
    <filter><q:text>connectorType = "com.evolveum.polygon.connector.ldap.LdapConnector"</q:text></filter>
</connectorRef>
```

  Add `and connectorVersion = "3.9"` to pin a version when several are deployed.

- Connector configuration lives in `connectorConfiguration/icfc:configurationProperties`, in the connector's own
  namespace (`.../bundle/<bundle-name>/<connector-class>`). Property names are connector-specific. For the
  connectors Evolveum maintains, the full list (type, required, default, description) is generated from the
  connector source code in `references/connectors/`: `ldap.md` (LDAP and Active Directory, connector-ldap),
  `csv.md` (connector-csv), `msgraph.md` (Entra ID via Microsoft Graph). For any other connector read the
  ConnectorType object's schema in midPoint (Repository objects → Connector) or copy from Evolveum samples. Secrets use `<t:clearValue>`.
- Other `connectorConfiguration` sections: `icfc:connectorPoolConfiguration`, `icfc:timeouts`,
  `icfc:resultsHandlerConfiguration` (switch off framework filtering/normalization handlers for big directories).

### Connector-specific reminders

| Connector | Watch out for |
|---|---|
| LDAP | `baseContext`, `vlvSortAttribute` or paged results for large trees; `operationalAttributes` (memberOf, createTimestamp); `passwordHashAlgorithm`; `managedAssociationPairs` for native group references (4.10 association model) |
| Active Directory | object class `ri:user`/`ri:group`; DN as identifier (`ri:dn`) with `distinguishedName` matching rule; password changes need SSL/TLS; `userAccountControl` handled as activation by the connector; Exchange/extra attributes may need a PowerShell/WinRM connector The current connector-ldap AD connector has no `winRm*` / `powershell*` properties: samples that set them target older connector releases; `check_connector_config.py` flags them. |
| CSV | `uniqueAttribute` (and `nameAttribute`); `ri:AccountObjectClass` by default; multi-valued columns via `multivalueDelimiter`; groups as a second CSV/objectClass when needed |
| DatabaseTable | one table per resource, `keyColumn`, `changeLogColumn` for live sync; use ScriptedSQL for joins or several tables |

## Capabilities

The connector declares **native** capabilities (in the resource after test connection). `capabilities/configured`
lets you disable them or **simulate** missing ones:

<!-- validate: CapabilitiesType 4.10 -->
```xml
<capabilities>
    <configured>
        <delete><enabled>false</enabled></delete>       <!-- midPoint will never delete on this resource -->
        <activation>                                     <!-- simulated enable/disable via an attribute -->
            <status>
                <attribute>ri:status</attribute>
                <enableValue>active</enableValue>
                <disableValue>inactive</disableValue>
            </status>
        </activation>
    </configured>
</capabilities>
```

Main capabilities: `schema`, `testConnection`, `create`, `read`, `update`, `delete`, `activation`
(status, validity, lockout), `credentials` (password), `liveSync`, `asyncUpdate`, `pagedSearch`, `countObjects`,
`addRemoveAttributeValues`, `auxiliaryObjectClasses`, `script`, `runAs`, `discoverConfiguration`; 4.10 adds
`references` (simulated reference attributes for associations) and `behavior`. Capabilities can also be overridden
per object type with `objectType/configuredCapabilities`.

- **Read-only resource**: disable `create`, `update`, `delete` (HR sources). midPoint still reads and synchronizes.
- **Manual resource**: `ManualConnector` creates cases (work items) for a human to do the change; semi-manual adds
  a CSV export to read back the real state. See "Manual Resource" pages in the docs map.
- **Provisioning scripts**: `scripts` section (or the `script` capability) runs scripts on the resource before/after
  operations, e.g. PowerShell after creating an AD account.
- **Consistency**: `consistency` (`avoidDuplicateValues`, `pendingOperationGracePeriod`, `operationRetryPeriod`...)
  controls retries and pending operations when the resource is down.
