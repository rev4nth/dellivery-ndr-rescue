#!/usr/bin/env bash
# Host check run by ndr-monitor.timer. Reads state only; problems go to the journal.
set -u
problems=0
report() { echo "PROBLEM: $*"; problems=$((problems + 1)); }

for service in backend worker frontend; do
  id=$(docker ps -aq --filter "label=com.docker.compose.project=ndr-rescue" \
    --filter "label=com.docker.compose.service=$service" | head -n1)
  if [ -z "$id" ]; then report "$service has no container"; continue; fi
  state=$(docker inspect -f '{{.State.Status}}{{if .State.Health}} {{.State.Health.Status}}{{end}}' "$id")
  case "$state" in
    running | "running healthy" | "running starting") ;;
    *) report "$service is $state" ;;
  esac
done

curl -fsS -m 10 -o /dev/null http://127.0.0.1/health || report "health check through nginx failed"

disk=$(df --output=pcent / | tail -n1 | tr -dc 0-9)
[ "$disk" -lt 80 ] || report "disk is ${disk}% full"
memory=$(awk '/MemAvailable/ {print int($2 / 1024)}' /proc/meminfo)
[ "$memory" -gt 300 ] || report "only ${memory} MB of memory available"

[ "$problems" -eq 0 ] && echo "OK: containers running, disk ${disk}%, ${memory} MB available"
exit "$((problems > 0))"
