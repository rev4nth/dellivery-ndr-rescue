# Console and customer chat

Next.js, TypeScript and Tailwind. Pages are in `src/app`: the console under `(console)`, the customer chat under `chat/[id]`.

| Task | Command |
|---|---|
| Develop | `npm run dev` with the backend on port 8000 |
| Types and lint | `npm run typecheck`, `npm run lint` |
| Unit tests | `npm test` |
| Browser tests | `npm run build:e2e`, then `npm run test:e2e` |

The browser tests start their own backend from `../backend/.venv` with a throwaway database and a TMS in memory, on ports 3020 and 8020. They use the installed Chrome. Set `E2E_CHANNEL=` to use Playwright's own browser.

`NEXT_PUBLIC_API_URL` is the only setting. It is public and fixed at build time.
