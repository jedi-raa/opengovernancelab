#!/usr/bin/env node
// Opens every page the portal itself links to by a fixed address, at 375 px, and says which ones fail. About a minute for 60 pages.
//
//   node tests/open_every_page.mjs ADDRESS          exit 0 when all opened, 1 when one failed
//   node tests/open_every_page.mjs --list           only the addresses, read from site/portal/src and site/tvilling/src
//
// ADDRESS is where the portal is served: an export on this machine before a merge, or the live site after a publish. New data can break a
// page nobody changed (docs/adr/0004-data-and-pages-in-two-parts.md). A page fails when its code throws, when it shows the portal's own
// "Det gikk ikke" or "Vi fikk ikke hentet siden", or when nothing is shown within 30 seconds.
// The surfaces at /tvilling/ (issue #1153) are opened too, at 375 and 1920 px. One fails when its code throws, when it says that something "kom ikke fram", when the page
// is wider than the window, when it shows its front page in place of the surface, or when a sign for AI stands without its words beside it. Requests that are not a plain read, or go to another host, are stopped.
import { createRequire } from "node:module";
import { readdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const source = fileURLToPath(new URL("../site/portal/src/", import.meta.url));
const code = readdirSync(source).filter(name => name.endsWith(".js")).map(name => readFileSync(source + name, "utf8")).join("\n");
const surfaces = [.../\bNAV = \[([^]*?)\n  \],/.exec(readFileSync(fileURLToPath(new URL("../site/tvilling/src/pyramide.js", import.meta.url)), "utf8"))[1].matchAll(/"([a-z]+)"/g)].map(m => "tvilling/#" + m[1]);
const pages = ["", "forside", ...new Set([...code.matchAll(/\blink\("([a-z0-9/_-]*[a-z0-9])"[,)]/g)].map(m => m[1]))].sort();
if (process.argv[2] === "--list") { console.log([...pages, ...surfaces].join("\n")); process.exit(0); }
if (!/^https?:\/\//.test(process.argv[2] || "")) { console.error("node tests/open_every_page.mjs ADDRESS | --list"); process.exit(2); }

const base = new URL(process.argv[2]), { chromium } = createRequire(import.meta.url)("playwright"), browser = await chromium.launch(), waiting = [...pages.map(hash => () => open(hash)), ...surfaces.flatMap(at => [375, 1920].map(width => () => surface(at, width)))];
let failed = 0;

async function visit(name, width, look) {
  const page = await browser.newPage({ viewport: { width, height: width < 700 ? 800 : 1080 }, locale: "nb-NO" }), faults = [];
  await page.route("**/*", route => new URL(route.request().url()).host === base.host && ["GET", "HEAD"].includes(route.request().method()) ? route.continue() : route.abort());
  page.on("pageerror", error => faults.push("error in the page's code: " + error.message));
  try { faults.push(...await look(page)); } catch (error) { faults.push(String(error.message).split("\n")[0]); }
  await page.close();
  if (faults.length) { failed++; console.log(name + "\n  " + faults.slice(0, 3).join("\n  ")); }
}

const open = hash => visit("#" + hash, 375, async page => {
    await page.goto(base.href + "#" + hash);
    await page.waitForFunction(() => { const v = document.getElementById("view"), o = document.getElementById("xp"); return location.pathname.endsWith("/tvilling/") || (o && o.innerText.length > 50) || (v && v.childElementCount && !/^\s*Henter …/.test(v.innerText)); }, null, { timeout: 30000 });
    await page.waitForTimeout(1500);  // the parts that come after the first text
    const said = await page.evaluate(() => (/(Det gikk ikke|Vi fikk ikke hentet siden)[^]{0,160}/.exec(document.body.innerText) || [""])[0]);
    if (!hash && new URL(page.url()).pathname.endsWith("/tvilling/")) await page.waitForFunction(() => !document.getElementById("load"), null, { timeout: 30000 });   // the front page leads there
    return said ? ["the page says: " + said.replace(/\s+/g, " ")] : [];
});

const surface = (at, width) => visit(`${at} at ${width} px`, width, async page => {
    const answer = await page.goto(new URL(at, base).href);
    if (!answer.ok()) return [`the page is not there: ${answer.status()}`];
    // The first line stands until the data has come, and says so when it has not.
    await page.waitForFunction(() => !document.getElementById("load") || /kom ikke fram/.test(document.getElementById("load").innerText), null, { timeout: 30000 });
    await page.waitForTimeout(2500);  // the picture and the table
    return page.evaluate(id => {
      const seen = node => node.checkVisibility() && node.getClientRects().length > 0, faults = [];
      const said = /[^\n]{0,80}kom ikke fram[^\n]{0,60}/.exec(document.body.innerText);
      if (said) faults.push("the page says: " + said[0].trim());
      if (!document.getElementById("ttl")?.innerText.trim() && !said) faults.push("the surface has no heading");
      if (id !== "tvillingen" && location.hash === "#tvillingen") faults.push("the front page is shown and not this surface");   // what an address it does not know leads to
      if (document.documentElement.scrollWidth > innerWidth) faults.push(`the page is ${document.documentElement.scrollWidth - innerWidth} px wider than the window`);
      for (const sign of document.querySelectorAll(".kig")) if (seen(sign.firstElementChild) && !seen(sign.lastElementChild)) { faults.push("a sign for AI has no words beside it: " + sign.parentElement.innerText.slice(0, 80)); break; }
      return faults;
    }, at.split("#")[1]);
});

await Promise.all([1, 2, 3].map(async () => { while (waiting.length) await waiting.shift()(); }));
await browser.close();
console.log(`${pages.length + surfaces.length * 2} pages opened, ${failed} failed`);
process.exit(failed ? 1 : 0);
