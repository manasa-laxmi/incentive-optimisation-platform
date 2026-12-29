import { MODEL_ART } from "./art.js";
import { check, lines } from "./charts.js";
import { C, all, count, find, get, hints, page, rupees, whole } from "./core.js";

/* What each model does, for someone meeting it for the first time. */
const ABOUT = {
  "Likely buyers (logistic)": ["Likely buyers, simple", "scikit-learn", "Logistic regression. It predicts who will buy once contacted.", "It never asks what would happen without the offer, so it picks people who were coming anyway."],
  "Likely buyers (trees)": ["Likely buyers", "LightGBM", "The same question, answered by boosted decision trees. This is how offers are often targeted.", "It is good at finding buyers, but buyers are not the people an offer changes."],
  "S-learner": ["S-learner", "LightGBM", "One model that treats the offer as one more input. Each customer is scored twice, with the offer on and off, and the gap is their uplift.", "The offer is one input among many, so the model can pay too little attention to it."],
  "T-learner": ["T-learner", "LightGBM", "Two models: one learns from customers who got the offer, the other from those who didn't. Uplift is the gap between their answers.", "Each model makes its own mistakes, and subtracting one from the other adds them up."],
  "X-learner": ["X-learner", "LightGBM", "It starts like the T-learner, then uses each model to guess what the other group's customers would have done. Two more models learn those guessed effects directly.", "It relies on the first two models being reasonable."],
  "Uplift tree (own code)": ["One uplift tree", "Own code, NumPy", "Splits customers wherever the offer's effect differs most. Half the customers choose the splits and the other half measure the effect, so it can't flatter itself.", "Easy to read, but one tree is jumpy: slightly different customers can give a different tree."],
  "Causal forest (own code)": ["Causal forest", "Own code, NumPy", "The average of 200 uplift trees. Each sees a random half of the customers, and random features at each split.", "Far steadier than one tree, but you can no longer read it as a set of rules."],
  "Neural network (PyTorch)": ["Neural network", "PyTorch", "Shared layers learn what kind of customer this is. One output then predicts buying without the offer, and another predicts how much the offer changes it.", "Results change slightly from one computer to another, and it doesn't clearly beat the simpler models."],
  "Average of four": ["Average of four", "Our choice", "The average of the S-learner, X-learner, causal forest and neural network. They work in different ways, so their mistakes partly cancel out.", "It finishes level with its best members. We use it because it is steady, not because it wins by a lot."],
};
const MEASURES = {
  gain_20: { name: "Extra purchases", words: "Extra purchases per 1,000 customers when contacting each model's best 200", random: (e) => e.model_curves.Random[20], digits: 1 },
  qini: { name: "Ranking quality", words: "Qini score: how far a model's curve sits above random, on average", random: () => 0, digits: 1 },
};
const QUESTIONS = [["1a", "Ranks customers better than chance", "Qini"], ["1b", "Ranks better than choosing likely buyers", "Qini"], ["2.", "Top 20% beats a random 20%", "extra per 1,000"], ["3a", "Earns more than contacting everyone", "money"], ["3b", "Earns more than the same number at random", "money"], ["3c", "Earns more than doing nothing", "money"]];

