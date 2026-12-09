// Testy obliczeń narzędzi: node tools/test_narzedzia.js  (kod wyjścia 1 = błąd)
const Z = require("../docs/narzedzia/narzedzia.js");
let fails = 0, n = 0;
function ok(cond, msg) { n++; if (!cond) { fails++; console.error("✗ " + msg); } }
const sum = a => a.reduce((x, y) => x + y, 0);

// liczby wpisywane po polsku
ok(Z.parseAmount("1 500") === 1500, "spacja jako separator tysięcy");
ok(Z.parseAmount("1 500,50 zł") === 1500.5, "przecinek dziesiętny + zł");
ok(Z.parseAmount("1.500,50") === 1500.5, "kropka tysięcy + przecinek");
ok(Z.parseAmount("2,5") === 2.5, "2,5");
ok(Z.parseAmount("1,500") === 1500, "1,500 jako tysiąc pięćset");
ok(isNaN(Z.parseAmount("abc")) && isNaN(Z.parseAmount("")), "niepoprawne -> NaN");
ok(Z.fmt(1378) === "1 378 zł", "formatowanie kwoty");
ok(Z.plural(1, "a", "b", "c") === "a" && Z.plural(3, "a", "b", "c") === "b" && Z.plural(12, "a", "b", "c") === "c" && Z.plural(22, "a", "b", "c") === "b", "odmiana");

// podział kwoty – zawsze dokładna suma
for (const [t, w, s] of [[1378, Array.from({ length: 52 }, (_, i) => i + 1), 1], [5000, Array.from({ length: 52 }, (_, i) => i + 1), 1],
  [10000, Array(52).fill(1), 1], [3333, Array(7).fill(1), 1], [5000, Array.from({ length: 52 }, (_, i) => i + 1), 5], [999, Array(10).fill(1), 10]]) {
  const a = Z.distribute(t, w, s);
  ok(sum(a) === Math.round(t / s) * s, `suma ${t}/${s}: ${sum(a)}`);
  ok(a.every(x => x % s === 0), `wielokrotności ${s}`);
}
const classic = Z.distribute(1378, Array.from({ length: 52 }, (_, i) => i + 1), 1);
ok(classic[0] === 1 && classic[51] === 52, "klasyczne 52 tygodnie: 1…52");

// daty
ok(Z.iso(Z.addMonths(Z.parseDate("2027-01-31"), 1)) === "2027-02-28", "31 stycznia + 1 mies.");
ok(Z.iso(Z.addMonths(Z.parseDate("2028-01-31"), 1)) === "2028-02-29", "rok przestępny");
ok(Z.parseDate("2027-02-30") === null, "zła data");
ok(Z.iso(Z.addDays(Z.parseDate("2027-03-27"), 1)) === "2027-03-28", "zmiana czasu nie psuje dat");
ok(Z.periodDates(Z.parseDate("2027-01-01"), Z.parseDate("2027-12-31"), "m").length === 12, "12 wpłat miesięcznych");
ok(Z.periodDates(Z.parseDate("2027-01-01"), Z.parseDate("2027-12-31"), "t").length === 53, "53 wpłaty tygodniowe w roku od 1.01");

