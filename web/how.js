import { ART } from "./art.js";
import { bars } from "./charts.js";
import { C, find, get, page, pct, whole } from "./core.js";

export default async function how(here) {
  const e = await get("/api/evidence");
  if (!here()) return;
  const x = e.experiment.average_effect, top = e.final.top_20, plan = e.final.policies.find((p) => p.policy === "Our plan"), everyone = e.final.policies.find((p) => p.policy === "Contact everyone"), low = e.visits[0], high = e.visits.at(-1);
  const step = (n, art, title, words, side = "") => `<li class="step"><div class="pic">${ART[art]}</div><div class="words"><h2>${n}. ${title}</h2>${words}</div><div class="proof">${side}</div></li>`;
  page.innerHTML = `<div class="lead"><h2>Find the people an offer changes, not the people who buy</h2><p>Most people who use an offer would have bought anyway. This app predicts who wouldn't have, and contacts only the ones worth the cost.</p></div>
    <ol class="steps card">
      ${step(1, "split", "Start with a fair experiment", `<p>A grocery chain sent a text offer to a random half of ${whole(e.experiment.group_sizes.offered + e.experiment.group_sizes.not_offered)} customers. The split was random, so any difference afterwards was caused by the offer.</p>`, `<h3>Bought after the campaign</h3><div class="bars" id="b1"></div>`)}
      ${step(2, "crowd", "Notice who really changed", `<p>The offer added only ${(x.plain.effect * 100).toFixed(1)} buyers in every 100. The most frequent shoppers changed least, because ${pct(high.bought_if_not)} of them were buying anyway.</p>`, `<h3>Extra buyers per 100 contacted</h3><div class="bars" id="b2"></div>`)}
      ${step(3, "learn", "Teach models to predict the change", `<p>An ordinary model predicts who will buy. An uplift model predicts how much the offer <b>changes</b> that chance, by comparing similar people who did and didn't get it.</p><a class="link" href="#models">Compare the models</a>`, `<h3>Extra purchases per 1,000, contacting the best 200</h3><div class="bars" id="b3"></div>`)}
      ${step(4, "stop", "Decide where to stop", `<p>Contact someone only if the extra profit expected from them is more than their cashback and message. With an offer that costs almost nothing, that means nearly everyone.</p><a class="link" href="#plan">Try other amounts</a>`, `<h3>Is one customer worth it?</h3><p class="sumline"><span>Change in their chance × profit</span><span>Cashback if they buy</span><span>Message</span></p>`)}
      ${step(5, "lock", "Check it on people it never saw", `<p>One in five customers was locked away until the end. The plan earned ₹${whole(plan.profit)} per 1,000 of them. Contacting everyone would have ${everyone.profit < 0 ? "lost" : "earned"} ₹${whole(Math.abs(everyone.profit))}.</p><a class="link" href="#models">See the final test</a>`, `<h3>Extra purchases per 1,000, contacting 20%</h3><div class="bars" id="b4"></div>`)}
    </ol>
    <section class="limits"><div>${ART.list}</div><div><h2>What it can't tell you</h2><ul><li><b>Whether cashback works like a text message.</b> The experiment only tested a message.</li><li><b>What happens with customers who had already left.</b> Everyone here had shopped in the last few weeks.</li><li><b>Whether it would work the same in India.</b> The shoppers were customers of a Russian grocery chain in 2019.</li><li><b>What one person would really do.</b> Only averages over groups can be checked.</li></ul></div></section>`;
  const gain = (m) => e.models.find((r) => r.model === m).gain_20, row = (name, value, colour, text = value.toFixed(1), most) => ({ name, value, colour, text, most });
  const sets = {
    b1: [row("Got the offer", x.bought_if_offered * 100, C.coral, pct(x.bought_if_offered, 1), 100), row("Didn't get it", x.bought_if_not * 100, C.blue, pct(x.bought_if_not, 1), 100)],
    b2: [row("Least frequent shoppers", low.effect * 100, C.coral), row("Most frequent shoppers", high.effect * 100, C.idle)],
    b3: [row("Our model", gain("Average of four"), C.coral), row("Random", e.model_curves.Random[20], C.idle), row("Likely buyers", gain("Likely buyers (trees)"), C.blue)],
    b4: [row("Our model", top.ours, C.coral), row("Random", top.random, C.idle), row("Likely buyers", top.likely_buyers, C.blue)],
  };
  /* Each picture fills in when you reach it. */
  const seen = new IntersectionObserver((list) => list.forEach((i) => { if (i.isIntersecting) { bars(i.target, sets[i.target.id]); seen.unobserve(i.target); } }), { rootMargin: "0px 0px -60px" });
  for (const id in sets) { const box = find("#" + id); box.style.minHeight = sets[id].length * 46 + "px"; seen.observe(box); }
}
