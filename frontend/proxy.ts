// Dev-only proxy: forwards /api/* requests to FastAPI without buffering the body.
// In production (output: 'export'), this file is ignored — FastAPI serves everything.
import { NextRequest, NextResponse } from 'next/server';

const BACKEND = 'http://127.0.0.1:8000';

export async function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const target = `${BACKEND}${pathname}${search}`;

  const headers = new Headers(request.headers);
  headers.delete('host');

  const hasBody = request.method !== 'GET' && request.method !== 'HEAD';

  try {
    const upstream = await fetch(target, {
      method: request.method,
      headers,
      body: hasBody ? request.body : undefined,
      // @ts-expect-error – duplex is required for streaming request bodies
      duplex: 'half',
    });

    return new NextResponse(upstream.body, {
      status: upstream.status,
      headers: upstream.headers,
    });
  } catch {
    return NextResponse.json({ error: 'Backend ulaşılamıyor.' }, { status: 502 });
  }
}

export const config = {
  matcher: '/api/:path*',
};
