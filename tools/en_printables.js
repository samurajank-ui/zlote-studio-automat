// Test 3 (angielski): generuje 3 darmowe printables po angielsku – PDF (US Letter), podgląd strony i 3 piny na każdy.
// Uruchom raz (i po zmianie treści): node tools/en_printables.js  → docs/en/<slug>/
// Stronę i kanał RSS (rss-en.xml) buduje src/english.py przy każdym przebudowaniu strony.
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '..'), OUT = path.join(ROOT, 'docs', 'en');
const F = f => 'data:font/woff2;base64,' + fs.readFileSync(path.join(ROOT, 'assets', 'fonts', f)).toString('base64');
const DATA = f => 'data:image/png;base64,' + fs.readFileSync(f).toString('base64');
const FONTS = `@font-face{font-family:Fraunces;font-weight:900;src:url(${F('fraunces-latin-900-normal.woff2')})}
@font-face{font-family:Inter;font-weight:400;src:url(${F('inter-latin-400-normal.woff2')})}
@font-face{font-family:Inter;font-weight:700;src:url(${F('inter-latin-700-normal.woff2')})}`;
const G = '#c9a24a', D = '#113d34', C = '#fbf7ee';
const CSS = `${FONTS}@page{size:Letter;margin:0}*{box-sizing:border-box}body{margin:0;font-family:Inter;color:#222}
.pg{width:8.5in;height:11in;padding:.5in .55in .45in;position:relative;page-break-after:always;overflow:hidden}
h1{font-family:Fraunces;font-weight:900;color:${D};font-size:34px;margin:0 0 4px;letter-spacing:-.5px}
.sub{color:#8a7a52;font-size:12px;text-transform:uppercase;letter-spacing:2px;margin-bottom:14px}
h2{font-size:12px;text-transform:uppercase;letter-spacing:1.5px;color:#fff;background:${D};margin:14px 0 0;padding:5px 9px;border-radius:6px 6px 0 0}
table{width:100%;border-collapse:collapse;font-size:11px}td,th{border:1px solid #d9cfb5;height:23px;padding:2px 6px;text-align:left}
th{background:${C};font-weight:700;color:${D};font-size:10px;text-transform:uppercase;letter-spacing:.8px}
.row{display:flex;gap:14px}.row>div{flex:1}.box{border:1.5px solid ${G};border-radius:10px;padding:8px 10px;min-height:58px}
.box b{display:block;font-size:10px;text-transform:uppercase;letter-spacing:1px;color:#8a7a52}
.foot{position:absolute;bottom:.25in;left:.55in;right:.55in;font-size:9px;color:#9a8f75;display:flex;justify-content:space-between;border-top:1px solid #e6dcc3;padding-top:5px}
.line{border-bottom:1px solid #d9cfb5;height:24px;padding-top:7px}.ck{display:inline-block;width:11px;height:11px;border:1.3px solid ${D};border-radius:3px;vertical-align:-1px;margin-right:6px}
.grid{display:grid;gap:6px}.cell{border:1.3px solid #d9cfb5;border-radius:8px;padding:5px 7px;font-size:10px;color:#8a7a52;height:74px;position:relative}
.cell b{font-family:Fraunces;font-size:18px;color:${D};position:absolute;right:8px;bottom:5px}`;
const foot = t => `<div class="foot"><span>${t} · Free printable for personal use</span><span>zlotestudio.pl/en</span></div>`;
const rows = (n, cols) => Array.from({ length: n }, () => '<tr>' + cols.map(() => '<td></td>').join('') + '</tr>').join('');
const tbl = (cols, n, w) => `<table><tr>${cols.map((c, i) => `<th style="width:${(w || [])[i] || 'auto'}">${c}</th>`).join('')}</tr>${rows(n, cols)}</table>`;

