"use strict";
const D = JSON.parse(document.getElementById("data").textContent);
const $ = id => document.getElementById(id);
const POLICY = {fixed: "a fixed number of spares", reactive: "reacting to pressure", target_tracking: "tracking recent demand", scheduled: "a timetable from past weeks", predictive_point: "expected demand plus a reserve", predictive_quantile: "a high estimate of demand"};
const money = n => "$" + n.toLocaleString("en-US", {maximumFractionDigits: 0});
const signed = n => (n > 0 ? "+" : n < 0 ? "−" : "") + Math.abs(n).toFixed(1) + "%";
const span = v => v ? `${signed(v[0])} (${signed(v[1])} to ${signed(v[2])})` : "not comparable";
const color = v => v <= -2 ? "var(--pred)" : v >= 2 ? "var(--conv)" : "var(--same)";
function el(tag, attrs = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  node.append(...kids); return node;
}
function sv(tag, attrs = {}, text) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  if (text !== undefined) node.textContent = text; return node;
}
function table(target, head, rows) {
  const row = (cells, tag) => el("tr", {}, ...cells.map(c => el(tag, tag === "th" ? {scope: "col"} : {}, c)));
  target.replaceChildren(el("thead", {}, row(head, "th")), el("tbody", {}, ...rows.map(r => row(r, "td"))));
}

/* The pool: every tile is one browser */
{
  const STEP_MS = 170, HOLD = 14, still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  const rgb = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
  const FOAM = rgb(css("--foam")), INK = rgb(css("--deepink")), EMPTY = rgb(css("--deepline"));
  const LIT = {c: rgb(css("--convlit")), p: rgb(css("--predlit"))};
  const lanes = {c: "conventional", p: "predictive"};
  const most = Math.max(...Object.values(D.replay.scenes).flatMap(s => Object.values(lanes).map(k => Math.max(...s[k].busy.map((b, i) => b + s[k].ready[i] + s[k].starting[i])))));
  const SLOTS = Math.ceil(most / 60) * 60;
  const tiles = {c: [], p: []};
  let tick = 0, playing = !still, last = 0, drawn = 0, visible = true;
  const scene = () => D.replay.scenes[$("scene").value];
  const sum = (list, end) => list.slice(0, end + 1).reduce((a, b) => a + b, 0);

  function canvas(id, height) {
    const c = $(id), ratio = devicePixelRatio || 1, w = c.clientWidth;
    if (c.width !== Math.round(w * ratio) || c.height !== Math.round(height * ratio)) { c.width = Math.round(w * ratio); c.height = Math.round(height * ratio); c.style.height = height + "px"; }
    const g = c.getContext("2d"); g.setTransform(ratio, 0, 0, ratio, 0, 0); g.clearRect(0, 0, w, height); return [g, w];
  }
  function drawPool(key, ease) {
    const side = scene()[lanes[key]], busy = side.busy[tick], ready = side.ready[tick], starting = side.starting[tick];
    const wide = $("pool-" + key).clientWidth, cols = wide > 640 ? 60 : 24, gap = wide > 640 ? 4 : 2.5;
    const size = (wide - gap * (cols - 1)) / cols, [g] = canvas("pool-" + key, SLOTS / cols * (size + gap) - gap);
    let moving = false;
    for (let i = 0; i < SLOTS; i++) {
      const kind = i < busy ? 1 : i < busy + ready ? 2 : i < busy + ready + starting ? 3 : 0;
      const goal = kind === 1 ? [...FOAM, 1] : kind === 2 ? [...LIT[key], 1] : [...EMPTY, .5];
      const t = tiles[key][i] ??= goal.slice();
      for (let j = 0; j < 4; j++) { t[j] += (goal[j] - t[j]) * ease; if (Math.abs(goal[j] - t[j]) > .01) moving = true; }
      const x = (i % cols) * (size + gap), y = Math.floor(i / cols) * (size + gap);
      g.fillStyle = `rgb(${t[0]} ${t[1]} ${t[2]} / ${t[3]})`; g.beginPath(); g.roundRect(x, y, size, size, Math.min(4, size / 5)); g.fill();
      if (kind === 3) { g.strokeStyle = `rgb(${INK.join(" ")})`; g.lineWidth = 2; g.beginPath(); g.roundRect(x + 1, y + 1, size - 2, size - 2, 3); g.stroke(); }
    }
    return moving;
  }
  function drawDemand() {
    const list = scene().arrivals, [g, w] = canvas("demand", 64), top = 45, step = w / list.length;
    list.forEach((n, i) => { const h = Math.max(n / top * 62, 1.5); g.fillStyle = `rgb(${(i === tick ? INK : FOAM).join(" ")} / ${i <= tick ? 1 : .28})`; g.fillRect(i * step, 64 - h, Math.max(step - 1.5, 1), h); });
  }
  function story() {
    const s = scene(), c = s.conventional, p = s.predictive, n = side => side.ready[tick];
    if ($("scene").value === "w02-seasonal") return "Smooth demand. Both make nearly the same choices, so a forecast adds nothing here. A simple autoscaler is enough.";
    if (tick < 12) return "Normal demand. Both keep a handful of spares.";
    if (tick < 15) return "A surge arrives, and nothing announced it. Both run out of spares.";
    if (tick < 21) return "Both are starting browsers as fast as people arrive.";
    if (tick < 34) return `The surge is over. The ordinary autoscaler still holds ${n(c)} spares. BrowserPool holds ${n(p)}.`;
    return `Same crowd, very different waste: ${Math.round(sum(c.ready, tick) / 4)} idle browser-minutes against ${Math.round(sum(p.ready, tick) / 4)}. The price was ${sum(p.late, tick)} people waiting over a second instead of ${sum(c.late, tick)}.`;
  }
  let said = "";
  function show(ease) {
    for (const key of ["c", "p"]) {
      const side = scene()[lanes[key]];
      $("spare-" + key).textContent = side.ready[tick];
      $("late-" + key).textContent = sum(side.late, tick);
      $("idle-" + key).textContent = Math.round(sum(side.ready, tick) / 4);
    }
    $("seek").value = tick; const minutes = Math.floor(tick / 4), clock = `${minutes}:${String(tick % 4 * 15).padStart(2, "0")}`;
    $("clock").textContent = `${clock} of 25:00`; $("seek").setAttribute("aria-valuetext", `${clock} minutes`);
    const words = story(); if (words !== said) $("story").textContent = said = words;
    drawDemand(); return [drawPool("c", ease), drawPool("p", ease)].some(Boolean);
  }
  let queued = false, hold = 0;
  function frame(now) {
    queued = false;
    if (playing && visible && now - last > STEP_MS) {
      last = now;
      if (tick < 99) tick++; else if (++hold > HOLD) { tick = 0; hold = 0; }
    }
    const moving = show(still ? 1 : .22);
    if ((playing && visible) || moving) wake();
  }
  function wake() { if (!queued) { queued = true; requestAnimationFrame(frame); } }
  function setPlaying(on) { playing = on; $("play").textContent = on ? "Pause" : "Play"; wake(); }
  $("play").onclick = () => { if (!playing && tick === 99) tick = 0; setPlaying(!playing); };
  $("seek").oninput = e => { tick = +e.target.value; setPlaying(false); };
  $("scene").onchange = () => { tick = 0; hold = 0; if (still) wake(); else setPlaying(true); };
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; if (visible) wake(); }).observe($("pool-c"));
  addEventListener("resize", wake);
  if (still) { tick = 23; $("play").textContent = "Play"; }
  show(1); wake(); document.fonts?.ready.then(wake);
}

