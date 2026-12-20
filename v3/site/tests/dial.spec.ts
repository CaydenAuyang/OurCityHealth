import { expect, test, type Page } from '@playwright/test';
import { DRAG, PACIFIC, RATE, angle, asleep, chosen, end, gear, kept, movedAfter, now, open, read, settledEnd, still, trailSince, turnedSince, turning, type Sample, type Step, type Watch } from './earth';

// The front door's speed dial and what comes with it (Cayden, 15 December 2026). Beside the
// instruction a dial of three steps sets how fast the Earth turns: Still, Slow, Fast. Slow is the
// turn as it was, one turn in five minutes. Fast is one turn in forty-five seconds, and only the
// visitor picks it. At Fast the picture is a long exposure: every light is drawn out into a line
// along the way it travels, its length scaling with the speed, and there is none at Slow or at
// rest. While the lines show, the three lines and the city's label step aside. On the limb the
// cities are carried towards there is first light, faint at Slow and stronger at Fast, and behind
// the Earth a few stars that drift a little with the turn. Nothing is stored and nothing fetched.
//
// How the turn and the long exposure are read from the picture is in tests/earth.ts.
// Run `npm run build` first.

/** Degrees a second at Fast: one turn in forty-five seconds. */
const FAST = 360 / 45;
/** Seconds the shutter is open (EXPOSURE in scripts/front.ts): a light is drawn out as far as the
    Earth turns in that time, less what it turns at Slow. */
const EXPOSURE = 0.45;
const NAMES: Record<Step, string> = { still: 'Still', slow: 'Slow', fast: 'Fast' };
const step = (page: Page, s: Step) => page.locator(`[data-earth-dial] [data-speed="${s}"]`);
const between = (w: Watch, a: number, b: number): Sample[] => w.s.filter((x) => x.t > a && x.t <= b);
/** When the dial last came to a step, by the page's clock. */
const cameTo = async (page: Page, s: Step): Promise<number> => {
  const hit = (await read(page)).dial.filter((d) => d.to === s).pop();
  expect(hit, `the dial came to ${s}`).toBeTruthy();
  return hit!.t;
};
/** Waits until the page's clock has passed a time. */
const until = (page: Page, t: number): Promise<void> => expect.poll(() => now(page), { timeout: 60000 }).toBeGreaterThan(t);
/** The share of a speed the Earth kept over a stretch of its own clock (1 is exactly that speed). */
const keptOver = async (page: Page, a: number, b: number, rate: number): Promise<number> => {
  await until(page, b + 200);
  return kept(between(await read(page), a, b), rate);
};
/** Chooses a step with the pointer: a mouse on a desktop, a finger on a phone. */
const press = async (page: Page, s: Step, phone: boolean): Promise<void> => {
  if (phone) await step(page, s).tap();
  else await step(page, s).click();
  await expect(step(page, s)).toHaveAttribute('aria-checked', 'true');
};
const lines = (page: Page): Promise<{ ties: number; tag: number; on: boolean; trailing: boolean }> =>
  page.locator('[data-earth]').evaluate((el) => ({
    ties: Number(getComputedStyle(el.querySelector('[data-earth-ties]')!).opacity),
    tag: Number(getComputedStyle(el.querySelector('[data-earth-tag]')!).opacity),
    on: el.querySelector('[data-earth-tag]')!.classList.contains('is-on'),
    trailing: el.classList.contains('is-trailing'),
  }));

