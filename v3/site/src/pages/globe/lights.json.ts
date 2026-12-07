// The globe's lights (every city in the baseline layer), written once at build time.
import type { APIRoute } from 'astro';
import { packLights } from '../../lib/lights';

export const GET: APIRoute = () => new Response(JSON.stringify(packLights()), { headers: { 'content-type': 'application/json' } });
