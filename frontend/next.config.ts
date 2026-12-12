import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // "standalone" builds a minimal server folder, which keeps the Docker image small.
  output: "standalone",
  reactStrictMode: true,
  poweredByHeader: false,
};

export default nextConfig;
