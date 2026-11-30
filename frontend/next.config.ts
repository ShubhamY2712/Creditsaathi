import type { NextConfig } from "next";

// The browser always calls /api/... on this site; Next.js forwards it to the FastAPI backend.
// Laptop: BACKEND_URL=http://localhost:8000 (default). Online copy: set BACKEND_URL in Vercel.
const backend = process.env.BACKEND_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backend}/:path*` }];
  },
};

export default nextConfig;
