# Cloudflare Tunnel

**Cloudflare Tunnel is not used.** The API has HTTPS through a certificate for its IP address: see [HTTPS_SETUP.md](HTTPS_SETUP.md).

## Why

- A **quick tunnel** needs no domain, but its `trycloudflare.com` name changes each time it is created. The API address is built into the Vercel frontend, so every restart would break the console. Cloudflare offers it for testing only and gives no uptime guarantee.
- A **named tunnel** has a stable name but needs a domain in a Cloudflare account. We do not have one.

## If a domain becomes available

1. In the Cloudflare dashboard, create a tunnel under Networks, Tunnels.
2. Install `cloudflared` on the server with the command the dashboard shows. It registers a system service that starts at boot. The command contains a secret token, so do not save or share it.
3. Add a published application that sends the chosen hostname to `http://127.0.0.1:8000`.
4. Check `https://<hostname>/health`.
5. Set `NEXT_PUBLIC_API_URL` in Vercel to that hostname and redeploy.
6. Ports 80 and 443 can then be closed in the security group.

Cloudflare ends a request that gets no answer for about 100 seconds. Conversation replies normally take under 15 seconds, and a TMS write gives up after 45, so this fits. Check the current limit first.
