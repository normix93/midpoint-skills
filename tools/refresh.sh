#!/usr/bin/env bash
# Fetch the public Evolveum sources (sparse, shallow) and rebuild every GENERATED reference.
#   tools/refresh.sh [workdir]        default workdir: /tmp/mpsrc
# Needs git and python3 only. No credentials: all repositories are public.
set -euo pipefail
cd "$(dirname "$0")/.."
W="${1:-/tmp/mpsrc}"
mkdir -p "$W"

MIDPOINT_PATHS=(
  /LICENSE* /docs/
  /infra/schema/src/main/resources/xml/ns/
  /infra/schema/src/main/java/com/evolveum/midpoint/schema/constants/
  /infra/schema/src/main/java/com/evolveum/midpoint/schema/GetOperationOptions.java
  /model/model-api/src/main/java/com/evolveum/midpoint/model/api/expr/
  /model/model-api/src/main/java/com/evolveum/midpoint/model/api/ModelExecuteOptions.java
  /model/model-api/src/main/java/com/evolveum/midpoint/model/api/ModelAuthorizationAction.java
  /model/model-common/src/main/java/com/evolveum/midpoint/model/common/expression/functions/
  /model/rest-impl/src/main/java/
  /repo/security-api/src/main/java/com/evolveum/midpoint/security/api/
)
PRISM_PATHS=(
  /LICENSE*
  /infra/axiom/src/main/antlr4/
  /infra/prism-impl/src/main/java/com/evolveum/midpoint/prism/impl/query/lang/
)

sparse_clone() {  # repo branch dir paths...
  local repo=$1 branch=$2 dir=$3; shift 3
  if [ ! -d "$dir/.git" ]; then
    git clone -q --depth 1 --filter=blob:none --sparse -b "$branch" "https://github.com/$repo.git" "$dir"
  else
    git -C "$dir" fetch -q --depth 1 origin "$branch" && git -C "$dir" reset -q --hard FETCH_HEAD
  fi
  git -C "$dir" sparse-checkout set --no-cone "$@"
}

for v in 4.8 4.10; do
  sparse_clone Evolveum/midpoint "support-$v" "$W/midpoint-$v" "${MIDPOINT_PATHS[@]}"
  sparse_clone Evolveum/prism "support-$v" "$W/prism-$v" "${PRISM_PATHS[@]}"
done

# connectors: latest release tag of each repository
for c in connector-ldap connector-csv connector-microsoft-graph-api; do
  d="$W/$c"
  [ -d "$d/.git" ] || git clone -q --depth 1 "https://github.com/Evolveum/$c.git" "$d"
  git -C "$d" fetch -q --depth 1 --tags origin
  tag=$(git -C "$d" tag --sort=-v:refname | grep -viE 'snap|rc|-m[0-9]' | head -1)
  git -C "$d" fetch -q --depth 1 origin tag "$tag"
  git -C "$d" checkout -q "$tag"
done

M48="$W/midpoint-4.8"; M410="$W/midpoint-4.10"
python3 tools/build_schema.py --midpoint 4.8="$M48" --midpoint 4.10="$M410"
python3 tools/build_docsmap.py --midpoint 4.8="$M48" --midpoint 4.10="$M410"
python3 tools/build_authz.py --midpoint 4.8="$M48" --midpoint 4.10="$M410"
python3 tools/build_api.py --version 4.8 --midpoint "$M48" --prism "$W/prism-4.8" \
                           --version 4.10 --midpoint "$M410" --prism "$W/prism-4.10"
python3 tools/build_connectors.py --repo ldap="$W/connector-ldap" --repo csv="$W/connector-csv" \
                                  --repo msgraph="$W/connector-microsoft-graph-api"
echo "References rebuilt. Run: python3 -m unittest discover -s tests"
