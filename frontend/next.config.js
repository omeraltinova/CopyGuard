/** @type {import('next').NextConfig} */
const isDev = process.env.NODE_ENV === 'development';

const nextConfig = {
  ...(isDev ? {} : { output: 'export' }),
  images: {
    unoptimized: true,
  },
  experimental: {
    serverActions: {
      bodySizeLimit: '500mb',
    },
  },
  // /api/* requests are proxied to FastAPI via app/api/[...path]/route.ts
  // (no rewrite needed — the route handler streams with no body size limit)
};

module.exports = nextConfig;
