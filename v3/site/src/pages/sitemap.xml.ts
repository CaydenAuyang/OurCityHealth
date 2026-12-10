// The sitemap, for search engines: every page, with the date the data was last updated.
import type { APIRoute } from 'astro';
import { loadManifest } from '../lib/data';
import { allPages } from '../lib/pages';

export const GET: APIRoute = ({ site }) => {
  const root = new URL(import.meta.env.BASE_URL.replace(/^\//, ''), site ?? 'http://localhost/');
  const lastmod = loadManifest().asOf?.text;
  const urls = allPages()
    .map((p) => `<url><loc>${new URL(p.path, root).href}</loc>${lastmod ? `<lastmod>${lastmod}</lastmod>` : ''}</url>`)
    .join('\n');
  return new Response(`<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls}\n</urlset>\n`, {
    headers: { 'content-type': 'application/xml' },
  });
};
