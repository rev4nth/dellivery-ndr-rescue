# EC2 deployment

How the pilot server is set up and how to run it. Commands marked **PC** run in Git Bash or PowerShell on the operator's computer. All others run on the server.

## Server

| | |
|---|---|
| Instance | Dellivery NDR Rescue Server, `i-010c70ec0b64d247a`, `t3.large`, `ap-south-1` |
| System | Ubuntu 24.04 LTS, 2 CPUs, 8 GB memory, 40 GB gp3 |
| Address | `35.154.117.49` |
| Application | `/opt/ndr-rescue`, a clone of the private GitHub repository |
| Secrets | `/opt/ndr-rescue/.env`, readable by `ubuntu` only |
| Backups | `/home/ubuntu/backups` |

Unless this address is an Elastic IP, it changes when the instance is stopped and started. A reboot keeps it.

Connect (**PC**):

```bash
ssh -i "C:\Users\gamin\Downloads\acciojob.pem" ubuntu@35.154.117.49
```

## Architecture

```text
Internet -> nginx :80 (:443 once a domain exists)
              /api/, /health -> backend  127.0.0.1:8000
              everything else -> frontend 127.0.0.1:3000
worker   -> TMS and Supabase, no port
backend  -> Supabase, Gemini, TMS
```

- nginx runs on the host. The three services run in Docker Compose under the project name `ndr-rescue`.
- The console and the API share one address, so no address is compiled into the frontend (`NEXT_PUBLIC_API_URL=/`).
- nginx waits up to 180 seconds for an API reply, because a reply is sent only after the TMS write is confirmed.

## First installation

### Docker

Installed from Docker's own apt repository, following <https://docs.docker.com/engine/install/ubuntu/>: `docker-ce`, `docker-ce-cli`, `containerd.io`, `docker-buildx-plugin`, `docker-compose-plugin`. The service starts at boot, and `ubuntu` is in the `docker` group.

### Repository

The server reads GitHub with a **read-only deploy key**, `~/.ssh/ndr_deploy`. Revoke it under Settings, Deploy keys, "EC2 ndr-rescue (read only)".

```bash
sudo install -d -o ubuntu -g ubuntu /opt/ndr-rescue
git clone git@github.com:rev4nth/dellivery-ndr-rescue.git /opt/ndr-rescue
```

### Environment

Create `/opt/ndr-rescue/.env` with mode 600. Put values in single quotes, because Compose would otherwise expand `$`.

| Variable | Value on this server |
|---|---|
| `DATABASE_URL`, `TMS_BASE_URL`, `TMS_API_KEY`, `LLM_API_KEY` | Secret, same as local |
| `APP_ENV` | `production` |
| `OPS_API_TOKEN` | Secret, created on the server |
| `CORS_ORIGINS` | The public address |
| `NEXT_PUBLIC_API_URL` | `/` |
| `EVAL_HOOKS_ENABLED` | `true` |
| `LLM_MODEL` | `gemini-3.5-flash-lite` |
| `LLM_FALLBACK_MODELS` | `gemini-3.1-flash-lite` |

The application does not use the `SUPABASE_*` keys, so they are not on the server.

Read the operator token when you need to sign in:

```bash
grep OPS_API_TOKEN /opt/ndr-rescue/.env
```

### nginx and monitoring

```bash
cd /opt/ndr-rescue
sudo cp infra/nginx/ndr-rescue.conf /etc/nginx/sites-available/ndr-rescue
sudo ln -s ../sites-available/ndr-rescue /etc/nginx/sites-enabled/ndr-rescue
sudo rm /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx

sudo cp infra/monitoring/ndr-monitor.* /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now ndr-monitor.timer
```

## Everyday commands

Run these in `/opt/ndr-rescue`.

| Task | Command |
|---|---|
| Status | `docker compose ps` |
| Start everything | `docker compose up -d --wait` |
| Stop everything | `docker compose stop` |
| Restart the worker | `docker compose restart worker` |
| Follow logs | `docker compose logs -f --tail 100 backend worker` |
| Monitoring history | `journalctl -u ndr-monitor --since today` |
| Disk used by Docker | `docker system df` |

