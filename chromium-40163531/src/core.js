"use strict";

const SLOTS = 34;
const MARKER_HEIGHT = 0.1;
const PERIOD = 0.25;
const BAND = 0.035;

function marker(id) {
  if (!Number.isInteger(id) || id < 1 || id > 65535) throw new RangeError("Invalid frame ID");
  const slots = [1, 0];
  for (let bit = 15; bit >= 0; --bit) {
    const value = (id >> bit) & 1;
    slots.push(value, 1 - value);
  }
  return slots;
}

function position(elapsed) {
  return (elapsed / 4000) % PERIOD;
}

// Count intervals above 1.5 refresh periods independently on the two clocks.
// No inference about frames reaching the display is possible from either clock.
function summarize(samples, hz) {
  if (!Number.isFinite(hz) || hz <= 0 || samples.length < 2) throw new Error("Missing timing data");
  const limit = 1500 / hz;
  const gaps = [];
  let rafGaps = 0, arrivalGaps = 0, maxRaf = 0, maxArrival = 0;
  let previous;
  for (const sample of samples) {
    const [id, raf, arrival] = sample;
    if (id !== (previous ? previous[0] + 1 : 1) || id > 65535 ||
        !Number.isFinite(raf) || !Number.isFinite(arrival)) throw new Error("Invalid sample");
    if (previous) {
      const dt = raf - previous[1], da = arrival - previous[2];
      if (dt < 0 || da < 0) throw new Error("Non-monotonic clock");
      maxRaf = Math.max(maxRaf, dt);
      maxArrival = Math.max(maxArrival, da);
      if (dt > limit) ++rafGaps;
      if (da > limit) ++arrivalGaps;
      if (dt > limit || da > limit) gaps.push({id, rafMs: dt, arrivalMs: da});
    }
    previous = sample;
  }
  if (previous[1] === samples[0][1]) throw new Error("Missing elapsed time");
  return {frames: samples.length, limit, rafGaps, arrivalGaps, maxRaf, maxArrival,
    meanHz: 1000 * (samples.length - 1) / (previous[1] - samples[0][1]), gaps};
}

if (typeof module !== "undefined") module.exports = {marker, position, summarize};