const P = [
  {
    slug: 'monthly-budget-planner', name: 'Monthly Budget Planner',
    pages: [
      `<div class="pg"><div class="sub">Free printable · Month: ________________</div><h1>Monthly Budget Planner</h1>
      <div class="row"><div><h2>Income</h2>${tbl(['Source', 'Expected', 'Actual'], 4, ['50%'])}</div><div><h2>Savings & goals</h2>${tbl(['Goal', 'Amount', 'Done'], 4, ['55%'])}</div></div>
      <h2>Fixed bills</h2>${tbl(['Bill', 'Due date', 'Amount', 'Paid'], 10, ['46%', '18%', '22%'])}
      <h2>Variable spending (plan)</h2>${tbl(['Category', 'Budget', 'Spent', 'Left'], 7, ['46%'])}
      <div class="row" style="margin-top:14px"><div class="box"><b>Total income</b></div><div class="box"><b>Total spending</b></div><div class="box"><b>Left over</b></div></div>
      ${foot('Monthly Budget Planner')}</div>`,
      `<div class="pg"><div class="sub">Write down every purchase – 2 minutes a day</div><h1>Expense Tracker</h1>
      ${tbl(['Date', 'What I bought', 'Category', 'Amount'], 30, ['13%', '45%', '24%'])}
      <div class="row" style="margin-top:12px"><div class="box"><b>Biggest surprise this month</b></div><div class="box"><b>One thing to change next month</b></div></div>
      ${foot('Expense Tracker')}</div>`],
    pins: [['Free Monthly Budget Planner', 'Printable PDF · income, bills & spending on one page'], ['Budget Planner + Expense Tracker', 'Free 2-page printable – print & start today'], ['Where does your money go?', 'Find out with this free budget printable']],
    desc: 'A free 2-page monthly budget printable: income, fixed bills with due dates, variable spending plan, savings goals and a 30-line expense tracker. US Letter PDF, prints fine on A4.',
  },
  {
    slug: 'savings-challenge-tracker', name: '52-Week Savings Challenge Tracker',
    pages: [
      `<div class="pg"><div class="sub">Free printable · Start date: ______________</div><h1>52-Week Savings Challenge</h1>
      <p style="font-size:12px;margin:0 0 10px;color:#555">Save $1 in week 1, $2 in week 2… up to $52. Color each box when you've saved it. Total after 52 weeks: <b>$1,378</b>. Prefer it easier? Start at week 52 and go backwards.</p>
      <div class="grid" style="grid-template-columns:repeat(6,1fr)">${Array.from({ length: 52 }, (_, i) => `<div class="cell">Week ${i + 1}<b>$${i + 1}</b></div>`).join('')}
      <div class="cell" style="grid-column:span 2;background:${C};border-color:${G}">Saved so far<b style="font-size:14px">$______</b></div></div>
      ${foot('52-Week Savings Challenge')}</div>`,
      `<div class="pg"><div class="sub">Free printable</div><h1>Savings Goal Tracker</h1>
      <div class="row"><div class="box"><b>I'm saving for</b></div><div class="box"><b>Target amount</b></div><div class="box"><b>Deadline</b></div></div>
      <p style="font-size:12px;color:#555;margin:12px 0 6px">Each circle = 1% of your goal. Color one in for every 1% you save.</p>
      <div style="display:grid;grid-template-columns:repeat(20,1fr);gap:5px">${Array.from({ length: 100 }, (_, i) => `<div style="aspect-ratio:1;border:1.3px solid ${i % 10 === 9 ? G : '#d9cfb5'};border-radius:50%;font-size:7px;color:#b5a983;display:flex;align-items:center;justify-content:center">${i + 1}</div>`).join('')}</div>
      <h2>Deposits</h2>${tbl(['Date', 'Amount', 'Total so far', 'Note'], 22, ['16%', '18%', '22%'])}
      ${foot('Savings Goal Tracker')}</div>`],
    pins: [['52-Week Savings Challenge', 'Free printable tracker – save $1,378 in a year'], ['Savings Challenge + Goal Tracker', 'Free PDF: color a box every week'], ['Save $1,378 this year', 'Free 52-week challenge printable']],
    desc: 'A free 52-week money saving challenge chart ($1 to $52, $1,378 total) plus a savings goal tracker with 100 circles to color and a deposit log. US Letter PDF, prints fine on A4.',
  },
  {
    slug: 'weekly-meal-planner', name: 'Weekly Meal Planner + Grocery List',
    pages: [
      `<div class="pg"><div class="sub">Free printable · Week of: ______________</div><h1>Weekly Meal Planner</h1>
      <table style="margin-top:8px"><tr><th style="width:14%"></th><th>Breakfast</th><th>Lunch</th><th>Dinner</th><th style="width:16%">Snacks</th></tr>
      ${['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'].map(d => `<tr style="height:78px"><th style="background:${C}">${d}</th><td></td><td></td><td></td><td></td></tr>`).join('')}</table>
      <div class="row" style="margin-top:14px"><div class="box" style="min-height:150px"><b>Prep ahead (Sunday)</b></div><div class="box" style="min-height:150px"><b>Use up first (already in the fridge)</b></div></div>
      ${foot('Weekly Meal Planner')}</div>`,
      `<div class="pg"><div class="sub">Grouped by store section – no more running back</div><h1>Grocery List</h1>
      <div style="columns:2;column-gap:22px">${['Produce', 'Meat & Fish', 'Dairy & Eggs', 'Bakery', 'Pantry', 'Frozen', 'Household', 'Other'].map(s => `<div style="break-inside:avoid;margin-bottom:10px"><h2>${s}</h2>${Array.from({ length: s === 'Produce' || s === 'Pantry' ? 9 : 6 }, () => '<div class="line"><span class="ck"></span></div>').join('')}</div>`).join('')}</div>
      <div class="row"><div class="box"><b>Budget for this trip</b></div><div class="box"><b>Actually spent</b></div></div>
      ${foot('Grocery List')}</div>`],
    pins: [['Free Weekly Meal Planner', 'Printable PDF + grocery list by store section'], ['Meal Plan + Grocery List', 'Free printable – plan a week in 15 minutes'], ['Plan a week of dinners', 'Free meal planner printable with grocery list']],
    desc: 'A free weekly meal planner (breakfast, lunch, dinner, snacks for 7 days, prep-ahead and use-up-first boxes) and a grocery list grouped by store section. US Letter PDF, prints fine on A4.',
  },
];

