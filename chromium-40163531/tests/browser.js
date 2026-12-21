"use strict";

// Only linked by the local test runner. Read back rendered pixels in isolation,
// never while the benchmark is collecting timed samples.
(async () => {
  let exported;
  const makeURL = URL.createObjectURL.bind(URL);
  URL.createObjectURL = blob => { exported = blob; return makeURL(blob); };
  function check(condition, message) {
    if (!condition) throw new Error(message);
  }
  function checkMotion(mode, canvas, draw) {
    // At 0 and 500 ms the moving band advances an eighth of the canvas.
    for (const [elapsed, left, right] of [[0, 238, 24], [500, 24, 238], [1000, 238, 24]]) {
      draw(1, elapsed);
      const sample = x => {
        if (mode === "2d") return canvas.getContext("2d").getImageData(x, 60, 1, 1).data[1];
        const gl = canvas.getContext("webgl2"), rgba = new Uint8Array(4);
        gl.readPixels(x, 60, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, rgba);
        return rgba[1];
      };
      check(sample(5) === left && sample(47) === right, "movement mismatch " + mode);
    }
  }
  function strip(mode, id, canvas) {
    const w = canvas.width, h = canvas.height;
    const rgba = new Uint8Array(w * 4);
    if (mode === "webgl") {
      const gl = canvas.getContext("webgl2");
      gl.readPixels(0, h - 5, w, 1, gl.RGBA, gl.UNSIGNED_BYTE, rgba);
      check(gl.getError() === gl.NO_ERROR, "WebGL readback failed");
    } else {
      rgba.set(canvas.getContext("2d").getImageData(0, 4, w, 1).data);
    }
    const row = Array.from(rgba.filter((_, n) => n % 4 === 0), b => b > 127 ? "1" : "0").join("");
    const expected = id ? marker(id).map(v => String(v).repeat(10)).join("") : "0".repeat(340);
    check(row === expected, mode + " incorrect marker for " + id);
    console.log("OPTICAL " + mode + " " + id + " " + row);
  }
  try {
    for (const mode of ["2d", "webgl"]) {
      const canvas = document.createElement("canvas");
      canvas.width = 340;
      canvas.height = 120;
      const draw = makeRenderer(canvas, mode);
      checkMotion(mode, canvas, draw);
      for (const id of [0,1,2,3,4,5,255,256,1023,32768,65534]) {
        draw(id, id * 16);
        strip(mode, id, canvas);
      }
    }
    $("mode").value = "2d";
    button.click();
    button.click();
    check(!active && download.hidden, "stop");
    button.click();
    window.dispatchEvent(new Event("resize"));
    check(!active && download.hidden, "resize");
    for (const mode of ["webgl","2d"]) {
      $("mode").value = mode;
      button.click();
      check(active && download.hidden, "start " + mode + " " + statusBar.textContent);
      while (active) await new Promise(resolve => setTimeout(resolve, 100));
      check(!download.hidden, "missing download " + statusBar.textContent);
      check(download.download === "40163531-" + mode + "-60Hz.json", "filename");
      const trace = JSON.parse(await exported.text());
      check(trace.samples.length > 10 && trace.mode === mode && trace.summary.frames === trace.samples.length, "invalid trace");
      check(trace.samples[0][1] === 0 && trace.samples.at(-1)[1] > 9000, "time bounds");
      console.log("TRACE " + JSON.stringify({mode, frames:trace.samples.length, width:trace.width,
        height:trace.height, duration:trace.samples.at(-1)[1], gaps:trace.summary.gaps.length}));
    }
    console.log("BROWSER_PASS");
  } catch (error) {
    console.error("BROWSER_FAIL " + error.stack);
  }
})();
