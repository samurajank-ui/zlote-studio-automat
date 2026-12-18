// Testy obliczeń planerów (obiady + rozmowa). Uruchom: node tools/test_planery.js
"use strict";
var P = require("../docs/narzedzia/planery.js");
var fails = 0, checks = 0;
function ok(c, m) { checks++; if (!c) { fails++; console.log("BŁĄD: " + m); } }

// ---------- dane ----------
var ids = {};
P.RECIPES.forEach(function (r) {
  ok(!ids[r.id], "powtórzone id " + r.id); ids[r.id] = 1;
  ok(r.typ === "zupa" || r.typ === "danie", r.id + " typ");
  Object.keys(r.ing).forEach(function (k) { ok(P.ING[k], r.id + ": nieznany składnik " + k); ok(r.ing[k] > 0, r.id + " ilość " + k); });
  r.tags.forEach(function (t) { ok(P.TAGS[t], r.id + " tag " + t); });
  ok(Array.isArray(r.szafka) && r.szafka.length, r.id + " szafka");
  ok(typeof r.reheat === "boolean", r.id + " reheat");
});
// tagi muszą zgadzać się ze składnikami (wykluczenie nie może przepuścić składnika)
var TAG_ING = { grzyby: ["pieczarki"], kapusta: ["kapusta_biala", "kapusta_kiszona"], straczki: ["soczewica", "fasola_czerwona", "fasola_biala", "ciecierzyca"],
                nabial: ["smietana", "twarog", "ser_zolty", "mleko", "maslo", "jogurt"] };
P.RECIPES.forEach(function (r) {
  Object.keys(TAG_ING).forEach(function (t) {
    var has = TAG_ING[t].some(function (k) { return r.ing[k]; });
    if (has) ok(r.tags.indexOf(t) >= 0, r.id + " zawiera składnik z grupy " + t + ", brak tagu");
  });
  var meat = ["kurczak_udka", "kurczak_filet", "mielone", "kielbasa"].some(function (k) { return r.ing[k]; });
  ok(meat === r.mieso, r.id + " flaga mięsa niezgodna ze składnikami");
});
P.DZIALY.forEach(function (d) { ok(Object.keys(P.ING).some(function (k) { return P.ING[k][1] === d[0]; }), "pusty dział " + d[0]); });
Object.keys(P.ING).forEach(function (k) { ok(P.DZIALY.some(function (d) { return d[0] === P.ING[k][1]; }), "zły dział " + k); });

// ---------- pomocnicze ----------
ok(P.plural(1, "a", "b", "c") === "a" && P.plural(3, "a", "b", "c") === "b" && P.plural(5, "a", "b", "c") === "c" && P.plural(12, "a", "b", "c") === "c" && P.plural(22, "a", "b", "c") === "b", "plural");
ok(P.parsePrice("12,99") === 12.99 && P.parsePrice("12.5 zł") === 12.5 && P.parsePrice(" 7 ") === 7, "parsePrice ok");
ok(isNaN(P.parsePrice("")) && isNaN(P.parsePrice("abc")) && isNaN(P.parsePrice("-3")) && isNaN(P.parsePrice("1,2,3")), "parsePrice złe");
ok(P.money(12.5) === "12,50 zł" && P.money(1234) === "1 234 zł" && P.money(0.1 + 0.2) === "0,30 zł", "money " + P.money(0.1 + 0.2));
ok(P.roundQty(1, "g") === 50 && P.roundQty(50, "g") === 50 && P.roundQty(51, "g") === 100 && P.roundQty(1001, "g") === 1100 && P.roundQty(2.0000000001, "szt") === 2 && P.roundQty(2.1, "szt") === 3, "roundQty");
ok(P.fmtQty(1500, "g") === "1,5 kg" && P.fmtQty(250, "g") === "250 g" && P.fmtQty(1000, "ml") === "1 l", "fmtQty kg/l");
ok(P.fmtQty(2, "zabek") === "2 ząbki" && P.fmtQty(5, "zabek") === "5 ząbków" && /1 główka/.test(P.fmtQty(8, "zabek")) && /2 główki/.test(P.fmtQty(12, "zabek")), "fmtQty czosnek");
ok(P.fmtQty(1, "peczek") === "1 pęczek", "pęczek");

