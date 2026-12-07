// The WebGL globe's land texture, written once at build time.
import type { APIRoute } from 'astro';
import { landTextureSvg } from '../../lib/geo';

export const GET: APIRoute = () => new Response(landTextureSvg(), { headers: { 'content-type': 'image/svg+xml' } });