const BG = [C, '#f3e6c8', '#e3ece6'];
const pin = (p, v, img) => `<html><head><style>${FONTS}body{margin:0;width:1000px;height:1500px;background:${BG[v]};font-family:Inter;overflow:hidden;position:relative}
.top{position:absolute;top:70px;left:70px;right:70px;text-align:center}.lab{display:inline-block;background:${D};color:#fff;font-weight:700;letter-spacing:5px;font-size:28px;padding:14px 30px;border-radius:40px}
.t{font-family:Fraunces;font-weight:900;color:${D};font-size:${p.pins[v][0].length > 24 ? 74 : 86}px;line-height:1.02;margin:34px 0 18px;letter-spacing:-1px}.s{font-size:34px;color:#5b5240}
.im{position:absolute;left:50%;top:${v === 1 ? 560 : 540}px;width:640px;transform:translateX(-50%) rotate(${[-2.5, 0, 2.5][v]}deg);box-shadow:0 30px 70px rgba(0,0,0,.25);border-radius:6px}
.bot{position:absolute;bottom:0;left:0;right:0;background:${D};color:#fff;text-align:center;font-size:32px;padding:30px;font-weight:700}.bot span{color:${G}}</style></head>
<body><div class="top"><span class="lab">FREE PRINTABLE</span><div class="t">${p.pins[v][0]}</div><div class="s">${p.pins[v][1]}</div></div>
<img class="im" src="${img}"><div class="bot">Instant PDF download · <span>zlotestudio.pl/en</span></div></body></html>`;

(async () => {
  const b = await chromium.launch();
  for (const p of P) {
    const dir = path.join(OUT, p.slug); fs.mkdirSync(dir, { recursive: true });
    const pg = await b.newPage({ viewport: { width: 816, height: 1056 }, deviceScaleFactor: 2 });
    await pg.setContent(`<html><head><style>${CSS}</style></head><body>${p.pages.join('')}</body></html>`, { waitUntil: 'load' });
    await pg.evaluate(() => document.fonts.ready);
    await pg.pdf({ path: path.join(dir, p.slug + '.pdf'), format: 'Letter', printBackground: true });
    const shots = [];
    for (let i = 0; i < p.pages.length; i++) {
      const f = path.join(dir, `page-${i + 1}.png`);
      await (await pg.$$('.pg'))[i].screenshot({ path: f });
      shots.push(f);
    }
    const prev = await b.newPage({ viewport: { width: 816, height: 1056 } });
    await prev.setContent(`<body style="margin:0"><img src="${DATA(shots[0])}" style="width:816px"></body>`); await prev.screenshot({ path: path.join(dir, 'preview.jpg'), type: 'jpeg', quality: 82, clip: { x: 0, y: 0, width: 816, height: 1056 } });
    const pp = await b.newPage({ viewport: { width: 1000, height: 1500 } });
    for (let v = 0; v < 3; v++) {
      await pp.setContent(pin(p, v, DATA(shots[v === 1 ? 1 : 0])), { waitUntil: 'load' });
      await pp.evaluate(() => document.fonts.ready);
      await pp.screenshot({ path: path.join(dir, `pin-${v + 1}.jpg`), type: 'jpeg', quality: 85 });
    }
    shots.forEach(f => fs.unlinkSync(f));
    fs.writeFileSync(path.join(dir, 'info.json'), JSON.stringify({ slug: p.slug, name: p.name, desc: p.desc, pins: p.pins, pages: p.pages.length }, null, 1));
    console.log('ok', p.slug);
  }
  await b.close();
})();