// ---------- opcje i walidacja ----------
var o = P.mealOptions({ osoby: "99", dni: "1", start: "-4", tryb: "x", mieso: "x", bez: "grzyby,zle,kapusta" });
ok(o.osoby === 8 && o.dni === 3 && o.start === 0 && o.tryb === "co2" && o.mieso === "malo" && o.bez.join() === "grzyby,kapusta", "mealOptions clamp " + JSON.stringify(o));
ok(P.mealOptions({ osoby: "abc" }).osoby === 2, "osoby NaN → 2");
ok(P.encodeSwaps(P.decodeSwaps("2:curry,0:leniwe,x:zle,3:nieistnieje")) === "0:leniwe,2:curry", "swaps");

// ---------- plan: wszystkie kombinacje ----------
var bezAll = Object.keys(P.TAGS), combos = 0, errs = 0, relaxedN = 0;
function subsets(a) { var r = [[]]; a.forEach(function (x) { r = r.concat(r.map(function (s) { return s.concat([x]); })); }); return r; }
subsets(bezAll).forEach(function (bez) {
  ["tak", "malo", "nie"].forEach(function (mieso) {
    ["co2", "codziennie"].forEach(function (tryb) {
      [5, 7].forEach(function (dni) {
        [false, true].forEach(function (resztki) {
          for (var seed = 1; seed <= 6; seed++) {
            var osoby = (seed % 8) + 1;
            var plan = P.mealPlan({ osoby: osoby, dni: dni, tryb: tryb, mieso: mieso, bez: bez, resztki: resztki, seed: seed * 7919, start: seed % 7 });
            combos++;
            var tag = JSON.stringify({ bez: bez, mieso: mieso, tryb: tryb, dni: dni, r: resztki, seed: seed });
            if (!plan.ok) { errs++; ok(bez.length >= 2, "brak planu przy " + bez.length + " wykluczeniach " + tag); ok(plan.errors.length === 1 && /odznacz/.test(plan.errors[0]), "błąd bez opisu " + tag); continue; }
            ok(plan.days.length === dni, "dni " + tag);
            plan.days.forEach(function (d, i) { ok(d.d === i, "kolejność dni " + tag); ok(d.dzien === P.DNI[(plan.o.start + i) % 7], "nazwa dnia " + tag); });
            var seen = {}, soups = 0, meat = 0, prev = null;
            plan.cooks.forEach(function (s) {
              var r = s.r;
              ok(r, "slot bez dania " + tag);
              ok(!seen[r.id], "powtórzone danie " + r.id + " " + tag); seen[r.id] = 1;
              bez.forEach(function (t) { ok(r.tags.indexOf(t) < 0, "wykluczenie " + t + " złamane " + tag); });
              if (mieso === "nie") ok(!r.mieso, "mięso przy 'nie' " + tag);
              if (s.days.length > 1) ok(r.reheat, "danie na 2 dni bez reheat " + r.id + " " + tag);
              ok(s.porcje === osoby * s.days.length, "porcje " + tag);
              if (r.typ === "zupa") soups++;
              if (r.mieso) meat++;
              prev = r;
            });
            ok(soups <= P.MAX_SOUPS || (plan.relaxed.zupy && plan.warnings.some(function (w) { return /zupy/.test(w); })), "za dużo zup bez ostrzeżenia " + soups + " " + tag);
            if (soups > P.MAX_SOUPS) relaxedN++;
            if (mieso === "malo") { ok(meat <= 2 || (plan.relaxed.mieso && plan.warnings.some(function (w) { return /mięsnych/.test(w); })), "za dużo mięsa bez ostrzeżenia " + tag); if (meat > 2) relaxedN++; }
            if (!bez.length) ok(soups <= P.MAX_SOUPS && (mieso !== "malo" || meat <= 2), "limit złamany bez wykluczeń " + tag);
            // dni objęte gotowaniem + resztki = wszystkie dni, każde ugotowane danie zjedzone najpóźniej następnego dnia
            var covered = 0; plan.slots.forEach(function (s) { covered += s.days.length; ok(s.days.length <= 2, "slot > 2 dni"); });
            ok(covered === dni, "pokrycie dni " + tag);
            if (tryb === "codziennie") ok(plan.slots.every(function (s) { return s.days.length === 1; }), "codziennie = 1 dzień");
            var left = plan.days.filter(function (d) { return d.rodzaj === "resztki"; }).length;
            ok(left <= 1, "max 1 dzień resztek");
            if (left) ok(plan.days[plan.days.length - 1].rodzaj === "resztki", "resztki na końcu");
            ok(plan.obiady === osoby * dni, "liczba obiadów");
            // lista zakupów
            var shop = P.shopping(plan, {});
            var total = 0;
            shop.groups.forEach(function (g) { g.items.forEach(function (it) {
              total++; ok(it.qty > 0 && isFinite(it.qty), "ilość " + it.key + " " + tag);
              ok(!/NaN|undefined/.test(it.text + (it.pack || "")), "tekst ilości " + it.key);
              if (it.unit === "g" || it.unit === "ml") ok(it.qty % 50 === 0, "zaokrąglenie 50 " + it.key);
            }); });
            ok(total === shop.count && shop.toBuy === shop.count, "licznik listy");
            // każda pozycja >= suma z przepisów
            var need = {};
            plan.cooks.forEach(function (s) { Object.keys(s.r.ing).forEach(function (k) { need[k] = (need[k] || 0) + s.r.ing[k] * s.skala; }); });
            shop.groups.forEach(function (g) { g.items.forEach(function (it) { ok(it.qty >= need[it.key] - 1e-9, "za mało " + it.key + " " + tag); }); });
            bez.forEach(function (t) { (TAG_ING[t] || []).forEach(function (k) { ok(!need[k], "na liście składnik wykluczony " + k + " " + tag); }); });
            if (mieso === "nie") ["kurczak_udka", "kurczak_filet", "mielone", "kielbasa"].forEach(function (k) { ok(!need[k], "mięso na liście przy 'nie'"); });
            var txt = P.listText(plan, shop);
            ok(!/undefined|NaN/.test(txt) && txt.indexOf("☐") >= 0, "listText");
          }
        });
      });
    });
  });
});
ok(errs < combos * 0.05, "za dużo błędów planu: " + errs + "/" + combos);
// typowe ustawienia muszą zawsze działać
["tak", "malo", "nie"].forEach(function (m) { for (var s = 1; s < 200; s++) { var p = P.mealPlan({ osoby: 4, dni: 7, mieso: m, seed: s, tryb: s % 2 ? "co2" : "codziennie" }); ok(p.ok, "typowy plan nie działa " + m + " " + s); } });
// wszystkie wykluczenia naraz przy 7 dniach codziennie – brak dań → czytelny błąd, nie wyjątek
var hard = P.mealPlan({ dni: 7, tryb: "codziennie", mieso: "nie", bez: bezAll });
ok(hard.ok || /odznacz/.test(hard.errors[0]), "skrajny przypadek");

