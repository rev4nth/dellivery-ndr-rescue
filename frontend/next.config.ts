import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // A separate folder lets a production build run beside `next dev`.
  distDir: process.env.NEXT_DIST_DIR ?? ".next",
  output: "standalone",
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
