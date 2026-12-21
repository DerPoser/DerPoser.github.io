"use strict";

// The marker is part of the same submitted canvas as the moving bands.
// A separate DOM overlay can advance while a stale WebGL texture is on screen.
function makeRenderer(canvas, mode) {
  const {width: w, height: h} = canvas;
  if (mode === "2d") {
    const ctx = canvas.getContext("2d", {alpha: false});
    if (!ctx) throw new Error("Canvas 2D unavailable");
    return (id, elapsed) => {
      ctx.fillStyle = "#101820";
      ctx.fillRect(0, 0, w, h);
      ctx.fillStyle = "#50eed0";
      const top = Math.round(h * MARKER_HEIGHT);
      for (let x = position(elapsed) - PERIOD; x < 1; x += PERIOD)
        ctx.fillRect(Math.round(x * w), top, Math.round(w * BAND), h - top);
      const bits = id === 0 ? Array(SLOTS).fill(0) : marker(id);
      for (let i = 0; i < SLOTS; ++i) {
        ctx.fillStyle = bits[i] ? "#fff" : "#000";
        const start = Math.round(i * w / SLOTS);
        ctx.fillRect(start, 0, Math.round((i + 1) * w / SLOTS) - start, top);
      }
    };
  }
  if (mode !== "webgl") throw new Error("Unknown renderer");
  const gl = canvas.getContext("webgl2", {alpha: false, antialias: false});
  if (!gl) throw new Error("WebGL 2 unavailable. Switch to Canvas 2D for a control.");
  const program = gl.createProgram();
  function attach(type, code) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, code);
    gl.compileShader(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(shader));
    gl.attachShader(program, shader);
    gl.deleteShader(shader);
  }
  attach(gl.VERTEX_SHADER, `#version 300 es
    void main() {
      vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
      gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
    }`);
  attach(gl.FRAGMENT_SHADER, `#version 300 es
    precision highp float;
    precision highp int;
    uniform vec2 size;
    uniform int frame;
    uniform float offset;
    out vec4 color;
    void main() {
      vec2 uv = gl_FragCoord.xy / size;
      if (uv.y >= 1.0 - ${MARKER_HEIGHT}) {
        int cell = min(33, int(uv.x * 34.0));
        int value = 1 - cell;
        if (cell >= 2) {
          int bitIndex = 15 - (cell - 2) / 2;
          value = ((frame >> bitIndex) & 1) ^ (cell & 1);
        }
        color = vec4(vec3(frame == 0 ? 0.0 : float(value)), 1.0);
      } else {
        bool band = mod(uv.x - offset, ${PERIOD}) < ${BAND};
        vec3 rgb = band ? vec3(80, 238, 208) : vec3(16, 24, 32);
        color = vec4(rgb / 255.0, 1.0);
      }
    }`);
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(program));
  gl.useProgram(program);
  gl.uniform2f(gl.getUniformLocation(program, "size"), w, h);
  const number = gl.getUniformLocation(program, "frame");
  const offset = gl.getUniformLocation(program, "offset");
  return (id, elapsed) => {
    if (gl.isContextLost()) throw new Error("WebGL context lost");
    gl.uniform1i(number, id);
    gl.uniform1f(offset, position(elapsed));
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  };
}
