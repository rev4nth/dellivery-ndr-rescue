#!/usr/bin/env bash
# Recreate the backend container without refusing a single request, for example after changing
# .env or building a new image. A temporary copy serves traffic while the real one is replaced.
# With REDIS_URL set, evaluation conversations continue: their sealed TMS keys are in Redis.
# Without it they end, because the keys live only in the old process.
set -euo pipefail
cd "$(dirname "$0")/.."
site=/etc/nginx/sites-available/ndr-rescue
temp=ndr-rescue-backend-temp

point_nginx_at() {
  sudo sed -i -E "s/server 127\.0\.0\.1:800[01];/server 127.0.0.1:$1;/" "$site"
  sudo nginx -t -q && sudo systemctl reload nginx
}
wait_healthy() {
  for _ in $(seq 40); do
    curl -fsS -m 5 -o /dev/null "http://127.0.0.1:$1/health" 2>/dev/null && return 0
    sleep 1
  done
  echo "The backend on port $1 did not become healthy" >&2
  return 1
}

docker rm -f "$temp" >/dev/null 2>&1 || true
docker compose run -d --no-deps --name "$temp" -p 127.0.0.1:8001:8000 backend >/dev/null
if ! wait_healthy 8001; then
  docker logs --tail 20 "$temp"
  docker rm -f "$temp" >/dev/null
  echo "Nothing was changed. The old backend is still serving." >&2
  exit 1
fi

point_nginx_at 8001
docker compose up -d --no-deps --force-recreate --timeout 60 backend
# If this fails, the temporary backend keeps serving until the problem is fixed.
wait_healthy 8000
point_nginx_at 8000
sleep 15
docker stop --timeout 60 "$temp" >/dev/null
docker rm "$temp" >/dev/null
echo "Backend replaced"
