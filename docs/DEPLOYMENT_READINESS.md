# Deployment readiness

**State on 25 December 2026:** the new version is on the local branch `final-polish`. It is not pushed and not deployed. Production still runs commit `7b6ec20` or earlier.

**Recommendation:** deploy before grading starts, not during it. The new version closes privacy and STOP gaps that are live today.

## What changes

| Part | Change |
|---|---|
| Database | No migration |
| Settings | None required. Optional: `LLM_BUDGET_SECONDS`, `INFRA_MONTHLY_INR` |
| Evaluation API | Same paths, fields and shapes |
| Backend and worker | New image |
| nginx | Request limit. The file passed `nginx -t` on the server |
| Frontend | New design. Vercel builds it on a push to `main` |

## Order matters

**Backend first.** The new console needs data that the old backend does not send. The old console works with the new backend.

A backend swap refuses no request, but it **ends evaluation conversations in progress**.

## Steps

1. **PC:** push the branch. Vercel only makes a preview from it.

   ```bash
   git push origin final-polish
   ```

2. **Server:** check that nobody is being evaluated, then update.

   ```bash
   sudo grep '/api/eval' /var/log/nginx/access.log | tail -5
   cd /opt/ndr-rescue
   git fetch origin final-polish && git merge --ff-only FETCH_HEAD
   docker compose build backend
   bash infra/swap-backend.sh
   docker compose up -d --no-deps worker
   ```

3. **Server:** nginx.

   ```bash
   sudo cp /etc/nginx/sites-available/ndr-rescue ~/nginx-before-limits.conf
   sudo cp infra/nginx/ndr-rescue.conf /etc/nginx/sites-available/ndr-rescue
   sudo nginx -t && sudo systemctl reload nginx
   ```

4. **PC:** release the frontend.

   ```bash
   git checkout main && git merge --ff-only final-polish && git push origin main
   ```

5. **Server:** update the fallback console: `docker compose build frontend && docker compose up -d --no-deps --wait frontend`

6. **Check:** `/health`, sign-in, one case, one customer chat, `docker compose ps`, and `sudo systemctl start ndr-monitor && journalctl -u ndr-monitor -n 3`. Then run one scenario on a throwaway sandbox account:

   ```bash
   cd backend && uv run python ../evaluation/scripts/live_eval.py --api https://35.154.117.49 --only "hinglish slot"
   ```

## Going back

| Part | How |
|---|---|
| Frontend | Vercel, Deployments, the previous one, Instant Rollback |
| Backend | `git checkout 7b6ec20`, then build and swap as in step 2. Roll the frontend back as well |
| nginx | `sudo cp ~/nginx-before-limits.conf /etc/nginx/sites-available/ndr-rescue && sudo systemctl reload nginx` |

## Open before and after

| Item | Who | Effect |
|---|---|---|
| Paid Gemini key | Owner | 97% instead of 67% right on new phrasings |
| Make the repository public | Owner | Required by the brief |
| Database near the server | Owner | About 130 ms less for every database step. Needs a new Supabase project and a planned move |
| Native check of Hindi and Tamil | Owner | Trust in the wording |
| Individual operator accounts | Before a real rollout | Reliable audit trail |