// determinizm i zmiany
var a = P.mealPlan({ seed: 42, osoby: 3 }), b = P.mealPlan({ seed: 42, osoby: 3 }), c = P.mealPlan({ seed: 43, osoby: 3 });
ok(JSON.stringify(a.cooks.map(function (s) { return s.r.id; })) === JSON.stringify(b.cooks.map(function (s) { return s.r.id; })), "deterministyczny");
var diff = 0; for (var s2 = 1; s2 < 30; s2++) if (P.mealPlan({ seed: s2 }).cooks.map(function (x) { return x.r.id; }).join() !== a.cooks.map(function (x) { return x.r.id; }).join()) diff++;
ok(diff > 20, "losowanie daje różne zestawy");
var sw = P.mealPlan({ seed: 42, zamiany: "0:leniwe" });
ok(sw.cooks[0].r.id === "leniwe" && sw.cooks.filter(function (x) { return x.r.id === "leniwe"; }).length === 1, "zamiana slot 0");
var swBad = P.mealPlan({ seed: 42, zamiany: "0:placki" });   // placki nie na 2 dni
ok(swBad.cooks[0].r.id !== "placki", "zamiana na danie bez odgrzewania ignorowana");
var swMeat = P.mealPlan({ seed: 42, mieso: "nie", zamiany: "0:curry" });
ok(swMeat.cooks[0].r.id !== "curry", "zamiana na mięso przy 'nie' ignorowana");
// cykl zamian (jak przycisk 🔄) przechodzi przez wszystkich kandydatów bez powtórek w planie
var base = P.mealPlan({ seed: 5, dni: 7 }), slot = base.slots[1];
var cands = P.candidates(base.o, slot).filter(function (r) { return base.cooks.every(function (x) { return x === slot || x.r.id !== r.id; }); });
ok(cands.length >= 5, "mało kandydatów do zamiany: " + cands.length);
cands.forEach(function (r) { var p = P.mealPlan({ seed: 5, dni: 7, zamiany: "1:" + r.id }); ok(p.ok && p.cooks[1].r.id === r.id, "zamiana na " + r.id);
  var ids2 = p.cooks.map(function (x) { return x.r.id; }); ok(ids2.length === new Set(ids2).size, "duplikat po zamianie " + r.id); });

