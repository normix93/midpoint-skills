---
name: mp-gui-auth
description: Evolveum midPoint GUI customization and authentication for 4.8 LTS and 4.10 — adminGuiConfiguration (where it lives and how it merges), object collections and collection views (menu entries, columns, search), object details panels and forms, home page widgets, request-access wizard (role catalog, checkout), archetype display/icons; security policy with authentication modules and sequences (loginForm, httpBasic, OIDC, SAML2, LDAP, mail nonce, security questions, Duo), channels and URL suffixes, password policy and lockout, self-registration, password reset and identity recovery, GUI and REST authorizations. Use when someone customizes the midPoint UI, sets up SSO/MFA/login, or is locked out.
---

# midPoint GUI customization and authentication

Both topics are configured with objects, not code: GUI through `adminGuiConfiguration`, login through the
**security policy**. Element names below are checked against the schema; verify anything else with
`python3 ../mp-schema/scripts/schema_lookup.py type <Type>` and validate files with
`python3 ../mp-schema/scripts/validate_object.py file.xml --version 4.8|4.10`.

## Part 1 — GUI customization

### Where `adminGuiConfiguration` can live (and how it merges)

| Place | Applies to | Typical use |
|---|---|---|
| `systemConfiguration/adminGuiConfiguration` | everybody | global menu entries, default columns, home page, request access |
| a **role** (`role/adminGuiConfiguration`) | members of the role | "HR views" for HR staff, helpdesk screens |
| the **user** object | that user | rarely; personal tweaks |
| an **archetype** (`archetypePolicy/adminGuiConfiguration`) | objects of that archetype | object details layout, panels shown for "Application" roles |

midPoint merges system, role and user configurations into the user's *compiled GUI profile* (items are matched by
`identifier`; more specific wins). If a change "does nothing", check that the identifier matches the one you mean
to override, and log out/in: the profile is compiled at login.

**GUI config does not grant access.** Menus and panels only appear if the user also has the matching GUI
authorization (`authorization-ui-3#...`) and model authorizations to read the data. See `mp-roles-policies`
(`references/authorization-actions-<v>.md` lists every URI).

### What to change → which element

| Goal | Element (under `adminGuiConfiguration`) | Notes |
|---|---|---|
| New menu entry listing a filtered set of objects | `objectCollectionViews/objectCollectionView` with `type`, `collection/collectionRef` to an **objectCollection** (filter) or `collection/baseCollectionRef` + filter | `assets/gui-collection-view.xml` |
| Columns of a list | `objectCollectionView/column` (`name`, `path`, `previousColumn`, `display/label`, `export`), `includeDefaultColumns` | `previousColumn` orders them |
| List of accounts (shadows) | `shadowCollectionViews` | |
| Default search/paging of a list | `searchBoxConfiguration`, `paging` (experimental), `pagingOptions` (4.10 only) | |
| Panels / containers on the details page | `objectDetails/objectDetailsPage` (`type`, `panel`, `container`, `visibility`) | per archetype via archetype policy |
| Self-service profile page | `selfProfilePage` | 4.6+ |
| Home page widgets / dashboards | `homePage` (4.4+), `configurableUserDashboard` | `userDashboard` was removed in 4.8; `userDashboardLink` is deprecated since 4.6 (still in the 4.8 schema) |
| Request access wizard | `accessRequest` (`targetSelection`, `relationSelection`, `roleCatalog`, `checkout`) | catalog = org tree or collections |
| Extra link in the menu | `additionalMenuLink` | |
| Hide/disable a feature | `feature` (`identifier`, `visibility`) | |
| Date/time format, timezone | `displayFormats`, `defaultTimezone` | |
| Icon/colour/label of a type of object | `archetype/archetypePolicy/display` (`label`, `pluralLabel`, `icon/cssClass`, `icon/color`) | Font Awesome class names |

`objectForms` was removed in 4.8: forms for custom fields are done with **extension schema** + `objectDetails`
containers, or with archetype-specific item definitions (`archetypePolicy/itemConstraint`, object template
`item` definitions with `displayName`, `displayOrder`, `limitations`).

### Collections: filter rules

- An `objectCollection` holds a `type` and a `filter` in midPoint query language (see `mp-query-rest`; lint with
  `python3 ../mp-query-rest/scripts/lint_query.py`). Use backtick expressions for "now"-relative dates:
  `` activation/validTo < `basic.fromNow("P30D")` ``.
- Dereferencing (`archetypeRef/@/name = "Contractor"`) works only on the native (PostgreSQL) repository, which is
  the default for 4.8+ new installations.
- Escape `<` as `&lt;` inside XML.
- Collections can also be used by dashboards and reports (`dashboard` widgets, `report/objectCollection`).

## Part 2 — Authentication (security policy)

### Structure

```
securityPolicy                 (global one is referenced by systemConfiguration/globalSecurityPolicyRef;
│                               default OID 00000000-0000-0000-0000-000000000120;
│                               an archetype or org can point to its own security policy)
├── authentication
│   ├── modules                 loginForm, httpBasic, httpHeader, saml2, oidc, ldap, mailNonce, smsNonce,
│   │                           securityQuestionsForm, httpSecQ, attributeVerification, focusIdentification,
│   │                           hint, archetypeSelection, correlation, duo, other
│   ├── sequence (0..*)         identifier, channel (channelId, default, urlSuffix), module (identifier, order,
│   │                           necessity), requireAssignmentTarget, nodeGroup
│   └── ignoredLocalPath        paths with no authentication (e.g. /actuator/health)
├── credentials                 password (valuePolicyRef, lockout*, maxAge, history...), securityQuestions, nonce
├── flow                        selfRegistration, postAuthentication
├── credentialsReset            how "forgot password" works (references a sequence)
└── identityRecovery            4.8+: "forgot username" flow
```

