# Changelog

## 0.1.0 — 2026-11-14

First release.

- Nine skills for midPoint 4.8 LTS and 4.10: `mp-schema`, `mp-resources`, `mp-mappings`, `mp-roles-policies`,
  `mp-query-rest`, `mp-tasks`, `mp-workflows-certification`, `mp-notifications`, `mp-gui-auth`.
- Generated from Evolveum source code: schema reference per XSD file with since/deprecated/experimental/removed
  flags, 4.8→4.10 schema diff, expression function library (`midpoint.*`, `basic.*`, `log.*`), REST endpoints
  from the Spring controllers, authorization action URIs, query-language vocabulary, connector configuration
  properties (LDAP, Active Directory, CSV, MS Graph), map of the official documentation pages.
- Checkers: `validate_object.py` (XML objects against the schema of a chosen version), `lint_query.py` (midPoint
  query language), `check_connector_config.py` (connector properties), `schema_lookup.py`.
- Tests against official Evolveum samples and broken fixtures; weekly refresh workflow; blind evaluation set.