test.describe('/ the speed dial', () => {
  test.use({ timezoneId: 'America/New_York' });

  test('it is a group of three steps with a spoken name, Slow is the one chosen as the page opens, and the keyboard has one stop on it', async ({ page }, info) => {
    // Some twenty looks, a wait for the turn to begin and three seconds of it, then two keys: on
    // GitHub's slowest machine, once, the usual half minute ran out at the second key (20 December
    // 2026). Nothing here is timed, so the test has two minutes.
    test.setTimeout(120000);
    await open(page);
    const dial = page.getByRole('radiogroup', { name: 'How fast the Earth turns' });
    await expect(dial).toBeVisible();
    // Three steps, each spoken by its own word, one of them chosen.
    for (const s of ['still', 'slow', 'fast'] as Step[]) {
      const radio = dial.getByRole('radio', { name: NAMES[s], exact: true });
      await expect(radio).toBeVisible();
      await expect(radio).toHaveAttribute('aria-checked', String(s === 'slow'));
      await expect(radio).toHaveAttribute('tabindex', s === 'slow' ? '0' : '-1');
      // A finger's size: at least 44 pixels each way, and no step under another.
      const box = (await radio.boundingBox())!;
      expect(box.width, `${s}: width of its target`).toBeGreaterThanOrEqual(44);
      expect(box.height, `${s}: height of its target`).toBeGreaterThanOrEqual(44);
    }
    const boxes = await dial.getByRole('radio').evaluateAll((els) => els.map((el) => el.getBoundingClientRect()).map((r) => [r.left, r.right]));
    expect(boxes[0][1], 'Still ends before Slow begins').toBeLessThanOrEqual(boxes[1][0] + 0.5);
    expect(boxes[1][1], 'Slow ends before Fast begins').toBeLessThanOrEqual(boxes[2][0] + 0.5);
    // The page never picks Fast: left alone, it is still at Slow well after the turn has begun.
    await turning(page);
    await page.waitForTimeout(3000);
    expect(await chosen(page)).toBe('slow');
    expect((await trailSince(page, 0)).most, 'the longest any light was drawn out with the page left alone').toBe(0);
    if (info.project.name !== 'desktop') return;
    // One stop for the Tab key: from the search field to the step chosen, then on to the globe.
    await page.locator('#earth-find').focus();
    await page.keyboard.press('Tab');
    await expect(step(page, 'slow')).toBeFocused();
    await page.keyboard.press('Tab');
    await expect(page.locator('.earth__globe')).toBeFocused();
  });

  for (const by of ['pointer', 'key'] as const) {
    test(`each step chosen by ${by}: Fast is one turn in forty-five seconds, Slow one in five minutes, Still stops it for good, and it sets off again without the wait`, async ({ page }, info) => {
      test.setTimeout(180000);
      const phone = info.project.name === 'phone';
      await open(page);
      await turning(page);
      const asked: string[] = [];
      page.on('request', (r) => asked.push(r.url()));
      const choose = (s: Step): Promise<void> => (by === 'pointer' ? press(page, s, phone) : gear(page, s));
      // Fast. (A mouse on its way to the dial stops the Earth like any mouse that moves, and the
      // turn eases in again from rest over three seconds; a finger and a key do not stop it.)
      await choose('fast');
      let t = await cameTo(page, 'fast');
      expect((await movedAfter(page, t)) ?? 9999, 'milliseconds before it was turning after Fast was chosen').toBeLessThan(3000);
      let share = await keptOver(page, t + 3600, t + 6100, FAST);
      expect(share, 'share of one turn in forty-five seconds kept at Fast').toBeGreaterThanOrEqual(0.9);
      expect(share, 'share of one turn in forty-five seconds kept at Fast').toBeLessThanOrEqual(1.08);
      // Slow again.
      await choose('slow');
      t = await cameTo(page, 'slow');
      share = await keptOver(page, t + 3600, t + 6100, RATE);
      expect(share, 'share of one turn in five minutes kept at Slow').toBeGreaterThanOrEqual(0.9);
      expect(share, 'share of one turn in five minutes kept at Slow').toBeLessThanOrEqual(1.08);
      // Still: it comes to rest within about a second and stays there, well past the six seconds
      // any other stop lasts, and the page asks for nothing.
      await choose('still');
      t = await cameTo(page, 'still');
      await until(page, t + 1500);
      await still(page, 8000, 'at Still');
      await asleep(page);
      const a = await read(page);
      await page.waitForTimeout(1500);
      const b = await read(page);
      expect(b.frames - a.frames, 'frames asked for at Still').toBeLessThanOrEqual(1);
      expect(b.draws - a.draws, 'draws at Still').toBe(0);
      // Asked to turn again, it sets off without the six seconds.
      await choose('slow');
      t = await cameTo(page, 'slow');
      await expect.poll(() => movedAfter(page, t), { timeout: 15000 }).not.toBeNull();
      expect((await movedAfter(page, t))!, 'milliseconds before it moved after Still').toBeLessThan(3000);
      // The step lasts for the visit and is kept nowhere; choosing one fetches nothing.
      expect(asked, 'requests made while the dial was used').toEqual([]);
      expect(await page.evaluate(() => [localStorage.length, sessionStorage.length, document.cookie])).toEqual([0, 0, '']);
    });
  }

  test('the arrow keys go from step to step and stop at the ends, Home and End go to the ends, and Space and Enter choose the step in focus', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'the keyboard path is a desktop’s');
    // Eleven keys and up to four looks after each, and the keys take the Earth to Fast, where a
    // slow machine can take a second to answer one look: on GitHub's, once, the usual half minute
    // ran out at the last look (20 December 2026). Nothing here is timed, so the test has two minutes.
    test.setTimeout(120000);
    await open(page);
    await step(page, 'slow').focus();
    const after = async (key: string, s: Step): Promise<void> => {
      await page.keyboard.press(key);
      await expect(step(page, s), `after ${key}`).toHaveAttribute('aria-checked', 'true');
      await expect(step(page, s), `after ${key}`).toBeFocused();
      // One step chosen, one stop for the Tab key.
      expect(await page.locator('[data-earth-dial] [aria-checked="true"]').count()).toBe(1);
      expect(await page.locator('[data-earth-dial] [tabindex="0"]').count()).toBe(1);
    };
    await after('ArrowRight', 'fast');
    await after('ArrowRight', 'fast');
    await after('ArrowLeft', 'slow');
    await after('ArrowLeft', 'still');
    await after('ArrowLeft', 'still');
    await after('ArrowDown', 'slow');
    await after('ArrowUp', 'still');
    await after('End', 'fast');
    await after('Home', 'still');
    // A step that has focus without being chosen (a screen reader's own cursor can leave it there) is chosen by Space or Enter.
    await step(page, 'fast').focus();
    await page.keyboard.press('Space');
    await expect(step(page, 'fast')).toHaveAttribute('aria-checked', 'true');
    await step(page, 'slow').focus();
    await page.keyboard.press('Enter');
    await expect(step(page, 'slow')).toHaveAttribute('aria-checked', 'true');
  });

  test('focus from the keyboard shows as a ring in the caret’s colour around the step, and the step chosen is told apart by more than colour', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'the keyboard path is a desktop’s');
    await open(page, { turn: 0 });
    await page.locator('#earth-find').focus();
    await page.keyboard.press('Tab');
    const look = (s: Step) =>
      step(page, s).evaluate((el) => {
        const ring = getComputedStyle(el, '::after');
        const dot = getComputedStyle(el, '::before');
        const own = getComputedStyle(el);
        return { ring: ring.content !== 'none' && ring.borderTopStyle === 'solid' ? `${ring.borderTopWidth} ${ring.borderTopColor}` : '', dot: dot.content !== 'none' && parseFloat(dot.width) > 3, line: own.textDecorationLine };
      });
    const sodium = await page.evaluate(() => {
      const probe = document.createElement('i');
      probe.style.color = 'var(--sodium)';
      document.querySelector('[data-earth]')!.append(probe);
      const c = getComputedStyle(probe).color;
      probe.remove();
      return c;
    });
    expect(await look('slow'), 'Slow, chosen and in focus').toEqual({ ring: `2px ${sodium}`, dot: true, line: 'none' });
    expect(await look('fast'), 'Fast, neither').toEqual({ ring: '', dot: false, line: 'underline' });
    await page.keyboard.press('ArrowRight');
    expect(await look('fast'), 'Fast, chosen and in focus').toEqual({ ring: `2px ${sodium}`, dot: true, line: 'none' });
    expect(await look('slow'), 'Slow, neither').toEqual({ ring: '', dot: false, line: 'underline' });
  });

  test('between Slow and Fast the Earth takes about a second to change its speed and never stops: a key on the dial is not a key anywhere else', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'the keyboard path is a desktop’s');
    test.setTimeout(240000);
    // The change takes a second, so it can only be read on a machine that draws several times in
    // that second, and at Fast every light is a line, which is the most this page asks a machine to
    // draw. GitHub's slowest machines drew three times in the 2.8 seconds around the first change,
    // in two runs of six (20 December 2026), with another test at Fast beside this one. So the
    // window is a small one for a mouse (half the picture to draw, the same speeds and the same
    // second), and the two changes are made up to four times. Every time, every draw there was
    // must have moved the Earth on, and by no jump. The speeds are read from the first time the
    // machine drew enough to read them by: more than three draws around each change, the second
    // of the change seen from its first third to its last, and two draws or more in the stretch
    // after it.
    await page.setViewportSize({ width: 880, height: 560 });
    await open(page);
    await turning(page);
    // Up to its own speed first.
    await page.waitForTimeout(3500);
    const seen = (w: Watch, t: number): boolean => {
      const sec = between(w, t, t + 1000);
      return between(w, t - 400, t + 2400).length > 3 && sec.length > 1 && sec[0].t < t + 350 && sec[sec.length - 1].t > t + 650 && between(w, t + 1300, t + 2500).length > 1;
    };
    let [up, down] = [0, 0];
    let w = await read(page);
    for (let go = 0; go < 4; go++) {
      await gear(page, 'fast');
      up = await cameTo(page, 'fast');
      await until(page, up + 2600);
      await gear(page, 'slow');
      down = await cameTo(page, 'slow');
      await until(page, down + 2600);
      w = await read(page);
      // Never stopped: every draw from just before the change to well after it moved the Earth on.
      for (const [name, t] of [['Slow to Fast', up], ['Fast to Slow', down]] as const) {
        const run = between(w, t - 400, t + 2400);
        for (let i = 1; i < run.length; i++) expect(angle(run[i - 1].m, run[i].m), `${name}: degrees between two draws`).toBeGreaterThan(0);
        // And no draw jumped: none by more than Fast allows for its share of the time.
        for (let i = 1; i < run.length; i++) expect(angle(run[i - 1].m, run[i].m), `${name}: degrees between two draws`).toBeLessThanOrEqual(((FAST * Math.min(500, run[i].t - run[i - 1].t + 30)) / 1000) * 1.1);
      }
      if (seen(w, up) && seen(w, down)) break;
    }
    for (const [name, t] of [['Slow to Fast', up], ['Fast to Slow', down]] as const)
      expect(seen(w, t), `${name}: the machine drew enough around the change to read it by, in one of four goes (${between(w, t - 400, t + 2400).length} draws the last time)`).toBe(true);
    const mean = (a: number, b: number): number => {
      const s = between(w, a, b);
      return s.length > 1 ? angle(s[0].m, s[s.length - 1].m) / ((s[s.length - 1].t - s[0].t) / 1000) : NaN;
    };
    // Eased: over the second of the change the Earth goes at neither speed but between them, and after it at the new one.
    expect(mean(up, up + 1000), 'degrees a second over the second after Fast was chosen').toBeGreaterThan(RATE * 1.6);
    expect(mean(up, up + 1000), 'degrees a second over the second after Fast was chosen').toBeLessThan(FAST * 0.82);
    expect(kept(between(w, up + 1300, up + 2500), FAST), 'share of Fast kept once the second is over').toBeGreaterThan(0.9);
    expect(mean(down, down + 1000), 'degrees a second over the second after Slow was chosen').toBeGreaterThan(RATE * 1.6);
    expect(mean(down, down + 1000), 'degrees a second over the second after Slow was chosen').toBeLessThan(FAST * 0.82);
    expect(kept(between(w, down + 1300, down + 2500), RATE), 'share of Slow kept once the second is over').toBeLessThan(1.1);
  });

  // Found by the design review (15 December 2026). A press and a key on the dial held nothing, but a
  // mouse moving across it did, as a mouse moving anywhere does: so with a mouse the Earth was always
  // stopped dead on the way from one step to the next, and the second's ease between two speeds was
  // seen by a finger and by the keyboard only. And the drop, which closes over the search field,
  // stayed open under a mouse on the dial: a lit round behind the three words for as long as the
  // mouse rested there, which at Fast is the whole time the lights are lines.
  test('a mouse on the dial holds nothing and has no drop: from Fast to Slow by mouse the Earth eases over about a second and never stops', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'a mouse is a desktop’s');
    test.setTimeout(150000);
    await open(page);
    await turning(page);
    // The mouse comes to the dial from the Earth (which stops the Earth, as a moved mouse does) and chooses Fast.
    const vp = page.viewportSize()!;
    await page.mouse.move(vp.width * 0.6, vp.height * 0.4);
    await page.mouse.move(vp.width * 0.6 + 8, vp.height * 0.4 + 8, { steps: 2 });
    await expect.poll(async () => Math.max(0, ...(await read(page)).lift.slice(-3).map((x) => x.v)), { message: 'the drop, open under a mouse on the Earth', timeout: 20000 }).toBeGreaterThan(0.5);
    const mid = async (s: Step): Promise<[number, number]> => {
      const b = (await step(page, s).boundingBox())!;
      return [b.x + b.width / 2, b.y + b.height / 2];
    };
    const fast = await mid('fast');
    await page.mouse.move(fast[0], fast[1], { steps: 6 });
    await page.mouse.down();
    await page.mouse.up();
    await expect(step(page, 'fast')).toHaveAttribute('aria-checked', 'true');
    const up = await cameTo(page, 'fast');
    // Asked to turn, it sets off from rest with no wait and is at Fast three seconds on.
    expect(await keptOver(page, up + 3600, up + 5200, FAST), 'share of Fast kept with the mouse lying on the dial').toBeGreaterThan(0.9);
    // The drop has closed over the dial, as it does over the search field.
    const lying = (await read(page)).lift.filter((x) => x.t > up + 3600);
    expect(lying.length, 'draws with the mouse lying on the dial').toBeGreaterThan(3);
    expect(Math.max(...lying.map((x) => x.v)), 'the drop under a mouse lying on the dial').toBeLessThan(0.02);
    // Along the dial to Slow, in small moves as a hand makes them, and a press there.
    const from = await now(page);
    const slow = await mid('slow');
    await page.mouse.move(slow[0], slow[1], { steps: 10 });
    await page.mouse.down();
    await page.mouse.up();
    await expect(step(page, 'slow')).toHaveAttribute('aria-checked', 'true');
    const down = await cameTo(page, 'slow');
    await until(page, down + 2600);
    const w = await read(page);
    // Never stopped: every draw from before the mouse set off along the dial to well after the press moved the Earth on.
    const run = between(w, from - 300, down + 2400);
    expect(run.length, 'draws around the change').toBeGreaterThan(3);
    for (let i = 1; i < run.length; i++) expect(angle(run[i - 1].m, run[i].m), 'degrees between two draws as the mouse crossed the dial and chose Slow').toBeGreaterThan(0);
    // Eased: over the second after the press the Earth goes at neither speed, and after it at Slow.
    const sec = between(w, down, down + 1000);
    const mean = angle(sec[0].m, sec[sec.length - 1].m) / ((sec[sec.length - 1].t - sec[0].t) / 1000);
    expect(mean, 'degrees a second over the second after Slow was chosen').toBeGreaterThan(RATE * 1.6);
    expect(mean, 'degrees a second over the second after Slow was chosen').toBeLessThan(FAST * 0.82);
    expect(kept(between(w, down + 1300, down + 2500), RATE), 'share of Slow kept once the second is over').toBeGreaterThan(0.9);
    expect(kept(between(w, down + 1300, down + 2500), RATE), 'share of Slow kept once the second is over').toBeLessThan(1.1);
    // Off the dial the mouse is a mouse on the Earth again: its move stops the turn, and the drop opens.
    await page.mouse.move(vp.width * 0.6, vp.height * 0.4, { steps: 6 });
    const off = (await read(page)).move;
    await page.waitForTimeout(300);
    await still(page, 1000, 'after the mouse left the dial for the Earth');
    await expect.poll(async () => Math.max(0, ...(await read(page)).lift.filter((x) => x.t > off).map((x) => x.v)), { message: 'the drop, open again on the Earth', timeout: 20000 }).toBeGreaterThan(0.5);
  });

  test('at Fast the Earth gives way as it does at Slow: a key stops it at once and it comes back, to Fast, about six seconds later', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'the keyboard path is a desktop’s');
    test.setTimeout(120000);
    await open(page);
    await turning(page);
    await gear(page, 'fast');
    const t = await cameTo(page, 'fast');
    await until(page, t + 2000);
    // A key that is not the dial's: focus leaves the dial first, to nothing in particular.
    await page.evaluate(() => (document.activeElement as HTMLElement).blur());
    await page.keyboard.press('x');
    // The six seconds run from the key, by the page's own note of it. Asked of the page after the
    // key, the time comes late on a machine at Fast that is slow to answer, and the wait comes out
    // short by as much: 5.14 s on GitHub's, once, against a least of 5.3 (20 December 2026).
    const pressed = (await read(page)).key;
    expect(pressed, 'the page heard the key').toBeGreaterThan(t);
    // Stopped at once. The first draw after the key may still show the frame that was in hand when
    // the key came (the page draws only what has changed by a thousandth of a degree, so a smaller
    // step waits for the next draw): on a machine that draws about once a second at Fast that draw
    // can come later than any fixed wait. So nothing is waited out: from the first draw after the
    // key no draw may move the Earth at all, and that first one by no more than a frame's turn.
    await until(page, pressed + 3800);
    const from = async (): Promise<{ last?: Sample; held: Sample[] }> => {
      const s = (await read(page)).s;
      return { last: s.filter((x) => x.t <= pressed).pop(), held: s.filter((x) => x.t > pressed) };
    };
    const { last, held } = await from();
    const rest = held[0] ?? last;
    expect(rest, 'a draw to go by').toBeTruthy();
    if (last && held[0]) expect(angle(last.m, held[0].m), 'degrees between the last draw before the key and the first after it').toBeLessThanOrEqual(FAST * 0.5 * 1.1);
    for (const x of held.filter((x) => x.t <= pressed + 3800)) expect(angle(rest!.m, x.m), 'after a key at Fast: degrees turned after the first draw that followed the key').toBe(0);
    // And it comes back about six seconds after the key, timed from the key to the first draw that moves it again.
    const again = async (): Promise<number | null> => (await from()).held.find((x) => angle(rest!.m, x.m) > 0.002)?.t ?? null;
    await expect.poll(again, { message: 'the turn comes back', timeout: 20000 }).not.toBeNull();
    const after = (await again())! - pressed;
    expect(after, 'milliseconds before it moved again').toBeGreaterThanOrEqual(5300);
    expect(after, 'milliseconds before it moved again').toBeLessThanOrEqual(9500);
    expect(await chosen(page)).toBe('fast');
    const share = await keptOver(page, pressed + after + 3600, pressed + after + 5600, FAST);
    expect(share, 'share of Fast kept once it is back').toBeGreaterThan(0.9);
  });

  // At Fast an ocean comes round every few seconds, and the instruction then names the nearest city
  // with a page. On a phone 320 px wide that sentence took a second line for 42 of the 139 names,
  // and for two of them at 360 px, so the words under it jumped a line each time. A small phone
  // now has shorter words for it. Browsers do not set a line to the same width (Chrome 153, which
  // GitHub runs, sets this one 3% wider than Chrome 158), so one line is not enough to ask: the
  // longest name must leave 3% of its line to spare, at every width a phone has, and so must the
  // instruction a finger has otherwise.
  test('on a phone of any width the instruction keeps to one line with room to spare, also for a view with no page, whichever city it names', async ({ page }, info) => {
    test.skip(info.project.name !== 'phone', 'the short wordings are a phone’s');
    test.setTimeout(180000);
    await open(page, { turn: 0 });
    const names = await page.evaluate(async () => ((await (await fetch('/globe/lights.json')).json()) as { pages: { name: string }[] }).pages.map((p) => p.name));
    expect(names.length, 'cities with a page').toBeGreaterThan(100);
    const [seen, said] = [new Set<string>(), new Set<string>()];
    for (let w = 320; w <= 430; w++) {
      await page.setViewportSize({ width: w, height: 740 });
      // In one breath, so no frame of the page's own takes the class away between two names.
      const got = await page.evaluate((all) => {
        const host = document.querySelector('[data-earth]')!;
        const hint = document.querySelector<HTMLElement>('[data-earth-hint]')!;
        const none = hint.querySelector<HTMLElement>('.earth__hint-none')!;
        const button = document.querySelector('[data-earth-nearest]')!;
        const [was, kept] = [host.classList.contains('is-empty'), button.textContent];
        host.classList.remove('is-empty');
        const plain = hint.getBoundingClientRect().height;
        // The instruction a finger has otherwise, measured the same way.
        const usual = Array.from(hint.querySelectorAll<HTMLElement>(':scope > span')).find((el) => getComputedStyle(el).display !== 'none')!;
        usual.style.whiteSpace = 'nowrap';
        const [said, long] = [usual.innerText, usual.getBoundingClientRect().width];
        usual.style.whiteSpace = '';
        host.classList.add('is-empty');
        const words = Array.from(none.querySelectorAll<HTMLElement>(':scope > span')).filter((el) => getComputedStyle(el).display !== 'none').map((el) => el.textContent);
        const over = all.filter((name) => {
          button.textContent = name;
          return hint.getBoundingClientRect().height > plain + 1;
        });
        // The longest sentence, measured with no line break allowed, against the room it has.
        none.style.whiteSpace = 'nowrap';
        let [most, who] = [0, ''];
        for (const name of all) {
          button.textContent = name;
          const wide = none.getBoundingClientRect().width;
          if (wide > most) [most, who] = [wide, name];
        }
        none.style.whiteSpace = '';
        const room = hint.getBoundingClientRect().width;
        button.textContent = kept;
        host.classList.toggle('is-empty', was);
        return { words, over, most, who, room, said, long };
      }, names);
      expect(got.words.length, `wordings shown at ${w} px: ${got.words.join(' | ')}`).toBe(1);
      expect(got.over, `names that take the instruction onto a second line at ${w} px, with "${got.words[0]}"`).toEqual([]);
      expect(got.room / got.most, `at ${w} px "${got.words[0]} ${got.who}." is ${got.most.toFixed(1)} px wide in a line of ${got.room.toFixed(1)} px`).toBeGreaterThanOrEqual(1.03);
      expect(got.room / got.long, `at ${w} px "${got.said}" is ${got.long.toFixed(1)} px wide in a line of ${got.room.toFixed(1)} px`).toBeGreaterThanOrEqual(1.03);
      seen.add(got.words[0]!);
      said.add(got.said);
    }
    expect([...seen], 'the wordings a phone from 320 to 430 px wide is shown, smallest first').toEqual(['Nearest page:', 'No page here. Nearest:', 'No page here yet. Nearest:']);
    expect([...said], 'the instruction a finger has otherwise, smallest phone first').toEqual(['Drag to turn. Tap a ringed light.', 'Drag to turn. Tap a ringed light to open it.']);
  });

  // The dial takes the line the "Hold it still" switch had. Whichever step is chosen, nothing on
  // the first screen moves, at any width from a small phone to a wide desktop.
  for (const [w, h] of [[320, 568], [360, 672], [393, 852], [768, 1024], [1024, 768], [1440, 900]]) {
    test(`at ${w} by ${h} the dial has one line under the instruction, and choosing a step moves nothing on the first screen`, async ({ page }, info) => {
      test.skip((info.project.name === 'phone') !== w < 700, 'phones for the narrow windows, the desktop for the wide ones');
      test.setTimeout(120000);
      await page.setViewportSize({ width: w, height: h });
      await open(page);
      await expect(page.locator('[data-earth-tag]')).toHaveClass(/is-on/, { timeout: 15000 });
      const boxes = (): Promise<Record<string, number[]>> =>
        page.evaluate(() =>
          Object.fromEntries(
            ['.mast', '.earth__key', '.earth__in--find', '[data-earth-hint]', '[data-earth-dial]', '[data-speed="still"]', '[data-speed="slow"]', '[data-speed="fast"]'].map((q) => {
              const r = document.querySelector(q)!.getBoundingClientRect();
              // The instruction is as wide as its words, which change when the Earth turns to a view with no page, and on
              // a desktop the key and the field are as wide as the instruction: where each starts and how tall it is must
              // not change (the turn's own layout test goes by the same rule). The masthead and the dial keep their width too.
              const whole = q === '.mast' || q.startsWith('[data-earth-dial]') || q.startsWith('[data-speed');
              return [q, [r.left, r.top, whole ? r.width : 0, r.height].map((v) => Math.round(v * 10) / 10)];
            }),
          ),
        );
      const first = await boxes();
      // One line of the instruction's own size, inside the instruction, in the window, starting where the instruction starts.
      const [dial, hint] = [first['[data-earth-dial]'], first['[data-earth-hint]']];
      expect(dial[3], 'height of the dial’s line').toBeLessThan(24);
      // One line of instruction above it, so that the one-line instruction for a view with no page, which the turn
      // brings and takes away, moves nothing.
      expect(hint[3], 'height of the instruction with the dial’s line').toBeLessThan(44);
      expect(dial[1] + dial[3], 'the dial ends with the instruction').toBeLessThanOrEqual(hint[1] + hint[3] + 0.5);
      expect(dial[0] + dial[2], 'the dial’s right edge').toBeLessThanOrEqual(w);
      expect(first['[data-speed="still"]'][0], 'the first step’s target is in the window').toBeGreaterThanOrEqual(0);
      const text = await step(page, 'still').evaluate((el) => {
        const r = document.createRange();
        r.selectNodeContents(el);
        return r.getBoundingClientRect().left;
      });
      expect(Math.abs(text - hint[0]), 'pixels between the instruction’s left edge and the first step’s word').toBeLessThan(1);
      const shift0 = (await read(page)).shift;
      for (const s of ['fast', 'still', 'slow', 'fast', 'slow'] as Step[]) {
        await press(page, s, w < 700);
        // Through the second the change takes and a little more, with whatever it brings (at Fast the label steps aside).
        for (const wait of [150, 600, 900]) {
          await page.waitForTimeout(wait);
          expect(await boxes(), `with ${s} chosen`).toEqual(first);
        }
      }
      // What the browser itself counts as a shift nobody caused. The label's words change as cities pass (see the turn's own test).
      expect((await read(page)).shift - shift0, 'layout shift while the dial was used').toBeLessThan(0.02);
    });
  }
});