// skalowanie: 1 osoba vs 8 osób
var p1 = P.mealPlan({ seed: 9, osoby: 1, tryb: "codziennie" }), p8 = P.mealPlan({ seed: 9, osoby: 8, tryb: "codziennie" });
var s1 = P.shopping(p1), s8 = P.shopping(p8);
function qty(shop, k) { var q = 0; shop.groups.forEach(function (g) { g.items.forEach(function (it) { if (it.key === k) q = it.qty; }); }); return q; }
var k0 = Object.keys(p1.cooks[0].r.ing)[0];
ok(qty(s8, k0) >= qty(s1, k0) * 4, "skalowanie 1→8 osób");
ok(p1.cooks[0].skala === 0.25 && p8.cooks[0].skala === 2, "skala porcji");
// mam w domu i koszty
var pm = P.mealPlan({ seed: 11 }), sh = P.shopping(pm), first = sh.groups[0].items[0];
var mam = {}; mam[first.key] = 1;
var sh2 = P.shopping(pm, mam);
ok(sh2.toBuy === sh.count - 1, "mam w domu zmniejsza listę");
ok(P.listText(pm, sh2).indexOf(first.name + " –") < 0, "mam w domu znika z kopiowanej listy");
var prices = {}; var n = 0; sh.groups.forEach(function (g) { g.items.forEach(function (it) { prices[it.key] = "10"; n++; }); });
var cst = P.cost(sh, prices, 2, 7, "100");
ok(cst.total === n * 10 && cst.missing === 0 && cst.perMeal === Math.round(n * 10 / 14 * 100) / 100 && cst.diff === 100 - n * 10, "koszt " + JSON.stringify(cst));
var cst2 = P.cost(sh2, { }, 2, 7, "");
ok(cst2.priced === 0 && cst2.budget === null && cst2.total === 0, "brak cen");
var cst3 = P.cost(sh2, prices, 2, 7, "abc");
ok(cst3.total === (n - 1) * 10 && cst3.budget === null, "mam nie liczy się w koszcie");
// ostrzeżenie o ryżu
var rice = P.mealPlan({ seed: 1, zamiany: "0:curry" });
ok(rice.warnings.some(function (w) { return /ryż/i.test(w); }), "ostrzeżenie o ryżu");
var gol = P.mealPlan({ seed: 1, mieso: "tak", zamiany: "0:golabki" });
ok(gol.cooks.every(function (x) { return !x.r.ryzOsobno; }) ? !gol.warnings.length : true, "bez ostrzeżenia o ryżu przy gołąbkach");
Object.keys(P.ROLES).forEach(function (rola) { var r = P.interview({ rola: rola, ogloszenie: "dokładność" }); ok(r.questions.filter(function (q) { return q.story === "blad"; }).length === 1, "dwa pytania o błąd " + rola); });