Every module has an `identifier` (4.7+; `name` is deprecated). The sequence's `module/identifier` must match it
exactly.

### How sequences are chosen

- Each **channel** has one default sequence (`channel/default = true`): GUI user `...channels-3#user`, REST
  `...#rest`, actuator `...#actuator`, self-registration `...#selfRegistration`, password reset
  `...#resetPassword`, identity recovery `...#identityRecovery`, invitation `...#invitation`.
- Non-default sequences are reached by URL: `https://host/midpoint/auth/<urlSuffix>`. Keep a plain `loginForm`
  sequence reachable this way as an emergency door when you change the default.
- Modules run in `order`. `necessity` (default `sufficient`):

  | necessity | must succeed? | on success | on failure |
  |---|---|---|---|
  | `sufficient` | no | stop, authenticated | try the next module |
  | `required` | yes | continue | continue, but the sequence fails at the end |
  | `requisite` | yes | continue | stop immediately, sequence fails |
  | `optional` | no | continue | continue (does not decide the result) |

  If a sequence contains `required`/`requisite` modules, all of them must succeed. MFA = two such modules, e.g.
  `loginForm` (`requisite`) then `mailNonce`, `smsNonce` or `duo` (`required`). `focusIdentification`, `hint` and
  `attributeVerification` never authenticate on their own, whatever their necessity.

### Recipes

| Need | Do | Example |
|---|---|---|
| SSO with Entra ID / Keycloak / Okta (OIDC) | `oidc/client` with `registrationId`, `clientId`, `clientSecret`, `openIdProvider/issuerUri` (endpoints are discovered from `<issuerUri>/.well-known/openid-configuration`), `nameOfUsernameAttribute` (claim that equals the midPoint user name). The redirect URI registered in the IdP contains the sequence `urlSuffix` and the `registrationId`, so pick both once and keep them stable; take the exact URI from the failed-login redirect or the docs page for your version | `assets/security-policy-oidc.xml` |
| SAML2 | `saml2/serviceProvider` (`entityId`, `keys`, `identityProvider` with `entityId`, `metadata` and the required `nameOfUsernameAttribute`) | SP metadata: `/midpoint/auth/<urlSuffix>/<saml2 module identifier>/metadata/<registrationId>` |
| REST for integrations | sequence on channel `#rest` with `httpBasic` (or `httpHeader` behind a proxy, `oidc` with bearer tokens 4.6+); the REST user needs `authorization-rest-3#...` actions | see `mp-query-rest` |
| Header SSO from a reverse proxy | `httpHeader` with `usernameHeader`; restrict who can reach midPoint directly | |
| LDAP password check | `ldap` module (host, search filter, dnPattern) | user must exist in midPoint |
| Password reset by e-mail link | `credentialsReset` + a sequence on `#resetPassword` with `focusIdentification` / `mailNonce`; mail transport configured (see `mp-notifications`) | |
| Lockout | `credentials/password/lockoutMaxFailedAttempts`, `lockoutFailedAttemptsDuration`, `lockoutDuration` | unlock: user → Credentials or REST modify `behavior` |
| Password complexity | a **valuePolicy** object (`stringPolicy/limitations`) referenced by `credentials/password/valuePolicyRef`; default policy OID `00000000-0000-0000-0000-000000000003` | also used to generate passwords (`generate` evaluator) |

### Locked out?

1. Use a non-default sequence URL with a working `loginForm` module (`/midpoint/auth/<urlSuffix>`).
2. Use REST with `httpBasic` (if its sequence still works) to fix the security policy.
3. Offline: `ninja` (midPoint CLI) can export/import objects; import a corrected security policy with
   `ninja import --overwrite`. Restart is not needed for policy changes but sessions keep the old state.

## Version differences

| Topic | 4.8 LTS | 4.10 |
|---|---|---|
| `pagingOptions` on lists | — | yes |
| sequence `module/action` (GUI action after module) | — | 4.9+ |
| `fileUploadConfiguration` | — | present in the support-4.10 schema, marked "since 4.11" (backport) |
| Removed in 4.8 | `userDashboard`, `objectForms` | same |
| Deprecated | `userDashboardLink` (since 4.6) | same |

Full diff: `../mp-schema/references/schema/changes-4.8-to-4.10.md` (search `Gui`, `Authentication`, `Security`).

## Bundled examples (validated on 4.8 and 4.10)

| File | What |
|---|---|
| `assets/gui-collection-view.xml` | object collection with a relative-date filter + role with a collection view and custom columns |
| `assets/security-policy-oidc.xml` | GUI: OIDC SSO with login-form fallback; REST: HTTP Basic; password policy and lockout |

## Official pages

`grep -i "authentication\|security policy\|oidc\|saml\|collection view\|admin gui\|request access" ../mp-schema/references/docs-map-4.10.md`
(use `docs-map-4.8.md` for 4.8). The docs are CC BY-NC-ND: link them, do not paste them.