test.describe('/ the long exposure', () => {
  test.use({ timezoneId: 'America/New_York' });

  test('at Slow and at Still no light is drawn out: every draw of the globe has a line of no length, and the three lines and the label are there', async ({ page }) => {
    test.setTimeout(120000);
    await open(page);
    await expect(page.locator('[data-earth-tag]')).toHaveClass(/is-on/, { timeout: 15000 });
    await turning(page);
    // Six seconds of the turn at Slow, up to its full speed.
    await page.waitForTimeout(6000);
    const slow = await trailSince(page, 0);
    expect(slow.draws, 'draws of the globe at Slow').toBeGreaterThan(5);
    expect(slow.most, 'the longest any light was drawn out at Slow').toBe(0);
    expect((await read(page)).arc, 'the point lights’ own line at Slow').toBe(0);
    expect(await lines(page)).toMatchObject({ ties: 1, tag: 1, trailing: false });
    await gear(page, 'still');
    const t = await cameTo(page, 'still');
    await until(page, t + 1500);
    const rest = await trailSince(page, t);
    expect(rest.draws, 'draws of the globe as it came to rest').toBeGreaterThan(1);
    expect(rest.most, 'the longest any light was drawn out on the way to Still and at it').toBe(0);
    expect((await read(page)).arc, 'the point lights’ own line at Still').toBe(0);
    await settledEnd(page);
    expect(await lines(page)).toMatchObject({ ties: 1, tag: 1, on: true, trailing: false });
  });

  test('at Fast every light is drawn out, as far as the Earth turns past Slow with the shutter open; the three lines and the label step aside, and come back to a city at Slow', async ({ page }) => {
    // Five minutes: on a machine that drew a frame every second and a half the two and a half this
    // had ran out in its last wait, with the lines already on a city (20 December 2026).
    test.setTimeout(300000);
    await open(page);
    const tag = page.locator('[data-earth-tag]');
    await expect(tag).toHaveClass(/is-on/, { timeout: 15000 });
    await turning(page);
    await page.waitForTimeout(3500);
    await gear(page, 'fast');
    const t = await cameTo(page, 'fast');
    await until(page, t + 2800);
    // A machine that takes most of a second over a draw at Fast is given the time for three of them.
    await expect.poll(async () => (await trailSince(page, t + 1600)).draws, { message: 'draws at Fast', timeout: 30000 }).toBeGreaterThan(2);
    const w = await read(page);
    // It grows with the speed, from nothing: over the second the Earth takes to reach Fast, and
    // the shutter's time after it, no draw has a shorter line than the one before it (to a
    // rounding: the line is a sum over the frames the shutter was open for).
    const rise = w.trail.filter((x) => x.t > t && x.t <= t + 1000 + EXPOSURE * 1000);
    for (let i = 1; i < rise.length; i++) expect(rise[i].v, 'the line’s length, draw after draw, as the Earth speeds up').toBeGreaterThanOrEqual(rise[i - 1].v - 1e-9);
    // At Fast, once the shutter has been open at that speed for its whole time (the second of
    // the change and 0.45 s): the shutter's time at the speed past Slow, as a share of the way round.
    const full = w.trail.filter((x) => x.t > t + 1600);
    expect(full.length, 'draws at Fast').toBeGreaterThan(2);
    for (const x of full) {
      expect(x.v * 360, 'degrees every light is drawn out at Fast').toBeGreaterThan(EXPOSURE * (FAST - RATE) * 0.97);
      expect(x.v * 360, 'degrees every light is drawn out at Fast').toBeLessThan(EXPOSURE * (FAST - RATE) * 1.03);
    }
    expect(Math.asin(w.arc) * (180 / Math.PI), 'degrees the point lights are drawn out at Fast').toBeCloseTo(EXPOSURE * (FAST - RATE), 1);
    // The lines and the label have stepped aside: faded out, and the label out of reach. (Twenty
    // seconds for the look itself: with its graphics held back hard, a machine at Fast took more
    // than five to answer one question about the page, on this branch and before it.)
    await expect.poll(async () => (await lines(page)).ties, { timeout: 20000 }).toBe(0);
    expect(await lines(page)).toMatchObject({ ties: 0, tag: 0, on: false, trailing: true });
    // The instruction keeps its own words while they are away, whatever part of the Earth goes by.
    await expect(page.locator('[data-earth]')).not.toHaveClass(/is-empty/);
    // Back to Slow: the Earth is at Slow a second on, the shutter has let go of the last of Fast
    // 0.45 s after that, and then no light is drawn out and the lines are back on a city.
    await gear(page, 'slow');
    const back = await cameTo(page, 'slow');
    await until(page, back + 2100);
    const fall = (await read(page)).trail.filter((x) => x.t > back);
    for (let i = 1; i < fall.length; i++) expect(fall[i].v, 'the line’s length, draw after draw, as the Earth slows').toBeLessThanOrEqual(fall[i - 1].v + 1e-9);
    expect((await trailSince(page, back + 1000 + EXPOSURE * 1000 + 350)).most, 'the longest any light was drawn out once back at Slow').toBe(0);
    await expect.poll(async () => (await lines(page)).ties, { timeout: 20000 }).toBe(1);
    expect(await lines(page)).toMatchObject({ ties: 1, tag: 1, trailing: false });
    // They are back on a city wherever one is in view. A machine that took long over the steps above has let the
    // Earth turn on to the open Pacific: there the instruction names the nearest city, and its button turns to it.
    // The button is the turn's to take away again: the city it names is the next to come into view, and
    // then the lines run to that city with no press at all. So the press is tried only while the button
    // is there and is given five seconds, and a press that found it gone is no fault: the look after it
    // is at the lines. (The press used to be made once, on the word of an earlier look, and waited for
    // the button as long as the test had: GitHub's machine saw no city, Tokyo came into view before
    // the press, and the test waited out its last 75 seconds for a button that Asia kept away.)
    const earth = page.locator('[data-earth]');
    const empty = (): Promise<boolean> => earth.evaluate((el) => el.classList.contains('is-empty'));
    const tied = async (): Promise<boolean> => (await end(page)).every((n) => Number.isFinite(n));
    let pressed = false;
    await expect
      .poll(
        async () => {
          if (await tied()) return true;
          if (await empty())
            pressed ||= await page
              .locator('[data-earth-nearest]')
              .click({ timeout: 5000 })
              .then(
                () => true,
                () => false,
              );
          return tied();
        },
        { timeout: 60000, message: 'the lines run to a city again' },
      )
      .toBe(true);
    // Where the button was pressed, the Earth has turned to its city and the label is on it.
    if (pressed) await expect(tag).toHaveClass(/is-on/, { timeout: 20000 });
    expect(await lines(page)).toMatchObject({ ties: 1, tag: 1, trailing: false });
  });

  // Reading every lamp's path again is the dearest thing the globe draws: with no graphics card a
  // frame at Fast took more than twice as long as a frame at Slow, and a machine that could not
  // keep its frames paid for Fast with the size of its picture, which it does not get back at
  // Slow. Now the readings go first, and the picture is made smaller only once they are down to four.
  test('a machine that cannot keep its frames at Fast reads each light’s way fewer times, down to four, before its picture is made any smaller', async ({ page }, info) => {
    test.setTimeout(150000);
    // Every frame this machine draws takes 60 ms and more: none is in time.
    await open(page, { slow: Math.max(60, DRAG) });
    await turning(page);
    await gear(page, 'fast');
    const t = await cameTo(page, 'fast');
    await expect.poll(async () => (await trailSince(page, t)).most, { message: 'the lights are drawn out', timeout: 30000 }).toBeGreaterThan(0);
    await expect.poll(async () => (await read(page)).reads.pop()?.n, { message: 'readings of each light’s way, once frames have run long at Fast', timeout: 60000 }).toBe(4);
    const w = await read(page);
    // The first picture, in time or not, is whole: 12 readings on a wide window, 8 on a phone.
    expect(w.reads[0].n, 'readings before any frame has run long').toBe(info.project.name === 'phone' ? 8 : 12);
    // From the first line drawn: the readings only come down, and the picture is never made
    // smaller while there are more than four of them.
    const from = w.trail.find((x) => x.t > t && x.v > 0)!.t;
    const at = w.reads.filter((r) => r.t <= from).pop()!;
    const since = [at, ...w.reads.filter((r) => r.t > from)];
    for (let i = 1; i < since.length; i++) {
      expect(since[i].n, 'readings, change after change at Fast').toBeLessThanOrEqual(since[i - 1].n);
      if (since[i].w < since[i - 1].w) expect(since[i - 1].n, `readings when the picture went from ${since[i - 1].w} to ${since[i].w} pixels wide`).toBe(4);
    }
    // The line is as long as ever: fewer readings of it, not less of it.
    expect((await trailSince(page, (await now(page)) - 1500)).last * 360, 'degrees every light is drawn out, at four readings').toBeGreaterThan(EXPOSURE * (FAST - RATE) * 0.97);
  });

  // Found by the design review (15 December 2026). The line's length was the speed of the moment
  // times the shutter's time, so whatever stopped the Earth at Fast (a moved mouse, a press, a key)
  // took every line off the picture between one frame and the next: sixty-five pixels of light gone
  // at a cut. A shutter held open does not forget at once what it has just recorded. The line is
  // now what the turn has carried the ground past Slow while the shutter was open, the last 0.45
  // seconds: stopped, the lights draw back into points over that time, at the speed they had.
  test('at Fast, when something stops the Earth the lights are not cut off: each line draws back into its light over the shutter’s time, and then there is none', async ({ page }, info) => {
    test.setTimeout(150000);
    // Over the open Pacific: no city is in view, so a press on the Earth opens nothing.
    await open(page, { view: PACIFIC });
    await turning(page);
    await gear(page, 'fast');
    const t = await cameTo(page, 'fast');
    await until(page, t + 2600);
    await expect.poll(async () => (await trailSince(page, t + 1600)).draws, { message: 'draws at Fast', timeout: 30000 }).toBeGreaterThan(2);
    const excess = FAST - RATE;
    expect((await trailSince(page, t + 1600)).last * 360, 'degrees every light is drawn out at Fast').toBeGreaterThan(EXPOSURE * excess * 0.97);
    // The page notes each time the lines are put away or come back, with its own time: a slow
    // machine may have the Earth at Fast again by the time this test comes to look.
    await page.evaluate(() => {
      const host = document.querySelector('[data-earth]')!;
      const log: { t: number; away: boolean }[] = ((window as unknown as { ochAway: { t: number; away: boolean }[] }).ochAway = []);
      new MutationObserver(() => {
        const away = host.classList.contains('is-trailing');
        if (log[log.length - 1]?.away !== away) log.push({ t: performance.now(), away });
      }).observe(host, { attributes: true, attributeFilter: ['class'] });
    });
    // A mouse moved on the Earth with no press, or a finger put down on it.
    const vp = page.viewportSize()!;
    const phone = info.project.name === 'phone';
    const before = await now(page);
    if (phone) await page.touchscreen.tap(vp.width * 0.5, vp.height * 0.4);
    else {
      await page.mouse.move(vp.width * 0.5, vp.height * 0.4);
      await page.mouse.move(vp.width * 0.5 + 12, vp.height * 0.4 + 9, { steps: 3 });
    }
    // Timed from the page's own note of the hand's act (the last move it heard, or the press), not
    // from when this test learned of it. A moved mouse holds the Earth for two seconds from its
    // last move and a finger for six from the press, so nothing sets the Earth off again inside
    // the time read below, however long this machine took over the moves.
    const acted = (await read(page))[phone ? 'down' : 'move'];
    expect(acted, 'the page heard the hand').toBeGreaterThan(before);
    const heldTo = acted + (phone ? 5000 : 1800);
    // The loop draws while the line changes and once more when it has gone. A machine that draws
    // a few frames a second is given the time to get there; the draws are judged by their own times.
    await expect.poll(async () => (await read(page)).trail.some((x) => x.t > before && x.v === 0), { message: 'a draw with no line, after the hand', timeout: 30000 }).toBe(true);
    const w = await read(page);
    // The Earth stops at once, as before: the last draw that moved it was made before the page
    // heard the hand, or in the frame that was running then. Looked for among every draw since the
    // Earth was at Fast, because a machine may make one draw in a second and a half there.
    const around = w.s.filter((x) => x.t > t + 1600 && x.t < heldTo);
    let stop = -1;
    for (let i = 1; i < around.length; i++) if (angle(around[i - 1].m, around[i].m) > 0) stop = i;
    expect(stop, 'a draw that moved the Earth, before the stop').toBeGreaterThan(0);
    const stopped = around[stop];
    expect(stopped.t - acted, 'milliseconds from the hand’s act to the last draw that moved the Earth').toBeLessThan(100);
    // From that frame on every line is what the open shutter still holds: the full length less
    // what the time since has let go of, at the speed past Slow; never longer than the draw
    // before; and none once the shutter's time has passed. Time here is the frames' own (`f`),
    // the clock the loop counts by, so the sum is the same on a machine that draws five frames a
    // second as on one that draws a hundred. (On GitHub's machine the first form of this test,
    // which went by the time each draw reached the graphics card and wanted three draws inside
    // the 0.45 seconds, failed on both profiles: it draws one or two in that time. A machine
    // slower still draws none, and there the line is rightly gone by its next draw.)
    const drawn = w.trail.filter((x) => x.f >= stopped.f && x.t < heldTo);
    expect(drawn.length, 'draws from the last that moved the Earth on').toBeGreaterThan(1);
    expect(drawn[0].v * 360, 'degrees of line in the last draw that moved the Earth').toBeGreaterThan(EXPOSURE * excess * 0.97);
    for (let i = 1; i < drawn.length; i++) expect(drawn[i].v, 'the line’s length, draw after draw, once the Earth has stopped').toBeLessThanOrEqual(drawn[i - 1].v + 1e-9);
    for (const x of drawn) {
      const since = (x.f - stopped.f) / 1000;
      const held = Math.max(0, EXPOSURE - since);
      expect(Math.abs(x.v * 360 - excess * held), `degrees of line ${(since * 1000).toFixed(0)} ms of the loop’s time after the stop, against the ${(excess * held).toFixed(2)} the shutter still holds`).toBeLessThan(excess * 0.02);
    }
    expect(drawn[drawn.length - 1].v, 'the line in the last draw: the loop does not go to rest with a line still showing').toBe(0);
    // And the three lines come back while the Earth is still held, not before the last line has gone.
    const away = await page.evaluate(() => (window as unknown as { ochAway: { t: number; away: boolean }[] }).ochAway);
    const back = away.find((x) => !x.away && x.t > before);
    expect(back, 'the lines came back after the hand stopped the Earth').toBeTruthy();
    expect(back!.t, 'the page’s time when the lines came back, against the end of the hold').toBeLessThan(heldTo);
    const gone = drawn.find((x) => x.v === 0)!;
    expect(back!.t - gone.t, 'milliseconds from the first draw with no line to the lines’ return').toBeGreaterThan(-50);
  });

  test('at Fast, once anything holds the Earth and the shutter’s time has passed no light is drawn out and the label is back to be pressed; the lines come again when the Earth is let go', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'the keyboard path is a desktop’s');
    test.setTimeout(150000);
    await open(page);
    const tag = page.locator('[data-earth-tag]');
    await turning(page);
    await gear(page, 'fast');
    const t = await cameTo(page, 'fast');
    await until(page, t + 2500);
    expect((await trailSince(page, t + 1500)).last, 'the line’s length at Fast').toBeGreaterThan(0);
    // Focus comes to the globe by the Tab key: a keyboard's choice holds the Earth for as long as it stays.
    await page.keyboard.press('Tab');
    await expect(page.locator('.earth__globe')).toBeFocused();
    const held = await now(page);
    await page.waitForTimeout(1200);
    expect((await trailSince(page, held + EXPOSURE * 1000 + 350)).most, 'the longest any light was drawn out with the Earth held').toBe(0);
    // Somewhere on the way round there may be no city in view: step to one, as a keyboard does.
    await page.keyboard.press('ArrowLeft');
    await expect(tag).toHaveClass(/is-on/, { timeout: 15000 });
    await expect.poll(async () => (await lines(page)).ties, { timeout: 20000 }).toBe(1);
    await settledEnd(page);
    await still(page, 1500, 'with the globe in focus at Fast');
    // Focus leaves: six seconds later the Earth is off again at Fast, and the lights are lines again.
    await page.evaluate(() => (document.activeElement as HTMLElement).blur());
    const left = await now(page);
    await expect.poll(async () => (await trailSince(page, left)).last, { timeout: 30000 }).toBeGreaterThan(0);
    expect(await turnedSince(page, left)).toBeGreaterThan(0);
    await expect.poll(async () => (await lines(page)).on, { timeout: 20000 }).toBe(false);
  });
});

