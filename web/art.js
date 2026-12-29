/* Small drawings, all made from the same few shapes and colours. */
const D = "#16256b", B = "#2f5be0", S = "#8fb0ff", P = "#dbe5ff", O = "#ee5a45", W = "#fff";
const art = (w, h, inside) => `<svg class="art" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" aria-hidden="true">${inside}</svg>`;
const ticket = (x, y, w, h, fill, n = 6) => { const m = y + h / 2; return `<path d="M${x + 6} ${y}h${w - 12}a6 6 0 0 1 6 6V${m - n}a${n} ${n} 0 0 0 0 ${2 * n}V${y + h - 6}a6 6 0 0 1-6 6H${x + 6}a6 6 0 0 1-6-6V${m + n}a${n} ${n} 0 0 0 0-${2 * n}V${y + 6}a6 6 0 0 1 6-6z" fill="${fill}"/>`; };

/* A person from the chest up: skin, hair and shirt colours, and one of three hair styles. */
const face = (x, y, z, skin, hair, shirt, style = 0) => `<g transform="translate(${x} ${y}) scale(${z})">
  ${style === 1 ? `<path d="M-13 0c0-19 26-19 26 0v14c0 4-26 4-26 0z" fill="${hair}"/>` : ""}
  <path d="M-21 42c0-15 8-22 21-22s21 7 21 22z" fill="${shirt}"/><path d="M-5 10h10v11c0 6-10 6-10 0z" fill="${skin}"/><path d="M-5 14c3 3 7 3 10 0v3c-3 3-7 3-10 0z" fill="#000" opacity=".06"/>
  <circle cy="1" r="11" fill="${skin}"/>
  ${style === 0 ? `<path d="M-12 1c-2-16 8-17 13-15 9-1 13 6 11 15-2-6-6-8-10-8-5 2-11 1-14 8z" fill="${hair}"/>` : style === 1 ? `<path d="M-12 3c-1-15 23-17 24 0-4-3-8-6-10-9-3 5-8 7-14 9z" fill="${hair}"/>` : `<path d="M-12 0c0-16 24-16 24 0-3-4-6-5-12-5s-9 1-12 5z" fill="${hair}"/><circle cx="0" cy="-14" r="5" fill="${hair}"/>`}
</g>`;
const K1 = "#c98b66", K2 = "#8d5a3c", K3 = "#efc3a2", H = "#1b2247", H2 = "#5a3424";
const phone = (x, y, fill, inside) => `<rect x="${x}" y="${y}" width="28" height="42" rx="5" fill="${D}"/><rect x="${x + 2.5}" y="${y + 4}" width="23" height="33" rx="2.500" fill="${fill}"/>${inside}`;
const soft = (d) => `<path d="${d}" fill="${P}" opacity=".6"/>`;

