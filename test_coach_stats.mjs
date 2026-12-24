import assert from "node:assert/strict";
import { aggregate, sessions, rangeStart } from "./static/coach/stats-data.mjs";

const today = Date.parse("2026-12-24T12:00:00Z");
const data = {mode:"Exercise", sequence:[11,4,17], targets:{sets:2}, items:[
  {count:5, adjust:-1, sets:2}, {count:7, adjust:1, sets:2},
  {count:60, adjust:3, sets:2, observed:32450, ms:91000}
]};
const record = (id, overrides={}, changes={}) => ({id, revision:2, kind:"session",
  updated:"2026-12-24 00:00:00", data:{...data,...changes}, ...overrides});
const learn = record("learn",{}, {mode:"Learn"});
const midnight = sessions([record("midnight", {}, {startedAt:"2026-12-23T23:59:59.123Z"})]);
assert.equal(midnight[0].day,"2026-12-23");
assert.equal(aggregate(midnight,"Train","7",today).bars[0].name,"2026-12-23");
const rows = sessions([
  learn, learn, record("a"), record("a",{kind:"draft",revision:1}),
  record("b",{}, {completed:false}), record("c",{kind:"draft"}),
  record("d",{}, {autoProgression:false}), record("e",{}, {targets:undefined}),
  record("f",{}, {items:data.items.slice(0,1)}), record("g",{updated:"2026-02-30 01:01:00"}),
  record("h",{updated:"2026-12-17 23:59:59"}), record("i",{kind:"preset"})
]);
const result = aggregate(rows,"Learn","7",today);
assert.deepEqual(result.totals,[12,6]);
assert.deepEqual(result.bars.map(b=>[b.reps,b.hold]),[[4,0],[8,0],[0,32450]]);
assert.deepEqual(aggregate(rows,"Train","all",today).totals,[3,5]);
assert.deepEqual(aggregate(rows,"Train","7",today).bars,
  [{name:"2026-12-24",completed:1,unfinished:5}]);
assert.deepEqual(aggregate(rows,"Train","30",today).totals,[2,5]);
assert.equal(aggregate(rows,"Train","all",today).rows.at(-1).day,null);
assert.equal(rangeStart("3m",today),Date.parse("2026-09-25T00:00Z"));
assert.equal(rangeStart("1y",today),Date.parse("2025-12-25T00:00Z"));
assert.equal(rangeStart("7",today),Date.parse("2026-12-18T00:00Z"));
assert.deepEqual(aggregate([],"Learn","all",today).totals,[0,0]);
assert.deepEqual(aggregate([],"Train","all",today).bars,[]);
console.log("Coach stats aggregation, dates, history, incomplete records and deduplication passed.");