// ---------- rozmowa ----------
ok(P.detect("").length === 0 && P.detect("   ").length === 0, "detect pusty");
var ad = "Wymagania: komunikatywność, praca w zespole, odporność na stres, obsługa klienta, znajomość pakietu MS Office, język angielski B2. Oferujemy możliwość rozwoju w dynamicznie rozwijającej się firmie i zaprosimy na rozmowę.";
var d = P.detect(ad).map(function (x) { return x.id; });
["komunikacja", "zespol", "stres", "klient", "komputer", "jezyk"].forEach(function (id) { ok(d.indexOf(id) >= 0, "nie wykryto " + id + " w " + d); });
["nauka", "sprzedaz", "problemy"].forEach(function (id) { ok(d.indexOf(id) < 0, "fałszywe wykrycie " + id); });
var d2 = P.detect("Szukamy osoby dokładnej, samodzielnej, gotowej do pracy zmianowej i w weekendy. Mile widziana chęć do nauki.").map(function (x) { return x.id; });
["dokladnosc", "samodzielnosc", "elastycznosc", "nauka"].forEach(function (id) { ok(d2.indexOf(id) >= 0, "nie wykryto " + id + " w " + d2); });
var d3 = P.detect("Realizacja celów sprzedażowych, negocjacje z klientami, koordynowanie pracy zespołu.").map(function (x) { return x.id; });
["sprzedaz", "kierowanie", "klient", "zespol"].forEach(function (id) { ok(d3.indexOf(id) >= 0, "nie wykryto " + id); });

var roles = Object.keys(P.ROLES);
roles.forEach(function (rola) { ["brak", "mlody", "dosw"].forEach(function (staz) { ["stacjonarna", "online", "telefon"].forEach(function (forma) {
  [false, true].forEach(function (flag) {
    var r = P.interview({ rola: rola, staz: staz, forma: forma, przerwa: flag, zmiana: flag, odejscie: !flag, ogloszenie: flag ? ad : "" });
    var t = rola + "/" + staz + "/" + forma + "/" + flag;
    ok(r.questions.length >= 12 && r.questions.length <= 22, "liczba pytań " + r.questions.length + " " + t);
    ok(r.questions[0].id === "o_sobie", "pierwsze pytanie " + t);
    ok(r.questions[r.questions.length - 1].id === "pytania", "ostatnie pytanie " + t);
    var qids = r.questions.map(function (q) { return q.id; }), qtexts = r.questions.map(function (q) { return q.q; });
    ok(new Set(qids).size === qids.length && new Set(qtexts).size === qtexts.length, "duplikaty pytań " + t);
    r.questions.forEach(function (q, i) {
      ok(q.nr === i + 1, "numeracja " + t);
      ok(q.q && q.why && q.tip && !/undefined/.test(q.q + q.why + q.tip), "puste pole " + q.id);
      if (q.story) ok(P.STORIES.some(function (s) { return s[0] === q.story; }), "zła historia " + q.story);
    });
    var order = { start: 0, motywacja: 1, kompetencje: 2, trudne: 3, koniec: 4 };
    for (var i = 1; i < r.questions.length; i++) ok(order[r.questions[i].etap] >= order[r.questions[i - 1].etap], "kolejność etapów " + t);
    ok(r.askBack.length === 5 && r.askBack.every(Boolean) && new Set(r.askBack).size === r.askBack.length, "pytania do rekrutera " + t);
    ok(r.checklist.length >= 9 && r.checklist.every(Boolean), "lista kontrolna " + t);
    if (staz === "brak") ok(qids.indexOf("bez_dosw") >= 0, "brak doświadczenia " + t);
    if (flag) ok(qids.indexOf("przerwa") >= 0 && qids.indexOf("zmiana_branzy") >= 0, "sytuacje " + t);
    else ok(qids.indexOf("przerwa") < 0, "przerwa bez zaznaczenia " + t);
    ok(qids.some(function (x) { return x === "pieniadze"; }), "pytanie o pieniądze " + t);
    ok(Object.keys(r.storyUse).length >= 3, "historie użyte " + t);
  });
}); }); });
var withAd = P.interview({ rola: "magazyn", ogloszenie: ad });
ok(withAd.questions.some(function (q) { return q.src === "z ogłoszenia"; }), "pytania z ogłoszenia oznaczone");
ok(P.interview({ rola: "zle" }).o.rola === "inne", "nieznana rola");
ok(P.interview({ ogloszenie: "x".repeat(20000) }).o.ogloszenie.length === 8000, "limit ogłoszenia");

