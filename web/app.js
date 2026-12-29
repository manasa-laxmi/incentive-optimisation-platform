/* The frame around every screen: the menu, the current offer and moving between screens. */
import { LOGO, NAV } from "./art.js";
import { find, forget, offer, page, query, quiet, rupees, small } from "./core.js";
import customers from "./customers.js";
import home from "./home.js";
import how from "./how.js";
import learn from "./learn.js";
import models from "./models.js";
import plan from "./plan.js";
import score from "./score.js";

const SCREENS = { home: [home, "Home", true], plan: [plan, "Plan a campaign", true], customers: [customers, "Customers"], score: [score, "Score customers"], models: [models, "Models"], learn: [learn, "Live testing"], how: [how, "How it works"] };
const side = document.querySelector("#side"), top = document.querySelector("#top");
side.innerHTML = `<a class="logo" href="#home">${LOGO}<span>Incentive Optimisation</span></a>
  <nav aria-label="Main"><i class="glide"></i>${Object.entries(SCREENS).map(([k, s]) => `<a href="#${k}">${NAV[k]}<span>${s[1]}</span></a>`).join("")}</nav>
  <a class="ticket" href="#plan"><span>Current offer</span><b></b><small></small><em>Change offer</em></a>`;

function ticket() {
  find(".ticket b", side).textContent = offer.cashback ? `${small(offer.cashback)} cashback` : "Message only";
  find(".ticket small", side).innerHTML = `${small(offer.value)} profit per extra purchase<br>${offer.budget === null ? "No budget limit" : `${rupees(offer.budget)} budget`}`;
  const link = find("#download", top);
  if (link) link.href = "/api/list.csv?" + query();
}
document.addEventListener("offer", ticket);

/* Slides the highlight behind the menu to the current screen. */
function glide() {
  const on = find("nav a[aria-current]", side), g = find(".glide", side);
  if (on) Object.assign(g.style, { width: on.offsetWidth + "px", height: on.offsetHeight + "px", transform: `translate(${on.offsetLeft}px, ${on.offsetTop}px)` });
}

let leave = () => {}, visit = 0;
async function go() {
  const name = location.hash.slice(1) in SCREENS ? location.hash.slice(1) : "home", [screen, title, list] = SCREENS[name], me = ++visit;
  leave(); forget(); quiet();
  let here = true; leave = () => (here = false);
  side.querySelectorAll("nav a").forEach((a) => (a.hash === "#" + name ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
  glide();
  document.title = name === "home" ? "Incentive Optimisation Platform" : `${title} | Incentive Optimisation Platform`;
  top.innerHTML = `<h1>${title}</h1>${list ? `<a class="button" id="download">Download contact list</a>` : ""}`;
  page.className = name; page.innerHTML = ""; scrollTo(0, 0); ticket();
  try { await screen(() => here); } catch (e) { if (me === visit) { page.innerHTML = `<div class="card error"><h2>This screen couldn't load</h2><p></p></div>`; find("p").textContent = e.message; } }
}
addEventListener("hashchange", () => { go(); page.focus({ preventScroll: true }); });
addEventListener("resize", glide);
document.fonts.ready.then(go);
