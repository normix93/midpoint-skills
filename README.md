# midPoint Skills (unofficial)

A set of [Agent Skills](https://docs.claude.com/en/docs/agents-and-tools/agent-skills/overview) that turn Claude into an Evolveum **midPoint** reference for **4.8 LTS and 4.10**, built from midPoint's own source code instead of from memory:

> *"Which elements does `schemaHandling/objectType` accept in 4.8, and what changed in 4.10?"*
> *"Why does my AD resource never link existing accounts?"*
> *"Write a query for users who have the role 'Sales' assigned, by name."*
> *"Which notifier sends the generated account password to the owner?"*
> *"Is `<unlink/>` still allowed for the deleted situation?"*

The official documentation is large, split by version and partly out of date; the XSD is the truth. These skills answer structure questions from the schema of the version you run, check what Claude writes before you see it, and link the right docs.evolveum.com page for the rest. Generic by design: no instance data, no credentials, never connects to a midPoint server.

## Skills

| Skill | Ask it about |
|---|---|
| `mp-schema` | any element of any object, per version: own + inherited elements, enums, substitution groups, since/deprecated/experimental/removed flags, 4.8→4.10 diff, expression functions; validating XML; finding the docs page |
| `mp-resources` | connectors and their properties, `schemaHandling` (object types, delineation, attributes, activation, credentials), synchronization situations/reactions, correlation, associations (4.8 legacy vs 4.9+ `associationType`), protected/marked accounts, capabilities, shadows, simulations, troubleshooting |
| `mp-mappings` | mapping strength/range/conditions, inbound vs outbound, expression evaluators, Groovy and variables, function libraries, object templates |
| `mp-roles-policies` | assignments vs inducements, metaroles, relations, archetypes, orgs, autoassign, policy rules (SoD, min/max assignees...), authorizations with every action URI |
| `mp-query-rest` | midPoint query language (filters, dereferencing, referencedBy/ownedBy), REST endpoints per version with parameters and required authorizations |
| `mp-tasks` | activity-based tasks: import, reconciliation, live sync, recompute, bulk actions, cleanup, distribution, error handling |
| `mp-workflows-certification` | approvals (policy-rule `approval` action, stages, approvers), cases and work items, access certification campaigns |
| `mp-notifications` | which notifier sends what, filters, recipients and templates, transports (mail, SMS, file, custom), testing with redirectToFile |
| `mp-gui-auth` | `adminGuiConfiguration`, collection views, request access, security policy: authentication modules and sequences (OIDC, SAML2, MFA), password policy, recovery when locked out |

Resources get the deepest treatment: they are where most midPoint projects struggle.

## It checks, not just explains

Python 3, standard library only. Claude runs them before handing you something; you can run them yourself:

| Script | What it catches |
|---|---|
| `mp-schema/scripts/validate_object.py` | unknown elements with "did you mean" and "exists only in 4.10" hints, invalid enum values, removed/deprecated/experimental elements, elements too new for the chosen version; query text inside objects is linted too |
| `mp-schema/scripts/schema_lookup.py` | `type`, `element`, `enum`, `object`, `group`, `function`, `diff`, `search` |
| `mp-resources/scripts/check_connector_config.py` | misspelled or foreign connector properties ("`filePath` exists in CsvConnector"), missing required ones, secrets in plain text — for LDAP, AD, CSV and MS Graph |
| `mp-query-rest/scripts/lint_query.py` | SQL/Java habits (`==`, `&&`, `LIKE`, `IS NULL`, `IN`), unknown filters and matching rules, missing `.` before `inOid`/`referencedBy`, unbalanced brackets and quotes |

`tests/` runs them on Evolveum's own material (208 queries extracted from midpoint-samples, the bundled examples, every XML snippet marked in the skills: they must pass) and on deliberately broken fixtures (they must fail). During development the connector checker was also run on the 87 sample resources in midpoint-samples: 85 passed; of the 2 failures one was a false positive of the checker on an abstract template (fixed) and one was real (the obsolete `winRm*` properties below).

## Where the knowledge comes from

| Generated (weekly, by `tools/refresh.sh`) | Source |
|---|---|
| schema reference for every complex type, index, 4.8→4.10 diff | `infra/schema/.../*.xsd` of `support-4.8` and `support-4.10` |
| expression functions | `MidpointFunctions.java`, `BasicExpressionFunctions.java`, `LogExpressionFunctions.java` |
| REST endpoints, parameters, REST authorizations, REST type names | `ModelRestController.java`, `RestAuthorizationAction.java`, `ObjectTypes.java` |
| authorization action URIs (model, REST, GUI) | `ModelAuthorizationAction.java`, `AuthorizationConstants.java` |
| query language filters and aliases | Evolveum/prism `Filter.java` / `FilterNames.java`, ANTLR grammar |
| connector properties (type, required, default, help) | latest release tags of connector-ldap, connector-csv, connector-microsoft-graph-api |
| docs map: every reference page title → URL | `docs/` of each branch (titles only) |

The hand-written parts (decision guides, recipes, version pitfalls, validated XML examples) are in our own words. midPoint's documentation is CC BY-NC-ND 4.0, so it is linked, never copied; a test fails if a sentence from the docs shows up in a hand-written file.

## Measured, not claimed

On a 40-question set ([`evals/`](evals/)) graded blind by a separate agent, the same model scored **59/80 (74%) without the skills and 79/80 (99%) with them** (no web access in either run). midPoint is better known to models than many IAM products, so the closed-book baseline is high; the errors are the expensive kind. Without the skills the model invented a "collision" synchronization situation, said the CSV connector's default delimiter is a comma (it is `;`), put per-object-type shadow caching and the REST work-item endpoints into 4.8 (both are 4.9+/4.10), and configured SMTP credentials the deprecated way. Per-skill table: [`evals/results.md`](evals/results.md); side-by-side answers: [`evals/demo.md`](evals/demo.md).

The one point lost with the skills (`ownedBy` in authorization filters) came from a gap the answering agent itself reported; it is now covered, as are most of the other gaps it listed. Honest caveat: the questions were written from the same sources the skills use, so this shows the skills deliver what midPoint's schema and code say, not that they cover everything. Real-world questions are the most useful contribution.

## Install

**Claude Code**

```
/plugin marketplace add normix93/midpoint-skills
/plugin install midpoint-skills@midpoint-skills
```

**Claude apps (claude.ai / desktop)**: zip a skill folder together with `mp-schema` (the other skills call its scripts) and upload them in *Settings > Capabilities > Skills*.

**Any agent that reads skills**: copy the folders under `skills/` into its skills directory (e.g. `.claude/skills/`). Keep them side by side: they refer to each other with `../mp-schema/...`.

## Keeping it current

`.github/workflows/refresh-references.yml` runs `tools/refresh.sh` every week: sparse, shallow clones of the public Evolveum repositories, rebuild of every file whose banner says `GENERATED`, tests, and a pull request only if something really changed. No secrets. By hand:

```bash
tools/refresh.sh /tmp/mpsrc
python3 -m unittest discover -s tests
```

## Findings while building it

- **midPoint 4.10 is EUPL-1.2 only**; up to 4.8 the code was dual Apache-2.0/EUPL-1.2. The generated files keep the license of the branch they come from (see `NOTICE`).
- `<unlink/>` is **deprecated since 4.9** in the schema, while the 4.10 documentation examples still use it. The validator reports it as a warning on 4.10 only.
- `objectType/protected` and `objectType/association` are deprecated since 4.9 (replaced by `marking` and `schemaHandling/associationType`); mapping `<enabled>` is deprecated since 4.8 (use `lifecycleState` draft).
- The support-4.8 branch already contains backports such as mail `basicAuthentication`, and the support-4.10 schema contains an element marked "since 4.11": the schema of a support branch is the latest patch release, so older patch releases can lack things. The skills say so.
- Evolveum's own AD+Exchange sample still configures `winRm*` properties that the current connector-ldap AD connector no longer has; `check_connector_config.py` flags them.
- REST work-item endpoints (`/cases/{oid}/workItems/{id}/complete` …) and `returnTotalCount` on search exist in 4.10 but not in 4.8.

## Accuracy

The skills tell Claude to look structure up rather than guess, to state the version an answer applies to, and to validate every XML it writes. They cannot know your extension schema, your connector versions or your data: test in a non-production environment (simulations help) before importing.

## License and attribution

Hand-written content and tools: MIT (`LICENSE`). Generated references keep their upstream license: Apache-2.0 for files derived from midPoint/prism `support-4.8` and from the Evolveum connectors, EUPL-1.2 for files derived from `support-4.10`; texts in `LICENSES/`, details in `NOTICE`. Documentation map: titles and links only.

Not affiliated with, endorsed by, or supported by Evolveum. "midPoint" is a trademark of Evolveum, s.r.o.