// plan: wyzwanie 52 tygodni
for (const wariant of ["rosnaco", "malejaco", "rowno", "losowo"]) {
  for (const cel of [1378, 5000, 10000, 777, 60]) {
    const r = Z.plan({ tryb: "52", wariant, cel, start: "2027-01-04", krok: 1, seed: 5 });
    ok(r.ok, `52/${wariant}/${cel} ok`);
    ok(r.total === cel, `52/${wariant}/${cel} suma ${r.total}`);
    ok(r.cells.every(c => c.kwota > 0), `52/${wariant}/${cel} brak zerowych pól`);
    if (cel >= 1378) ok(r.cells.length === 52, `52/${wariant}/${cel}: 52 pola`);
  }
}
let r = Z.plan({ tryb: "52", wariant: "rosnaco", cel: 1378, start: "2027-01-04" });
ok(r.cells[0].kwota === 1 && r.cells[51].kwota === 52 && Z.iso(r.cells[51].data) === "2027-12-27", "klasyka: daty i kwoty");
r = Z.plan({ tryb: "52", wariant: "malejaco", cel: 1378, start: "2027-01-04" });
ok(r.cells[0].kwota === 52 && r.cells[51].kwota === 1, "malejąco");
const a1 = Z.plan({ tryb: "52", wariant: "losowo", cel: 2000, seed: 9 }).cells.map(c => c.kwota).join();
const a2 = Z.plan({ tryb: "52", wariant: "losowo", cel: 2000, seed: 9 }).cells.map(c => c.kwota).join();
ok(a1 === a2, "losowo: ten sam link = ta sama tabela");
r = Z.plan({ tryb: "52", wariant: "rosnaco", cel: 5000, krok: 5 });
ok(r.cells.every(c => c.kwota % 5 === 0) && r.total === 5000, "zaokrąglenie do 5 zł");
r = Z.plan({ tryb: "52", wariant: "rosnaco", cel: 5000, odlozone: 1000 });
ok(r.total === 4000 && r.saved === 1000, "odłożona kwota odjęta od celu");
r = Z.plan({ tryb: "52", wariant: "rosnaco", cel: 1378, max: 30, start: "2027-01-04" });
ok(r.over === 22 && r.suggest && r.suggest.wplat === 46, "limit wpłaty: ile pól za wysokich i propozycja");

// plan: cel na datę
r = Z.plan({ tryb: "cel", wariant: "rowno", cel: 4000, start: "2027-01-10", koniec: "2027-07-10", czest: "m" });
ok(r.ok && r.cells.length === 7 && r.total === 4000, "4000 zł do lipca: 7 wpłat");
ok(r.cells.every(c => c.kwota === 571 || c.kwota === 572), "równe kwoty różnią się max o 1 zł");
r = Z.plan({ tryb: "cel", wariant: "rosnaco", cel: 3000, start: "2027-01-01", koniec: "2027-06-30", czest: "2t" });
ok(r.ok && r.total === 3000 && r.cells[0].kwota < r.cells[r.cells.length - 1].kwota, "rosnąco co 2 tygodnie");
ok(!Z.plan({ tryb: "cel", cel: 3000, start: "2027-05-01", koniec: "2027-04-01", czest: "m" }).ok, "koniec przed startem -> błąd");
ok(!Z.plan({ tryb: "cel", cel: "", start: "2027-05-01", koniec: "2027-08-01", czest: "m" }).ok, "brak celu -> błąd");
ok(!Z.plan({ tryb: "cel", cel: 1000, odlozone: 1500, koniec: "2030-01-01", czest: "m" }).ok, "cel już osiągnięty -> komunikat");
ok(!Z.plan({ tryb: "cel", cel: 100000, start: "2027-01-01", koniec: "2035-01-01", czest: "t" }).ok, "za dużo wpłat -> błąd");
r = Z.plan({ tryb: "cel", cel: 50, start: "2027-01-01", koniec: "2027-12-31", czest: "t", krok: 10 });
ok(r.ok && r.cells.every(c => c.kwota > 0) && r.total === 50, "mała kwota przy dużym zaokrągleniu: tylko niezerowe wpłaty");
ok(r.warnings.length > 0, "…z ostrzeżeniem");
r = Z.plan({ tryb: "cel", cel: "1 234,56", start: "2027-01-01", koniec: "2027-03-01", czest: "m" });
ok(r.ok && r.total === 1235, "kwota z groszami zaokrąglona do złotówki");

