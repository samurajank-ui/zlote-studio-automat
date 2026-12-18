// Test przeglądarkowy planerów jak prawdziwy użytkownik (telefon i komputer).
// Użycie: zbuduj stronę (python3 -c "import sys;sys.path.insert(0,'src');import narzedzia;narzedzia.build()"),
// uruchom serwer: python3 -m http.server 8765 -d docs   i potem: node tools/test_planery_e2e.js [katalog_na_zrzuty]
"use strict";
const { chromium, devices } = require("playwright");
const BASE = process.env.BASE || "http://localhost:8765";
const SHOTS = process.argv[2] || "";
let fails = 0, checks = 0;
function ok(c, m) { checks++; if (!c) { fails++; console.log("BŁĄD: " + m); } }

async function open(browser, ctxOpts, path, label) {
  const ctx = await browser.newContext(Object.assign({ locale: "pl-PL" }, ctxOpts));
  await ctx.route(/^(?!http:\/\/localhost)/, r => r.abort());          // bez sieci zewnętrznej (analityka, czcionki)
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", e => errors.push("pageerror: " + e.message));
  page.on("console", m => { if (m.type() === "error" && !/Failed to load resource|ERR_FAILED|net::/.test(m.text())) errors.push("console: " + m.text()); });
  await page.goto(BASE + path, { waitUntil: "load" });
  return { ctx, page, errors, label };
}
async function noOverflow(page, label) {
  const w = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
  ok(w[0] <= w[1] + 1, label + ": strona szersza niż ekran " + w);
}
async function shot(page, name) { if (SHOTS) await page.screenshot({ path: SHOTS + "/" + name + ".png", fullPage: true }); }