test.describe('/ first light on the limb, and the stars', () => {
  test.use({ timezoneId: 'America/New_York' });

  test('first light is faint at Slow and at its strongest at Fast, the stars are behind the Earth at both, and at Still both are gone', async ({ page }) => {
    test.setTimeout(120000);
    await open(page);
    await turning(page);
    const slow = (await read(page)).sky;
    expect(slow.dawn, 'first light at Slow').toBeGreaterThan(0.2);
    expect(slow.dawn, 'first light at Slow').toBeLessThan(0.6);
    expect(slow.stars, 'the stars at Slow').toBe(1);
    await gear(page, 'fast');
    let t = await cameTo(page, 'fast');
    await until(page, t + 1500);
    const fast = (await read(page)).sky;
    expect(fast.dawn, 'first light at Fast').toBe(1);
    expect(fast.stars, 'the stars at Fast').toBe(1);
    await gear(page, 'still');
    t = await cameTo(page, 'still');
    await until(page, t + 1500);
    await asleep(page);
    const rest = (await read(page)).sky;
    expect(rest.dawn, 'first light at Still').toBe(0);
    expect(rest.stars, 'the stars at Still').toBe(0);
  });

  test('the stars drift with the turn, the same way as the ground and far more slowly, and nothing else moves them', async ({ page }) => {
    test.setTimeout(120000);
    await open(page);
    await turning(page);
    await gear(page, 'fast');
    const t = await cameTo(page, 'fast');
    await until(page, t + 1500);
    const a = await read(page);
    await until(page, a.now + 4000);
    const b = await read(page);
    const turned = angle(a.s[a.s.length - 1].m, b.s[b.s.length - 1].m);
    expect(turned, 'degrees the Earth turned in four seconds at Fast').toBeGreaterThan(8);
    // In squares of sky (38 pixels each). The sky's pattern comes round every 64 squares.
    const moved = (((a.sky.x - b.sky.x) % 64) + 64) % 64;
    const { ground, f } = await page.evaluate(() => {
      const host = document.querySelector<HTMLElement>('[data-earth]')!;
      const [w, h] = [host.clientWidth, host.clientHeight];
      const r = w < 740 || w < h * 0.8 ? Math.max(h * 0.62, w * 0.95) : Math.max(w * 0.85, h * 1.25);
      const f = r * Math.sqrt(2.5 * 2.5 - 1);
      // Pixels the ground under the camera moves for a degree of turn.
      return { ground: ((f / 1.5) * Math.PI) / 180, f };
    });
    expect(f).toBeGreaterThan(0);
    const share = (moved * 38) / (turned * ground);
    expect(moved, 'squares of sky the stars drifted').toBeGreaterThan(0);
    expect(share, 'the stars’ drift as a share of the ground’s').toBeGreaterThan(0.03);
    expect(share, 'the stars’ drift as a share of the ground’s').toBeLessThan(0.05);
    // Held, the Earth is not drawn at all, so no star can move or change: the page is at rest.
    await gear(page, 'still');
    const s = await cameTo(page, 'still');
    await until(page, s + 1500);
    await asleep(page);
    const c = await read(page);
    await page.waitForTimeout(1500);
    expect((await read(page)).draws - c.draws, 'draws at rest').toBe(0);
  });

  test('with reduced motion the Earth is still and the picture is the plain one: no first light, no stars, no light drawn out, and no dial', async ({ page }) => {
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await open(page);
    await expect(page.locator('[data-earth-tag]')).toHaveClass(/is-on/, { timeout: 15000 });
    await page.waitForTimeout(4000);
    await asleep(page);
    const w = await read(page);
    expect(w.draws, 'the globe was drawn').toBeGreaterThan(0);
    expect(w.sky.dawn, 'first light').toBe(0);
    expect(w.sky.stars, 'the stars').toBe(0);
    expect(Math.max(...w.trail.map((x) => x.v)), 'the longest any light was drawn out').toBe(0);
    await expect(page.locator('[data-earth-dial]')).toBeHidden();
    // Switched on while the Earth is turning with both showing: they go with the turn.
    await page.emulateMedia({ reducedMotion: 'no-preference' });
    await turning(page);
    expect((await read(page)).sky.stars).toBe(1);
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await page.waitForTimeout(300);
    await asleep(page);
    const off = (await read(page)).sky;
    expect([off.dawn, off.stars], 'first light and the stars once reduced motion is on').toEqual([0, 0]);
  });

  test('the still picture is as it was: its own screenshot is taken with no first light, no stars and no light drawn out, and without WebGL the page shows that picture', async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'tools/still.mjs opens its own windows');
    await open(page, { still: true });
    const earth = page.locator('[data-earth]');
    await expect.poll(() => earth.getAttribute('data-view'), { timeout: 30000 }).toBeTruthy();
    const w = await read(page);
    expect(w.draws, 'the globe was drawn').toBeGreaterThan(0);
    expect([w.sky.dawn, w.sky.stars, Math.max(...w.trail.map((x) => x.v))], 'first light, the stars and the longest line in the picture the still is taken from').toEqual([0, 0, 0]);
    const plain = await page.context().newPage();
    await open(plain, { noWebGL: true });
    await expect(plain.locator('.earth__still img')).toBeVisible({ timeout: 15000 });
    expect(await plain.locator('.earth__still img').evaluate((img: HTMLImageElement) => new URL(img.currentSrc).pathname)).toMatch(/\/globe\/still-(wide|tall)\.webp$/);
    await expect(plain.locator('[data-earth-dial]')).toBeHidden();
    expect((await read(plain)).draws, 'draws without WebGL').toBe(0);
    await plain.close();
  });
});

