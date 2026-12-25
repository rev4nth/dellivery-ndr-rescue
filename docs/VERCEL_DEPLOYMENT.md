# Frontend on Vercel

Vercel serves the pages and scripts of the console and the customer chat. It holds no secret and never receives customer data: the browser calls the API on EC2 directly.

**Address:** <https://dellivery-ndr-rescue-pi.vercel.app>, project `dellivery-ndr-rescue`, Hobby plan.

## Project settings

| Setting | Value |
|---|---|
| Repository | `rev4nth/dellivery-ndr-rescue`, branch `main` |
| Root Directory | `frontend` |
| Framework Preset | Next.js |
| Build, output and install commands | Defaults |
| Node.js version | 22.x or later |
| Environment variable, Production only | `NEXT_PUBLIC_API_URL` = `https://35.154.117.49` |

Add no other variable. Anything named `NEXT_PUBLIC_` is readable by every visitor. The operator token is typed in by the operator and stays in that browser tab.

`frontend/vercel.json` adds security headers. `next.config.ts` leaves out the Docker-only standalone output when it runs on Vercel.

## First deployment

1. Sign in at <https://vercel.com/new> with GitHub.
2. Allow Vercel to access **only** `dellivery-ndr-rescue`, then choose Import.
3. Enter the settings above. Root Directory matters most: the build fails without it.
4. Choose Deploy and note the production address. It is not always `<project>.vercel.app`.
5. Add that address to `CORS_ORIGINS` on the server: see [operations](VERCEL_EC2_OPERATIONS.md).

## Later deployments

Each push to `main` deploys automatically. After changing `NEXT_PUBLIC_API_URL`, redeploy, because the value is fixed at build time.

Preview deployments build, but they cannot load data. They have no API address and are not in `CORS_ORIGINS`. This is deliberate: previews should not reach production customer data.

## Plan

The free Hobby plan is for [personal, non-commercial use](https://vercel.com/docs/accounts/plans/hobby). It suits a hackathon. Real use by Dellivery would need a paid plan or the EC2 frontend.
