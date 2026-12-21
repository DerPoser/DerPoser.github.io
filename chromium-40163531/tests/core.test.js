const test = require("node:test");
const assert = require("node:assert/strict");
const {marker, position, summarize} = require("../src/core.js");

test("every frame has valid reference cells and complementary pairs", () => {
  for (let id = 1; id <= 65535; id++) {
    const strip = marker(id);
    assert.deepEqual(strip.slice(0, 2), [1, 0]);
    let reconstructed = 0;
    for (let i = 2; i < 34; i += 2) {
      assert.equal(strip[i] + strip[i+1], 1);
      reconstructed = reconstructed * 2 + strip[i];
    }
    assert.equal(reconstructed, id);
  }
  for (const id of [-1, 0, 65536, 0.2, NaN]) assert.throws(() => marker(id), RangeError);
});

test("phase is tied to elapsed time, resets after one period", () => {
  assert.equal(position(0), 0);
  assert.equal(position(1000), 0);
  assert.equal(position(2500), 0.125);
});

test("smooth 60Hz control", () => {
  const values = Array.from({length: 601}, (_,i) => [i+1, 1000*i/60, 1000*i/60 + 0.4]);
  const {meanHz, gaps} = summarize(values, 60);
  assert.equal(meanHz, 60);
  assert.equal(gaps.length, 0);
});

test("RAF and arrival gaps can occur independently", () => {
  const info = summarize([[1,0,1],[2,16,36],[3,50,53]], 60);
  assert.equal(info.rafGaps, 1);
  assert.equal(info.arrivalGaps, 1);
  assert.deepEqual(info.gaps.map(g => g.id), [2,3]);
  assert.equal(info.maxArrival, 35);
  assert.equal(info.maxRaf, 34);
});

test("threshold depends on configured display", () => {
  const samples = [[1,0,1],[2,25,26]];
  assert.equal(summarize(samples,60).gaps.length, 0);
  assert.equal(summarize(samples,120).gaps.length, 1);
});

test("invalid traces cannot look like success", () => {
  for (const data of [[],[[1,0,0]],[[1,0,1],[3,1,1]],[[1,0,3],[2,1,1]],
    [[1,0,0],[2,0,0]],[[1,0,0],[2,NaN,1]]]) assert.throws(() => summarize(data,60));
});
