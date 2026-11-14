# Groovy cookbook for midPoint expressions (4.8 / 4.10)

Every function used here exists in both bundled versions (checked against `../mp-schema/references/functions-*.md`).
Scripts can run several times per operation and with null inputs: keep them side-effect free and null-safe.

## Strings and names

```groovy
// fullName from parts (stringifies and trims, skips nulls)
basic.concatName(givenName, familyName)

// clean input from a source (PolyString-safe)
basic.stringify(input)?.trim()

// lower case without diacritics, like PolyString "norm": "Šťastný" -> "stastny"
basic.norm(basic.stringify(familyName))

// username: first letter of given name + family name, normalized, with iteration suffix (jsmith, jsmith1, ...)
// (object template or outbound mapping; needs iteration/maxIterations configured)
basic.norm(basic.stringify(givenName))?.take(1) + basic.norm(basic.stringify(familyName)) + iterationToken

// e-mail
basic.norm(basic.stringify(givenName)) + '.' + basic.norm(basic.stringify(familyName)) + '@example.com'

// LDAP DN
basic.composeDnWithSuffix('uid', name, 'ou=people,dc=example,dc=com')
```

`basic.norm` follows the configured PolyString normalizer (lower case, transliteration). Test it on names with
spaces, apostrophes and hyphens and strip what your target does not accept, e.g. `.replaceAll('[^a-z0-9]', '')`.

## Dates

```groovy
basic.formatDateTime('yyyy-MM-dd', activation?.validTo)   // XMLGregorianCalendar -> String
basic.parseDateTime('dd.MM.yyyy', input)                  // String -> XMLGregorianCalendar
basic.fromNow('P30D')                                     // now + ISO-8601 duration
basic.currentDateTime()
```

## Reading other objects (outbound / template / notification)

```groovy
// the user's account on a resource and one of its attributes ("ri:" namespace assumed)
def shadow = midpoint.getLinkedShadow(focus, '0c9a3e1f-6b2d-4c8e-a7f1-3d5b9e2c4a10')
def mail = shadow ? basic.getAttributeValue(shadow, 'mail') : null

import com.evolveum.midpoint.xml.ns._public.common.common_3.*

// find an object by name
def org = midpoint.searchObjectByName(OrgType.class, 'Finance')

// query with midPoint Query Language (also preparedQueryFor with ? or :named placeholders)
def users = midpoint.searchObjects(midpoint.queryFor(UserType.class, 'costCenter = "CC-100"'))

// membership / assignment checks
midpoint.isMemberOf(focus, orgOid)                // org membership (parentOrgRef)
midpoint.isDirectlyAssigned(focus, roleOid)       // direct assignment only, no conditions evaluated
midpoint.getManagers(focus)                       // managers via org structure
```

Type classes (`UserType`, `OrgType`, ...) live in `com.evolveum.midpoint.xml.ns._public.common.common_3`; start the
script with `import com.evolveum.midpoint.xml.ns._public.common.common_3.*` as Evolveum's examples do.
Searches inside mappings run on every evaluation: keep them selective, avoid them in hot outbound mappings on
large reconciliations, or move the logic to an object template / function library.

## Conditions

```groovy
// only for employees (archetype by OID; archetypeRef is multi-valued)
focus?.archetypeRef?.any { it.oid == '00000000-0000-0000-0000-000000000702' }

// only when a value actually exists (condition false later => value removed)
emailAddress != null

// different behaviour on create vs modify
operation == 'add'
```

## Inbound value conversions

```groovy
// code to lifecycle state
switch (input) { case 'A': return 'active'; case 'T': return 'archived'; default: return null }

// multi-valued source to list (relativityMode absolute gives the whole collection)
input?.collect { basic.stringify(it).toUpperCase() }
```

## Velocity (text templates: notifications, descriptions)

```
#set($u = $requestee)
Hello $!u.givenName, your account on $!event.resourceName is ready.
```

Use `$!var` (quiet reference) to print nothing instead of `$var` when the value is null.

## Logging and debugging

```groovy
log.info('mapping {} input={}', 'full-name', input)   // goes to the midPoint log
```

Prefer an operation trace (Preview changes → trace) over log statements: it shows every mapping, its inputs, output
and why it did (not) apply.
