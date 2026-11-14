# Side by side

Same model, same question. Left: closed-book. Right: with the skills. Picked where the grader gave 0 without the skills.

## res-02: List all midPoint synchronization situations and the synchronization actions I can use in a reaction (4.10).

**Without skills**

Situations (SynchronizationSituationType): linked, unlinked, unmatched, disputed, deleted, collision (collision is rarely used). Actions usable in schemaHandling/objectType/synchronization/reaction/actions (4.6+, unchanged in 4.10): <synchronize/>, <link/>, <unlink/>, <addFocus/>, <deleteFocus/>, <inactivateFocus/>, <deleteResourceObject/>, <inactivateResourceObject/>, <createCorrelationCase/>. Typical mapping: linked -> synchronize, unlinked -> link, unmatched -> addFocus (source) or deleteResourceObject/inactivateResourceObject (target), deleted -> deleteFocus/inactivateFocus/unlink, disputed -> createCorrelationCase. A reaction may also carry <name>, <channel>, <condition> and <order>.

**With skills**

Situations (SynchronizationSituationType): `linked` (shadow has an owner), `unlinked` (correlation found exactly one owner, not yet linked), `unmatched` (no owner found), `disputed` (several/uncertain owners), `deleted` (object vanished from the resource). Reaction actions (SynchronizationActionsType, inside `schemaHandling/objectType/synchronization/reaction/actions`, 4.6+): `synchronize`, `link`, `unlink` (deprecated since 4.9), `addFocus`, `deleteFocus`, `inactivateFocus`, `deleteResourceObject`, `inactivateResourceObject`, `createCorrelationCase`. Actions accept options such as `reconcile`, `reconcileAll`, `limitPropagation`, `objectTemplateRef` (defaults in `synchronization/defaultSettings`); a reaction can be restricted with `<channel>` or `<condition>`. A situation with no reaction is only recorded. Typical: linked→synchronize, unlinked→link, unmatched→addFocus (source) or nothing/report (target), disputed→createCorrelationCase, deleted→synchronize/inactivateFocus.

## res-06: CSV connector: which property tells it which column is the unique key, which one is mandatory, and what is the default field delimiter?

**Without skills**

uniqueAttribute names the column holding the unique key (it becomes __UID__ and, unless nameAttribute is set, also __NAME__). uniqueAttribute is mandatory, together with filePath. fieldDelimiter defaults to ',' (comma); other common properties are multivalueDelimiter, quote (default '"'), encoding (UTF-8), passwordAttribute and nameAttribute.

**With skills**

`uniqueAttribute` names the column that uniquely identifies a record (must be present and unique; becomes the identifier). The only required property in connector-csv 2.10 is `filePath` (path to the CSV file); `uniqueAttribute` is not formally required by the connector but you need it in practice. Default `fieldDelimiter` is `;` (semicolon), not comma. Related: `nameAttribute` (human-readable name, defaults to the unique column), `passwordAttribute`, `multivalueDelimiter`/`multivalueAttributes`, `headerExists` (default true), `encoding` (utf-8), `quote`, `readOnly`.

## res-10: Can I configure shadow caching per object type in midPoint 4.8?

**Without skills**

Only to a limited degree. In 4.8 shadow caching is still an experimental feature configured with <caching><cachingStrategy>passive</cachingStrategy></caching> (resource level, with some per-objectType override possibility), and it was not recommended for production. The reworked, production-ready shadow caching with proper per-object-type configuration (schemaHandling/objectType/caching: cachingStrategy, scope for attributes/associations/activation/credentials, timeToLive, defaultCacheUse) came in 4.9. So for per-type caching you should target 4.9+/4.10.

**With skills**

No. In 4.8 the only shadow caching setting is resource-wide `resource/caching/cachingStrategy` (`none`|`passive`, CachingPolicyType) plus password caching on the credentials definition; there is no `caching` on ResourceObjectTypeDefinitionType and no per-attribute `cached`. Per-object-type caching (`schemaHandling/objectType/caching`, ShadowCachingPolicyType with `cachingStrategy`, `scope` (attributes/associations/activation/auxiliaryObjectClasses, credentials in 4.10), `timeToLive`, `defaultCacheUse`) and attribute-level `cached` arrived in 4.9 and are available in 4.10 (also `internals/shadowCaching`). Upgrade to 4.10 if you need it.

## rst-02: Can I approve an approval work item through the REST API in 4.8 LTS and 4.10?

**Without skills**

Yes, via the case work item operations: POST /ws/rest/cases/{caseOid}/workItems/{workItemId}/complete with a body containing the output (e.g. {"output": {"outcome": "http://midpoint.evolveum.com/xml/ns/public/model/approval/outcome#approve", "comment": "ok"}}), and similar /delegate and /claim/release operations. These are present in 4.8 LTS and 4.10. The caller needs authorization-rest-3 for the operation and the model authorization to complete work items (#completeWorkItem, typically assignee-based). On older versions the fallback is POST /ws/rest/rpc/executeScript calling the case/workflow service from Groovy.

**With skills**

4.10: yes. `POST /ws/rest/cases/{caseOid}/workItems/{id}/complete` with body {"output":{"@type":"c:AbstractWorkItemOutputType","outcome":"http://midpoint.evolveum.com/xml/ns/public/model/approval/outcome#approve","comment":"ok"}} (`#reject` to reject); REST action `authorization-rest-3#completeWorkItem`. Also /delegate, /claim, /release and POST /cases/{oid}/cancel. Find the case via POST /cases/search (e.g. state = "open"). 4.8 LTS: no work-item endpoints exist; complete work items in the GUI, or via a bulk action/script (e.g. POST /rpc/executeScript with Groovy using the case/workflow service).

## ntf-02: How do I configure SMTP credentials for midPoint mail in 4.10?

**Without skills**

Since 4.5 mail transport is configured in systemConfiguration/messageTransportConfiguration (not notificationConfiguration/mail): <messageTransportConfiguration><mail><name>mail</name><server><host>smtp.example.com</host><port>587</port><username>midpoint@example.com</username><password><t:clearValue>secret</t:clearValue></password><transportSecurity>starttlsRequired</transportSecurity></server><defaultFrom>midpoint@example.com</defaultFrom><debug>false</debug></mail></messageTransportConfiguration>. The password is a ProtectedString and is encrypted on import. Notifiers then reference it by <transport>mail</transport>; set redirectToFile for testing.

**With skills**

In systemConfiguration `messageTransportConfiguration/mail/server`, put credentials in `basicAuthentication` (4.10 and current 4.8.x):
<messageTransportConfiguration><mail><name>main</name>
  <server><host>smtp.example.com</host><port>587</port>
    <transportSecurity>starttlsRequired</transportSecurity>
    <basicAuthentication><username>idm@example.com</username><password><t:clearValue>secret</t:clearValue></password></basicAuthentication>
  </server>
  <defaultFrom>idm@example.com</defaultFrom>
</mail></messageTransportConfiguration>
The older `server/username` and `server/password` are DEPRECATED since 4.10 (removal planned in 5.0). For Microsoft 365/Gmail use `oauth2Authentication` (username, clientId, clientSecret, tokenEndpoint, scope; experimental, tested with O365). transportSecurity: none | starttlsEnabled | starttlsRequired | ssl. Use `redirectToFile` for testing; notifiers reference the transport by name.