/* How long a customer waits */
{
  const b = D.browser, rows = [["A slow cold start (1 in 20)", 8, "8 s or more, assumed"], ["A typical cold start", 2, "2 s, assumed"], ["The target", 1, "1 s"], ["Cold Chrome on a laptop", b.cold[0], b.cold[0].toFixed(2) + " s, measured"], ["Chrome already running", b.prewarmed[0], b.prewarmed[0].toFixed(2) + " s, measured"]];
  const svg = sv("svg", {viewBox: "0 0 960 214", role: "img", "aria-label": rows.map(r => `${r[0]}: ${r[2]}`).join(". "), style: "min-width:560px"}), x = s => 220 + s * 68;
  rows.forEach(([name, s, note], i) => {
    const y = 12 + i * 40;
    svg.append(sv("text", {x: 0, y: y + 18, "font-weight": 650}, name), sv("rect", {x: x(0), y, width: Math.max(s * 68, 3), height: 26, rx: 3, fill: i === 2 ? "var(--pred)" : i > 2 ? "var(--same)" : "var(--ink)"}), sv("text", {x: x(s) + 10, y: y + 18, class: "t"}, note));
  });
  svg.append(sv("line", {x1: x(1), x2: x(1), y1: 4, y2: 118, stroke: "var(--pred)", "stroke-dasharray": "4 4"}));
  $("waits").append(el("h3", {style: "margin-bottom:14px"}, "How long a customer waits for a browser"), el("div", {class: "chart"}, svg));
}

