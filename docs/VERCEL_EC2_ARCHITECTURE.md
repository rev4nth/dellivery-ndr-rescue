# Vercel and EC2 architecture

The frontend moves to Vercel. The backend and the worker stay on EC2. No domain is needed and nothing new is paid for.

## Before

```text
Browser --HTTP--> nginx on EC2 --> frontend container
                               --> backend container --> Supabase, Gemini, TMS
                  worker container ------------------> Supabase, TMS
```

Everything was served over plain HTTP from `http://35.154.117.49`.

## After

```text
Browser --HTTPS--> Vercel: Next.js frontend (pages and scripts only)
Browser --HTTPS--> https://35.154.117.49: nginx on EC2 --> backend container --> Supabase, Gemini, TMS
                                          worker container -------------------> Supabase, TMS
```

- The browser calls the API directly. Vercel never sees customer data, the operator token or any other secret.
- The Vercel build holds one setting, `NEXT_PUBLIC_API_URL`, which is public by nature.
- The API accepts browser calls only from the origins in `CORS_ORIGINS`.
- There is one worker, on EC2. There is no worker code on Vercel.
- The console refreshes by polling. It uses no WebSockets, server-sent events or cookies.

## HTTPS without a domain

A page served over HTTPS may not call an HTTP API, so the backend needs a trusted certificate.

| Option | Stable address | Limits | Result |
|---|---|---|---|
| Let's Encrypt certificate for the IP address | Yes, as long as the IP stays | Valid about 6 days, so renewal must work | **Chosen** |
| Cloudflare quick tunnel | No, a new random name after each restart | For testing only, no uptime guarantee, 200 requests at a time | Rejected: the address is built into the frontend, so each restart would break it |
| Cloudflare named tunnel | Yes | Needs a domain in the Cloudflare account | Not possible without a domain |
| Vercel forwarding to `http://` | Yes | The link from Vercel to EC2 would be unencrypted | Rejected |

Sources: [Cloudflare quick tunnels](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/do-more-with-tunnels/trycloudflare/), [Cloudflare tunnel setup](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/get-started/create-remote-tunnel/), [Let's Encrypt IP certificates](https://letsencrypt.org/2026/01/15/6day-and-ip-general-availability).

## Migration order

1. Turn on HTTPS on EC2 while the existing HTTP console keeps working.
2. Deploy the frontend to Vercel and leave the EC2 frontend running.
3. Allow the Vercel address in `CORS_ORIGINS`.
4. Test everything through Vercel.
5. Remove the EC2 frontend container, with the owner's approval.

Steps 1 to 4 were completed on 25 Dec 2026. Each step can be undone without touching the database. See [operations](VERCEL_EC2_OPERATIONS.md).
