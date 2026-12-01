import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // A self-contained server bundle for a small production image (M7 Docker).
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
