// Grafiki pakietu „Domowe finanse” (3 poradniki w jednym PDF): 2 piny (docs/pakiet-domowe-finanse/pin-1.jpg, pin-2.jpg) i kwadratowa okładka do sklepu (okladka.jpg).
// Uruchom raz: node tools/pakiet_grafiki.js
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '..'), OUT = path.join(ROOT, 'docs', 'pakiet-domowe-finanse');
const b64 = (f, t) => `data:${t};base64,` + fs.readFileSync(f).toString('base64');
const F = f => b64(path.join(ROOT, 'assets', 'fonts', f), 'font/woff2');
const C = id => b64(path.join(ROOT, 'docs', 'blog', 'covers', id + '.png'), 'image/png');
const FONTS = `@font-face{font-family:Fr;font-weight:900;src:url(${F('fraunces-latin-900-normal.woff2')});unicode-range:U+0000-00FF}
@font-face{font-family:Fr;font-weight:900;src:url(${F('fraunces-latin-ext-900-normal.woff2')});unicode-range:U+0100-024F,U+2000-206F}
@font-face{font-family:In;font-weight:400;src:url(${F('inter-latin-400-normal.woff2')});unicode-range:U+0000-00FF}
@font-face{font-family:In;font-weight:400;src:url(${F('inter-latin-ext-400-normal.woff2')});unicode-range:U+0100-024F,U+2000-206F}
@font-face{font-family:In;font-weight:700;src:url(${F('inter-latin-700-normal.woff2')});unicode-range:U+0000-00FF}
@font-face{font-family:In;font-weight:700;src:url(${F('inter-latin-ext-700-normal.woff2')});unicode-range:U+0100-024F,U+2000-206F}`;
const fan = (w, top) => ['budzet', 'oszczedzanie', 'gotowanie'].map((id, i) =>
  `<img src="${C(id)}" style="position:absolute;width:${w}px;left:50%;top:${top + (i === 1 ? -30 : 0)}px;transform:translateX(${(i - 1) * w * 0.84 - w / 2}px) rotate(${(i - 1) * 7}deg);z-index:${i === 1 ? 3 : 1};border-radius:10px;box-shadow:0 26px 60px rgba(0,0,0,.35)">`).join('');
const sheets = (top) => `<div style="position:absolute;left:0;right:0;top:${top}px;display:flex;justify-content:center;gap:16px">${['📘 3 poradniki w 1 pliku', '🗓 Plan na 4 tygodnie', '⚡ PDF od razu'].map(t => `<span style="background:#fff;color:#113d34;font:700 26px In;padding:12px 18px;border-radius:12px;box-shadow:0 8px 20px #0002">${t}</span>`).join('')}</div>`;
const pages = [
  ['pin-1.jpg', 1000, 1500, `<div class="lab">PAKIET · 3 PORADNIKI PDF</div><div class="t" style="top:150px">Domowe finanse<br>w jednym pakiecie</div>
   <div class="s" style="top:390px">Budżet · oszczędzanie · tanie gotowanie</div>${fan(330, 540)}${sheets(1150)}
   <div class="bot">Budżet + oszczędzanie + gotowanie · <b>zlotestudio.pl</b></div>`],
  ['pin-2.jpg', 1000, 1500, `<div class="lab">PLAN NA 4 TYGODNIE</div><div class="t" style="top:150px">Wiesz, ile wydajesz.<br>Jesz taniej.<br>Odkładasz.</div>
   ${fan(310, 660)}${sheets(1200)}<div class="bot">Pakiet „Domowe finanse” · <b>zlotestudio.pl</b></div>`],
  ['okladka.jpg', 1600, 1600, `<div class="lab" style="top:90px;font-size:30px">PAKIET · 3 PORADNIKI PDF W JEDNYM PLIKU</div><div class="t" style="top:170px;font-size:110px">Domowe finanse</div>
   <div class="s" style="top:330px;font-size:42px">Budżet · oszczędzanie · tanie gotowanie</div>${fan(420, 470)}${sheets(1250).replace(/26px/g, '34px')}`],
];
(async () => {
  const b = await chromium.launch();
  for (const [name, w, h, inner] of pages) {
    const p = await b.newPage({ viewport: { width: w, height: h } });
    await p.setContent(`<html><head><style>${FONTS}body{margin:0;width:${w}px;height:${h}px;position:relative;overflow:hidden;font-family:In;
background:radial-gradient(circle at 50% 45%,#1d5a4c,#113d34 70%);color:#f7f1e2}
.lab{position:absolute;top:70px;left:0;right:0;text-align:center;color:#e6c36a;font:700 26px In;letter-spacing:5px}
.t{position:absolute;left:40px;right:40px;text-align:center;font:900 92px/1.02 Fr;color:#fff}.s{position:absolute;left:0;right:0;text-align:center;font:400 36px In;color:#e9dfc6}
.bot{position:absolute;bottom:0;left:0;right:0;background:#e6c36a;color:#113d34;text-align:center;font:400 32px In;padding:28px}</style></head><body>${inner}</body></html>`, { waitUntil: 'load' });
    await p.evaluate(() => document.fonts.ready);
    await p.screenshot({ path: path.join(OUT, name), type: 'jpeg', quality: 88 });
  }
  await b.close(); console.log('ok');
})();