**Do not restart or update the backend while an evaluation is running.** The TMS keys of evaluation conversations are held in memory only, so a restart ends them. Restarting only the worker is safe.

Containers restart after a crash and after a reboot. Containers you stopped by hand stay stopped until `docker compose up -d`.

## Update the application

Push the change to `main`, then:

```bash
cd /opt/ndr-rescue
git pull --ff-only
docker compose build
docker compose run --rm backend alembic current   # compare with: alembic heads
docker compose up -d --wait
docker compose ps
curl -fsS http://127.0.0.1/health
```

If `infra/nginx/` changed, copy the file again and reload nginx. Once certbot has edited the installed file, merge changes by hand instead of copying.

To go back, run `git checkout <earlier commit>`, then build and start again. Return with `git checkout main`.

## Database migrations

The database was already at `2a7c51e0b9d4`, the latest revision, when this server was set up, so nothing was run. When a later version adds a migration, back up first and then:

```bash
docker compose run --rm backend alembic upgrade head
```

Never use `alembic downgrade` here. It would drop columns that hold pilot data.

## Backup and recovery

```bash
umask 077; mkdir -p ~/backups; cd /opt/ndr-rescue
set -a; . ./.env; set +a
export DATABASE_URL="$(printf %s "$DATABASE_URL" | sed -E 's#^postgres(ql)?(\+psycopg)?://#postgresql://#')"
docker run --rm -e DATABASE_URL postgres:17-alpine \
  sh -c 'pg_dump "$DATABASE_URL" -Fc -n public' > ~/backups/ndr-$(date +%Y%m%d-%H%M).dump
unset DATABASE_URL TMS_API_KEY LLM_API_KEY OPS_API_TOKEN
```

This uses the PostgreSQL client only. No database runs on the server. Backups contain customer data, so keep them private. They are not scheduled and not copied off the server.

Restore into a **new** Supabase project with `pg_restore`, check it, and then change `DATABASE_URL`. Do not restore over the live database.

If the server is lost, start a new one from this document. The application keeps no data on it apart from `.env` and the backups.

## Security group

| Port | Source |
|---|---|
| 22 | Your own address only, as `/32` |
| 80, 443 | Anywhere |

Nothing else should be open. Ports 3000 and 8000 also listen on loopback only, so they stay private even if the group is changed by mistake.

If SSH times out, your address has probably changed. Update the rule for port 22 under EC2, Security Groups, Inbound rules, and choose "My IP".

## HTTPS

Not active: a certificate needs a domain. Until then the operator token and customer details travel unencrypted, so avoid signing in from networks you do not trust, and replace the token once HTTPS works.

1. Allocate an Elastic IP and associate it with the instance.
2. Create a DNS A record for the domain with that address.
3. In `/etc/nginx/sites-available/ndr-rescue`, change `server_name _;` to the domain and reload nginx.
4. Request the certificate:

   ```bash
   sudo apt-get install -y certbot python3-certbot-nginx
   sudo certbot --nginx -d <domain> --redirect
   sudo certbot renew --dry-run
   ```

5. Set `CORS_ORIGINS=https://<domain>` in `.env`. Replace the operator token with the output of `openssl rand -hex 32`. Run `docker compose up -d --wait`.

## Troubleshooting

| Symptom | Check |
|---|---|
| 502 from nginx | `docker compose ps`, then `docker compose logs backend` or `frontend` |
| Console says "Sign in to see the NDR feed" | Enter the operator token. It is forgotten when the tab closes |
| Console API answers 503 | `OPS_API_TOKEN` is missing from `.env` |
| `/health` shows the database as not connected | The Supabase project may be paused, or `DATABASE_URL` is wrong |
| Feed time does not advance | `docker compose logs --tail 50 worker`. Single TMS 500 errors are normal and are retried |
| Log shows `LLM ... unavailable` | Gemini is throttling the key. The agent continues on local rules. A paid key fixes it |
| Evaluation endpoints answer 404 | `EVAL_HOOKS_ENABLED` is not `true` |
| Disk is filling up | `docker image prune` removes old, unused builds |

Run only one worker for this database and TMS key. Do not run a local worker while this server is up.
