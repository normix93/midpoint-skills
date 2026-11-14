# Results

40 questions, 0–2 points each (max 80). Blind grading by a separate agent.

| Skill | Questions | Without skills | With skills |
|---|---|---|---|
| mp-gui-auth | 4 | 6/8 | 8/8 |
| mp-mappings | 6 | 11/12 | 12/12 |
| mp-notifications | 3 | 4/6 | 6/6 |
| mp-query-rest | 7 | 10/14 | 13/14 |
| mp-resources | 10 | 13/20 | 20/20 |
| mp-roles-policies | 5 | 9/10 | 10/10 |
| mp-tasks | 3 | 4/6 | 6/6 |
| mp-workflows-certification | 2 | 2/4 | 4/4 |
| **Total** | 40 | **59/80 (74%)** | **79/80 (99%)** |

## Per question

| id | without | with | grader note (without) | grader note (with) |
|---|---|---|---|---|
| res-01 | 1 | 2 | Misses 4.10 deprecation of unlink; alternatives and 4.8 validity present. | Deprecated since 4.9 but parses, fine on 4.8, alternatives given. |
| res-02 | 0 | 2 | Invents 'collision' situation (must_not). | Correct situations, full action list incl. deprecated unlink, no-reaction behavior. |
| res-03 | 2 | 2 | Marking with Protected OID and pattern; protected deprecated, still works. | Marking with OID/pattern, protected deprecated since 4.9 but accepted. |
| res-04 | 2 | 2 | associationType subject/object in 4.9+; legacy association deprecated. | associationType with subject/object in 4.9+; objectType/association deprecated. |
| res-05 | 2 | 2 | connectionSecurity, ssl/starttls, default port 389. | connectionSecurity, ssl/starttls, default port 389. |
| res-06 | 0 | 2 | Claims default delimiter is comma (must_not). | uniqueAttribute, filePath required, default delimiter semicolon. |
| res-07 | 2 | 2 | Not valid in current AdLdapConnector; remove or use separate connector. | Not properties of AdLdapConnector 3.10; older release; remove/separate connector. |
| res-08 | 2 | 2 | Filter on connectorType, optional connectorVersion, no hardcoded OID. | Filter on connectorType, optional connectorVersion, no OID. |
| res-09 | 2 | 2 | Items correlator on employeeNumber, disputed, createCorrelationCase. | Items correlator, disputed situation, createCorrelationCase for operator. |
| res-10 | 0 | 2 | Claims 4.8 has some per-objectType caching override; misleading partial yes. | No in 4.8; objectType/caching since 4.9, available 4.10. |
| map-01 | 2 | 2 | All three strengths correct, normal default, usage guidance. | All strengths correctly described with use cases, normal default. |
| map-02 | 2 | 2 | assignmentTargetSearch with filter from attribute; createOnDemand mentioned. | assignmentTargetSearch with filter on attribute value. |
| map-03 | 1 | 2 | Recommends lifecycleState draft but wrongly says enabled doesn't exist; no deprecation info. | Deprecated since 4.8, removal planned 4.9; lifecycleState draft. |
| map-04 | 2 | 2 | getLinkedShadow with kind/intent and repositoryObjectOnly overloads. | getLinkedShadow with overloads and repositoryObjectOnly. |
| map-05 | 2 | 2 | hasEffectiveMark, 4.9+, manual check on older versions. | hasEffectiveMark, not in 4.8, available in 4.10. |
| map-06 | 2 | 2 | runAsRef deprecated; privileges/runPrivileged since 4.8. | runAsRef deprecated since 4.8; privileges element, runPrivileged. |
| rol-01 | 1 | 2 | Values and default right, but wrong config path systemConfiguration/projectionPolicy and dubious 'mark'. | All four values, relative default. |
| rol-02 | 2 | 2 | requirement since 4.9, not in 4.8, workaround given. | requirement since 4.9, not available in 4.8. |
| rol-03 | 2 | 2 | All nine policy actions listed. | All nine policy actions listed correctly. |
| rol-04 | 2 | 2 | Both REST authorization and model#read required. | Both rest-3#getObject and model-3#read required. |
| rol-05 | 2 | 2 | Correct assignment vs inducement; order 2 metarole explained. | Correct distinction; order 2 metarole pattern explained. |
| qry-01 | 2 | 2 | Dereference syntax and native-repository-only restriction. | targetRef/@/name dereference, native repository noted. |
| qry-02 | 2 | 2 | = , and, startsWith fix. | = , and, startsWith fix. |
| qry-03 | 2 | 2 | Correct referencedBy with @type and @path. | Correct referencedBy with @type and @path. |
| qry-04 | 1 | 1 | Says no but omits native-only and in-memory/resource reasons. | Hedged 'not reliably'; explains native-only and in-memory, not a clear no. |
| rst-01 | 1 | 2 | POST search correct; does not name returnTotalCount, vague about newer versions. | POST /users/search, returnTotalCount in 4.10, absent in 4.8. |
| rst-02 | 0 | 2 | Claims workItems endpoints exist in 4.8 (must_not). | 4.10 complete/delegate/claim/release; none in 4.8. |
| rst-03 | 2 | 2 | POST resources/{oid}/test and tasks/{oid}/run, suspend/resume. | POST test and run endpoints with suspend/resume. |
| tsk-01 | 1 | 2 | Correct work definitions and replacement, but omits deprecation since 4.6. | import/reconciliation/liveSynchronization; deprecated since 4.6, explicitChangeExecution. |
| tsk-02 | 1 | 2 | Since 4.9 yes, but misses certificationStartCampaign and CloseCurrentStage. | All five work definitions, 4.9+, not in 4.8. |
| tsk-03 | 2 | 2 | running, runnable, waiting, suspended, closed. | running, runnable, waiting, suspended, closed. |
| apr-01 | 1 | 2 | Approver elements correct; does not say where the policy rule is attached. | approverRef/Relation/Expression, approvalSchema stages; role or metarole attachment. |
| apr-02 | 1 | 2 | Notifiers correct but wrong category certReviewEvent (should be certCaseEvent) would break filter. | All three certification notifiers correctly named. |
| ntf-01 | 2 | 2 | accountPasswordNotifier and simpleWorkflowNotifier. | accountPasswordNotifier and simpleWorkflowNotifier. |
| ntf-02 | 0 | 2 | Username/password directly under server, no deprecation (must_not). | basicAuthentication/oauth2; server username/password deprecated since 4.10. |
| ntf-03 | 2 | 2 | Not in 4.8; simpleActivityPolicyRuleNotifier in 4.10. | simpleActivityPolicyRuleNotifier new in 4.10, not in 4.8. |
| gui-01 | 2 | 2 | Four necessities, ordered modules, MFA with two mandatory modules. | Necessities, order, MFA with two required modules. |
| gui-02 | 2 | 2 | Use identifier, name deprecated, sequence references must match. | name deprecated since 4.7, use identifier, sequence refs must match. |
| gui-03 | 1 | 2 | Points to homePage but doesn't state userDashboard removed in 4.8. | userDashboard removed in 4.8; homePage and configurableUserDashboard. |
| gui-04 | 1 | 2 | Wrong element 'sms' instead of smsNonce, dubious 'otp', omits other. | Full correct module list. |