// poduszka finansowa
let c = Z.cushion({ wydatki: ["2000", "500", "1200", "300"], dochod: "etat" });
ok(c.ok && c.expenses === 4000 && c.rec === 3 && c.target === 12000, "etat: 3 miesiące");
c = Z.cushion({ wydatki: ["4000"], dochod: "dg", jedyny: true, utrzymanie: true, niepewna: true, kredyt: true });
ok(c.rec === 12, "maks. 12 miesięcy");
c = Z.cushion({ wydatki: ["3000"], dochod: "zlecenie", jedyny: true });
ok(c.rec === 8 && c.reasons.length === 2, "zlecenie + jeden dochód = 8");
c = Z.cushion({ wydatki: ["3000"], dochod: "etat", miesiace: 6, odlozone: 4500, miesiecznie: 500, start: "2027-01-15" });
ok(c.target === 18000 && c.gap === 13500 && c.monthsTo === 27 && Z.iso(c.reach) === "2029-04-15", "czas dojścia i data");
ok(Math.abs(c.runway - 1.5) < 1e-9, "runway 1,5 mies.");
ok(c.marks.length === 3 && c.marks[0].gotowe && !c.marks[1].gotowe && c.marks[1].za === 9, "kamienie milowe");
c = Z.cushion({ wydatki: ["3000"], dochod: "etat", miesiace: 3, odlozone: 20000 });
ok(c.gap === 0 && c.monthsTo === 0 && c.share === 1, "pełna poduszka");
c = Z.cushion({ wydatki: ["3000"], dochod: "etat", miesiace: 1 });
ok(c.marks.length === 1, "1 miesiąc: jeden próg");
c = Z.cushion({ wydatki: ["", "abc", "-50"], dochod: "etat" });
ok(!c.ok, "brak wydatków -> komunikat");
c = Z.cushion({ wydatki: ["3 333,33"], dochod: "etat" });
ok(c.ok && c.target === 10000, "zaokrąglenie kwoty poduszki w górę do 10 zł");
c = Z.cushion({ wydatki: ["3000"], dochod: "etat", miesiace: 3 });
ok(c.monthsTo === null && c.options[0].kwota === 750, "bez tempa: propozycje kwot miesięcznych");

// zapis w adresie
const st = { tryb: "cel", nazwa: "Wakacje & plaża", cel: "4000", jedyny: true, puste: "" };
const back = Z.decode("#" + Z.encode(st));
ok(back.nazwa === "Wakacje & plaża" && back.cel === "4000" && back.jedyny === "1" && !("puste" in back), "link do planu");


// ---------- plan spłaty długów ----------
const near = (a, b, eps) => Math.abs(a - b) <= (eps || 1);
const EX = [{ nazwa: "Raty za telefon", kwota: "2 400", proc: "0", rata: "200" }, { nazwa: "Karta kredytowa", kwota: "3 200", proc: "20", rata: "160" },
            { nazwa: "Pożyczka", kwota: "6 000", proc: "12", rata: "300" }];