/* Challenge */
for (let i = 0; i < 40; i++) $("slots").append(el("i"));
for (const id of Object.keys(D.challenge.scenarios)) $("week").append(el("option", {value: id}, D.names[id]));
function challenge() {
  const id = $("week").value, n = +$("spares").value, week = D.challenge.scenarios[id], base = week.fixed[0].cost;
  $("weekstory").textContent = D.stories[id]; $("count").textContent = n; $("spares").setAttribute("aria-valuetext", n + " spare browsers");
  [...$("slots").children].forEach((s, i) => s.classList.toggle("on", i < n));
  const rows = [["You", week.fixed[n], "var(--you)"], ["Ordinary autoscaler", week.conventional, "var(--conv)"], ["BrowserPool", week.predictive, "var(--pred)"]], most = week.fixed[40].cost - base;
  $("score").replaceChildren(...rows.map(([name, r, c]) => {
    const extra = r.cost - base;
    return el("tr", {}, el("th", {scope: "row"}, name), el("td", {}, (r.fast * 100).toFixed(1) + "%"), el("td", {}, money(extra)), el("td", {class: "bar2"}, el("span", {style: `background:${c};width:${Math.max(extra, 0) / most * 100}%`})));
  }));
  const you = week.fixed[n], pred = week.predictive, first = week.fixed.findIndex(r => r.fast >= .99), times = (you.cost - base) / (pred.cost - base);
  let text;
  if (you.fast < .99) text = `Not quite: ${((1 - you.fast) * 100).toFixed(1)}% of people were not served within 1 second. The limit is 1%.`;
  else if (n > first) text = `You met the target, but ${first} spares would have been enough.`;
  else text = `That is the smallest number that meets the target. It still adds ${times.toFixed(1)} times as much avoidable cost as BrowserPool.`;
  if (pred.fast < .99) text += ` BrowserPool itself served ${(pred.fast * 100).toFixed(1)}%, just under the target.`;
  $("verdict").textContent = text;
}
$("week").onchange = $("spares").oninput = challenge; challenge();

/* Sizing: the same formula as PointDemand.spares, with lead = slow start + interval + margin */
function size() {
  const rate = +$("rate").value, boot = +$("boot").value, safety = +$("safety").value, price = +$("price").value;
  const lead = boot + D.sizing.interval_s + D.sizing.margin_s, demand = rate / 60 * lead, spares = Math.ceil(demand + safety * Math.sqrt(demand));
  $("rate-o").value = rate; $("boot-o").value = boot + " s"; $("safety-o").value = safety + "×"; $("price-o").value = "$" + price.toFixed(2);
  $("answer").textContent = spares;
  $("working").textContent = `About ${demand.toFixed(1)} people arrive in the ${lead.toFixed(1)} seconds before a new decision can help. The reserve covers bad luck. Holding this many all month would cost about ${money(spares * price * 730)}.`;
  $("advice").textContent = boot <= 1 ? "Your slow starts already meet a 1-second target. You may not need any spares, so test that first." : "A forecast changes the expected number of people. It pays off when that number moves quickly.";
}
for (const id of ["rate", "boot", "safety", "price"]) $(id).oninput = size; size();

/* Dots with intervals, shared by both charts */
function dots(rows, {low, high, step, label, goal, pick, chosen, strict}) {
  const W = 960, left = 210, right = 120, top = 34, h = 32, H = top + rows.length * h + 14;
  const x = v => left + (v - low) / (high - low) * (W - left - right);
  const svg = sv("svg", {viewBox: `0 0 ${W} ${H}`, role: pick ? "group" : "img", "aria-label": label});
  for (let v = low; v <= high; v += step) {
    svg.append(sv("line", {x1: x(v), x2: x(v), y1: top - 6, y2: H - 10, stroke: v === 0 ? "var(--soft)" : "var(--line)", "stroke-width": v === 0 ? 1.5 : 1}));
    svg.append(sv("text", {x: x(v), y: 16, "text-anchor": "middle", class: "t"}, v === 0 ? "Same cost" : signed(v).replace(".0", "")));
  }
  if (goal) svg.append(sv("line", {x1: x(-15), x2: x(-15), y1: top - 6, y2: H - 10, stroke: "var(--soft)", "stroke-dasharray": "4 4"}));
  rows.forEach((r, i) => {
    const y = top + i * h + h / 2, g = sv("g", pick ? {class: "mark", tabindex: 0, role: "button", "aria-pressed": r.id === chosen, "aria-label": `${r.name}: ${span(r.value)}`} : {class: "mark"});
    g.append(sv("rect", {class: "hit", x: 0, y: y - h / 2, width: W, height: h, rx: 6}));
    if (r.id && r.id === chosen) g.append(sv("rect", {x: 0, y: y - h / 2 + 5, width: 4, height: h - 10, rx: 2, fill: "var(--ink)"}));
    g.append(sv("text", {x: 14, y: y + 5, "font-weight": r.main ? 700 : 400}, r.name));
    if (r.value) {
      const [v, a, b] = r.value, c = strict && a <= 0 && b >= 0 ? "var(--same)" : color(v);
      g.append(sv("line", {x1: x(Math.max(a, low)), x2: x(Math.min(b, high)), y1: y, y2: y, stroke: c, "stroke-width": 3, "stroke-linecap": "round"}));
      g.append(sv("circle", {cx: x(v), cy: y, r: 6.5, fill: c, stroke: "var(--water)", "stroke-width": 2}));
      g.append(sv("text", {x: W - 8, y: y + 5, "text-anchor": "end", "font-weight": 650}, signed(v)));
    } else g.append(sv("text", {x: W - 8, y: y + 5, "text-anchor": "end", class: "t"}, "not comparable"));
    g.append(sv("title", {}, `${r.name}: ${span(r.value)}`));
    if (pick) { g.onclick = () => pick(r.id); g.onkeydown = e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(r.id, true); } }; }
    svg.append(g);
  });
  svg.style.minWidth = "620px"; return el("div", {class: "chart"}, svg);
}

