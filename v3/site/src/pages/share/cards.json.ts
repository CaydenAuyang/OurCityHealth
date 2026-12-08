// What tools/share.mjs draws: one card per share image (lib/share.ts).
import type { APIRoute } from 'astro';
import { shareCards } from '../../lib/share';

export const GET: APIRoute = () => new Response(JSON.stringify(shareCards()), { headers: { 'content-type': 'application/json' } });
