---
name: mp-notifications
description: Evolveum midPoint notifications for 4.8 LTS and 4.10 — which notifier/event sends which message (user, account, password, work item/approval, certification, task, policy rule, registration/reset), event filters (category, operation, status, focusType, expressionFilter), recipients/subject/body expressions, Velocity and Groovy variables (event, requestee, requester, assignee), message templates with localization, mail/SMS/file/custom transports, SMTP and OAuth2 mail settings, redirectToFile testing. Use when someone asks why a midPoint e-mail was (not) sent, wants to change its text or recipients, or configures notification transports.
---

# midPoint notifications

Configuration lives in the **system configuration** object: `notificationConfiguration/handler` (who reacts to
which events and composes the message) and, since 4.5, `messageTransportConfiguration` (how messages leave:
mail, sms, file, customTransport). Reusable texts are **message template** objects (4.5+). The pre-4.5
`notificationConfiguration/mail|sms|file|customTransport` are deprecated.

**Nothing is sent until you configure a handler and a transport.** midPoint ships without active notifiers.

## Which notifier for which situation

| Situation | Notifier (element under `handler`) | Event category |
|---|---|---|
| User created/modified/deleted | `simpleUserNotifier` (users) / `simpleFocalObjectNotifier` (any focus) | `modelEvent` |
| Account created/modified/deleted on a resource | `simpleResourceObjectNotifier` | `resourceObjectEvent` |
| Account password generated/changed (send it to the owner) | `accountPasswordNotifier` | `resourceObjectEvent` |
| midPoint user password changed | `userPasswordNotifier` | `modelEvent` |
| Approval work item created/completed, request finished | `simpleWorkflowNotifier` | `workItemEvent`, `workflowProcessEvent` (`workflowEvent` = both) |
| Manual provisioning / correlation cases | `simpleCaseManagementNotifier` | `caseManagementEvent` |
| Certification campaign start/close, stage open/close | `simpleCampaignNotifier`, `simpleCampaignStageNotifier` | `certCampaignEvent`, `certCampaignStageEvent` |
| Reviewer has open certification cases / deadline | `simpleReviewerNotifier` | `certCaseEvent` |
| Task finished/failed | `simpleTaskNotifier` | `taskEvent` |
| Report created | `simpleReportNotifier` | |
| Policy rule triggered (with `notification` action) | `simplePolicyRuleNotifier` | `policyRuleEvent` |
| Activity policy triggered (4.10) | `simpleActivityPolicyRuleNotifier` | |
| Assignment/validity about to expire | `timeValidityNotifier` | |
| Self-registration confirmation / password reset link / account activation | `userRegistrationNotifier`, `passwordResetNotifier`, `accountActivationNotifier` | |
| Anything else / full control | `generalNotifier`, `customNotifier` | any |

## Notifier fields (all notifiers)

Filters: `category`, `operation` (`add`/`modify`/`delete`), `status` (`success`, `alsoSuccess`, `failure`,
`onlyFailure`, `inProgress`), `focusType`, `objectKind`/`objectIntent` (resource objects), `expressionFilter`
(boolean script). Message: `recipientExpression`, `ccExpression`, `bccExpression`, `fromExpression`,
`subjectExpression` or `subjectPrefix`, `bodyExpression`, `contentType` (e.g. `text/html`), `attachment`,
`messageTemplateRef` (4.5+), `transport` (name of a configured transport, e.g. `main`, or kind `mail`/`sms`/`file`,
or `file:users`), `watchAuxiliaryAttributes`, `showModifiedValues`, `showTechnicalInformation`;
4.9+ `notificationSendingStrategy` (`separateNotificationToEachRecipient` default / `sameNotificationToAllRecipients`).

Always set `recipientExpression`: defaults depend on the notifier and are a frequent "mail went to nobody" cause.

## Variables in notification expressions

`event` (the event; `event.isUserRelated()`, `event.getStatusAsText()`, `event.focusContext`, `event.requesteeName`...),
`requestee` (the object changed, or the owner of the changed account), `requester` (who did it; may be null),
`assignee` (work item events), `transportName`, plus `midpoint.*`/`basic.*`. In Velocity use `$!requestee.name`
(quiet reference) and `#if/#foreach`.

## Transports

```xml
<messageTransportConfiguration>
    <mail>
        <name>main</name>
        <server>
            <host>smtp.example.com</host>
            <port>587</port>
            <transportSecurity>starttlsRequired</transportSecurity>  <!-- none | starttlsEnabled | starttlsRequired | ssl -->
            <!-- current 4.8.x and 4.10: <basicAuthentication><username/><password/></basicAuthentication> or <oauth2Authentication>
                 older 4.8.x: <username>/<password> directly here (deprecated since 4.10, removal planned in 5.0) -->
        </server>
        <defaultFrom>idm@example.com</defaultFrom>
        <redirectToFile>/opt/midpoint/var/log/mails.log</redirectToFile>  <!-- testing: write instead of send -->
    </mail>
</messageTransportConfiguration>
```

Several transports of a kind are allowed (distinguished by `name`); several `server`s are tried in order.
`whiteList`/`blackList`/`recipientFilterExpression` restrict real recipients (safe test environments). SMS gateways
are HTTP calls (`urlExpression`, `headersExpression`, `bodyExpression`); `customTransport` runs an expression or
a Java class (`type`).
OAuth2 for mail (`oauth2Authentication`: clientId, clientSecret, tokenEndpoint, scope) — needed for Microsoft 365 /
Gmail where basic SMTP auth is disabled. It is in the 4.10 schema and in the current support-4.8 schema (backport):
on an older 4.8.x patch release check that your version accepts it (validate the file, or try it on a test node).

## Examples (validated)

- `assets/notification-config.xml` — account password to owner, work items to approvers, custom "user disabled"
  mail to managers with a message template, SMTP transport with redirectToFile.
- `assets/message-template.xml` — default + Italian localized content (picked by recipient `preferredLanguage`/`locale`).

## Troubleshooting

1. Use `redirectToFile` and read the file: is the message produced at all?
2. If nothing is produced: event category/operation/status filters too strict, `expressionFilter` false, or the
   change happened in a channel/task where the notifier does not apply.
3. If produced but not delivered: transport name mismatch (`transport` must match `mail/name`), SMTP auth/TLS,
   recipient list empty (check `recipientExpression` with a trace), white/black list.
4. Logging: `com.evolveum.midpoint.notifications` at DEBUG/TRACE.
