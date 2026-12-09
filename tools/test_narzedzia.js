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

console.log(`${n - fails}/${n} testów OK`);
process.exit(fails ? 1 : 0);