export const ART = {
  split: art(168, 120, `${soft("M20 88C2 60 24 22 62 20c30-12 82-10 92 22 10 30-8 60-46 62-32 6-72 8-88-16z")}
    ${face(40, 60, 1.1, K1, H, B, 0)}
    <path d="M70 60h10c10 0 8-26 20-26M80 60c10 0 8 28 20 28" fill="none" stroke="${S}" stroke-width="3" stroke-linecap="round"/>
    ${phone(108, 8, W, `<rect x="113" y="16" width="18" height="12" rx="2.500" fill="${O}"/><path d="M117 22h10" stroke="${W}" stroke-width="2" stroke-linecap="round"/><path d="M114 33h16" stroke="${S}" stroke-width="2.400" stroke-linecap="round"/>`)}
    ${phone(108, 66, W, `<path d="M114 77h16M114 84h11" stroke="${P}" stroke-width="2.400" stroke-linecap="round"/>`)}<circle cx="139" cy="12" r="7.500" fill="${O}"/><path d="M139 8.500v4.200M139 15.400v.100" stroke="${W}" stroke-width="2" stroke-linecap="round"/>`),
  crowd: art(168, 120, `${soft("M14 84C4 50 36 26 78 24c42-6 80 14 78 48-2 26-38 32-70 32-34 0-64 2-72-20z")}
    ${face(38, 56, 0.98, K3, H2, S, 1)}${face(136, 57, 0.95, K2, H, S, 0)}
    <path d="M103 80c7-8 8-18 7-32" fill="none" stroke="${O}" stroke-width="10" stroke-linecap="round"/><circle cx="110" cy="45" r="6" fill="${K1}"/>
    ${face(84, 50, 1.3, K1, H, O, 2)}<path d="m116 28 4-8M124 34l8-4M108 27l-1-8" stroke="${O}" stroke-width="2.800" stroke-linecap="round"/>`),
  learn: art(168, 120, `${soft("M16 76C8 40 44 14 90 18c44 0 70 26 64 56-6 30-42 30-74 30-32 2-58-2-64-28z")}
    <rect x="66" y="14" width="86" height="62" rx="6" fill="${W}" stroke="${D}" stroke-width="3"/><path d="M76 64c12-1 16-26 30-26 11 0 14 7 34 3" fill="none" stroke="${B}" stroke-width="3.200" stroke-linecap="round"/>
    ${[[79, 58], [89, 54], [98, 43], [112, 40], [126, 44], [138, 36]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="3" fill="${O}"/>`).join("")}<path d="M109 76v20M94 98h30" stroke="${D}" stroke-width="3.500" stroke-linecap="round"/>
    <path d="M52 84c8-4 12-12 16-20" fill="none" stroke="${B}" stroke-width="9" stroke-linecap="round"/><circle cx="69" cy="62" r="5" fill="${K2}"/>${face(36, 62, 1.12, K2, H, B, 1)}`),
  stop: art(168, 120, `${soft("M12 80C6 44 40 20 84 20c46 0 78 24 72 58-4 22-40 26-72 26S16 104 12 80z")}
    <path d="M10 104C40 98 56 54 86 54s44 34 74 50z" fill="${S}"/><path d="M10 104C36 99 52 66 68 58c6 16-6 30 6 46z" fill="${B}" opacity=".28"/>
    <path d="M86 56V14" stroke="${D}" stroke-width="3.500" stroke-linecap="round"/><path d="M88 15h31l-8 9.500 8 9.500H88z" fill="${O}"/>
    ${[[28, 97], [42, 87], [54, 74], [66, 62]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="3.200" fill="${W}"/>`).join("")}`),
  lock: art(168, 120, `${soft("M16 74C10 38 46 16 86 18c42 0 72 24 68 56-4 28-38 30-70 30s-64-2-68-30z")}
    <rect x="34" y="30" width="72" height="68" rx="6" fill="${W}" stroke="${D}" stroke-width="3"/>${[45, 62, 79].map((y) => `<circle cx="48" cy="${y}" r="5" fill="${S}"/><path d="M60 ${y}h32" stroke="${P}" stroke-width="4" stroke-linecap="round"/>`).join("")}
    <path d="M104 66V55a14 14 0 0 1 28 0v11" fill="none" stroke="${D}" stroke-width="5"/><rect x="94" y="64" width="48" height="38" rx="7" fill="${O}"/><circle cx="118" cy="80" r="5" fill="${W}"/><path d="M118 82v9" stroke="${W}" stroke-width="4" stroke-linecap="round"/>`),
  list: art(168, 120, `${soft("M14 78C6 42 42 18 84 18c44-2 76 22 70 56-4 28-40 30-72 30-32 0-62 0-68-26z")}
    <rect x="70" y="16" width="64" height="84" rx="7" fill="${W}" stroke="${D}" stroke-width="3"/><rect x="88" y="10" width="28" height="12" rx="5" fill="${D}"/>
    ${[38, 57, 76].map((y, k) => `<circle cx="84" cy="${y}" r="6" fill="${k === 1 ? S : O}"/>${k === 1 ? "" : `<path d="m81 ${y} 2.200 2.200 4-4.400" fill="none" stroke="${W}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>`}<path d="M97 ${y}h${k === 1 ? 18 : 26}" stroke="${P}" stroke-width="4.500" stroke-linecap="round"/>`).join("")}
    ${face(42, 62, 1.12, K3, H2, B, 0)}`),
};

