// The site search (pages/find/): matches the words typed against every page's title, each word
// against the start of a word in the title, accents ignored. Cities first, then questions,
// rankings, issues and the pages about the site.
import { base } from './core';
import { norm } from './find';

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
    const hits = list
      .map((r) => ({ r, w: words(`${r[0]} ${r[3]} ${r[4] ?? ''}`) }))
      .filter(({ w }) => q.every((x) => w.some((y) => y.startsWith(x))))
      .sort((a, b) => (ORDER[a.r[2]] ?? 9) - (ORDER[b.r[2]] ?? 9) || a.r[0].localeCompare(b.r[0]))
      .slice(0, 40);
    all.hidden = true;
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
    // Said aloud by a screen reader: how many were found, or that nothing was.
    status.textContent = hits.length ? `${hits.length === 40 ? 'The first 40' : hits.length} ${hits.length === 1 ? 'page' : 'pages'} found.` : 'Nothing on the site matches that yet.';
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