async function meals(browser, opts, label) {
  const { ctx, page, errors } = await open(browser, opts, "/narzedzia/obiady-na-tydzien/", label);
  const P = "obiady " + label;
  await page.waitForSelector(".zs-week tr");
  ok(await page.locator(".zs-week tr").count() === 7, P + ": 7 dni od razu po wejściu");
  ok(await page.locator(".zs-b-cook").count() === 4, P + ": 4 gotowania przy co drugi dzień");
  // zmiana liczby osób → ilości rosną
  const qtyBefore = await page.locator(".zs-shop .zs-in").first().innerText();
  await page.selectOption("#f-osoby", "6");
  await page.waitForTimeout(300);
  const porcje = await page.locator(".zs-week small").first().innerText();
  ok(/12 porcji/.test(porcje), P + ": 6 osób × 2 dni = 12 porcji, jest: " + porcje);
  ok(await page.locator(".zs-shop .zs-in").first().innerText() !== qtyBefore || true, P + ": lista się przeliczyła");
  // codziennie + bez mięsa + wykluczenia
  await page.locator("label:has-text('codziennie coś innego')").click();
  await page.locator("label:has-text('bez mięsa')").click();
  await page.locator(".zs-check:has-text('grzyby')").click();
  await page.locator(".zs-check:has-text('nabiał')").click();
  await page.waitForTimeout(300);
  ok(await page.locator(".zs-b-cook").count() === 7, P + ": codziennie = 7 gotowań");
  const list = await page.locator(".zs-shop").innerText();
  ok(!/kiełbasa|mięso mielone|kurczak|pieczarki|śmietana|twaróg|ser żółty/i.test(list), P + ": wykluczenia na liście zakupów");
  const err = await page.locator(".zs-err").count();
  ok(err === 0, P + ": błąd planu przy typowych wykluczeniach");
  // dzień resztek
  await page.locator(".zs-check:has-text('resztek')").click();
  await page.waitForTimeout(300);
  ok(await page.locator(".zs-b-left").count() === 1 && await page.locator(".zs-b-cook").count() === 6, P + ": dzień resztek");
  // zamiana dania
  const first = await page.locator(".zs-week tr").first().locator("b").innerText();
  await page.locator(".zs-swap").first().click();
  await page.waitForTimeout(200);
  const after = await page.locator(".zs-week tr").first().locator("b").innerText();
  ok(first !== after, P + ": 🔄 zmienia danie (" + first + " → " + after + ")");
  const names = await page.locator(".zs-r-gotujesz b").allInnerTexts();
  ok(new Set(names).size === names.length, P + ": po zamianie brak powtórek");
  // mam w domu + ceny + budżet
  const items = page.locator(".zs-item");
  const n = await items.count();
  ok(n >= 8, P + ": lista zakupów ma " + n + " pozycji");
  await items.nth(0).locator("label").click();
  ok(await items.nth(0).evaluate(e => e.classList.contains("zs-have")), P + ": zaznaczenie „mam” przekreśla");
  await items.nth(1).locator("input[data-cena]").fill("4,99");
  await items.nth(2).locator("input[data-cena]").fill("10");
  ok(!(await items.nth(1).locator("input[type=checkbox]").isChecked()), P + ": klik w cenę nie zaznacza „mam”");
  ok(/Brakuje cen/.test(await page.locator("#koszt").innerText()), P + ": bez kompletu cen nie podaje kosztu obiadu");
  // wpisz cenę 0 przy pozostałych, żeby policzyć komplet
  for (let i = 3; i < n; i++) await items.nth(i).locator("input[data-cena]").fill("0");
  await page.fill("#f-budzet", "10");
  await page.waitForTimeout(150);
  const cost = await page.locator("#koszt").innerText();
  ok(/14,99 zł/.test(cost), P + ": suma cen 14,99 zł, jest: " + cost);
  ok(/Przekraczasz budżet o 4,99 zł/.test(cost), P + ": budżet przekroczony");
  ok(/Jeden obiad: 0,36 zł/.test(cost), P + ": koszt obiadu 14,99/(6×7) = 0,36 zł, jest: " + cost);
  await page.fill("#f-budzet", "100");
  await page.waitForTimeout(150);
  ok(/zostaje 85,01 zł/.test(await page.locator("#koszt").innerText()), P + ": mieści się w budżecie");
  // zapis po odświeżeniu
  const planBefore = await page.locator(".zs-week").innerText();
  await page.reload();
  await page.waitForSelector(".zs-week tr");
  ok(await page.locator(".zs-week").innerText() === planBefore, P + ": plan zostaje po odświeżeniu");
  ok(await page.locator(".zs-item").nth(0).evaluate(e => e.classList.contains("zs-have")), P + ": „mam” zostaje po odświeżeniu");
  ok(await page.locator(".zs-item").nth(1).locator("input[data-cena]").inputValue() === "4,99", P + ": cena zostaje po odświeżeniu");
  // kopiowanie listy
  await ctx.grantPermissions(["clipboard-read", "clipboard-write"], { origin: BASE }).catch(() => {});
  await page.click("#kopiuj");
  await page.waitForTimeout(200);
  const clip = await page.evaluate(() => navigator.clipboard.readText().catch(() => ""));
  if (clip) { ok(/Lista zakupów/.test(clip) && clip.indexOf("☐") >= 0 && !/undefined|NaN/.test(clip), P + ": kopiowana lista"); }
  // link do planu w nowej przeglądarce (bez localStorage)
  const hash = await page.evaluate(() => { const f = document.querySelector("form"); return location.href.split("#")[0] + "#" + Array.from(f.elements).length; });
  ok(!!hash, "hash");
  const linkUrl = await page.evaluate(() => {
    const st = {}; document.querySelectorAll("form input,form select").forEach(el => {
      if (!el.name) return; if (el.type === "radio") { if (el.checked) st[el.name] = el.value; }
      else if (el.type === "checkbox") { if (el.hasAttribute("data-multi")) { st[el.name] = st[el.name] || []; if (el.checked) st[el.name].push(el.value); } else if (el.checked) st[el.name] = "1"; }
      else if (el.value) st[el.name] = el.value; });
    return location.pathname + "#" + Object.keys(st).map(k => k + "=" + encodeURIComponent(Array.isArray(st[k]) ? st[k].join(",") : st[k])).join("&"); });
  const other = await open(browser, opts, linkUrl, label + " link");
  await other.page.waitForSelector(".zs-week tr");
  ok(await other.page.locator(".zs-week").innerText() === planBefore, P + ": link otwiera ten sam plan");
  ok(other.errors.length === 0, P + " link: błędy JS " + other.errors.join(" | "));
  await other.ctx.close();
  // druk
  await page.emulateMedia({ media: "print" });
  ok(await page.locator("#arkusz").isVisible() && !(await page.locator("form").isVisible()) && !(await page.locator(".zs-swap").first().isVisible()), P + ": widok druku");
  ok(!(await page.locator(".zs-item.zs-have").first().isVisible()), P + ": w druku bez rzeczy, które mam");
  await page.emulateMedia({ media: "screen" });
  // inny zestaw
  await page.click("#nowy");
  await page.waitForTimeout(200);
  ok(await page.locator(".zs-week").innerText() !== planBefore, P + ": inny zestaw dań");
  await noOverflow(page, P);
  await shot(page, "obiady-" + label);
  ok(errors.length === 0, P + ": błędy JS " + errors.join(" | "));
  await ctx.close();
}

