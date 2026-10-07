import type { NextConfig } from "next";

const apiBaseUrl = process.env.NEXT_PUBLIC_API_BASE_URL?.trim().replace(/\/+$/, "");

const nextConfig: NextConfig = {
  turbopack: {
    root: process.cwd(),
  },
  // The browser reaches the dashboard API through this site's own /api path. Requests stay on one
  // origin, so the API does not need to list this site among its allowed origins, and every
  // response header, X-Total-Count included, is readable.
  async rewrites() {
    return apiBaseUrl ? [{ source: "/api/:path*", destination: `${apiBaseUrl}/:path*` }] : [];
  },
};

export default nextConfig;