/* One small picture per model, showing how it works. */
const node = (x, y, c, r = 7) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${c}"/>`, wire = (d, c = S) => `<path d="${d}" fill="none" stroke="${c}" stroke-width="2.500" stroke-linecap="round"/>`;
const tree = (x, y, s, c = B) => `<g transform="translate(${x} ${y}) scale(${s})">${wire("M0 0-18 22M0 0 18 22M-18 22-27 44M-18 22-9 44M18 22 9 44M18 22 27 44")}${node(0, 0, D)}${node(-18, 22, c)}${node(18, 22, c)}${node(-27, 44, P, 6)}${node(-9, 44, S, 6)}${node(9, 44, P, 6)}${node(27, 44, O, 6)}</g>`;
export const MODEL_ART = {
  "Likely buyers (logistic)": art(132, 84, `${wire("M12 74h108M12 74V8", D)}<path d="M18 66c34 0 40-2 50-24s18-26 46-26" fill="none" stroke="${B}" stroke-width="4" stroke-linecap="round"/>${node(34, 65, P, 5)}${node(52, 60, S, 5)}${node(86, 22, S, 5)}${node(106, 16, O, 5)}`),
  "Likely buyers (trees)": art(132, 84, tree(66, 14, 1.25)),
  "S-learner": art(132, 84, `${wire("M22 22C44 22 40 42 58 42M22 62c22 0 18-20 36-20M74 42h30")}${ticket(8, 12, 28, 19, O, 3)}<rect x="8" y="53" width="28" height="19" rx="5" fill="${W}" stroke="${S}" stroke-width="2.200" stroke-dasharray="3 3"/>${node(66, 42, B, 15)}<rect x="99" y="31" width="24" height="22" rx="6" fill="${D}"/><path d="M105 42h12" stroke="${W}" stroke-width="3" stroke-linecap="round"/>`),
  "T-learner": art(132, 84, `${wire("M34 22h20M34 62h20M74 22c18 0 14 20 28 20M74 62c18 0 14-20 28-20")}${ticket(8, 12, 28, 19, O, 3)}<rect x="8" y="53" width="28" height="19" rx="5" fill="${W}" stroke="${S}" stroke-width="2.200" stroke-dasharray="3 3"/>${node(64, 22, B, 13)}${node(64, 62, B, 13)}<rect x="99" y="31" width="24" height="22" rx="6" fill="${D}"/><path d="M105 42h12" stroke="${W}" stroke-width="3" stroke-linecap="round"/>`),
  "X-learner": art(132, 84, `${wire("M22 20C44 20 46 64 68 64M22 64c22 0 24-44 46-44M80 20c18 0 14 22 28 22M80 64c18 0 14-22 28-22")}${node(20, 20, B, 12)}${node(20, 64, B, 12)}${node(74, 20, S, 12)}${node(74, 64, S, 12)}${node(112, 42, O, 11)}`),
  "Uplift tree (own code)": art(132, 84, tree(66, 14, 1.25, S)),
  "Causal forest (own code)": art(132, 84, `${tree(24, 34, 0.7)}${tree(108, 34, 0.7)}${tree(66, 10, 0.76, O)}`),
  "Neural network (PyTorch)": art(132, 84, `${[14, 42, 70].flatMap((a) => [14, 42, 70].map((b) => wire(`M16 ${a}L52 ${b}`, P))).join("")}${[14, 42, 70].flatMap((a) => [26, 58].map((b) => wire(`M52 ${a}L88 ${b}`, P))).join("")}${wire("M88 26h30M88 58h30")}${[14, 42, 70].map((y) => node(16, y, S) + node(52, y, B)).join("")}${node(88, 26, B)}${node(88, 58, B)}${node(118, 26, D)}${node(118, 58, O)}`),
  "Average of four": art(132, 84, `${[12, 32, 52, 72].map((y) => wire(`M22 ${y}C56 ${y} 60 42 92 42`)).join("")}${[12, 32, 52, 72].map((y, i) => node(20, y, [B, S, D, B][i], 8)).join("")}${node(98, 42, O, 16)}<path d="M90 38h16M90 46h16" stroke="${W}" stroke-width="3" stroke-linecap="round"/>`),
};

/* Menu pictures: plain outlines in the colour of their label. */
const nav = (inside) => `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${inside}</svg>`;
export const NAV = {
  home: nav(`<path d="M3.5 11.500 12 4l8.500 7.500M6 9.800V20h12V9.800M10 20v-5.500h4V20"/>`),
  learn: nav(`<path d="M9.500 3.500h5M10.500 3.500v6L5 18.500a1.500 1.500 0 0 0 1.300 2h11.400a1.500 1.500 0 0 0 1.300-2l-5.500-9v-6M7.500 15h9"/>`),
  plan: nav(`<path d="M4 7h8.800M17.200 7H20M4 17h2.800M11.200 17H20"/><circle cx="15" cy="7" r="2.200"/><circle cx="9" cy="17" r="2.200"/>`),
  customers: nav(`<circle cx="9" cy="8" r="3.500"/><path d="M2.500 20a6.500 6.500 0 0 1 13 0M16 4.800a3.500 3.500 0 0 1 0 6.400M18 14.500a6.500 6.500 0 0 1 3.500 5.500"/>`),
  score: nav(`<circle cx="10" cy="8" r="3.500"/><path d="M3.500 20a6.500 6.500 0 0 1 9.500-5.800M18 14v6M15 17h6"/>`),
  models: nav(`<path d="M4 4v16h16M8.500 16v-4M13 16V8M17.500 16v-6"/>`),
  how: nav(`<path d="M12 6.500C9.500 4.700 6.500 4.500 4 5v13.500c2.500-.5 5.500-.3 8 1.500 2.500-1.800 5.500-2 8-1.500V5c-2.500-.5-5.500-.3-8 1.500zM12 6.500V20"/>`),
};
export const LOGO = `<svg viewBox="0 0 28 28" width="30" height="30" aria-hidden="true"><rect width="28" height="28" rx="7" fill="#2f5be0"/><path d="M7.700 20.500v-3M14 20.500v-7" stroke="#fff" stroke-width="3.800" stroke-linecap="round"/><path d="M20.300 20.500v-12" stroke="#ff8a76" stroke-width="3.800" stroke-linecap="round"/></svg>`;
