// The globe's lights as one small file, fetched after first paint.
import type { APIRoute } from 'astro';
import { loadLights } from '../../lib/lights';

export const GET: APIRoute = () => new Response(JSON.stringify(loadLights()), { headers: { 'content-type': 'application/json' } });