/* Final test */
let chosen = "w04-random-pulses";
function finalTest(refocus) {
  const view = $("view").value, rows = D.final.filter(r => r.id !== "w12-capacity-cap").map(r => ({...r, value: r[view]})).sort((a, b) => a.value[0] - b.value[0]);
  $("finalchart").replaceChildren(dots(rows, {low: -45, high: 15, step: 15, goal: true, chosen, label: "Change in avoidable cost with forecasting, by demand pattern", pick: (id, key) => { chosen = id; finalTest(key); }}));
  if (refocus) $("finalchart").querySelector('[aria-pressed="true"]').focus();
  const r = D.final.find(r => r.id === chosen), c = r.conventional, p = r.predictive;
  $("detail").replaceChildren(el("h3", {}, r.name), el("p", {class: "soft"}, r.story + (r.main ? " One of the three main claims." : " Exploratory, so treat it as a hint.")),
    el("ul", {},
      el("li", {}, `Best ordinary autoscaler: ${POLICY[c.policy]}. Served ${c.fast.toFixed(2)}% within 1 second.`),
      el("li", {}, `Best forecasting one: ${POLICY[p.policy]}. Served ${p.fast.toFixed(2)}%.`),
      el("li", {}, `Avoidable cost with forecasting: ${span(r.tuned)} as tuned, ${span(r.equal)} at equal service.`),
      el("li", {}, `Whole bill: ${signed(r.bill)}, from ${money(c.total)} to ${money(p.total)}.`)));
  if (r.id === "w05-step-change") $("detail").append(el("p", {class: "soft"}, "At equal service the difference is about zero, so this is not a reliable saving."));
}
$("view").onchange = () => finalTest(); finalTest();
table($("finaltable"), ["Demand", "As tuned", "At equal service", "Whole bill", "Ordinary, within 1 s", "Forecast, within 1 s", "Finding"],
  D.final.map(r => [r.name, span(r.tuned), span(r.equal), signed(r.bill), r.conventional.fast.toFixed(2) + "%", r.predictive.fast.toFixed(2) + "%", r.finding]));

/* Assumptions */
const NOTE = {
  "w04-random-pulses": "Less certain than the final test suggests. Forecasting was cheaper as tuned in all 11 changes, but at equal service only 3 were clear.",
  "w14-combined": "The saving held in 10 of 11 changes.",
  "w03-scheduled-batches": "The saving held in 9 of 11 changes.",
  "w02-seasonal": "There was no saving to begin with. Forecasting cost more with slower starts and with four times the traffic."};
for (const id of Object.keys(D.sensitivity)) $("sens").append(el("option", {value: id}, D.names[id]));
function assumptions() {
  const id = $("sens").value, rows = D.sensitivity[id];
  $("senschart").replaceChildren(dots(rows.map((r, i) => ({name: r.name, main: i === 0, value: r.equal})), {low: -80, high: 20, step: 20, strict: true, label: "Change in avoidable cost at equal service, by assumption"}));
  $("sensnote").textContent = NOTE[id] + " The chart compares at equal service, on four seeds from earlier work, so it is not new proof. Long lines mean the seeds disagreed.";
  table($("senstable"), ["Assumption", "As tuned", "At equal service", "Finding"], rows.map(r => [r.name, span(r.tuned), span(r.equal), r.finding]));
}
$("sens").onchange = assumptions; assumptions();
