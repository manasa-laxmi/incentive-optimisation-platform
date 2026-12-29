import { lines } from "./charts.js";
import { C, all, find, get, page, pct, rupees, short, whole } from "./core.js";

/* Two campaigns played forward. Each method starts knowing nothing. */
const NAMES = { "A/B test": "A/B test", Bandit: "Bandit", "Bandit with details": "Bandit that looks at the customer" };
const SETS = {
  grocery: { button: "Grocery cashback", unit: "₹ per 1,000 customers", write: short, tell: rupees, sent: [["No offer", "#dbe5ff"], ["Cashback", "coral"]],
    title: "When offers cost money, knowing the customer pays", under: "Profit per 1,000 customers at each point of the campaign",
    lesson: "The A/B test keeps paying cashback to half of everyone. The plain bandit learns that the offer loses money on average, so it slowly stops. Only the bandit that looks at each customer finds the people worth paying." },
  emails: { button: "Clothing emails", unit: "visits per 1,000 customers", write: whole, tell: whole, sent: [["No email", "#dbe5ff"], ["Men's email", "blue"], ["Women's email", "coral"]],
    title: "When one offer suits everyone, a simple bandit is enough", under: "Website visits per 1,000 customers at each point of the campaign",
    lesson: "The men's email works about as well or better for almost everyone. The plain bandit settles on it quickly. Looking at each customer adds nothing here, so the simpler method is the right choice." },
};
let chosen = "grocery";

export default async function learn(here) {
  const d = await get("/api/live-testing");
  if (!here()) return;
  const data = { grocery: d.grocery.methods, emails: d.emails }, line = { "A/B test": "#8b98bd", Bandit: C.blue, "Bandit with details": C.coral };
  const EXPECTED = ["Yes", "No", "Unclear", "Yes", "No"], ASKED = ["Women's email: model beats random order", "Women's email: model beats a simple rule", "Men's email: model beats random order", "Bandit beats an A/B test", "Customer details help the bandit"];
  page.innerHTML = `<div class="pick ways" role="group" aria-label="Campaign"><i></i>${Object.entries(SETS).map(([k, s]) => `<button type="button" data-set="${k}">${s.button}</button>`).join("")}</div>
    <div class="grid"><section class="card race"><h2 id="title"></h2><p class="soft" id="under"></p><div id="race"></div><ul class="key">${Object.entries(NAMES).map(([k, n]) => `<li><i style="background:${line[k]}"></i><span>${n}</span></li>`).join("")}</ul>
      <div class="play"><button type="button" class="button" id="run">Run the campaign</button><input type="range" id="at" min="0" max="50" aria-label="Campaign progress"><output id="done"></output></div></section>
    <section class="card sent"><div><h2>What each method is sending</h2><p class="soft" id="when"></p></div><div id="mixes" style="display:grid;gap:18px"></div><ul class="key" id="kinds"></ul><p class="lesson" id="lesson"></p></section>
    <section class="card second"><h2>The same method on a second company's data</h2><p class="soft">${whole(d.customers)} customers of a clothing shop, set aside until the questions were written down. A yes needs the whole range above zero.</p>
      <table><thead><tr><th>Question</th><th>Expected</th><th>Likely range</th><th>Answer</th></tr></thead><tbody>${d.questions.map((q, i) => { const [, l, h] = q.result, f = (n) => (n < 0 ? "−" : "") + Math.abs(n).toFixed(1); return `<tr><td>${ASKED[i]}</td><td>${EXPECTED[i]}</td><td>${f(l)} to ${f(h)} ${i < 3 ? "Qini" : "visits"}</td><td><b class="${l > 0 ? "pass" : "no"}">${l > 0 ? "Yes" : "No"}</b></td></tr>`; }).join("")}</tbody></table></section>
    <section class="card learned"><h2>What the second test taught us</h2><p><b>The method carries over.</b> With the same settings, it found the people the women's email changes.</p><p><b>It isn't always needed.</b> A simple rule did as well: send it to people who bought women's clothes before.</p><p><b>Some offers have nothing to target.</b> Almost everyone reacts to the men's email in the same way.</p></section></div>
    <p class="foot">Each campaign is a replay of a real random experiment, repeated on many reshuffled groups of customers and averaged. The bandit chooses for each customer, and learns only when its choice matches what that customer really received. Grocery figures assume ₹150 profit, ₹10 cashback and ₹0.25 a message.</p>`;
  let at = 50, draw, timer;
  const settings = () => { const s = SETS[chosen], m = data[chosen]; return { height: 300, left: 64, under: "Campaign progress", moment: "At", stop: at / 50, stopWords: "", write: s.write, tell: s.tell, label: `${s.under}, for three methods`, series: ["Bandit with details", "Bandit", "A/B test"].map((k) => ({ name: NAMES[k], values: m[k].path, colour: line[k], wide: k === "Bandit with details" ? 3 : 2.4 })) }; };
  const moment = (smooth) => {
    const s = SETS[chosen], m = data[chosen], slide = find("#at");
    slide.value = at; slide.style.setProperty("--at", at * 2 + "%"); find("#done").textContent = pct(at / 50); find("#when").textContent = at === 0 ? "At the start, nothing is known" : at === 50 ? "At the end of the campaign" : `After ${pct(at / 50)} of the campaign`;
    if (!find("#mixes").children.length) find("#mixes").innerHTML = Object.keys(NAMES).map((k) => `<div class="mix" data-mix="${k}"><span>${NAMES[k]}</span><b></b><div class="stack" role="img"></div></div>`).join("");
    all("[data-mix]").forEach((el) => { const v = m[el.dataset.mix], stack = find(".stack", el); if (stack.children.length !== s.sent.length) stack.innerHTML = s.sent.map(([, c]) => `<i style="background:${C[c] || c}"></i>`).join(""); all("i", stack).forEach((b, i) => (b.style.width = v.sent[i][at] * 100 + "%")); find("b", el).textContent = s.tell(v.path[at]); stack.setAttribute("aria-label", s.sent.map(([n], i) => `${n} ${pct(v.sent[i][at])}`).join(", ")); });
    draw && draw.at(at / 50);
  };
  const halt = () => { clearInterval(timer); timer = null; find("#run").textContent = "Run the campaign"; };
  const show = () => {
    const s = SETS[chosen]; all("[data-set]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.set === chosen));
    find("#title").textContent = s.title; find("#under").textContent = s.under; find("#lesson").textContent = s.lesson;
    find("#kinds").innerHTML = s.sent.map(([n, c]) => `<li><i style="background:${C[c] || c}"></i><span>${n}</span></li>`).join("");
    draw ? draw(settings()) : (draw = lines(find("#race"), settings())); moment();
  };
  all("[data-set]").forEach((b) => (b.onclick = () => { halt(); chosen = b.dataset.set; at = 50; show(); }));
  find("#at").oninput = (e) => { halt(); at = +e.target.value; moment(); };
  find("#run").onclick = () => {
    if (timer) return halt();
    if (at === 50) at = 0;
    find("#run").textContent = "Pause"; moment();
    timer = setInterval(() => { if (!here()) return clearInterval(timer); at++; moment(); if (at >= 50) halt(); }, 130);
  };
  show();
}
