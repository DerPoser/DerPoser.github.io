"use strict";

const $ = id => document.getElementById(id);
const stage = $("stage"), statusBar = $("status"), button = $("start"), download = $("export");
const controls = [$("mode"), $("hz"), $("seconds")];
let active = null;
let url;

function preview() {
  const target = stage.firstElementChild;
  target.width = 1020;
  target.height = 360;
  makeRenderer(target, "2d")(0, 420);
}

function finish(message, report) {
  if (active) cancelAnimationFrame(active.handle);
  active = null;
  button.textContent = "Starten";
  for (const control of controls) control.disabled = false;
  statusBar.textContent = message;
  if (report) {
    url = URL.createObjectURL(new Blob([JSON.stringify(report)], {type:"application/json"}));
    download.href = url;
    download.download = "40163531-" + report.mode + "-" + report.hz + "Hz.json";
    download.hidden = false;
  }
}

function interrupt(message) {
  if (active) finish(message + " Keine verwertbare Messung gespeichert.");
}

function start() {
  if (active) return interrupt("Gestoppt.");
  if (url) URL.revokeObjectURL(url);
  download.hidden = true;
  download.removeAttribute("href");
  const mode = $("mode").value, hz = Number($("hz").value), seconds = Number($("seconds").value);
  const target = document.createElement("canvas");
  target.setAttribute("aria-label", "Messfeld mit Bildnummer und vier beweglichen Streifen");
  const ratio = window.devicePixelRatio || 1;
  const width = target.width = Math.max(136, Math.round(stage.clientWidth * ratio));
  const height = target.height = Math.max(30, Math.round(stage.clientHeight * ratio));
  stage.replaceChildren(target);
  let draw;
  try {
    draw = makeRenderer(target, mode);
  } catch (err) {
    finish("Fehler beim Start. " + err.message);
    return;
  }
  const run = active = {handle: 0};
  const samples = [];
  let warmup, first;
  button.textContent = "Stopp";
  for (const control of controls) control.disabled = true;
  statusBar.textContent = "Vorlauf und Messung laufen. Tab im Vordergrund lassen.";
  const tick = time => {
    const arrival = performance.now();
    if (active !== run) return;
    if (document.hidden || ratio !== window.devicePixelRatio) return interrupt("Anzeige geändert.");
    try {
      if (warmup === undefined) warmup = time;
      if (time - warmup < 2000) {
        draw(0, time - warmup);
      } else {
        if (first === undefined) first = time;
        if (time - first >= seconds * 1000) {
          const info = summarize(samples, hz);
          const warning = Math.abs(info.meanHz - hz) / hz > 0.05 ? " Eingestellte Hz prüfen." : "";
          finish(info.frames + " Aufrufe · " + info.meanHz.toFixed(1) + " Hz · " + info.rafGaps +
            " rAF-Lücken · " + info.arrivalGaps + " Ankunftslücken." + warning,
            {schema: 1, mode, hz, seconds, width, height, ratio, samples, summary: info});
          return;
        }
        const id = samples.length + 1;
        if (id >= 65535) throw new Error("Zu viele Bilder");
        draw(id, time - first);
        samples.push([id, time - first, arrival - first]);
      }
    } catch (err) {
      return interrupt(err.message);
    }
    run.handle = requestAnimationFrame(tick);
  };
  run.handle = requestAnimationFrame(tick);
}

button.addEventListener("click", start);
window.addEventListener("resize", () => interrupt("Fenstergröße geändert."));
document.addEventListener("visibilitychange", () => {
  if (document.hidden) interrupt("Tab ausgeblendet.");
});
preview();
