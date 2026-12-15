/* 自家动效零件共用的小工具：缓动、按帧取进度、建元素。每个零件一个 render(frame)，30 帧/秒，HyperFrames 按时间线逐帧调用。 */
const clamp01 = x => (x < 0 ? 0 : x > 1 ? 1 : x);
const EASE = {
  out: t => 1 - Math.pow(1 - t, 3), out5: t => 1 - Math.pow(1 - t, 5), inOut: t => (t < .5 ? 4*t*t*t : 1 - Math.pow(-2*t + 2, 3)/2),
  linear: t => t,
};
const ramp = (f, start, dur, e = EASE.out) => e(clamp01((f - start) / Math.max(1e-6, dur)));
const mix = (a, b, t) => a + (b - a) * t;
const FONT = '"SF Pro Display", -apple-system, "Segoe UI Variable Display", "Segoe UI", Inter, "Helvetica Neue", Arial, "Microsoft YaHei", sans-serif';
const UNITLESS = new Set(['opacity', 'fontWeight', 'lineHeight', 'zIndex', 'flex']);
const h = (tag, style = {}, ...kids) => {
  const el = document.createElement(tag);
  for (const k in style) { const v = style[k]; if (v === undefined) continue; el.style[k] = (typeof v === 'number' && !UNITLESS.has(k)) ? v + 'px' : v; }
  for (const c of kids) el.append(c);
  return el;
};
const FILL = { position: 'absolute', left: 0, top: 0, width: 1920, height: 1080 };
/* 注册时间线：HyperFrames 用 window.__timelines['main']；直接用浏览器打开时自动循环播放 */
function register(render, frames, fps = 30) {
  window.render = render;
  window.__timelines = window.__timelines || {};
  const tl = gsap.timeline({ paused: true }), p = { f: 0 };
  tl.to(p, { f: frames, duration: frames / fps, ease: 'none', onUpdate: () => render(p.f) }, 0);
  window.__timelines['main'] = tl;
  render(0);
  if (location.search.includes('play')) tl.repeat(-1).play();
}