// pitch
var empty = P.pitch({});
ok(!empty.ok && empty.text === "" && empty.seconds === 0 && empty.tips.length === 3, "pitch pusty");
var words = function (n) { return new Array(n + 1).join("słowo ").trim(); };
var good = P.pitch({ teraz: words(40), wczesniej: words(60), dlaczego: words(40) });
ok(good.ok && good.seconds >= 60 && good.seconds <= 70, "pitch dobry " + good.seconds);
var long = P.pitch({ teraz: words(100), wczesniej: words(100), dlaczego: words(50) });
ok(!long.ok && long.tips.some(function (x) { return /skróć/.test(x); }), "pitch za długi");
var short = P.pitch({ teraz: "Jestem kasjerką", wczesniej: "Pracowałam w sklepie", dlaczego: "Chcę się rozwijać" });
ok(!short.ok && short.text === "Jestem kasjerką. Pracowałam w sklepie. Chcę się rozwijać." && short.tips.some(function (x) { return /40 sekund/.test(x); }), "pitch krótki " + short.text);
ok(P.speakSeconds(words(130)) === 60, "130 słów = 60 s");

// STAR
ok(P.starCheck({}).filled === 0 && P.starCheck({}).tips.length === 0, "STAR pusty bez uwag");
var st = P.starCheck({ s: "W sklepie przed świętami.", t: "Kolejka rosła.", a: "Otworzyłam drugą kasę, poprosiłam kolegę o pomoc przy pakowaniu i ustawiłam klientów z małymi zakupami osobno. Potem zapisałam pomysł dla kierowniczki.", r: "Kolejka skróciła się o połowę w 15 minut." });
ok(st.filled === 4 && st.ok, "STAR dobry " + JSON.stringify(st.tips));
var we = P.starCheck({ s: "W pracy w zespole projektowym.", t: "Termin się zbliżał.", a: "Zrobiliśmy plan i podzieliliśmy zadania, potem przygotowaliśmy raport.", r: "Było ok." });
ok(!we.ok && we.tips.some(function (x) { return /zrobiłam/.test(x); }) && we.tips.some(function (x) { return /efekt/.test(x); }), "STAR my/brak efektu " + JSON.stringify(we.tips));
var part = P.starCheck({ s: "Sytuacja", a: "Coś zrobiłem" });
ok(part.tips.some(function (x) { return /dokładniej/.test(x); }), "STAR za krótkie działanie");
ok(part.filled === 2 && part.tips.filter(function (x) { return /Uzupełnij/.test(x); }).length === 2, "STAR częściowy");
ok(P.practiceFeedback(10).level === "krotko" && P.practiceFeedback(60).level === "ok" && P.practiceFeedback(200).level === "dlugo", "feedback ćwiczeń");

console.log(fails ? "\n" + fails + " błędów na " + checks + " sprawdzeń (" + combos + " planów)" : "OK – " + checks + " sprawdzeń, " + combos + " planów (" + errs + " z czytelnym błędem, " + relaxedN + " z poluzowanym limitem i ostrzeżeniem)");
process.exit(fails ? 1 : 0);
