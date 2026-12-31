#!/usr/bin/env node
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { execFileSync } = require("node:child_process");
const root = path.resolve(__dirname, "..");
const file = path.join(root, "assets/spotlight-rotation.js");
const r = require(file);
const at = s => r.brandForDate(new Date(s));

assert.deepEqual(r.order, ["yugioh", "onepiece", "pokemon", "gundam"]);
const days = [
  ["2026-12-30", "gundam"],
  ["2026-12-31", "yugioh"],
  ["2027-01-01", "onepiece"],
  ["2027-01-02", "pokemon"],
  ["2027-01-03", "gundam"],
  ["2027-01-04", "yugioh"],
  ["2026-12-27", "yugioh"],
];
for (const [day, brand] of days) assert.equal(at(day + "T17:00:00Z"), brand, day);

// Toronto is UTC-5 in winter.
assert.equal(at("2027-01-01T04:59:59.999Z"), "yugioh");
assert.equal(at("2027-01-01T05:00:00.000Z"), "onepiece");

// Spring forward: 2027-03-14 (day 73 since anchor).
assert.equal(at("2027-03-14T04:59:59Z"), "yugioh");
assert.equal(at("2027-03-14T05:00:00Z"), "onepiece");
assert.equal(at("2027-03-15T03:59:59Z"), "onepiece");
assert.equal(at("2027-03-15T04:00:00Z"), "pokemon");
// Fall back: 2027-11-07 (day 311 since anchor).
assert.equal(at("2027-11-07T03:59:59Z"), "pokemon");
assert.equal(at("2027-11-07T04:00:00Z"), "gundam");
assert.equal(at("2027-11-07T05:30:00Z"), "gundam");
assert.equal(at("2027-11-07T06:30:00Z"), "gundam");
assert.equal(at("2027-11-08T04:59:59Z"), "gundam");
assert.equal(at("2027-11-08T05:00:00Z"), "yugioh");

const now = new Date("2026-12-31T17:00:00Z");
for (const [q, expected] of [
  ["?spotlight=yugioh", "yugioh"],
  ["?spotlight=onepiece", "onepiece"],
  ["?spotlight=one-piece", "onepiece"],
  ["?spotlight=" + encodeURIComponent("Pokémon"), "pokemon"],
  ["?spotlight=GUNDAM&lang=fr", "gundam"],
  ["?spotlight=unknown", "yugioh"],
  ["?spotlight=all", "yugioh"],
  ["", "yugioh"],
]) assert.equal(r.brandForPage(now, q), expected, q);

// The visitor's own time zone must not affect the result.
for (const tz of ["UTC", "Asia/Tokyo", "Pacific/Kiritimati", "America/Los_Angeles", "Europe/Athens"]) {
  const code = "const r=require(process.argv[1]);console.log(r.brandForDate(new Date('2027-01-01T04:30:00Z')));";
  assert.equal(execFileSync(process.execPath, ["-e", code, file], { env: { ...process.env, TZ: tz } }).toString().trim(), "yugioh", tz);
}

// Every panel points to a live lineup pack of the same brand, and official flagged art exists.
const html = fs.readFileSync(path.join(root, "index.html"), "utf8");
const manifest = JSON.parse(fs.readFileSync(path.join(root, "assets/placeholder-art.json"), "utf8")).assets;
const packs = { yugioh: "yugioh-25", onepiece: "onepiece-25", pokemon: "pokemon-25", gundam: "gundam-5" };
const live = {
  "yugioh-25": 25, "onepiece-25": 25, "pokemon-25": 25, "gundam-5": 5
};
const section = html.slice(html.indexOf('<section class="h3-spot" id="spotlight">'));
const panels = section.slice(0, section.indexOf("</section>")).split('<div class="sp sp-static').slice(1);
assert.equal(panels.length, 4);
panels.forEach((panel, i) => {
  const brand = r.order[i];
  assert.ok(panel.includes('data-spotlight="' + brand + '"'));
  assert.equal(/^[^]*?<div class="sp-stub">/.exec(panel)[0].includes(" hidden>"), i !== 0);
  const pack = packs[brand];
  assert.ok(panel.includes('href="pack-' + pack + '.html"'));
  assert.ok(html.includes('<a class="drop rv" href="pack-' + pack + '.html"'));
  assert.ok(panel.includes('<b><span data-l="en">$' + live[pack] + '</span>'));
  assert.ok(panel.includes("Reveal your card"));
  const art = /class="sp-char" src="([^"?]+)/.exec(panel)[1];
  assert.ok(art.startsWith("assets/brands/official/"));
  assert.ok(fs.existsSync(path.join(root, art)));
  assert.equal(manifest[art].placeholder_art, true, art);
  assert.ok(!/wildlands/i.test(panel));
});
console.log("spotlight rotation: all tests passed");
