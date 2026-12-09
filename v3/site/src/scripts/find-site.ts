// The site search (pages/find/): matches the words typed against every page's title, each word
// against the start of a word in the title, accents ignored. Cities first, then questions,
// rankings, issues and the pages about the site.
import { base } from './core';
import { norm } from './find';
import { quietWords } from '../config/search';

// At most one letter added, dropped, changed or swapped.
const near = (a: string, b: string): boolean => {
  if (a === b) return true;
  if (Math.abs(a.length - b.length) > 1) return false;
  let i = 0;
  while (i < a.length && i < b.length && a[i] === b[i]) i++;
  const ra = a.slice(i + 1);
  const rb = b.slice(i + 1);
  return ra === rb || a.slice(i) === b.slice(i + 1) || a.slice(i + 1) === b.slice(i) || (a[i] === b[i + 1] && a[i + 1] === b[i] && a.slice(i + 2) === b.slice(i + 2));
};

type Row = [title: string, path: string, kind: string, country: string, also: string];
const form = document.querySelector<HTMLFormElement>('[data-find]');
const input = form?.querySelector<HTMLInputElement>('[data-find-q]');
const out = form?.querySelector<HTMLUListElement>('[data-find-results]');
const status = form?.querySelector<HTMLElement>('[data-find-status]');
const all = document.querySelector<HTMLElement>('[data-find-all]');
const ORDER: Record<string, number> = { city: 0, question: 1, ranking: 2, issue: 3, about: 4 };
const KIND: Record<string, string> = { city: 'City', question: 'Question', ranking: 'Ranking', issue: 'Issue', about: 'About the site' };

if (form && input && out && status && all) {
  form.hidden = false;
  let rows: Row[] | undefined;
  const load = (): Promise<Row[]> => (rows ? Promise.resolve(rows) : fetch(`${base()}find.json`).then((r) => r.json() as Promise<Row[]>).then((r) => (rows = r)));
  const words = (s: string) => norm(s).split(/[^\p{L}\p{N}]+/u).filter(Boolean);
  const run = async (): Promise<void> => {
    const q = words(input.value);
    if (!q.length) {
      out.replaceChildren();
      status.textContent = '';
      all.hidden = false;
      return;
    }
    const list = await load();
    // Words such as "city", "the" or "best" are dropped. If they are all that was typed, nothing is
    // guessed ("worst city" is not a page): the site offers its rankings and its index instead.
    const ask = q.filter((x) => !quietWords.includes(x));
    // A name typed as one word ("hongkong") matches two words written apart: each pair of
    // neighbouring words is also indexed joined.
    const indexed = list.map((r) => {
      const w = words(`${r[0]} ${r[3]} ${r[4] ?? ''}`);
      const t = words(`${r[0]} ${r[4] ?? ''}`);
      return { r, w: [...w, ...w.slice(1).map((y, i) => w[i] + y)], title: [...t, ...t.slice(1).map((y, i) => t[i] + y)] };
    });
    // Pages whose own name (or its other names and words) holds every word come first within
    // their kind, so "roma" lists Rome before a city that is only in Romania.
    const inTitle = (x: { title: string[] }) => (ask.every((q) => x.title.some((y) => y.startsWith(q))) ? 0 : 1);
    const order = (a: (typeof indexed)[number], b: (typeof indexed)[number]) => (ORDER[a.r[2]] ?? 9) - (ORDER[b.r[2]] ?? 9) || inTitle(a) - inTitle(b) || a.r[0].localeCompare(b.r[0]);
    let hits = ask.length ? indexed.filter(({ w }) => ask.every((x) => w.some((y) => y.startsWith(x)))) : [];
    const exact = hits.length > 0;
    // Nothing found: allow one slip in a word of four letters or more ("chigago"), against a whole
    // word only, so "best" never finds Boston and "house" never finds Houston.
    if (!hits.length && ask.length) hits = indexed.filter(({ w }) => ask.every((x) => w.some((y) => y.startsWith(x) || (x.length >= 4 && near(x, y)))));
    hits = hits.sort(order).slice(0, 40);
    all.hidden = hits.length > 0;
    out.replaceChildren(
      ...hits.map(({ r }) => {
        const li = document.createElement('li');
        const a = document.createElement('a');
        a.href = `${base()}${r[1]}`;
        const ul = document.createElement('span');
        ul.className = 'ul';
        ul.textContent = r[0];
        a.append(ul);
        const meta = document.createElement('span');
        meta.className = 'pg-list__meta';
        meta.textContent = KIND[r[2]] ?? '';
        li.append(a, meta);
        return li;
      }),
    );
    // The words these results answer, so a test (or anything else) can tell fresh results from the last query's.
    out.dataset.findFor = input.value;
    // Said aloud by a screen reader: how many were found, or that nothing was.
    // A slip that was forgiven is said, so "essex" is not taken for a place the site has.
    if (hits.length) status.textContent = `${hits.length === 40 ? 'The first 40' : hits.length} ${hits.length === 1 ? 'page' : 'pages'} found${exact ? '' : ' for a close spelling: nothing matches those letters exactly'}.`;
    else {
      // Nothing found: say so, and give the next step. Every page is listed again below.
      const rank = document.createElement('a');
      rank.href = `${base()}rankings/`;
      rank.innerHTML = '<span class="ul">every ranking</span>';
      const every = document.createElement('a');
      every.href = '#find-cities-h';
      every.innerHTML = '<span class="ul">every page, listed below</span>';
      status.replaceChildren('Nothing on the site matches that yet. Try a city’s name, or look through ', rank, ' or ', every, '.');
    }
  };
  input.addEventListener('input', () => void run());
  // Arrow keys move from the field into the results and between them.
  form.addEventListener('keydown', (e) => {
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    const links = [...out.querySelectorAll<HTMLAnchorElement>('a')];
    if (!links.length) return;
    const at = links.indexOf(document.activeElement as HTMLAnchorElement);
    e.preventDefault();
    if (e.key === 'ArrowDown') links[Math.min(links.length - 1, at + 1)].focus();
    else if (at <= 0) input.focus();
    else links[at - 1].focus();
  });
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const first = out.querySelector('a');
    if (first) first.click();
  });
  const start = new URLSearchParams(location.search).get('q');
  if (start) {
    input.value = start;
    void run();
  }
}
