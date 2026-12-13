import { existsSync, readFileSync } from 'node:fs';
import { expect, test } from '@playwright/test';

// The design review of the search build (2026-12-13, art-direction/search-pages/REVIEW.md): each
// "done when" of the fixes that went in, read against the data, never against a list of cities.
const DATA = new URL('../../data/', import.meta.url);
const read = (name: string) => JSON.parse(readFileSync(new URL(name, DATA), 'utf8'));
const has = (name: string) => existsSync(new URL(name, DATA));

interface Row {
  id: string;
  name: string;
}
const CITIES: Row[] = read('cities.json').cities;
const ISSUES: { id: string; name: string; voices: string[] }[] = read('methods.json').issues;
type Kind = 'news' | 'search';
const voice = (kind: Kind, city: string) => (has(`${kind}/${city}.json`) ? read(`${kind}/${city}.json`) : undefined);
/** A voice is drawn on an issue page when its file holds the issue and the gate published it. */
const drawn = (kind: Kind, city: string, issue: string) => voice(kind, city)?.categories?.[issue]?.published === true;
const official = (city: string, issue: string) => has(`official/${city}/${issue}.json`);
const titleOf = (html: string) => (html.match(/<title>([^<]*)<\/title>/)?.[1] ?? '').split(',')[0].trim();
const text = (html: string) =>
  html
    .replace(/<(script|style)[^>]*>[\s\S]*?<\/\1>/g, ' ')
    .replace(/<[^>]+>/g, ' ')
    .replace(/&amp;/g, '&')
    .replace(/\s+/g, ' ');

// Every issue page with no official figure, in every city.
const PAGES = CITIES.flatMap((c) => ISSUES.filter((i) => !official(c.id, i.id)).map((i) => ({ c, i })));

test('an issue page is named only for the voices it draws', async ({ request }) => {
  const wrong: string[] = [];
  let checked = 0;
  for (const { c, i } of PAGES) {
    const res = await request.get(`/${c.id}/${i.id}/`);
    if (res.status() !== 200) continue;
    const title = titleOf(await res.text());
    if (title === i.name) {
      // Named for the issue alone: it should draw nothing, or it is an official page (named for its indicator).
      if (drawn('news', c.id, i.id) || drawn('search', c.id, i.id)) wrong.push(`${c.id}/${i.id}: "${title}" hides a drawn voice`);
    } else {
      const saysNews = title.includes('in the news');
      const saysSearch = / search$/.test(title);
      if (saysNews !== drawn('news', c.id, i.id) || saysSearch !== drawn('search', c.id, i.id)) wrong.push(`${c.id}/${i.id}: "${title}"`);
    }
    checked++;
  }
  expect(checked).toBeGreaterThan(100);
  expect(wrong).toEqual([]);
});

test('"followed through attention only" is said of issues with no official measure anywhere, and no other', async ({ request }) => {
  const wrong: string[] = [];
  for (const { c, i } of PAGES) {
    for (const path of [`/${c.id}/${i.id}/`]) {
      const res = await request.get(path);
      if (res.status() !== 200) continue;
      if (text(await res.text()).includes('followed through attention only') && i.voices.includes('official')) wrong.push(path);
    }
  }
  for (const c of CITIES) {
    const res = await request.get(`/${c.id}/`);
    const t = text(await res.text());
    // On a city page the sentence sits beside the issue it is about; none but governance may carry it.
    for (const i of ISSUES.filter((x) => x.voices.includes('official'))) {
      const at = t.indexOf(`${i.name} No official measure. This issue is followed through attention only.`);
      if (at >= 0) wrong.push(`/${c.id}/ ${i.id}`);
    }
  }
  expect(wrong).toEqual([]);
});

test('an issue page with nothing to draw in a city with official figures is the plain page', async ({ page }) => {
  const plain = PAGES.find(({ c, i }) => hasOfficialAnywhere(c.id) && i.voices.includes('official') && voice('search', c.id)?.categories?.[i.id] && !drawn('search', c.id, i.id) && !drawn('news', c.id, i.id));
  expect(plain, 'a city with official figures and a hidden search set').toBeTruthy();
  const { c, i } = plain!;
  await page.goto(`/${c.id}/${i.id}/`);
  await expect(page).toHaveTitle(new RegExp(`^${i.name}, `));
  await expect(page.locator('.ihead__says')).toContainText(`No official figures for`);
  await expect(page.locator('#att-h')).toHaveCount(0);
});
function hasOfficialAnywhere(city: string) {
  return ISSUES.some((i) => official(city, i.id));
}

test('no page says too few people searched: the hidden sets state the rule that hid them', async ({ request }) => {
  const sparse = CITIES.filter((c) => {
    const s = voice('search', c.id);
    return s && Object.values(s.categories as Record<string, { sparse: boolean }>).some((x) => x.sparse);
  });
  expect(sparse.length).toBeGreaterThan(0);
  for (const c of sparse.slice(0, 12)) {
    const t = text(await (await request.get(`/${c.id}/`)).text());
    expect(t, c.id).not.toContain('too few people searched');
    expect(t, c.id).not.toContain('Too few searches');
  }
  const s = voice('search', sparse[0].id);
  const hidden = Object.entries(s.categories as Record<string, { sparse: boolean }>).find(([, x]) => x.sparse)![0];
  const t = text(await (await request.get(`/${sparse[0].id}/${hidden}/`)).text());
  expect(t).toContain('read zero in more than one month in ten over the whole Google Trends record');
});

test('the Status page dates searches by their newest download', async ({ page }) => {
  const newest = CITIES.filter((c) => has(`search/${c.id}.json`))
    .map((c) => read(`search/${c.id}.json`).method.retrieved_between[1] as string)
    .sort()
    .at(-1)!;
  expect(read('status.json').refresh.voices.search.last_updated).toBe(newest);
  await page.goto('/status/');
  const [y, m, d] = newest.split('-').map(Number);
  const words = new Date(Date.UTC(y, m - 1, d)).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
  await expect(page.locator('tr', { hasText: 'Searches' }).first()).toContainText(words);
});

test('a search card names where the searches come from, not outlets', async ({ request }) => {
  const lone = PAGES.filter(({ c, i }) => drawn('search', c.id, i.id) && !drawn('news', c.id, i.id)).slice(0, 20);
  expect(lone.length).toBeGreaterThan(0);
  for (const { c, i } of lone) {
    const t = text(await (await request.get(`/${c.id}/${i.id}/`)).text());
    expect(t, `${c.id}/${i.id}`).toContain('Where the searches come from');
    expect(t, `${c.id}/${i.id}`).not.toContain('The outlets counted');
  }
});

test('the alignment page gives its key first and lists every city it holds, each a jump to its table', async ({ page }) => {
  await page.goto('/alignment/');
  const links = page.locator('nav.al-jump a');
  const n = await links.count();
  expect(n).toBeGreaterThan(3);
  const sections = await page.locator('section[id]').evaluateAll((els) => els.map((e) => e.id).filter((id) => !id.endsWith('-h')));
  const hrefs = await links.evaluateAll((els) => els.map((e) => (e as HTMLAnchorElement).hash.slice(1)));
  for (const h of hrefs) expect(sections, h).toContain(h);
  const keyTop = await page.locator('#key-h').evaluate((e) => e.getBoundingClientRect().top + window.scrollY);
  const firstCity = await page.locator(`#${hrefs[0]}`).evaluate((e) => e.getBoundingClientRect().top + window.scrollY);
  expect(keyTop).toBeLessThan(firstCity);
});
