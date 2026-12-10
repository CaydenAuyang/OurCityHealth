// The site search's list: every page's title and address, fetched only when someone searches.
import type { APIRoute } from 'astro';
import { allPages } from '../lib/pages';

export const GET: APIRoute = () =>
  new Response(
    JSON.stringify(
      allPages()
        .filter((p) => p.kind !== 'home')
        .map((p) => [p.title, p.path, p.kind, p.country ?? '', p.also ?? '']),
    ),
    { headers: { 'content-type': 'application/json' } },
  );
