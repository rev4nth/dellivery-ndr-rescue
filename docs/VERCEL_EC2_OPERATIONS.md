# Operating Vercel and EC2 together

| Part | Where | Updated by |
|---|---|---|
| Frontend | Vercel, <https://dellivery-ndr-rescue-pi.vercel.app> | Push to `main` |
| Backend and worker | EC2, `/opt/ndr-rescue` | Commands below |
| Database | Supabase | Alembic, only when a release needs it |

Server basics such as SSH, logs, backups and migrations are in [EC2_DEPLOYMENT.md](EC2_DEPLOYMENT.md).

## Allow a frontend address

`CORS_ORIGINS` in `/opt/ndr-rescue/.env` lists the exact origins, separated by commas, with no slash at the end:

```text
CORS_ORIGINS='https://35.154.117.49,https://dellivery-ndr-rescue-pi.vercel.app'
```

Apply it without downtime:

```bash
cd /opt/ndr-rescue
bash infra/swap-backend.sh
```

Never use `*`.

## Release

```bash
cd /opt/ndr-rescue
git pull --ff-only
docker compose build backend
bash infra/swap-backend.sh
docker compose up -d --no-deps worker
```

- **Do not do this during an evaluation.** The swap refuses no request, but it ends evaluation conversations in progress, because their TMS keys are only in memory.
- If an API change is not compatible with the current frontend, release the backend first and push the frontend afterwards. A push to `main` updates Vercel at once.
- Keep exactly one worker. Never start one on Vercel or on a developer's computer.

## Roll back

| Problem | Action |
|---|---|
| New frontend is broken | Vercel, Deployments, choose the last good one, Instant Rollback |
| New backend is broken | `git checkout <earlier commit>`, then build and swap as above. Return with `git checkout main` |
| HTTPS configuration is broken | `sudo cp ~/nginx-before-https.conf /etc/nginx/sites-available/ndr-rescue && sudo systemctl reload nginx`. This returns to plain HTTP, which the Vercel frontend cannot use |

## Troubleshooting

| Symptom | Check |
|---|---|
| Console on Vercel says the API is not reachable | Browser developer tools. A CORS message means the address is missing from `CORS_ORIGINS`. A certificate message: see [HTTPS_SETUP.md](HTTPS_SETUP.md) |
| Requests go to `localhost:8000` | `NEXT_PUBLIC_API_URL` was missing when Vercel built. Set it and redeploy |
| Asked to sign in again | Normal in a new tab. The token is per tab and per address |
| 502 from the API | `docker compose ps` and `docker compose logs --tail 50 backend` |

## Security

- Open ports: 22 from your own address, 80 and 443 from anywhere. Ports 3000 and 8000 listen on loopback only.
- The console API needs the operator token on every request. No cookies are used.
- The customer chat and evaluation endpoints are public by design. They have no rate limit yet.