// A thread that built none of the dial or the long exposure tried to break them (15 December
// 2026: the break pass of Cayden's plan). What it found wrong is below, each as a test that
// failed before its fix. What it tried and found sound is in the pull request's report.
test.describe('/ the dial and the long exposure when things go wrong', () => {
  test.use({ timezoneId: 'America/New_York' });

  // Over a view with no page the instruction ends in the nearest city's name, which turns the
  // Earth to it, and the dial has the line below. On a phone under 370 px wide the wording is
  // the shortest one ("Nearest page:"), which puts the name straight over the dial's last step.
  // Each step's target reaches 13 px up into the line above, and the dial lay over that line:
  // the lower part of the name, letters and all, was Fast's to press. A tap on "Lima" set the
  // Earth spinning at Fast and turned to no city (measured at 320 and 360 px: 56% of the name's
  // target went to Fast, and a tap on its middle chose Fast).
  test('on a small phone the nearest city’s name is the name’s to press and each step’s word is the step’s: no press meant for one goes to the other', async ({ page }, info) => {
    test.skip(info.project.name !== 'phone', 'the wording that puts the name over the dial is a small phone’s');
    test.setTimeout(120000);
    await open(page, { view: PACIFIC, turn: 0 });
    const earth = page.locator('[data-earth]');
    await expect(earth, 'no city with a page in view').toHaveClass(/is-empty/, { timeout: 30000 });
    const names = await page.evaluate(async () => ((await (await fetch('/globe/lights.json')).json()) as { pages: { name: string }[] }).pages.map((p) => p.name));
    expect(names.length, 'cities with a page').toBeGreaterThan(100);
    for (const w of [320, 344, 360, 369, 370, 393, 430]) {
      await page.setViewportSize({ width: w, height: 740 });
      // In one breath, so no frame of the page's own changes the name between two looks.
      const got = await page.evaluate((all) => {
        const button = document.querySelector<HTMLElement>('[data-earth-nearest]')!;
        const steps = Array.from(document.querySelectorAll<HTMLElement>('[data-earth-dial] button'));
        const kept = button.textContent;
        // Where an element's own letters are: the box of its text, not of the finger's target around it.
        const word = (el: Element): DOMRect => {
          const r = document.createRange();
          r.selectNodeContents(el);
          return r.getBoundingClientRect();
        };
        // The share of a word, looked at in 45 places, that is its own element's to press.
        const own = (el: Element): number => {
          const b = word(el);
          let n = 0;
          for (let i = 0; i < 9; i++) for (let j = 0; j < 5; j++) if (document.elementFromPoint(b.left + ((i + 0.5) * b.width) / 9, b.top + ((j + 0.5) * b.height) / 5) === el) n++;
          return n / 45;
        };
        // How many pixels of the column through a word's middle are its own element's to press.
        const tall = (el: Element): number => {
          const [b, r] = [word(el), el.getBoundingClientRect()];
          let n = 0;
          for (let y = Math.ceil(r.top); y < r.bottom; y++) if (document.elementFromPoint(b.left + b.width / 2, y + 0.5) === el) n++;
          return n;
        };
        const lost: string[] = [];
        let [least, over] = [Infinity, 0];
        for (const name of all) {
          button.textContent = name;
          const mine = own(button);
          if (mine < 1) lost.push(`${name}: ${Math.round(mine * 100)}% of the name is the name’s`);
          steps.forEach((s) => {
            const its = own(s);
            if (its < 1) lost.push(`${name}: ${Math.round(its * 100)}% of “${s.textContent}” is the step’s`);
            least = Math.min(least, tall(s));
          });
          least = Math.min(least, tall(button));
          const b = button.getBoundingClientRect();
          if (steps.some((s) => s.getBoundingClientRect().right > b.left + 1)) over++;
        }
        button.textContent = kept;
        return { lost, least, over, lines: document.querySelector<HTMLElement>('[data-earth-hint]')!.getBoundingClientRect().height };
      }, names);
      expect(got.lost, `at ${w} px: words that are not wholly their own to press`).toEqual([]);
      expect(got.least, `at ${w} px: the least height of a name’s or a step’s own target, through the middle of its word`).toBeGreaterThanOrEqual(24);
      // The test has its case: under 370 px every name stands over the dial, and from 370 px none does.
      expect(got.over, `at ${w} px: names that stand over a step of the dial`).toBe(w < 370 ? names.length : 0);
    }
    // And a finger on the middle of the name, on the smallest phone: the Earth turns to that city and the dial is as it was.
    await page.setViewportSize({ width: 320, height: 568 });
    await expect(earth).toHaveClass(/is-empty/);
    const name = page.locator('[data-earth-nearest]');
    const said = await name.textContent();
    const at = await name.evaluate((el) => {
      const r = document.createRange();
      r.selectNodeContents(el);
      const b = r.getBoundingClientRect();
      return [b.left + b.width / 2, b.top + b.height / 2];
    });
    await page.touchscreen.tap(at[0], at[1]);
    await expect(page.locator('[data-earth-tag]'), 'the label of the city the Earth turned to').toHaveClass(/is-on/, { timeout: 20000 });
    await expect(page.locator('[data-earth-tag] [data-earth-tag-name]')).toHaveText(said ?? '');
    expect(await chosen(page), 'the step chosen after a tap on the city’s name').toBe('slow');
  });

  // At Fast the rings are faded, the three lines and the label are away, and the ground goes by
  // at seventy pixels a second on a phone and twice that on a desktop: nothing on the Earth says
  // which light has a page, and nobody can aim at one. A press there is a hand stopping the
  // Earth. It used to open whichever city with a page lay within a finger of it as well (44 px,
  // 26 for a mouse): along the latitudes of northern Europe's cities on a phone, seven of ten
  // taps left for a city's page.
  // The press is made by the page itself in the frame it reads the city's place in: one sent from
  // outside lands up to a second later on a machine that draws in software, seventy pixels on.
  test('at Fast a press on the Earth stops it and opens nothing, also where a city with a page lies under it; once the lines have drawn back, the same press in the same place opens the city', async ({ page }, info) => {
    test.setTimeout(150000);
    const kind = info.project.name === 'phone' ? 'touch' : 'mouse';
    type Pressed = { x: number; y: number; diving: boolean; href: string | null; trail: number };
    /** Presses and lets go on the Earth and says whether it set off for a city. With no place
        given: where the three lines end, on their city's light, as soon as every light is drawn
        out by two degrees (two thirds of what Fast comes to). With one: there, as soon as no
        light is drawn out. */
    const press = (at?: Pressed): Promise<Pressed> =>
      page.evaluate(
        ([pointerType, place]) =>
          new Promise<Pressed>((done, fail) => {
            const w = (window as unknown as { ochWatch: Watch }).ochWatch;
            const host = document.querySelector<HTMLElement>('[data-earth]')!;
            const canvas = document.querySelector<HTMLElement>('[data-earth-canvas]')!;
            const tag = document.querySelector<HTMLAnchorElement>('[data-earth-tag]')!;
            const path = document.querySelector<SVGPathElement>('[data-tie="official"]')!;
            const from = performance.now();
            const look = (): void => {
              // The line's length in the last draw, in degrees round the Earth.
              const trail = (w.trail[w.trail.length - 1]?.v ?? 0) * 360;
              const trailing = host.classList.contains('is-trailing');
              const ready = place ? !trailing && trail === 0 : trailing && trail > 2 && Boolean(path.getAttribute('d'));
              if (ready) {
                const q = place ?? path.getPointAtLength(path.getTotalLength()).matrixTransform(path.getScreenCTM()!);
                const o = { pointerType: pointerType as string, pointerId: 1, isPrimary: true, button: 0, clientX: q.x, clientY: q.y, bubbles: true };
                canvas.dispatchEvent(new PointerEvent('pointerdown', { ...o, buttons: 1 }));
                canvas.dispatchEvent(new PointerEvent('pointerup', { ...o, buttons: 0 }));
                done({ x: q.x, y: q.y, diving: host.classList.contains('is-diving'), href: tag.getAttribute('href'), trail });
              } else if (performance.now() - from > 60000) fail(new Error(place ? 'the lines never drew back' : 'the lights were never drawn out with a city for the three lines'));
              else setTimeout(look, 16);
            };
            look();
          }),
        [kind, at ?? null] as const,
      );
    // Opened with the Earth at rest at Slow (Fast is the page's own, eight degrees a second). A
    // step with the arrow keys brings a city to the middle of the picture and the three lines to
    // it. From there the turn carries the lines with the city exactly, so where they end is its
    // light on a machine of any speed, and the city has half the window to cross before the lines
    // leave it for the next. (The city the page opens on stands near the limb on a wide window,
    // and the lines leave it within a second of the lights being drawn out.)
    await open(page, { turn: 0 });
    const tag = page.locator('[data-earth-tag]');
    await expect(tag).toHaveClass(/is-on/, { timeout: 15000 });
    await page.locator('.earth__globe').focus();
    await page.keyboard.press('ArrowLeft');
    await asleep(page);
    await expect(tag).toHaveClass(/is-on/);
    const home = await tag.getAttribute('href');
    // The page is watching for its moment before the dial is touched: a watch set up after it
    // starts seconds late on a busy machine, with the city gone from the window.
    const [first] = await Promise.all([press(), gear(page, 'fast')]);
    expect(first.href, 'the city the three lines were on when the press landed').toBe(home);
    expect(first.trail, 'degrees each light was drawn out to when the press landed').toBeGreaterThan(2);
    expect(first.diving, `a press on ${first.href} at Fast set off for it`).toBe(false);
    // The press stopped the Earth, as any press does: the city is where it was pressed.
    await still(page, 1200, 'after a press on the Earth at Fast');
    expect(new URL(page.url()).pathname, 'the page').toBe('/');
    // The same press in the same place, once the lights are lights again and their rings are back, opens the city.
    const second = await press(first);
    expect(second.diving, 'the same press at the same place, with no light drawn out, set off for a city').toBe(true);
    await page.waitForURL((u) => u.pathname !== '/', { timeout: 30000 });
  });

  // The stars drift with the turn. Where they stood was worked out afresh in every frame as the
  // whole turn so far times the drift for one degree, and that drift goes by the size of the
  // picture: so a change of window moved the stars by the whole turn so far times the change,
  // more the longer the Earth had turned (measured on a window taken from 1440 to 1300 px wide:
  // 4 px at once, 21 px after 20 seconds at Fast, 38 px after 40, which is 0.85 px for every
  // second at Fast and some 500 px after ten minutes; and a window dragged by its edge slid the
  // stars about as it went). They are now carried on from where they are, frame by frame, so a
  // change of window leaves them where the turn put them.
  test('a change of window does not move the stars: they stay where the turn has carried them, however long the Earth has turned', async ({ page }) => {
    test.setTimeout(150000);
    await open(page);
    await turning(page);
    await gear(page, 'fast');
    const t = await cameTo(page, 'fast');
    // Twelve seconds at Fast: about a hundred degrees of turn behind the stars.
    await until(page, t + 12000);
    await gear(page, 'still');
    const s = await cameTo(page, 'still');
    await until(page, s + 1500);
    await asleep(page);
    const a = await read(page);
    expect(angle(a.s[0].m, a.s[a.s.length - 1].m), 'degrees between the first view and this one').toBeGreaterThan(40);
    const size = page.viewportSize()!;
    for (const k of [0.85, 0.7, 1]) {
      const before = await read(page);
      await page.setViewportSize({ width: Math.round(size.width * k), height: Math.round(size.height * k) });
      // The picture is drawn again for its new size, and then the page is at rest again.
      await expect.poll(async () => (await read(page)).draws, { message: 'draws after the window changed', timeout: 30000 }).toBeGreaterThan(before.draws);
      await asleep(page);
      const b = await read(page);
      // In squares of sky, the short way round its 64.
      const moved = ((((b.sky.x - a.sky.x) % 64) + 96) % 64) - 32;
      expect(Math.abs(moved), `squares of sky the stars moved when the window became ${k} of its size`).toBeLessThan(0.01);
      expect(b.sky.stars, 'the stars at Still').toBe(0);
    }
  });
});