export default async function models(here) {
  const e = await get("/api/evidence");
  if (!here()) return;
  const list = [...e.models].sort((a, b) => b.gain_20 - a.gain_20); let chosen = "Average of four", measure = "gain_20";
  page.innerHTML = `<div class="grid">
    <section class="card board"><div class="head"><div><h2>How the models compare</h2><p class="soft" id="words"></p></div><div class="pick small" role="group" aria-label="Measure"><i></i>${Object.entries(MEASURES).map(([k, m]) => `<button type="button" data-m="${k}">${m.name}</button>`).join("")}</div></div>
      <div class="ranks"><u class="random"><span>Random</span></u>${list.map((m) => `<button type="button" class="rank" data-model="${m.model}"><span>${ABOUT[m.model][0]}</span><span class="rail"><i></i><s></s></span><b></b></button>`).join("")}</div><p class="soft small">The dot is the result and the bar is its likely range. Every customer was scored by models that hadn't seen them. Choose a model to read about it.</p></section>
    <section class="card about" id="about" aria-live="polite"></section>
    <section class="card half"><h2>Contact more people, gain more buyers</h2><p class="soft">Extra purchases per 1,000 customers. The faster a line rises, the better the ranking.</p><div id="gain"></div><ul class="key" id="gain-key"></ul></section>
    <section class="card half"><h2>Do the predictions come true?</h2><p class="soft">Extra buyers per 100, in ten equal groups of customers the model never saw</p><div id="tenths"></div><ul class="key"><li class="k0"><i></i><span>Predicted</span></li><li class="bar-key"><i></i><span>Measured, with its likely range</span></li></ul></section>
    <section class="card test"><div class="intro"><h2>The final test</h2><p>${whole(e.final.customers)} customers were locked away from the start. We wrote down the model, the costs and these six questions, then opened the group once.</p><p class="soft small">A yes needs the whole likely range to be above zero. Money results assume ₹150 profit from an extra purchase, ₹10 cashback and ₹0.25 a message.</p></div>
      <table><thead><tr><th>Question</th><th>Result</th><th>Likely range</th><th></th></tr></thead><tbody>${QUESTIONS.map(([k, q, unit]) => { const [v, l, h] = e.final.answers[Object.keys(e.final.answers).find((a) => a.startsWith(k))], w = unit === "money" ? rupees : (n) => n.toFixed(1); return `<tr><td>${q}</td><td>${unit === "money" ? `${w(v)} per 1,000` : unit === "Qini" ? `${w(v)} Qini` : `+${w(v)} per 1,000`}</td><td>${w(l)} to ${w(h)}</td><td><b class="${l > 0 ? "pass" : "fail"}">${l > 0 ? "Yes" : "No"}</b></td></tr>`; }).join("")}</tbody></table></section>
  </div>`;
  const rows = all(".rank"), rank = Object.fromEntries(e.models.map((m) => [m.model, m]));
  const settings = () => { const roomy = find("#gain").clientWidth > 500, other = chosen === "Likely buyers (trees)" ? [] : [{ name: "Likely buyers", values: e.model_curves["Likely buyers (trees)"], colour: C.blue, at: roomy && [0.6, 10, 20, "start"] }]; return { height: 290, left: 34, most: 35, write: (v) => whole(v), tell: (v) => v.toFixed(1), label: `Extra purchases for ${ABOUT[chosen][0]}, likely buyers and random`, series: [{ name: ABOUT[chosen][0], values: e.model_curves[chosen], colour: C.coral, wide: 3, at: roomy && (chosen.startsWith("Likely") ? [0.6, 10, 34, "start"] : [0.3, -14, -22, "middle"]) }, { name: "Random", values: e.model_curves.Random, colour: "#7c89ad", dash: "4 5", at: roomy && [0.5, -8, -8, "end"] }, ...other] }; };
  const scale = () => {
    const m = MEASURES[measure], lo = Math.min(0, ...list.map((r) => r[measure + "_low"])) * 1.05, hi = Math.max(...list.map((r) => r[measure + "_high"])) * 1.03, at = (v) => ((v - lo) / (hi - lo)) * 100;
    find("#words").textContent = m.words; all("[data-m]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.m === measure));
    const order = [...list].sort((p, q) => q[measure] - p[measure]).map((r) => r.model);
    rows.forEach((el) => { const r = rank[el.dataset.model]; el.style.order = order.indexOf(r.model); const a = r[measure + "_low"], b = r[measure + "_high"]; find("i", el).style.left = at(a) + "%"; find("i", el).style.width = at(b) - at(a) + "%"; find("s", el).style.left = at(r[measure]) + "%"; count(find("b", el), r[measure], (n) => (n < 0 ? "−" : "") + Math.abs(n).toFixed(m.digits)); el.dataset.tip = `<b>${ABOUT[r.model][0]}</b><br>Likely ${a.toFixed(1).replace("-", "−")} to ${b.toFixed(1).replace("-", "−")}`; });
    find(".random").style.setProperty("--x", at(m.random(e)) / 100); hints(find(".ranks"));
  };
  let draw;
  const choose = (name) => {
    chosen = name; const [title, made, does, care] = ABOUT[name]; rows.forEach((r) => r.setAttribute("aria-pressed", r.dataset.model === name));
    find("#about").innerHTML = `<div class="pic">${MODEL_ART[name]}</div><h2>${title}</h2><p class="made">${made}</p><p>${does}</p><h3>Watch out for</h3><p>${care}</p>`;
    const s = settings(); draw ? draw(s) : (draw = lines(find("#gain"), s));
    find("#gain-key").innerHTML = s.series[0].at ? "" : s.series.map((l) => `<li><i style="background:${l.colour}"></i><span>${l.name}</span></li>`).join("");
  };
  rows.forEach((r) => (r.onclick = () => choose(r.dataset.model)));
  all("[data-m]").forEach((b) => (b.onclick = () => { measure = b.dataset.m; scale(); }));
  requestAnimationFrame(scale); choose(chosen); check(find("#tenths"), e.tenths);
}
