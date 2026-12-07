// Save Google's own list of Trends areas to v3/pipeline/inputs/search/trends_geos.json.
// Runs inside `ego-browser nodejs` on Cayden's Mac, in the "och-trends" task Space:
//   { printf 'const OCH = { root: "%s" };\n' "$PWD/v3/pipeline"; cat v3/pipeline/tools/trends/fetch_geos.mjs; } | ~/.local/bin/ego-browser nodejs
// It reads the geo picker endpoint the Explore page itself uses, parses the JSON, and writes a
// flat code -> name map plus the raw response's hash. It never signs in or clicks anything.
const fs = await import("node:fs/promises");
const crypto = await import("node:crypto");
const path = await import("node:path");
const INTERIM = path.join(OCH.root, "tools/trends/local");
await fs.mkdir(INTERIM, { recursive: true });
const spaces = await listTaskSpaces();
const entry = spaces.find((s) => s.name === "och-trends");
const task = entry ? (entry.ownership === "user" ? await claimTaskSpace(entry.id) : await taskSpace(entry.id)) : await taskSpace("och-trends");
await fs.writeFile(path.join(INTERIM, "taskspace.txt"), String(task.spaceId) + "\n");
const page = (await task.pages())[0] ?? (await task.adopt((await task.tabs())[0].page));
const url = "https://trends.google.com/trends/api/explore/pickers/geo?hl=en-US&tz=0";
// Opening the endpoint as a page is aborted (Chrome treats the JSON as a download), so load the
// public Explore page and read the endpoint with that page's own fetch, as the page does.
await page.goto("https://trends.google.com/trends/explore?hl=en-US", { timeout: 60000 });
const res = await page.fetch(url, { timeout: 30000 });
if (!res.ok) throw new Error(`geo picker returned ${res.status} ${res.statusText}`);
const raw = res.body;
const json = JSON.parse(raw.slice(raw.indexOf("{")));
const geos = {};
// Region ids may come as full codes ("US-NY") or bare ("NY"); metro ids are numbers ("501").
(function walk(node, parent) {
  let code = parent;
  if (node.id) {
    const id = String(node.id);
    code = !parent || id.includes("-") ? id : parent + "-" + id;
    if (node.name) geos[code] = node.name;
  }
  for (const c of node.children || []) walk(c, code);
})(json, "");
await fs.writeFile(path.join(INTERIM, "trends_geos_raw.json"), raw);
const out = {
  source: url,
  retrieved_utc: new Date().toISOString().replace(/\.\d{3}Z$/, "Z"),
  sha256: crypto.createHash("sha256").update(raw).digest("hex"),
  count: Object.keys(geos).length,
  geos: Object.fromEntries(Object.entries(geos).sort()),
};
await fs.writeFile(path.join(OCH.root, "inputs/search/trends_geos.json"), JSON.stringify(out, null, 1) + "\n");
console.log(`saved ${out.count} areas`);
console.log("OCH_STATUS=ok");
