# HTTPS on EC2 without a domain

The API is served at `https://35.154.117.49` with a free Let's Encrypt certificate issued for the IP address itself. Browsers, Python and curl trust it without extra settings.

## How it is set up

- Certbot comes from the official snap. Version 5.4 or later is needed for IP addresses.
- The certificate is named `ndr-rescue` and is stored in `/etc/letsencrypt/live/ndr-rescue/`.
- It lasts about six days. `snap.certbot.renew.timer` runs twice a day and renews it when it is due.
- After each renewal, `/etc/letsencrypt/renewal-hooks/deploy/reload-nginx.sh` reloads nginx.
- The host check reports a problem when fewer than 36 hours are left.
- Ports 80 and 443 must stay open. Port 80 is needed for renewal.

## Install from scratch

```bash
sudo snap install --classic certbot
sudo mkdir -p /var/www/certbot
```

nginx must already answer `/.well-known/acme-challenge/` on port 80 from `/var/www/certbot`. On a new server, start with only the port 80 block of `infra/nginx/ndr-rescue.conf`, because the 443 block needs the certificate. Then:

```bash
sudo certbot certonly --non-interactive --agree-tos --register-unsafely-without-email \
  --webroot -w /var/www/certbot --required-profile shortlived \
  --cert-name ndr-rescue --ip-address <public IP>

printf '#!/bin/sh\nnginx -t -q && systemctl reload nginx\n' | \
  sudo tee /etc/letsencrypt/renewal-hooks/deploy/reload-nginx.sh
sudo chmod 755 /etc/letsencrypt/renewal-hooks/deploy/reload-nginx.sh
```

Install the full nginx file and reload.

## Check it

```bash
sudo certbot certificates
sudo certbot renew --dry-run --no-random-sleep-on-renew
curl https://35.154.117.49/health
```

## What still works over plain HTTP

`/api/eval/...` and `/health` also answer on port 80, because an evaluator may already have that address and many clients do not follow a redirected POST. Everything else is redirected to HTTPS. Give new users the HTTPS address. To close the HTTP path later, delete those two `location` blocks from the port 80 server and reload nginx.

## If the IP address changes

Stopping and starting the instance changes the address unless it is an Elastic IP. A reboot does not. After a change:

1. Issue a certificate for the new address with the command above.
2. Change `NEXT_PUBLIC_API_URL` in Vercel and redeploy.
3. Tell evaluators the new address.