let d = Z.debts({ dlugi: EX, dodatkowo: "300", metoda: "lawina", start: "2027-01-01" });
ok(d.ok && d.months === 13 && near(d.interest, 757), "lawina: 13 mies., ~757 zł odsetek");
ok(Z.iso(d.end) === "2028-01-01", "lawina: koniec styczeń 2028");
ok(d.other.method === "sniezna" && d.other.months === 14 && near(d.other.interest, 903), "porównanie: kula śnieżna 14 mies., ~903 zł");
ok(d.base && d.base.done && d.base.months === 20 && near(d.base.interest, 1318), "bez dopłaty: 20 mies., ~1318 zł");
ok(d.steps.map(s => s.nazwa).join("|") === "Karta kredytowa|Raty za telefon|Pożyczka" && d.steps.map(s => s.miesiac).join() === "8,12,13", "lawina: kolejność i miesiące spłaty");
ok(d.budget === 960 && d.mins === 660 && d.total === 11600, "budżet = raty + dopłata, suma długów");
ok(d.schedule.length === d.months, "harmonogram: tyle wpłat, ile miesięcy");
ok(near(sum(d.schedule.map(x => x.kwota)), d.total + d.interest, 0.05), "harmonogram: wpłaty = długi + odsetki");
ok(d.schedule.slice(0, -1).every(x => near(x.kwota, 960, 0.01)) && d.schedule[d.months - 1].kwota <= 960, "pełne wpłaty, ostatnia mniejsza lub równa");
ok(near(d.schedule[d.months - 1].zostalo, 0, 0.01), "na końcu nic nie zostaje");
let s1 = Z.debts({ dlugi: EX, dodatkowo: "300", metoda: "sniezna", start: "2027-01-01" });
ok(s1.ok && s1.steps[0].nazwa === "Raty za telefon" && s1.months === 14 && s1.other.method === "lawina", "kula śnieżna: najpierw najmniejszy");
ok(s1.interest >= d.interest, "lawina nigdy droższa niż kula śnieżna (ten przykład)");
let z = Z.debts({ dlugi: [{ kwota: "1000", proc: "", rata: "100" }], dodatkowo: "", start: "2027-03-01" });
ok(z.ok && z.months === 10 && z.interest === 0 && z.base === null, "0%: 1000 zł po 100 zł = 10 miesięcy, bez odsetek");
ok(z.steps[0].nazwa === "Dług 1", "domyślna nazwa");
ok(Z.iso(z.end) === "2027-12-01", "data końca = start + miesiące − 1");
let big = Z.debts({ dlugi: [{ kwota: "500", proc: "10", rata: "5000" }], start: "2027-01-01" });
ok(big.ok && big.months === 1 && near(big.schedule[0].kwota, 500 + 500 * 10 / 1200, 0.01), "rata wyższa niż dług: spłata w 1 miesiąc");
let comma = Z.debts({ dlugi: [{ kwota: "1 500,50", proc: "7,5", rata: "100,25" }] });
ok(comma.ok && comma.total === 1500.5 && comma.debts[0].proc === 7.5 && comma.debts[0].rata === 100.25, "kwoty z przecinkiem i spacją");
ok(!Z.debts({ dlugi: [] }).ok && !Z.debts({ dlugi: [{ nazwa: "", kwota: "", proc: "", rata: "" }] }).ok, "brak długów -> komunikat");
let noRate = Z.debts({ dlugi: [{ nazwa: "Karta", kwota: "2000", proc: "20", rata: "" }] });
ok(!noRate.ok && /Karta/.test(noRate.errors[0]) && /ratę/.test(noRate.errors[0]), "brak raty -> komunikat z nazwą");
ok(!Z.debts({ dlugi: [{ kwota: "2000", proc: "250", rata: "100" }] }).ok, "oprocentowanie > 200% -> komunikat");
ok(!Z.debts({ dlugi: [{ kwota: "-5", proc: "0", rata: "100" }] }).ok, "ujemna kwota -> komunikat");
let grow = Z.debts({ dlugi: [{ kwota: "10000", proc: "24", rata: "150" }] });
ok(!grow.ok && /odsetek/.test(grow.errors[0]), "rata < odsetki i brak dopłaty -> ostrzeżenie, że dług rośnie");
let slow = Z.debts({ dlugi: [{ kwota: "100000", proc: "10", rata: "834" }] });
ok(!slow.ok && /lat/.test(slow.errors[0]), "spłata > 50 lat -> komunikat");
let warn = Z.debts({ dlugi: [{ nazwa: "Karta", kwota: "10000", proc: "24", rata: "150" }, { nazwa: "Raty", kwota: "1000", proc: "0", rata: "100" }], dodatkowo: "300" });
ok(warn.ok && warn.warnings.some(w => /Karta/.test(w)), "ostrzeżenie: rata niższa niż odsetki, ale budżet wystarcza");
ok(!Z.debts({ dlugi: Array.from({ length: 11 }, () => ({ kwota: "100", proc: "0", rata: "10" })) }).ok, "więcej niż 10 długów -> komunikat");
ok(Z.debts({ dlugi: Array.from({ length: 10 }, (_, i) => ({ kwota: String(100 * (i + 1)), proc: String(i), rata: "50" })), dodatkowo: "100" }).ok, "10 długów działa");
// losowe dane: wynik zawsze spójny
for (let t = 0; t < 200; t++) {
  const rnd = (a, b) => a + Math.floor(Math.random() * (b - a + 1));
  const list = Array.from({ length: rnd(1, 6) }, () => ({ kwota: String(rnd(100, 50000)), proc: String(rnd(0, 30)), rata: String(rnd(30, 2000)) }));
  const r = Z.debts({ dlugi: list, dodatkowo: String(rnd(0, 1500)), metoda: t % 2 ? "lawina" : "sniezna", start: "2027-01-01" });
  if (!r.ok) { ok(r.errors.length > 0, "losowe: błąd ma komunikat"); continue; }
  ok(r.months >= 1 && r.months <= Z.MAX_MONTHS && r.schedule.length === r.months, "losowe: liczba miesięcy");
  ok(near(sum(r.schedule.map(x => x.kwota)), r.total + r.interest, 0.5), "losowe: suma wpłat = długi + odsetki");
  ok(r.steps.length === r.debts.length && Math.max.apply(null, r.steps.map(s => s.miesiac)) === r.months, "losowe: każdy dług spłacony, ostatni w ostatnim miesiącu");
  const law = r.method === "lawina" ? r.interest : r.other.interest, sn = r.method === "lawina" ? r.other.interest : r.interest;
  ok(law <= sn + 0.5, "losowe: lawina nie droższa od kuli śnieżnej");
  if (r.base && r.base.done) ok(r.base.months >= r.months && r.base.interest + 0.5 >= r.interest, "losowe: dopłata nie wydłuża spłaty");
}

