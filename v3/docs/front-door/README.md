# Front door (Thread 3)

The page at `/`: the globe at night with cities as lights, the city search, and the headline that wipes away to show what was measured. Built from `BRIEF.md` section 6 and the signed-off `DESIGN.md` (sections 3, 7 and 8). No sound, as signed off.

## What is where

| File | What it does |
| :-- | :-- |
| `v3/site/src/pages/index.astro` | The page: layout, search form, the plain list of cities |
| `v3/site/src/components/Globe.astro` | The still globe, drawn at build time as SVG, and the city lights as links |
| `v3/site/src/components/Reveal.astro` | The headline layer and the measured layer under it |
| `v3/site/src/scripts/front.ts` | Momentum, keyboard, the dive, search, the liquid reveal |
| `v3/site/src/scripts/globe-gl.ts` | The live globe: one WebGL shader, loaded after first paint |
| `v3/site/src/lib/globe.ts` | The one projection used by the still globe, the lights and the shader |
| `v3/site/src/lib/geo.ts`, `src/pages/globe/land.svg.ts` | Land outlines (Natural Earth 1:110m, public domain, via `world-atlas`), at build time only |
| `v3/site/tests/front-door.mjs` | Browser checks: keyboard, reduced motion, WebGL off, no script (`npm run test:front`, run in CI). The page is also in the Lighthouse budgets (`lighthouserc.json`) |
| `v3/site/tests/frame-rate.mjs` | The frame-rate trace (`npm run test:frame-rate -- <label> <cpu-throttle> [trace] [summary]`) |

## How each effect degrades

| Effect | Normal | Reduced motion | Keyboard | WebGL off or no script |
| :-- | :-- | :-- | :-- | :-- |
| Globe | WebGL, fades in over the still image after first paint | Same globe, no idle spin, no momentum | The globe takes focus; arrow keys turn it (Shift for bigger steps). Tab reaches each city; a city round the back turns the globe to it | The still image, in the same position. Near-side lights are links |
| Momentum | A flick keeps turning and dies away | None | Arrow keys ease to the next position | None |
| Dive | 1.2 s: the globe turns to the city, zooms in and goes from night to day, then the city page opens on its name. Any key, click or tap skips it | A cut | Enter on a city | A plain link |
| Liquid reveal | The pointer or a finger wipes the headline away; the headline flows back after about two seconds | A static split: the measured layer sits under the headline | "Show what was measured" button; Escape puts the headline back | Static split |
| Search | Finds a city by name, long name or local name, then dives | Then cuts | Native form | Without WebGL it still works; without script the list of city links does the job |

## Decisions made here

- **The headline layer is the question, and under it is the answer.** The layer that wipes away is the headline "How is your city doing?" with its standfirst. Under it is one measured reading for the city nearest the middle of the globe (or the light being pointed at): the indicator, the stave with its three voices, and the official sentence. The sentence comes from `sentence.ts`, so it uses the same measure as the line (DESIGN.md section 6, rule 3), and every number is traced. The data has no headline text, so nothing pretends to be a real headline.
- **Lights are only the cities in `cities.json`.** A light is a city with a score page. No decorative lights, so the globe never suggests more coverage than there is. When more cities pass the gates, they light up with no change here.
- **The globe is a shader, not a 3D library.** One triangle and one fragment shader ray-cast the sphere and read land from a texture built from SVG at build time. The live globe adds about 4.5 KB of script; the whole front door is about 16 KB of script.
- **Lights are HTML on top of the globe**, positioned with the same projection as the shader. They stay sharp, focusable and identical between the still and live globe.
- **The canvas is capped at two device pixels per CSS pixel at rest, and one during the dive**, where everything moves too fast for more to show.
- **The globe stays still where the visitor has asked to save data** (`navigator.connection.saveData`).
- **Not built: the lights re-forming as three lines** (DESIGN.md section 8, "Particles once"). It was not in Thread 3's task line, and it would add a second animation on the way into a city that the dive already covers. Left for a later thread to decide.

## Frame rate

Target: 60 frames a second on an iPhone 11 class device (BRIEF.md section 6).

Measured in the cloud with headless Chromium on an iPhone 11 sized viewport (414 by 896, two device pixels per CSS pixel). The cloud machines have no GPU, so WebGL runs in software (SwiftShader). That makes these numbers a floor: a phone's GPU draws this shader far faster than a CPU does.

| Run | Idle spin | Drag | Momentum | Dive |
| :-- | :-- | :-- | :-- | :-- |
| Software WebGL (`frame-rate-swiftshader.json`) | 53.8 fps | 52.7 fps | 56.0 fps | 59.1 fps |
| Software WebGL, traced (`frame-rate-swiftshader-traced.json`, trace in `trace-iphone11-swiftshader.json.gz`) | 56.8 fps | 56.8 fps | 57.6 fps | 60.0 fps |
| Software WebGL, CPU slowed four times (`frame-rate-swiftshader-cpu4x.json`) | 38.9 fps | 33.2 fps | 32.2 fps | 43.1 fps |

Median frame time is 16.7 ms in every phase of the unthrottled runs.

Lighthouse (mobile profile, three runs) on `/`: largest paint 1.06 s, layout shift 0, accessibility 100. Total blocking time is 440 to 750 ms, from drawing the land texture and starting WebGL after load; it is not one of the budgets, but it is the first thing to move off the main thread if it matters. The trace opens in the Performance panel of Chrome's developer tools (unzip it first).

Not yet measured: a real phone GPU. A run on Cayden's Mac was tried and did not complete (the Claude app's browser does not open local addresses). The checks to run there, or on a phone, are in `tests/frame-rate.mjs`.

## Screens

`screens/` has the front door at 1440, 820 and 390 pixels wide, the wipe mid-stroke, the measured layer opened with the button, two frames of the dive, WebGL off, and the phone with script off.
