// Runtime for hand-written shots. A shot is HTML + CSS + script; every frame must be a pure function of t.
window.clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
window.lerp = (a, b, p) => a + (b - a) * p;
window.ease = {
  linear: p => p,
  in: p => p * p * p,
  out: p => 1 - Math.pow(1 - p, 3),
  inOut: p => p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2,
  back: p => 1 + 2.7 * Math.pow(p - 1, 3) + 1.7 * Math.pow(p - 1, 2),
  spring: p => p >= 1 ? 1 : 1 - Math.exp(-6 * p) * Math.cos(9 * p),
};
// Progress 0..1 of something that starts at `start` and lasts `dur` seconds, eased.
window.tween = (t, start, dur, fn = window.ease.out) => fn(window.clamp((t - start) / dur));
// Repeatable random numbers: never use Math.random in a shot.
window.random = seed => () => (seed = (seed * 16807) % 2147483647) / 2147483647;

// For storyboard scenes: the fields given to the animation, when each cue is spoken, and the length.
window.PARAMS = window.SHOT.params || {};
window.TIMES = window.SHOT.times || [];
window.DUR = window.SHOT.seconds;
window.esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

// Hand-over from the previous scene: its last frame sits on top and dissolves, drifting slightly closer.
const before = window.SHOT.prev && ["dissolve", "zoom", "push", "rise", "circle"].includes(window.SHOT.transition)
  ? document.documentElement.appendChild(new Image()) : null;
if (before) {
  before.src = window.SHOT.prev;
  before.style.cssText = "position:fixed;left:0;top:0;width:1280px;height:720px;z-index:9998;pointer-events:none";
}

window.seek = t => {
  if (before) {
    const p = window.ease.inOut(window.clamp(t / 0.6));
    before.style.opacity = 1 - p;
    before.style.transform = `scale(${1 + 0.05 * p})`;
    before.style.filter = `blur(${14 * p}px)`;  // soft focus, so two sets of words never read over each other
    before.style.display = p >= 1 ? "none" : "";
  }
  // CSS and Web Animations are held and moved to t, so they are safe to use.
  for (const a of document.getAnimations()) { a.pause(); a.currentTime = t * 1000; }
  if (window.draw) window.draw(t);
  const cap = document.getElementById("cap");
  const now = window.SHOT.captions.find(c => t >= c.start && t < c.end);
  cap.textContent = now ? now.text : "";
  cap.style.visibility = now ? "visible" : "hidden";
};
window.fit = () => 1;