// ---------- ile godzin pracy ----------
let h1 = Z.hours({ zarobki: "5000", okres: "m", godziny: "8", dojazd: "1", koszty: "300", cena: "3999" });
ok(h1.ok && near(h1.nominal, 29.76, 0.01) && near(h1.real, 24.87, 0.01), "stawka: 29,76 → realna 24,87 zł/h");
ok(near(h1.hours, 160.8, 0.1) && near(h1.days, 20.1, 0.05), "telefon 3999 zł = 160,8 h ≈ 20,1 dnia");
ok(near(h1.shareOfMonth, 0.7998, 0.001), "udział w miesięcznej pensji");
ok(h1.habits.map(x => Math.round(x.godziny)).join() === "151,251,43", "nawyki: kawa 151 h, dowóz 251 h, subskrypcje 43 h");
let h2 = Z.hours({ zarobki: "30", okres: "h", godziny: "8", dojazd: "0", koszty: "", cena: "450" });
ok(h2.ok && near(h2.real, 30, 0.001) && near(h2.hours, 15, 0.001) && !h2.adjusted, "stawka godzinowa: 450 zł / 30 zł = 15 h");
let h3 = Z.hours({ zarobki: "5000", okres: "m", godziny: "abc", cena: "15" });
ok(h3.ok && h3.perDay === 8 && near(h3.hours, 15 / (5000 / 168), 0.001), "zła liczba godzin -> 8");
ok(Z.hours({ zarobki: "4000", okres: "m", cena: "" }).ok && !Z.hours({ zarobki: "4000", okres: "m", cena: "" }).hours, "bez ceny: tylko stawka");
ok(!Z.hours({ zarobki: "", cena: "100" }).ok, "brak zarobków -> komunikat");
ok(!Z.hours({ zarobki: "1000", koszty: "1000", cena: "100" }).ok, "koszty ≥ zarobki -> komunikat");
ok(Z.fmtHours(161.2) === "161 godzin" && Z.fmtHours(2) === "2 godziny" && Z.fmtHours(1) === "1 godzina" && Z.fmtHours(1.5) === "1,5 godziny" && Z.fmtHours(0.4) === "24 minuty" && Z.fmtHours(0.01) === "1 minuta" && Z.fmtHours(22) === "22 godziny", "odmiana godzin i minut");
ok(Z.fmtRate(24.8677) === "24,87 zł/h", "format stawki");

console.log(`${n - fails}/${n} testów OK`);
process.exit(fails ? 1 : 0);
