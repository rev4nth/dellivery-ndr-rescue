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

# A running container is not enough: the worker must also be finishing its polls.
worker=$(docker ps -q --filter "label=com.docker.compose.project=ndr-rescue" \
  --filter "label=com.docker.compose.service=worker" | head -n1)
if [ -n "$worker" ] && [ -z "$(docker logs --since 15m "$worker" 2>&1 | grep -m1 -E 'poll complete|worker started')" ]; then
  report "worker has not finished a poll for 15 minutes"
fi

health=$(curl -fsS -m 10 http://127.0.0.1/health) || report "health check through nginx failed"
case "$health" in
  *'"redis":{"configured":true,"connected":false}'*) report "Redis is not reachable; processes work alone" ;;
esac

# The certificate lasts about six days and renews after about four.
echo | openssl s_client -connect 127.0.0.1:443 2>/dev/null | openssl x509 -noout -checkend 129600 >/dev/null 2>&1 ||
  report "HTTPS certificate is missing or expires within 36 hours"

disk=$(df --output=pcent / | tail -n1 | tr -dc 0-9)
[ "$disk" -lt 80 ] || report "disk is ${disk}% full"
memory=$(awk '/MemAvailable/ {print int($2 / 1024)}' /proc/meminfo)
[ "$memory" -gt 300 ] || report "only ${memory} MB of memory available"

[ "$problems" -eq 0 ] && echo "OK: containers running, disk ${disk}%, ${memory} MB available"
exit "$((problems > 0))"