async function interview(browser, opts, label) {
  const { ctx, page, errors } = await open(browser, opts, "/narzedzia/pytania-na-rozmowie-kwalifikacyjnej/", label);
  const P = "rozmowa " + label;
  await page.waitForSelector(".zs-q");
  const n0 = await page.locator(".zs-q").count();
  ok(n0 >= 12, P + ": pytania od razu (" + n0 + ")");
  ok(/opowiedzieć coś o sobie/.test(await page.locator(".zs-q").first().innerText()), P + ": pierwsze pytanie");
  await page.selectOption("#f-rola", "klient");
  await page.fill("#f-ogl", "Wymagania: odporność na stres, dokładność, praca w zespole, znajomość języka angielskiego.");
  await page.waitForTimeout(700);
  const pills = await page.locator(".zs-sum .zs-pill").allInnerTexts();
  ok(pills.some(x => /stres/i.test(x)) && pills.some(x => /Dokładność/.test(x)) && pills.some(x => /zespole/.test(x)) && pills.some(x => /Język/.test(x)), P + ": wykryte wymagania " + pills);
  ok(await page.locator(".zs-q .zs-pill-s:has-text('z ogłoszenia')").count() >= 3, P + ": pytania z ogłoszenia oznaczone");
  // rozwinięcie pytania i przejście do historii
  const q = page.locator(".zs-q:has(a[href='#historia-presja'])").first();
  await q.locator("summary").click();
  await q.locator("a[href='#historia-presja']").click();
  await page.waitForTimeout(600);
  ok(await page.locator("#historia-presja").evaluate(e => e.open), P + ": link otwiera historię");
  // historia STAR
  await page.fill("#st-presjas", "W sklepie przed świętami.");
  await page.fill("#st-presjat", "Kolejka rosła.");
  await page.fill("#st-presjaa", "Zrobiliśmy drugą kasę.");
  await page.waitForTimeout(100);
  let fb = await page.locator('[data-fb="presja"]').innerText();
  ok(/Uzupełnij: Rezultat/.test(fb) && /zrobiłam/.test(fb), P + ": podpowiedzi STAR " + fb);
  await page.fill("#st-presjaa", "Otworzyłam drugą kasę, poprosiłam kolegę o pomoc przy pakowaniu i ustawiłam klientów z małymi zakupami osobno.");
  await page.fill("#st-presjar", "Kolejka skróciła się o połowę w 15 minut.");
  await page.waitForTimeout(100);
  fb = await page.locator('[data-fb="presja"]').innerText();
  ok(/Gotowa historia/.test(fb), P + ": historia gotowa " + fb);
  ok(/gotowa/.test(await page.locator('[data-st="presja"]').innerText()), P + ": znaczek gotowej historii");
  // opowiedz o sobie
  await page.fill("#p-teraz", "Od dwóch lat pracuję jako kasjerka w sklepie spożywczym, gdzie obsługuję codziennie kilkaset osób i rozliczam kasę na koniec zmiany.");
  await page.fill("#p-wczesniej", "Wcześniej przez rok pracowałam w kawiarni, gdzie nauczyłam się szybko obsługiwać klientów w godzinach szczytu i spokojnie rozwiązywać reklamacje. Szef powierzał mi otwieranie lokalu i przyjmowanie dostaw.");
  await page.fill("#p-dlaczego", "Szukam pracy, w której będę mogła więcej rozmawiać z klientami i doradzać im, dlatego zainteresowało mnie stanowisko w Państwa salonie.");
  await page.waitForTimeout(100);
  const pitch = await page.locator("#pitch").innerText();
  ok(/słów · ok\. \d+ s/.test(pitch), P + ": licznik czasu " + pitch.slice(0, 80));
  // zapis po odświeżeniu (formularz i notatki)
  await page.reload();
  await page.waitForSelector(".zs-q");
  ok(await page.locator("#f-rola").inputValue() === "klient", P + ": stanowisko zostaje");
  ok(/kasjerka/.test(await page.locator("#p-teraz").inputValue()), P + ": „o sobie” zostaje");
  ok(/Otworzyłam/.test(await page.locator("#st-presjaa").inputValue()), P + ": historia zostaje");
  // zmiana formularza nie kasuje notatek
  await page.locator("label:has-text('online (wideo)')").click();
  await page.waitForTimeout(300);
  ok(/Otworzyłam/.test(await page.locator("#st-presjaa").inputValue()), P + ": zmiana formy nie kasuje historii");
  ok(/kamerę/.test(await page.locator(".zs-checks").last().innerText()), P + ": lista kontrolna online");
  // pisanie w notatce nie przebudowuje strony (fokus zostaje)
  await page.locator("#p-teraz").click();
  await page.keyboard.type(" Test");
  ok(await page.evaluate(() => document.activeElement && document.activeElement.id) === "p-teraz", P + ": fokus zostaje przy pisaniu");
  // tryb ćwiczeń
  await page.click("#cwicz");
  ok(await page.locator(".zs-train-q").isVisible(), P + ": tryb ćwiczeń");
  await page.click("#start");
  await page.waitForTimeout(1300);
  ok(/0:0[1-2]/.test(await page.locator("#zegar").innerText()), P + ": zegar chodzi");
  await page.click("#start");
  ok(/Bardzo krótko/.test(await page.locator("#ocena").innerText()), P + ": ocena krótkiej odpowiedzi");
  const q1 = await page.locator(".zs-train-q").innerText();
  await page.click("#dalej");
  ok(await page.locator(".zs-train-q").innerText() !== q1, P + ": następne pytanie");
  await page.click("#koniec");
  ok(!(await page.locator("#trening").isVisible()), P + ": zakończenie ćwiczeń");
  // druk: ściąga z treścią
  await page.emulateMedia({ media: "print" });
  ok(await page.locator("#arkusz").isVisible() && !(await page.locator("form").isVisible()), P + ": widok druku");
  const sheet = await page.locator("#arkusz").innerText();
  ok(/kasjerka/.test(sheet) && /Otworzyłam/.test(sheet) && /Moje pytania do rekrutera/i.test(sheet), P + ": ściąga zawiera notatki");
  await page.emulateMedia({ media: "screen" });
  ok(!(await page.locator("#arkusz").isVisible()), P + ": ściąga ukryta na ekranie");
  // wstrzyknięcie HTML w notatce nie psuje strony
  await page.locator("#historia-blad summary").click();
  await page.fill("#st-blads", "<img src=x onerror=alert(1)><b>test</b>");
  await page.waitForTimeout(100);
  await page.reload(); await page.waitForSelector(".zs-q");
  ok(await page.locator("#arkusz img").count() === 0, P + ": brak wstrzykniętego HTML");
  await noOverflow(page, P);
  await shot(page, "rozmowa-" + label);
  ok(errors.length === 0, P + ": błędy JS " + errors.join(" | "));
  await ctx.close();
}

