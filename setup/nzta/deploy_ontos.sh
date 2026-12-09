#!/usr/bin/env bash
# Deploy NZTA-branded Ontos v1.0.2 on field-eng-east. Safe to re-run.
# Uses the workspace profile (azure-cli). Skips account-group / publisher SP steps.
set -euo pipefail

PROFILE="${PROFILE:-__DATABRICKS_PROFILE__}"
APP_NAME="${APP_NAME:-__ONTOS_APP_NAME__}"
LAKEBASE_PROJECT="${LAKEBASE_PROJECT:-__ONTOS_APP_NAME__}"
APP_CATALOG="${APP_CATALOG:-__ONTOS_CATALOG__}"
WAREHOUSE_ID="${WAREHOUSE_ID:-__WAREHOUSE_ID__}"
ONTOS_SRC="${ONTOS_SRC:-$(cd "$(dirname "$0")/../../ontos-src/src" && pwd)}"
STAGE="$(cd "$(dirname "$0")/../.." && pwd)/ontos-app"
BRANCH="projects/$LAKEBASE_PROJECT/branches/production"
THEME_CSS="$ONTOS_SRC/backend/static/nzta-theme.css"

log() { printf '%s\n' "$*"; }
sql() {
  databricks experimental aitools tools query "$1" --warehouse "$WAREHOUSE_ID" --profile "$PROFILE" >/dev/null
}

[ -f "$ONTOS_SRC/app.yaml" ] && [ -d "$ONTOS_SRC/backend/static" ] || {
  log "ONTOS_SRC needs app.yaml and built backend/static"; exit 1; }

log "== Lakebase project $LAKEBASE_PROJECT"
if databricks postgres get-project "projects/$LAKEBASE_PROJECT" --profile "$PROFILE" >/dev/null 2>&1; then
  log "  exists"
else
  databricks postgres create-project "$LAKEBASE_PROJECT" --profile "$PROFILE" \
    --json '{"spec": {"display_name": "NZTA Ontos metadata"}}' >/dev/null
  log "  created"
  # Wait for branch readiness
  for i in $(seq 1 60); do
    if databricks postgres list-databases "$BRANCH" --profile "$PROFILE" -o json 2>/dev/null | grep -q name; then break; fi
    sleep 5
  done
fi
DATABASE=$(databricks postgres list-databases "$BRANCH" --profile "$PROFILE" -o json | python3 -c 'import json,sys; d=json.load(sys.stdin); d=d if isinstance(d,list) else d.get("databases",[]); print(d[0]["name"])')
log "  database $DATABASE"

log "== Volume $APP_CATALOG.app_ontos.app_files"
sql "CREATE CATALOG IF NOT EXISTS $APP_CATALOG COMMENT 'NZTA Ontos app files'"
sql "CREATE SCHEMA IF NOT EXISTS $APP_CATALOG.app_ontos"
sql "CREATE VOLUME IF NOT EXISTS $APP_CATALOG.app_ontos.app_files"
# Tag app catalog for cleanup too
databricks entity-tag-assignments create "$APP_CATALOG" remove_after catalogs --tag-value 2027-05-16 --profile "$PROFILE" >/dev/null 2>&1 || true

log "== Stage $STAGE"
rm -rf "$STAGE" && mkdir -p "$STAGE"
rsync -a --exclude frontend --exclude node_modules --exclude e2e --exclude 'backend/tests' \
  --exclude '__pycache__' --exclude '*.map' --exclude databricks.yaml --exclude package.json \
  "$ONTOS_SRC/" "$STAGE/"

log "== App $APP_NAME"
if databricks apps get "$APP_NAME" --profile "$PROFILE" >/dev/null 2>&1; then
  log "  exists"
else
  SPEC=$(python3 - <<PY
import json
print(json.dumps({
    "name": "$APP_NAME",
    "description": "NZTA Ontos v1.0.2 — data contract marketplace (governance-as-code)",
    "resources": [
        {"name": "postgres", "postgres": {"branch": "$BRANCH", "database": "$DATABASE",
                                          "permission": "CAN_CONNECT_AND_CREATE"}},
        {"name": "sql-warehouse", "sql_warehouse": {"id": "$WAREHOUSE_ID", "permission": "CAN_USE"}},
        {"name": "volume", "uc_securable": {"securable_full_name": "$APP_CATALOG.app_ontos.app_files",
                                            "securable_type": "VOLUME", "permission": "WRITE_VOLUME"}}],
    "user_api_scopes": ["sql", "files.files", "dashboards.genie", "catalog.connections",
                        "catalog.catalogs:read", "catalog.schemas:read", "catalog.tables:read"],
}))
PY
)
  databricks apps create --json "$SPEC" --profile "$PROFILE" >/dev/null
  log "  created"
fi

ME=$(databricks current-user me --profile "$PROFILE" -o json | python3 -c 'import json,sys; print(json.load(sys.stdin)["userName"])')
WS="/Workspace/Users/$ME/apps/$APP_NAME"
log "== Deploy from $WS"
databricks sync "$STAGE" "$WS" --full --profile "$PROFILE" >/dev/null
databricks apps deploy "$APP_NAME" --source-code-path "$WS" --profile "$PROFILE" >/dev/null

APP_URL=$(databricks apps get "$APP_NAME" --profile "$PROFILE" -o json | python3 -c 'import json,sys; print(json.load(sys.stdin)["url"])')
log "== Ontos at $APP_URL"

# Apply NZTA theme via settings API once the app is up (needs a user token; azure-cli may not work for apps).
if [ -f "$THEME_CSS" ]; then
  log "== Branding: theme CSS ready at $THEME_CSS ($(wc -c < "$THEME_CSS") bytes)"
  log "  After the app is healthy, PUT /api/settings with ui_custom_css from that file,"
  log "  ui_app_display_name='NZ Transport Agency Waka Kotahi', ui_app_short_name='NZTA',"
  log "  ui_custom_logo_url='$APP_URL/static/nzta-logo.svg'"
fi

printf '%s\n' "$APP_URL"
