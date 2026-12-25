import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // A separate folder lets a production build run beside `next dev`.
  distDir: process.env.NEXT_DIST_DIR ?? ".next",
  // Vercel packages the build itself. The standalone server is for the Docker image.
  output: process.env.VERCEL ? undefined : "standalone",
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
