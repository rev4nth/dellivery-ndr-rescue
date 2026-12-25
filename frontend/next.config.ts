import type { NextConfig } from "next";

const apiOrigin = () => {
  try {
    return new URL(process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").origin;
  } catch {
    return ""; // "/" means the API shares this origin
  }
};

// Next.js starts its pages with small inline scripts, so scripts need 'unsafe-inline'. The rest
// still keeps a page from loading foreign code, being framed, or sending data anywhere else.
const contentPolicy = [
  "default-src 'self'",
  "script-src 'self' 'unsafe-inline'",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data:",
  "font-src 'self'",
  `connect-src 'self' ${apiOrigin()}`.trim(),
  "object-src 'none'",
  "base-uri 'none'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

const securityHeaders = [
  { key: "Content-Security-Policy", value: contentPolicy },
  { key: "Permissions-Policy", value: "microphone=(self), camera=(), geolocation=()" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  // A chat link opens the chat, so it must not be sent to other sites.
  { key: "Referrer-Policy", value: "same-origin" },
];

const nextConfig: NextConfig = {
  // A separate folder lets a production build run beside `next dev`.
  distDir: process.env.NEXT_DIST_DIR ?? ".next",
  // Vercel packages the build itself. The standalone server is for the Docker image.
  output: process.env.VERCEL ? undefined : "standalone",
  // The development server needs eval and a socket, which the policy forbids.
  headers: async () =>
    process.env.NODE_ENV === "production" ? [{ source: "/(.*)", headers: securityHeaders }] : [],
  // Evaluators may use the address of this site as well as the address of the API.
  rewrites: async () => {
    const api = apiOrigin();
    return api ? [{ source: "/api/eval/:path*", destination: `${api}/api/eval/:path*` }] : [];
  },
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
