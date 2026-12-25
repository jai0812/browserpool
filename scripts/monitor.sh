#!/usr/bin/env bash
# Start the API, Prometheus and Grafana, reachable only from this computer. Ctrl-C stops all.
set -euo pipefail
cd "$(dirname "$0")/.."
for program in prometheus grafana; do
  command -v "$program" > /dev/null || { echo "$program is not installed" >&2; exit 1; }
done
data="$PWD/artifacts/monitoring"
mkdir -p "$data"
[ -d "$data/grafana/plugins/prometheus" ] || { echo "run 'make monitor-setup' first" >&2; exit 1; }

children=()
stop() {
  trap - EXIT INT TERM
  for child in "${children[@]}"; do kill "$child" 2> /dev/null || true; done
  wait
}
trap stop EXIT
trap 'exit 0' INT TERM

.venv/bin/browserpool serve --port 8000 &
children+=($!)
prometheus --config.file=monitoring/prometheus.yml --storage.tsdb.path="$data/prometheus" \
  --storage.tsdb.retention.time=2d --web.listen-address=127.0.0.1:9090 --log.level=warn &
children+=($!)

# Viewing needs no account. No administrator is created, so there is no password to protect.
export GF_SERVER_HTTP_ADDR=127.0.0.1 GF_SERVER_HTTP_PORT=3000
export GF_AUTH_ANONYMOUS_ENABLED=true GF_AUTH_ANONYMOUS_ORG_ROLE=Viewer
export GF_AUTH_DISABLE_LOGIN_FORM=true GF_SECURITY_DISABLE_INITIAL_ADMIN_CREATION=true
export GF_ANALYTICS_REPORTING_ENABLED=false GF_ANALYTICS_CHECK_FOR_UPDATES=false
export GF_ANALYTICS_CHECK_FOR_PLUGIN_UPDATES=false GF_PLUGINS_PREINSTALL_DISABLED=true
export GF_NEWS_NEWS_FEED_ENABLED=false GF_LOG_LEVEL=error
export GF_DASHBOARDS_MIN_REFRESH_INTERVAL=1s
export GF_PATHS_DATA="$data/grafana" GF_PATHS_LOGS="$data/grafana/logs"
export GF_PATHS_PLUGINS="$data/grafana/plugins"
export GF_PATHS_PROVISIONING="$PWD/monitoring/grafana/provisioning"
export BROWSERPOOL_DASHBOARDS="$PWD/monitoring/grafana/dashboards"
home="$(dirname "$(dirname "$(realpath "$(command -v grafana)")")")/share/grafana"
grafana server --homepath "$home" &
children+=($!)

echo "Dashboard: http://127.0.0.1:3000/d/browserpool"
echo "Start a run: see 'Watch a run' in README.md"
# If any program stops, stop the others too.
while true; do
  for child in "${children[@]}"; do kill -0 "$child" 2> /dev/null || exit 1; done
  sleep 1
done