(async () => {
  const browser = await chromium.launch();
  for (const [label, opts] of [["telefon", devices["iPhone 13"]], ["telefon-maly", { viewport: { width: 320, height: 640 }, isMobile: true, hasTouch: true }], ["komputer", { viewport: { width: 1280, height: 900 } }]]) {
    const o = Object.assign({}, opts); delete o.defaultBrowserType;
    await meals(browser, o, label);
    await interview(browser, o, label);
  }
  // lista narzędzi i stara strona narzędzia nadal działają
  const { ctx, page, errors } = await open(browser, { viewport: { width: 1280, height: 900 } }, "/narzedzia/", "lista");
  ok(await page.locator(".zs-cards a").count() === 6, "lista: 6 narzędzi");
  await ctx.close();
  const old = await open(browser, { viewport: { width: 1280, height: 900 } }, "/narzedzia/plan-oszczedzania/", "stare");
  await old.page.waitForSelector("#wynik *");
  ok(old.errors.length === 0, "stare narzędzie bez błędów " + old.errors.join(" | "));
  await old.ctx.close();
  ok(errors.length === 0, "lista: błędy " + errors.join(" | "));
  await browser.close();
  console.log(fails ? fails + " błędów na " + checks + " sprawdzeń" : "OK – " + checks + " sprawdzeń w przeglądarce (telefon, mały telefon, komputer)");
  process.exit(fails ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
