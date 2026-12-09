/* Złote Studio – darmowe narzędzia: plan oszczędzania, poduszka finansowa, plan spłaty długów, godziny pracy.
   Bez bibliotek i bez wysyłania danych: wszystko liczy się w przeglądarce. Obliczenia (Z.*) są testowane: tools/test_narzedzia.js */
(function (root) {
  "use strict";
  var Z = {};
  var DAY = 86400000;
  var MAX_CELLS = 156;

  // ---------- liczby i daty ----------
  Z.parseAmount = function (v) {
    if (typeof v === "number") return isFinite(v) ? v : NaN;
    var s = String(v == null ? "" : v).replace(/zł|pln/gi, "").replace(/[\s ]/g, "");
    if (!s) return NaN;
    if (/,\d{1,2}$/.test(s)) s = s.replace(/\./g, "").replace(",", ".");   // 1.500,50
    else s = s.replace(/,/g, "");                                         // 1,500
    if (!/^-?\d+(\.\d+)?$/.test(s)) return NaN;
    return parseFloat(s);
  };
  Z.fmt = function (n) {
    var r = Math.round(n);
    var s = String(Math.abs(r)).replace(/\B(?=(\d{3})+(?!\d))/g, " ");
    return (r < 0 ? "−" : "") + s + " zł";
  };
  Z.utc = function (y, m, d) { return new Date(Date.UTC(y, m, d, 12)); };
  Z.today = function () { var n = new Date(); return Z.utc(n.getFullYear(), n.getMonth(), n.getDate()); };
  Z.parseDate = function (s) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(s || ""));
    if (!m) return null;
    var d = Z.utc(+m[1], +m[2] - 1, +m[3]);
    return d.getUTCMonth() === +m[2] - 1 ? d : null;
  };
  Z.iso = function (d) { return d.toISOString().slice(0, 10); };
  Z.addDays = function (d, n) { return new Date(d.getTime() + n * DAY); };
  Z.addMonths = function (d, n) {
    var y = d.getUTCFullYear(), m = d.getUTCMonth() + n, day = d.getUTCDate();
    var last = new Date(Date.UTC(y, m + 1, 0, 12)).getUTCDate();
    return Z.utc(y, m, Math.min(day, last));
  };
  var MONTHS = ["stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca", "lipca", "sierpnia", "września", "października", "listopada", "grudnia"];
  var MONTHS_NOM = ["styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec", "lipiec", "sierpień", "wrzesień", "październik", "listopad", "grudzień"];
  Z.MONTHS_SHORT = ["sty", "lut", "mar", "kwi", "maj", "cze", "lip", "sie", "wrz", "paź", "lis", "gru"];
  Z.longDate = function (d) { return d.getUTCDate() + " " + MONTHS[d.getUTCMonth()] + " " + d.getUTCFullYear(); };
  Z.monthYear = function (d) { return MONTHS_NOM[d.getUTCMonth()] + " " + d.getUTCFullYear(); };
  Z.shortDate = function (d) { return ("0" + d.getUTCDate()).slice(-2) + "." + ("0" + (d.getUTCMonth() + 1)).slice(-2); };
  Z.plural = function (n, one, few, many) {
    n = Math.abs(n);
    if (n === 1) return one;
    var d = n % 10, t = n % 100;
    return d >= 2 && d <= 4 && (t < 12 || t > 14) ? few : many;
  };

  // Dzieli kwotę na części proporcjonalne do wag, w wielokrotnościach `step`, tak żeby suma była dokładna (metoda największych reszt).
  Z.distribute = function (total, weights, step) {
    step = step > 0 ? step : 1;
    var units = Math.round(total / step);
    var wsum = weights.reduce(function (a, b) { return a + b; }, 0);
    if (!wsum || units <= 0) return weights.map(function () { return 0; });
    var raw = weights.map(function (w) { return units * w / wsum; });
    var out = raw.map(Math.floor);
    var left = units - out.reduce(function (a, b) { return a + b; }, 0);
    var order = raw.map(function (r, i) { return [r - Math.floor(r), i]; }).sort(function (a, b) { return b[0] - a[0] || a[1] - b[1]; });
    for (var k = 0; k < left; k++) out[order[k % order.length][1]] += 1;
    return out.map(function (u) { return u * step; });
  };

  // Deterministyczne tasowanie (ten sam link = ta sama kolejność).
  Z.shuffle = function (arr, seed) {
    var a = arr.slice(), s = (seed >>> 0) || 1;
    function rnd() { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; }
    for (var i = a.length - 1; i > 0; i--) { var j = Math.floor(rnd() * (i + 1)); var t = a[i]; a[i] = a[j]; a[j] = t; }
    return a;
  };

  Z.periodDates = function (start, end, freq) {
    var out = [];
    for (var i = 0; out.length <= MAX_CELLS; i++) {
      var d = freq === "m" ? Z.addMonths(start, i) : Z.addDays(start, i * (freq === "2t" ? 14 : 7));
      if (d.getTime() > end.getTime()) break;
      out.push(d);
    }
    return out;
  };

  // ---------- generator planu oszczędzania ----------
  // o: {tryb:'cel'|'52', wariant:'rowno'|'rosnaco'|'malejaco'|'losowo', cel, odlozone, start, koniec, czest:'t'|'2t'|'m', krok, max, seed, nazwa}
  Z.plan = function (o) {
    var err = [], warn = [];
    var step = [1, 5, 10, 50, 100].indexOf(+o.krok) >= 0 ? +o.krok : 1;
    var goal = Z.parseAmount(o.cel), saved = Z.parseAmount(o.odlozone);
    if (isNaN(saved) || saved < 0) saved = 0;
    if (isNaN(goal) || goal <= 0) err.push("Wpisz kwotę, którą chcesz uzbierać (np. 5000).");
    else if (goal > 10000000) err.push("To bardzo duża kwota – wpisz cel do 10 mln zł.");
    var start = Z.parseDate(o.start) || Z.today();
    var dates, weights, variant = o.wariant || "rowno";
    if (o.tryb === "52") {
      dates = [];
      for (var w = 0; w < 52; w++) dates.push(Z.addDays(start, 7 * w));
      if (variant === "rowno") weights = dates.map(function () { return 1; });
      else weights = dates.map(function (_, i) { return variant === "malejaco" ? 52 - i : i + 1; });
    } else {
      var end = Z.parseDate(o.koniec);
      if (!end) err.push("Wybierz datę, do kiedy chcesz uzbierać pieniądze.");
      else if (end.getTime() <= start.getTime()) err.push("Data celu musi być późniejsza niż data startu.");
      else {
        dates = Z.periodDates(start, end, o.czest);
        if (dates.length > MAX_CELLS) err.push("Za dużo wpłat w planie (ponad " + MAX_CELLS + "). Wybierz rzadsze wpłaty albo bliższy termin.");
      }
      if (dates) weights = dates.map(function (_, i) { return variant === "rosnaco" ? i + 1 : variant === "malejaco" ? dates.length - i : 1; });
    }
    if (err.length) return { ok: false, errors: err };
    var need = goal - saved;
    if (need <= 0) return { ok: false, errors: ["Masz już odłożone tyle, ile wynosi cel – gratulacje! Ustaw wyższy cel albo nowy."] };
    var amounts = Z.distribute(need, weights, step);
    if (amounts.some(function (a) { return a <= 0; })) {
      // przy bardzo małej kwocie część wpłat wyszłaby 0 zł – zostawiamy tylko wpłaty z kwotą
      warn.push("Przy tej kwocie i zaokrągleniu część wpłat wyszłaby 0 zł, więc plan ma mniej wpłat. Możesz wybrać mniejsze zaokrąglenie.");
    }
    var cells = [];
    amounts.forEach(function (a, i) { if (a > 0) cells.push({ n: i + 1, kwota: a, data: dates[i] }); });
    cells.forEach(function (c, i) { c.n = i + 1; });
    if (variant === "losowo") {
      var order = Z.shuffle(cells.map(function (c) { return c.kwota; }), o.seed || 52);
      cells = order.map(function (k, i) { return { n: i + 1, kwota: k, data: null }; });
    }
    var total = cells.reduce(function (a, c) { return a + c.kwota; }, 0);
    var max = cells.reduce(function (a, c) { return Math.max(a, c.kwota); }, 0);
    var min = cells.reduce(function (a, c) { return Math.min(a, c.kwota); }, Infinity);
    if (Math.abs(total - need) >= 0.5) warn.push("Przez zaokrąglenie do " + step + " zł plan daje " + Z.fmt(total) + " zamiast " + Z.fmt(need) + ".");
    var limit = Z.parseAmount(o.max), over = 0, suggest = null;
    if (!isNaN(limit) && limit > 0) {
      over = cells.filter(function (c) { return c.kwota > limit; }).length;
      if (over) {
        var per = o.tryb === "52" ? "t" : o.czest;
        var n = Math.ceil(need / limit);
        var last = per === "m" ? Z.addMonths(start, n - 1) : Z.addDays(start, (n - 1) * (per === "2t" ? 14 : 7));
        suggest = { wplat: n, data: last };
      }
    }
    var lastDate = null;
    cells.forEach(function (c) { if (c.data) lastDate = c.data; });
    return { ok: true, errors: [], warnings: warn, cells: cells, total: total, need: need, saved: saved, goal: goal,
             max: max, min: min, perPeriod: variant === "rowno" ? cells[0].kwota : null, over: over, suggest: suggest,
             start: start, end: lastDate, step: step };
  };

  // ---------- kalkulator poduszki finansowej ----------
  // o: {wydatki:[...] albo suma, dochod:'etat'|'okreslony'|'zlecenie'|'dg', jedyny, utrzymanie, niepewna, kredyt, miesiace (nadpisanie), odlozone, miesiecznie, start}
  Z.cushion = function (o) {
    var err = [];
    var exp = Z.parseAmount(o.suma);
    if (isNaN(exp)) exp = (o.wydatki || []).reduce(function (a, v) { var x = Z.parseAmount(v); return a + (isNaN(x) || x < 0 ? 0 : x); }, 0);
    if (!(exp > 0)) err.push("Wpisz swoje miesięczne niezbędne wydatki (np. czynsz, rachunki, jedzenie).");
    if (exp > 1000000) err.push("Sprawdź kwotę wydatków – wygląda na zbyt dużą jak na jeden miesiąc.");
    var base = { etat: 3, okreslony: 4, zlecenie: 6, dg: 6 }[o.dochod] || 3;
    var reasons = [{ txt: { etat: "umowa o pracę na czas nieokreślony to w miarę stabilny dochód", okreslony: "umowa na czas określony może się skończyć – przyda się dłuższy zapas",
                            zlecenie: "przy zleceniach i pracy dorywczej dochód bywa nieregularny", dg: "przy własnej działalności dochód i zlecenia się wahają" }[o.dochod] || "punkt wyjścia: 3 miesiące wydatków", m: base }];
    var add = 0;
    if (o.jedyny) { add += 2; reasons.push({ txt: "utrzymujesz dom z jednego dochodu", m: 2 }); }
    if (o.utrzymanie) { add += 1; reasons.push({ txt: "masz kogoś na utrzymaniu (np. dzieci)", m: 1 }); }
    if (o.niepewna) { add += 2; reasons.push({ txt: "Twoja praca lub branża jest niepewna – nowa praca może zająć dłużej", m: 2 }); }
    if (o.kredyt) { add += 1; reasons.push({ txt: "masz kredyt lub duże stałe zobowiązania, których nie da się odłożyć", m: 1 }); }
    var rec = Math.max(3, Math.min(12, base + add));
    var months = +o.miesiace >= 1 && +o.miesiace <= 24 ? Math.round(+o.miesiace) : rec;
    if (err.length) return { ok: false, errors: err, rec: rec, reasons: reasons };
    var saved = Z.parseAmount(o.odlozone); if (isNaN(saved) || saved < 0) saved = 0;
    var monthly = Z.parseAmount(o.miesiecznie); if (isNaN(monthly) || monthly < 0) monthly = 0;
    var target = Math.ceil(exp * months / 10) * 10;
    var gap = Math.max(0, target - saved);
    var start = Z.parseDate(o.start) || Z.today();
    var runway = saved / exp;
    var monthsTo = gap === 0 ? 0 : monthly > 0 ? Math.ceil(gap / monthly) : null;
    var reach = monthsTo === null ? null : Z.addMonths(start, monthsTo);
    var marks = [];
    [[1, "Pierwszy bezpieczny próg: 1 miesiąc wydatków"], [3, "3 miesiące – większość nagłych sytuacji pod kontrolą"], [months, "Cała poduszka: " + months + " " + Z.plural(months, "miesiąc", "miesiące", "miesięcy")]]
      .forEach(function (m) {
        if (m[0] > months || marks.some(function (x) { return x.mies === m[0]; })) return;
        var amt = Math.min(target, Math.ceil(exp * m[0] / 10) * 10);
        var left = Math.max(0, amt - saved);
        var k = left === 0 ? 0 : monthly > 0 ? Math.ceil(left / monthly) : null;
        marks.push({ mies: m[0], label: m[1], kwota: amt, gotowe: left === 0, za: k, data: k === null ? null : Z.addMonths(start, k) });
      });
    var options = [12, 24, 36].map(function (n) { return { mies: n, kwota: gap > 0 ? Math.ceil(gap / n / 10) * 10 : 0 }; });
    return { ok: true, errors: [], expenses: exp, rec: rec, months: months, reasons: reasons, target: target, saved: saved, gap: gap,
             monthly: monthly, runway: runway, monthsTo: monthsTo, reach: reach, marks: marks, options: options,
             share: Math.min(1, saved / target) };
  };

  // ---------- plan spłaty długów ----------
  // o: {dlugi:[{nazwa,kwota,proc,rata}], dodatkowo, metoda:'lawina'|'sniezna', start}
  // Co miesiąc: najpierw odsetki (oprocentowanie roczne / 12), potem raty minimalne, a cała reszta budżetu
  // (dopłata + raty już spłaconych długów) idzie na dług, który jest pierwszy w kolejności metody.
  Z.MAX_DEBTS = 10;
  Z.MAX_MONTHS = 600;
  Z.debtOrder = function (debts, method) {
    var idx = debts.map(function (_, i) { return i; });
    return idx.sort(function (a, b) {
      var x = debts[a], y = debts[b];
      if (method === "sniezna") return x.kwota - y.kwota || y.proc - x.proc || a - b;
      return y.proc - x.proc || x.kwota - y.kwota || a - b;
    });
  };
  Z.simulateDebts = function (debts, budget, order) {
    var bal = debts.map(function (d) { return d.kwota; });
    var paidOff = debts.map(function () { return null; });
    var months = [], interest = 0, m = 0;
    function left() { return bal.some(function (b) { return b > 0.005; }); }
    while (left() && m < Z.MAX_MONTHS) {
      m++;
      var monthInterest = 0;
      bal.forEach(function (b, i) { if (b > 0.005) { var it = b * debts[i].proc / 100 / 12; bal[i] += it; monthInterest += it; } });
      interest += monthInterest;
      var cash = budget, paid = 0;
      bal.forEach(function (b, i) { if (b > 0.005) { var p = Math.min(debts[i].rata, b, cash); bal[i] -= p; cash -= p; paid += p; } });
      for (var k = 0; k < order.length && cash > 0.005; k++) {
        var i = order[k];
        if (bal[i] > 0.005) { var p = Math.min(cash, bal[i]); bal[i] -= p; cash -= p; paid += p; }
      }
      bal.forEach(function (b, i) { if (b <= 0.005 && paidOff[i] === null) { bal[i] = 0; paidOff[i] = m; } });
      months.push({ n: m, paid: paid, interest: monthInterest, left: bal.reduce(function (a, v) { return a + Math.max(0, v); }, 0) });
    }
    return { done: !left(), months: months, count: m, interest: interest, paidOff: paidOff };
  };
  Z.debts = function (o) {
    var err = [], warn = [];
    var list = [];
    (o.dlugi || []).forEach(function (d, i) {
      var kwota = Z.parseAmount(d.kwota), proc = Z.parseAmount(d.proc), rata = Z.parseAmount(d.rata);
      var name = String(d.nazwa || "").trim();
      var empty = isNaN(kwota) && isNaN(rata) && !name;
      if (empty) return;
      var label = name || "Dług " + (i + 1);
      if (!(kwota > 0)) { err.push("„" + label + "”: wpisz, ile zostało do spłaty."); return; }
      if (isNaN(proc) || String(d.proc).trim() === "") proc = 0;
      if (proc < 0 || proc > 200) { err.push("„" + label + "”: sprawdź oprocentowanie (0–200% rocznie)."); return; }
      if (!(rata > 0)) { err.push("„" + label + "”: wpisz ratę minimalną (ile musisz płacić co miesiąc)."); return; }
      if (kwota > 1e8) { err.push("„" + label + "”: kwota wygląda na zbyt dużą."); return; }
      list.push({ nazwa: label, kwota: kwota, proc: proc, rata: Math.min(rata, kwota * (1 + proc / 1200)) });
    });
    if (!list.length && !err.length) err.push("Wpisz co najmniej jeden dług: ile zostało do spłaty i jaka jest rata minimalna.");
    if (list.length > Z.MAX_DEBTS) err.push("Kalkulator obsługuje do " + Z.MAX_DEBTS + " długów naraz.");
    var extra = Z.parseAmount(o.dodatkowo);
    if (isNaN(extra) || extra < 0) extra = 0;
    if (err.length) return { ok: false, errors: err };
    var method = o.metoda === "sniezna" ? "sniezna" : "lawina";
    var mins = list.reduce(function (a, d) { return a + d.rata; }, 0);
    var budget = mins + extra;
    var firstInterest = list.reduce(function (a, d) { return a + d.kwota * d.proc / 1200; }, 0);
    if (budget <= firstInterest + 0.01) {
      return { ok: false, errors: ["Przy tych kwotach raty nie pokrywają nawet odsetek (ok. " + Z.fmt(Math.ceil(firstInterest)) + " miesięcznie) – dług by rósł. " +
        "Sprawdź oprocentowanie i raty albo zwiększ dopłatę. W takiej sytuacji warto jak najszybciej porozmawiać z wierzycielem lub skorzystać z bezpłatnego poradnictwa."] };
    }
    var order = Z.debtOrder(list, method);
    var sim = Z.simulateDebts(list, budget, order);
    if (!sim.done) return { ok: false, errors: ["Przy tych kwotach spłata trwałaby ponad " + (Z.MAX_MONTHS / 12) + " lat. Zwiększ dopłatę albo sprawdź oprocentowanie i raty."] };
    var otherMethod = method === "lawina" ? "sniezna" : "lawina";
    var other = Z.simulateDebts(list, budget, Z.debtOrder(list, otherMethod));
    var base = extra > 0 ? Z.simulateDebts(list, mins, Z.debtOrder(list, method)) : null;
    var start = Z.parseDate(o.start) || Z.today();
    var dateOf = function (m) { return Z.addMonths(start, m - 1); };
    var total = list.reduce(function (a, d) { return a + d.kwota; }, 0);
    list.forEach(function (d, i) {
      if (d.rata < d.kwota * d.proc / 1200) warn.push("„" + d.nazwa + "”: rata minimalna jest niższa niż miesięczne odsetki – bez dopłat ten dług by rósł.");
    });
    var steps = order.map(function (i, k) { return { nr: k + 1, nazwa: list[i].nazwa, kwota: list[i].kwota, proc: list[i].proc, miesiac: sim.paidOff[i], data: dateOf(sim.paidOff[i]) }; })
      .sort(function (a, b) { return a.miesiac - b.miesiac || a.nr - b.nr; });
    return {
      ok: true, errors: [], warnings: warn, method: method, debts: list, budget: budget, mins: mins, extra: extra, total: total,
      months: sim.count, end: dateOf(sim.count), interest: sim.interest, schedule: sim.months.map(function (x) { return { n: x.n, data: dateOf(x.n), kwota: x.paid, zostalo: x.left }; }),
      steps: steps, start: start,
      other: { method: otherMethod, months: other.count, end: dateOf(other.count), interest: other.interest },
      base: base ? { done: base.done, months: base.count, end: base.done ? dateOf(base.count) : null, interest: base.interest } : null
    };
  };

  // ---------- ile godzin pracy kosztuje rzecz ----------
  // o: {zarobki, okres:'m'|'h', godziny (dziennie), dojazd (h dziennie, w obie strony), koszty (zł miesięcznie), cena}
  Z.WORKDAYS = 21;
  Z.hours = function (o) {
    var err = [];
    var pay = Z.parseAmount(o.zarobki), price = Z.parseAmount(o.cena);
    var perDay = Z.parseAmount(o.godziny); if (!(perDay > 0) || perDay > 16) perDay = 8;
    var commute = Z.parseAmount(o.dojazd); if (isNaN(commute) || commute < 0 || commute > 8) commute = 0;
    var costs = Z.parseAmount(o.koszty); if (isNaN(costs) || costs < 0) costs = 0;
    if (!(pay > 0)) err.push(o.okres === "h" ? "Wpisz, ile zarabiasz na rękę za godzinę." : "Wpisz, ile zarabiasz miesięcznie na rękę.");
    if (err.length) return { ok: false, errors: err };
    var workHours = perDay * Z.WORKDAYS;
    var monthly = o.okres === "h" ? pay * workHours : pay;
    var nominal = monthly / workHours;
    var realMoney = monthly - costs;
    if (realMoney <= 0) return { ok: false, errors: ["Koszty dojazdu są równe zarobkom albo wyższe – sprawdź kwoty."] };
    var real = realMoney / (workHours + commute * Z.WORKDAYS);
    var res = { ok: true, errors: [], monthly: monthly, nominal: nominal, real: real, perDay: perDay, adjusted: costs > 0 || commute > 0 };
    if (price > 0) {
      res.price = price;
      res.hours = price / real;
      res.days = res.hours / perDay;
      res.shareOfMonth = price / monthly;
    }
    res.habits = [
      { nazwa: "Kawa na mieście w dni robocze", opis: "15 zł × 250 dni", rok: 15 * 250 },
      { nazwa: "Jedzenie z dowozem 2× w tygodniu", opis: "60 zł × 104 razy", rok: 60 * 104 },
      { nazwa: "3 subskrypcje", opis: "90 zł × 12 miesięcy", rok: 90 * 12 }
    ].map(function (h) { h.godziny = h.rok / real; return h; });
    return res;
  };
  Z.fmtHours = function (h) {
    if (h < 1) { var m = Math.max(1, Math.round(h * 60)); return m + " " + Z.plural(m, "minuta", "minuty", "minut"); }
    var r = h < 10 ? Math.round(h * 10) / 10 : Math.round(h);
    var s = String(r).replace(".", ",");
    return s + " " + (r % 1 ? "godziny" : Z.plural(r, "godzina", "godziny", "godzin"));
  };
  Z.fmtRate = function (n) { return (Math.round(n * 100) / 100).toFixed(2).replace(".", ",") + " zł/h"; };

  // ---------- zapis stanu w adresie strony (link do planu) ----------
  Z.encode = function (obj) {
    return Object.keys(obj).filter(function (k) { return obj[k] !== "" && obj[k] != null && obj[k] !== false; })
      .map(function (k) { return encodeURIComponent(k) + "=" + encodeURIComponent(obj[k] === true ? "1" : obj[k]); }).join("&");
  };
  Z.decode = function (s) {
    var out = {};
    String(s || "").replace(/^#/, "").split("&").forEach(function (p) {
      if (!p) return;
      var i = p.indexOf("="), k = decodeURIComponent(i < 0 ? p : p.slice(0, i)), v = i < 0 ? "1" : p.slice(i + 1);
      try { out[k] = decodeURIComponent(v.replace(/\+/g, " ")); } catch (e) { out[k] = v; }
    });
    return out;
  };

  if (typeof module !== "undefined" && module.exports) { module.exports = Z; return; }
  root.ZS = Z;

  // =====================================================================================
  // Interfejs (tylko w przeglądarce)
  // =====================================================================================
  var doc = root.document;
  function $(s, el) { return (el || doc).querySelector(s); }
  function $$(s, el) { return Array.prototype.slice.call((el || doc).querySelectorAll(s)); }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function store(k, v) { try { if (v === undefined) return JSON.parse(root.localStorage.getItem(k) || "null"); root.localStorage.setItem(k, JSON.stringify(v)); } catch (e) { return null; } }
  function track(name) { try { if (root.gtag) root.gtag("event", name); } catch (e) { /* brak analityki – nic */ } }

  function formState(form) {
    var o = {};
    $$("input,select", form).forEach(function (el) {
      if (!el.name) return;
      if (el.type === "radio") { if (el.checked) o[el.name] = el.value; }
      else if (el.type === "checkbox") o[el.name] = el.checked;
      else o[el.name] = el.value;
    });
    return o;
  }
  function fillForm(form, st) {
    $$("input,select", form).forEach(function (el) {
      if (!el.name || !(el.name in st)) return;
      if (el.type === "radio") el.checked = el.value === st[el.name];
      else if (el.type === "checkbox") el.checked = st[el.name] === "1" || st[el.name] === true;
      else el.value = st[el.name];
    });
  }
  function shareLink(btn, url, title) {
    if (!btn) return;
    btn.addEventListener("click", function () {
      var u = url();
      if (root.navigator.share) { root.navigator.share({ title: title, url: u }).catch(function () {}); return; }
      var done = function () { var t = btn.textContent; btn.textContent = "Skopiowano link ✓"; setTimeout(function () { btn.textContent = t; }, 1800); };
      if (root.navigator.clipboard) root.navigator.clipboard.writeText(u).then(done, function () { root.prompt("Skopiuj link:", u); });
      else root.prompt("Skopiuj link:", u);
    });
  }

  // ---------- generator planu ----------
  function initPlan(box) {
    var form = $("form", box), out = $("#wynik", box), sheet = $("#arkusz", box);
    var t = Z.today();
    if (!$("[name=start]", form).value) $("[name=start]", form).value = Z.iso(t);
    if (!$("[name=koniec]", form).value) $("[name=koniec]", form).value = Z.iso(Z.addMonths(t, 6));
    var fromHash = Z.decode(root.location.hash);
    if (Object.keys(fromHash).length) fillForm(form, fromHash);
    else { var saved = store("zs-plan-form"); if (saved) fillForm(form, saved); }
    if (!$("[name=seed]", form).value) $("[name=seed]", form).value = String(Math.floor(Math.random() * 1e6) + 1);

    function sync() {
      var st = formState(form);
      if (st.tryb !== "52" && (st.wariant === "malejaco" || st.wariant === "losowo")) {
        var rw = $("[name=wariant][value=rowno]", form); if (rw) rw.checked = true; st.wariant = "rowno";
      }
      box.setAttribute("data-tryb", st.tryb);
      $$("[data-tylko]", form).forEach(function (el) { el.hidden = el.getAttribute("data-tylko") !== st.tryb; });
      $$("[data-wariant-52]", form).forEach(function (el) { el.hidden = st.tryb !== "52"; });
      return st;
    }
    function key(st) { return "zs-plan-" + Z.encode({ a: st.tryb, b: st.wariant, c: st.cel, d: st.odlozone, e: st.start, f: st.koniec, g: st.czest, h: st.krok, i: st.wariant === "losowo" ? st.seed : "" }); }

    var last = null;
    function render(force) {
      var st = sync();
      var sig = JSON.stringify(st);
      if (sig === last && force !== true) return;   // nic się nie zmieniło – nie przerysowujemy (kliknięcia w wynik nie przepadają)
      last = sig;
      store("zs-plan-form", st);
      var r = Z.plan(st);
      if (!r.ok) {
        out.innerHTML = '<div class="zs-err" role="alert">' + r.errors.map(esc).join("<br>") + "</div>";
        sheet.innerHTML = ""; sheet.hidden = true; return;
      }
      var name = (st.nazwa || "").trim() || (st.tryb === "52" ? "Wyzwanie 52 tygodni" : "Mój cel");
      var per = { t: "tydzień", "2t": "2 tygodnie", m: "miesiąc" }[st.tryb === "52" ? "t" : st.czest];
      var lines = [];
      if (r.perPeriod) lines.push("<strong>" + Z.fmt(r.perPeriod) + "</strong> co " + per + (r.cells.some(function (c) { return c.kwota !== r.perPeriod; }) ? " (część wpłat o kilka zł wyższa, żeby suma się zgadzała)" : ""));
      else lines.push("od <strong>" + Z.fmt(r.min) + "</strong> do <strong>" + Z.fmt(r.max) + "</strong> na wpłatę");
      lines.push(r.cells.length + " " + Z.plural(r.cells.length, "wpłata", "wpłaty", "wpłat") + (r.end ? ", ostatnia " + Z.longDate(r.end) : ""));
      lines.push("razem <strong>" + Z.fmt(r.total) + "</strong>" + (r.saved ? " + " + Z.fmt(r.saved) + " już odłożone = " + Z.fmt(r.total + r.saved) : ""));
      var html = '<div class="zs-sum"><p class="zs-big">' + lines[0] + "</p><p>" + lines.slice(1).join(" · ") + "</p>";
      if (r.over) html += '<p class="zs-warn">⚠️ ' + r.over + " " + Z.plural(r.over, "wpłata przekracza", "wpłaty przekraczają", "wpłat przekracza") + " Twój limit. " +
        "Przy maks. " + Z.fmt(Z.parseAmount(st.max)) + " na raz dojdziesz do celu około <strong>" + Z.longDate(r.suggest.data) + "</strong>" +
        (st.tryb === "52" && st.wariant === "rosnaco" ? " – albo wybierz wariant „malejąco” lub „równo”, żeby nie było wysokich kwot na końcu." : " – możesz przesunąć termin albo obniżyć cel.") + "</p>";
      r.warnings.forEach(function (w) { html += '<p class="zs-warn">' + esc(w) + "</p>"; });
      html += '<div class="zs-actions"><button type="button" class="zs-btn" id="drukuj">🖨️ Drukuj / zapisz PDF</button>' +
              '<button type="button" class="zs-btn zs-ghost" id="udostepnij">🔗 Link do planu</button></div>' +
              '<p class="zs-small">Odhaczaj wpłaty na wydruku albo tutaj – zaznaczenia zapamiętuje ta przeglądarka. Link do planu zapisuje Twoje ustawienia (bez danych osobowych).</p></div>';
      out.innerHTML = html;
      var k = key(st), done = store(k) || {};
      var small = r.cells.length > 60 ? " zs-many" : "";
      var cells = r.cells.map(function (c) {
        return '<button type="button" class="zs-cell' + (done[c.n] ? " zs-done" : "") + '" data-n="' + c.n + '" aria-pressed="' + (done[c.n] ? "true" : "false") + '">' +
          '<span class="zs-no">' + c.n + "</span><b>" + Z.fmt(c.kwota).replace(" zł", "") + "<i> zł</i></b>" +
          (c.data ? '<span class="zs-date">' + Z.shortDate(c.data) + (r.cells.length > 12 && st.czest === "m" && st.tryb !== "52" ? "." + String(c.data.getUTCFullYear()).slice(2) : "") + "</span>" : '<span class="zs-date">__.__</span>') + "</button>";
      }).join("");
      var sub = st.tryb === "52" ? { rosnaco: "rosnąco", malejaco: "malejąco", rowno: "równe kwoty", losowo: "w dowolnej kolejności – co tydzień skreśl dowolne pole" }[st.wariant] : "co " + per;
      sheet.innerHTML = '<div class="zs-sheet-head"><div><h3>' + esc(name) + '</h3><p>Cel: <strong>' + Z.fmt(r.total + r.saved) + "</strong> · " + esc(sub) +
        (r.end ? " · do " + Z.longDate(r.end) : "") + '</p></div><div class="zs-prog"><span>Odłożone: <b id="odlozone">0 zł</b></span><i><u id="pasek"></u></i></div></div>' +
        '<div class="zs-grid' + small + '">' + cells + '</div><p class="zs-foot">Plan z darmowego generatora · zlotestudio.pl/narzedzia</p>';
      sheet.hidden = false;
      function progress() {
        var sum = r.saved;
        r.cells.forEach(function (c) { if (done[c.n]) sum += c.kwota; });
        $("#odlozone", sheet).textContent = Z.fmt(sum);
        $("#pasek", sheet).style.width = Math.min(100, Math.round(100 * sum / (r.total + r.saved))) + "%";
      }
      progress();
      $$(".zs-cell", sheet).forEach(function (b) {
        b.addEventListener("click", function () {
          var n = b.getAttribute("data-n");
          if (done[n]) delete done[n]; else done[n] = 1;
          b.classList.toggle("zs-done", !!done[n]); b.setAttribute("aria-pressed", done[n] ? "true" : "false");
          store(k, done); progress();
        });
      });
      $("#drukuj", out).addEventListener("click", function () { track("plan_druk"); root.print(); });
      shareLink($("#udostepnij", out), function () {
        var s = formState(form); delete s.max;
        return root.location.href.split("#")[0] + "#" + Z.encode(s);
      }, "Mój plan oszczędzania");
    }
    var timer;
    form.addEventListener("input", function () { clearTimeout(timer); timer = setTimeout(render, 150); });
    form.addEventListener("change", render);
    form.addEventListener("submit", function (e) { e.preventDefault(); render(); track("plan_generuj"); var y = out.getBoundingClientRect().top + root.pageYOffset - 20; root.scrollTo({ top: y, behavior: "smooth" }); });
    $$("[data-cel]", form).forEach(function (b) { b.addEventListener("click", function () { $("[name=cel]", form).value = b.getAttribute("data-cel"); render(); }); });
    root.addEventListener("hashchange", function () { var h = Z.decode(root.location.hash); if (Object.keys(h).length) { fillForm(form, h); render(); } });
    $$("[data-losuj]", form).forEach(function (b) { b.addEventListener("click", function () { $("[name=seed]", form).value = String(Math.floor(Math.random() * 1e6) + 1); render(); }); });
    render();
  }

  // ---------- kalkulator poduszki ----------
  function initCushion(box) {
    var form = $("form", box), out = $("#wynik", box);
    var fromHash = Z.decode(root.location.hash);
    if (Object.keys(fromHash).length) fillForm(form, fromHash);
    else { var saved = store("zs-poduszka-form"); if (saved) fillForm(form, saved); }
    var touchedMonths = !!fromHash.miesiace;
    var last = null;
    function render(force) {
      var st = formState(form);
      var sig = JSON.stringify(st) + touchedMonths;
      if (sig === last && force !== true) return;
      last = sig;
      store("zs-poduszka-form", st);
      var fields = $$("[data-wydatek]", form).map(function (el) { return el.value; });
      var sumEl = $("#suma-wydatkow", form);
      var r0 = Z.cushion({ wydatki: fields, dochod: st.dochod, jedyny: st.jedyny, utrzymanie: st.utrzymanie, niepewna: st.niepewna, kredyt: st.kredyt });
      var expSum = fields.reduce(function (a, v) { var x = Z.parseAmount(v); return a + (isNaN(x) || x < 0 ? 0 : x); }, 0);
      sumEl.textContent = Z.fmt(expSum);
      var slider = $("[name=miesiace]", form);
      if (!touchedMonths) slider.value = r0.rec;
      $("#ile-miesiecy", form).textContent = slider.value + " " + Z.plural(+slider.value, "miesiąc", "miesiące", "miesięcy");
      $("#rekomendacja", form).textContent = "Nasza propozycja dla Ciebie: " + r0.rec + " " + Z.plural(r0.rec, "miesiąc", "miesiące", "miesięcy") + (+slider.value !== r0.rec ? " (Ty wybierasz: " + slider.value + ")" : "");
      var r = Z.cushion({ wydatki: fields, dochod: st.dochod, jedyny: st.jedyny, utrzymanie: st.utrzymanie, niepewna: st.niepewna, kredyt: st.kredyt,
                          miesiace: slider.value, odlozone: st.odlozone, miesiecznie: st.miesiecznie });
      if (!r.ok) { out.innerHTML = '<div class="zs-info">' + r.errors.map(esc).join("<br>") + "</div>"; return; }
      var h = '<div class="zs-sum"><p class="zs-label">Twoja poduszka finansowa</p><p class="zs-huge">' + Z.fmt(r.target) + '</p><p>' + r.months + " × " + Z.fmt(r.expenses) + " niezbędnych wydatków miesięcznie</p>";
      h += '<div class="zs-bar" aria-hidden="true"><u style="width:' + Math.round(r.share * 100) + '%"></u></div>';
      h += "<p>" + (r.saved > 0 ? "Masz już <strong>" + Z.fmt(r.saved) + "</strong> (" + Math.round(r.share * 100) + "%). Gdyby dziś zniknął Twój dochód, wystarczy Ci na około <strong>" +
        (r.runway < 1 ? Math.max(1, Math.round(r.runway * 30)) + " dni" : (Math.round(r.runway * 10) / 10).toString().replace(".", ",") + " mies.") + "</strong>." : "Zaczynasz od zera – to normalne. Każdy próg poniżej to realne bezpieczeństwo.") + "</p>";
      if (r.gap === 0) h += '<p class="zs-ok">🎉 Twoja poduszka jest już pełna. Kolejny krok: oszczędzanie na konkretne cele.</p>';
      else if (r.monthsTo !== null) h += '<p class="zs-big">Przy ' + Z.fmt(r.monthly) + " miesięcznie: gotowe za <strong>" + r.monthsTo + " " + Z.plural(r.monthsTo, "miesiąc", "miesiące", "miesięcy") + "</strong> (" + Z.monthYear(r.reach) + ")</p>";
      else h += "<p>Brakuje <strong>" + Z.fmt(r.gap) + "</strong>. Wpisz, ile możesz odkładać miesięcznie, a policzymy datę – albo zobacz tempo niżej.</p>";
      h += "</div>";
      h += '<h3>Kamienie milowe</h3><ol class="zs-marks">' + r.marks.map(function (m) {
        return '<li class="' + (m.gotowe ? "zs-done" : "") + '"><b>' + Z.fmt(m.kwota) + "</b> – " + esc(m.label) + "<br><small>" +
          (m.gotowe ? "✓ masz to" : m.data ? "około " + Z.monthYear(m.data) + " (za " + m.za + " mies.)" : "") + "</small></li>";
      }).join("") + "</ol>";
      if (r.gap > 0) h += '<h3>Ile odkładać, żeby zdążyć?</h3><div class="zs-opts">' + r.options.map(function (x) {
        return "<div><b>" + Z.fmt(x.kwota) + "</b><span>miesięcznie → gotowe za " + x.mies + " mies.</span></div>"; }).join("") + "</div>";
      h += '<h3>Dlaczego ' + r.rec + " " + Z.plural(r.rec, "miesiąc", "miesiące", "miesięcy") + '?</h3><ul class="zs-why">' + r.reasons.map(function (x) {
        return "<li>" + esc(x.txt) + " <small>(" + (x === r.reasons[0] ? "punkt wyjścia: " + x.m + " mies." : "+" + x.m + " mies.") + ")</small></li>"; }).join("") +
        (r.rec === 12 ? "<li>Górna granica naszej propozycji to 12 miesięcy.</li>" : "") + "</ul>";
      var planGoal = r.gap > 0 ? r.gap : r.target;
      var mon = r.monthly > 0 ? r.monthly : r.options[0].kwota;
      var n = Math.max(1, Math.ceil(planGoal / Math.max(1, mon)));
      var planUrl = "/narzedzia/plan-oszczedzania/#" + Z.encode({ tryb: "cel", wariant: "rowno", nazwa: "Poduszka finansowa", cel: Math.round(r.target), odlozone: Math.round(r.saved),
        czest: "m", start: Z.iso(Z.today()), koniec: Z.iso(Z.addMonths(Z.today(), Math.min(n, 120) - 1)), krok: 10 });
      h += '<div class="zs-actions"><a class="zs-btn" href="' + planUrl + '" id="do-planu">📅 Zrób z tego plan do wydruku</a>' +
           '<button type="button" class="zs-btn zs-ghost" id="udostepnij">🔗 Zapisz wynik (link)</button></div>';
      out.innerHTML = h;
      $("#do-planu", out).addEventListener("click", function () { track("poduszka_do_planu"); });
      shareLink($("#udostepnij", out), function () { var s = formState(form); return root.location.href.split("#")[0] + "#" + Z.encode(s); }, "Moja poduszka finansowa");
    }
    var timer;
    form.addEventListener("input", function (e) {
      if (e.target.name === "miesiace") touchedMonths = true;
      clearTimeout(timer); timer = setTimeout(render, 120);
    });
    form.addEventListener("change", render);
    form.addEventListener("submit", function (e) { e.preventDefault(); render(); track("poduszka_licz"); var y = out.getBoundingClientRect().top + root.pageYOffset - 20; root.scrollTo({ top: y, behavior: "smooth" }); });
    var reset = $("#przywroc", form);
    if (reset) reset.addEventListener("click", function () { touchedMonths = false; render(true); });
    render();
  }

  // ---------- plan spłaty długów ----------
  var DEBT_ROWS_START = 3;
  function initDebts(box) {
    var form = $("form", box), out = $("#wynik", box), sheet = $("#arkusz", box), rowsEl = $("#dlugi", form);
    var tpl = function (i) {
      return '<div class="zs-debt" data-i="' + i + '"><div class="zs-debt-top"><input type="text" name="n' + i + '" maxlength="30" placeholder="Nazwa, np. karta kredytowa" aria-label="Nazwa długu ' + (i + 1) + '">' +
        '<button type="button" class="zs-del" data-del aria-label="Usuń dług ' + (i + 1) + '">✕</button></div>' +
        '<div class="zs-debt-row"><label><span>Ile zostało</span><div class="zs-money"><input type="text" inputmode="decimal" autocomplete="off" name="k' + i + '" placeholder="np. 3000"></div></label>' +
        '<label><span>Oprocentowanie</span><div class="zs-pct"><input type="text" inputmode="decimal" autocomplete="off" name="p' + i + '" placeholder="0"></div></label>' +
        '<label><span>Rata min.</span><div class="zs-money"><input type="text" inputmode="decimal" autocomplete="off" name="r' + i + '" placeholder="np. 150"></div></label></div></div>';
    };
    var count = 0;
    function addRow() { if (count >= Z.MAX_DEBTS) return; rowsEl.insertAdjacentHTML("beforeend", tpl(count)); count++; $("#dodaj", form).hidden = count >= Z.MAX_DEBTS; }
    function rows(n) { while (count < n) addRow(); }
    var fromHash = Z.decode(root.location.hash), saved = store("zs-dlugi-form");
    var init = Object.keys(fromHash).length ? fromHash : saved || {};
    var need = DEBT_ROWS_START;
    Object.keys(init).forEach(function (k) { var m = /^[nkpr](\d+)$/.exec(k); if (m && init[k] !== "") need = Math.max(need, +m[1] + 1); });
    rows(Math.min(need, Z.MAX_DEBTS));
    if (Object.keys(init).length) fillForm(form, init);
    if (!$("[name=start]", form).value) { var t = Z.today(); $("[name=start]", form).value = Z.iso(Z.utc(t.getUTCFullYear(), t.getUTCMonth() + 1, 1)); }

    function readDebts(st) {
      var list = [];
      for (var i = 0; i < count; i++) list.push({ nazwa: st["n" + i], kwota: st["k" + i], proc: st["p" + i], rata: st["r" + i] });
      return list;
    }
    var last = null;
    function render(force) {
      var st = formState(form);
      var sig = JSON.stringify(st) + count;
      if (sig === last && force !== true) return;
      last = sig;
      store("zs-dlugi-form", st);
      var r = Z.debts({ dlugi: readDebts(st), dodatkowo: st.dodatkowo, metoda: st.metoda, start: st.start });
      if (!r.ok) { out.innerHTML = '<div class="zs-info" role="status">' + r.errors.map(esc).join("<br>") + "</div>"; sheet.innerHTML = ""; sheet.hidden = true; return; }
      var y = Math.floor(r.months / 12), mo = r.months % 12;
      var dur = (y ? y + " " + Z.plural(y, "rok", "lata", "lat") + (mo ? " i " : "") : "") + (mo ? mo + " " + Z.plural(mo, "miesiąc", "miesiące", "miesięcy") : "");
      var h = '<div class="zs-sum"><p class="zs-label">Wolność od długów</p><p class="zs-huge">' + Z.monthYear(r.end) + " 🎉</p>" +
        "<p>Za " + dur + " · co miesiąc <strong>" + Z.fmt(Math.round(r.budget)) + "</strong> (raty " + Z.fmt(Math.round(r.mins)) + (r.extra ? " + dopłata " + Z.fmt(Math.round(r.extra)) : "") + ")" +
        " · odsetki razem ok. <strong>" + Z.fmt(Math.round(r.interest)) + "</strong></p>";
      if (r.base) {
        if (!r.base.done) h += '<p class="zs-ok">Bez dopłaty spłata trwałaby ponad ' + (Z.MAX_MONTHS / 12) + " lat – dopłata robi ogromną różnicę.</p>";
        else {
          var dm = r.base.months - r.months, di = Math.round(r.base.interest - r.interest);
          if (dm > 0 || di > 0) h += '<p class="zs-ok">Dzięki dopłacie: <strong>' + dm + " " + Z.plural(dm, "miesiąc", "miesiące", "miesięcy") + " szybciej</strong> i <strong>" + Z.fmt(di) + " mniej odsetek</strong> niż bez dopłaty.</p>";
        }
      } else h += '<p class="zs-hint">Wpisz dopłatę – nawet 50 zł miesięcznie – a zobaczysz, ile szybciej i taniej spłacisz długi.</p>';
      r.warnings.forEach(function (w) { h += '<p class="zs-warn">' + esc(w) + "</p>"; });
      var names = { lawina: ["🏔️ Lawina", "najpierw najwyżej oprocentowany – najtaniej"], sniezna: ["❄️ Kula śnieżna", "najpierw najmniejszy – szybkie sukcesy"] };
      var mine = { method: r.method, end: r.end, interest: r.interest, months: r.months };
      var both = r.method === "lawina" ? [mine, r.other] : [r.other, mine];
      h += '<div class="zs-cmp">' + both.map(function (x) {
        var on = x.method === r.method;
        return '<button type="button" class="zs-cmpbox' + (on ? " zs-on" : "") + '" data-metoda="' + x.method + '" aria-pressed="' + on + '"><small>' + names[x.method][0] + (on ? " ✓" : "") + "</small><b>" +
          Z.monthYear(x.end) + "</b><small>" + names[x.method][1] + " · odsetki " + Z.fmt(Math.round(x.interest)) + "</small></button>";
      }).join("") + "</div>";
      h += '<h3>Kolejność i daty spłaty</h3><ol class="zs-steps">' + r.steps.map(function (s) {
        return "<li><b>" + esc(s.nazwa) + "</b><span>" + Z.monthYear(s.data) + "</span><small>" + Z.fmt(Math.round(s.kwota)) + (s.proc ? " · " + String(s.proc).replace(".", ",") + "%" : " · 0%") + "</small></li>";
      }).join("") + "</ol>";
      h += '<div class="zs-actions"><button type="button" class="zs-btn" id="drukuj">🖨️ Drukuj / zapisz PDF</button><button type="button" class="zs-btn zs-ghost" id="udostepnij">🔗 Link do planu</button></div>' +
        '<p class="zs-small">Symulacja zakłada stałe oprocentowanie i raty. Odhaczaj wpłaty na wydruku albo tutaj – zaznaczenia zapamiętuje ta przeglądarka.</p></div>';
      out.innerHTML = h;
      // arkusz do odhaczania
      var marks = {};
      r.steps.forEach(function (s) { (marks[s.miesiac] = marks[s.miesiac] || []).push(s.nazwa); });
      var shown = r.schedule.slice(0, 120);
      var k = "zs-dlugi-" + Z.encode({ s: Z.iso(r.start), b: Math.round(r.budget), m: r.months, t: Math.round(r.total) }), done = store(k) || {};
      var cells = shown.map(function (c) {
        var mk = marks[c.n], lastOne = c.n === r.months;
        return '<button type="button" class="zs-cell' + (mk ? " zs-mark" : "") + (done[c.n] ? " zs-done" : "") + '" data-n="' + c.n + '" aria-pressed="' + (done[c.n] ? "true" : "false") + '">' +
          '<span class="zs-no">' + c.n + "</span><b>" + Z.fmt(Math.round(c.kwota)).replace(" zł", "") + "<i> zł</i></b>" +
          '<span class="zs-date">' + Z.MONTHS_SHORT[c.data.getUTCMonth()] + " " + String(c.data.getUTCFullYear()).slice(2) + "</span>" +
          (mk ? '<span class="zs-tag">' + (lastOne ? "🏁 koniec" : "🎯 " + esc(mk.join(", "))) + "</span>" : "") + "</button>";
      }).join("");
      sheet.innerHTML = '<div class="zs-sheet-head"><div><h3>Mój plan wyjścia z długów</h3><p>Co miesiąc <strong>' + Z.fmt(Math.round(r.budget)) + "</strong> · " +
        (r.method === "lawina" ? "metoda lawiny" : "metoda kuli śnieżnej") + " · cel: <strong>" + Z.monthYear(r.end) + '</strong></p></div><div class="zs-prog"><span>Spłacone: <b id="splacone">0 zł</b></span><i><u id="pasek"></u></i></div></div>' +
        '<div class="zs-grid">' + cells + "</div>" + (r.months > 120 ? '<p class="zs-small">Pokazujemy pierwsze 120 miesięcy z ' + r.months + ".</p>" : "") +
        '<p class="zs-foot">Plan z darmowego kalkulatora · zlotestudio.pl/narzedzia</p>';
      sheet.hidden = false;
      var paidTotal = r.schedule.reduce(function (a, c) { return a + c.kwota; }, 0);
      function progress() {
        var sum = 0; shown.forEach(function (c) { if (done[c.n]) sum += c.kwota; });
        $("#splacone", sheet).textContent = Z.fmt(Math.round(sum));
        $("#pasek", sheet).style.width = Math.min(100, Math.round(100 * sum / paidTotal)) + "%";
      }
      progress();
      $$(".zs-cell", sheet).forEach(function (b) {
        b.addEventListener("click", function () {
          var n = b.getAttribute("data-n");
          if (done[n]) delete done[n]; else done[n] = 1;
          b.classList.toggle("zs-done", !!done[n]); b.setAttribute("aria-pressed", done[n] ? "true" : "false");
          store(k, done); progress();
        });
      });
      $$("[data-metoda]", out).forEach(function (b) {
        b.addEventListener("click", function () { var v = b.getAttribute("data-metoda"); var radio = $("[name=metoda][value=" + v + "]", form); if (radio) { radio.checked = true; render(); } });
      });
      $("#drukuj", out).addEventListener("click", function () { track("dlugi_druk"); root.print(); });
      shareLink($("#udostepnij", out), function () { return root.location.href.split("#")[0] + "#" + Z.encode(formState(form)); }, "Mój plan spłaty długów");
    }
    var timer;
    form.addEventListener("input", function () { clearTimeout(timer); timer = setTimeout(render, 150); });
    form.addEventListener("change", render);
    form.addEventListener("submit", function (e) { e.preventDefault(); render(); track("dlugi_licz"); var yy = out.getBoundingClientRect().top + root.pageYOffset - 20; root.scrollTo({ top: yy, behavior: "smooth" }); });
    $("#dodaj", form).addEventListener("click", function () { addRow(); var inp = $('[name="n' + (count - 1) + '"]', form); if (inp) inp.focus(); render(true); });
    rowsEl.addEventListener("click", function (e) {
      var del = e.target.closest ? e.target.closest("[data-del]") : null;
      if (!del) return;
      var row = del.parentNode.parentNode;
      $$("input", row).forEach(function (inp) { inp.value = ""; });
      render(true);
    });
    root.addEventListener("hashchange", function () { var hh = Z.decode(root.location.hash); if (Object.keys(hh).length) { fillForm(form, hh); render(true); } });
    render();
  }

  // ---------- ile godzin pracy ----------
  function initHours(box) {
    var form = $("form", box), out = $("#wynik", box);
    var fromHash = Z.decode(root.location.hash);
    if (Object.keys(fromHash).length) fillForm(form, fromHash);
    else { var saved = store("zs-godziny-form"); if (saved) fillForm(form, saved); }
    var last = null, current = null;
    function render(force) {
      var st = formState(form);
      var sig = JSON.stringify(st);
      if (sig === last && force !== true) return;
      last = sig;
      store("zs-godziny-form", st);
      var r = Z.hours(st);
      current = r;
      if (!r.ok) { out.innerHTML = '<div class="zs-info" role="status">' + r.errors.map(esc).join("<br>") + "</div>"; return; }
      var what = (st.co || "").trim();
      var h = "";
      if (r.hours) {
        h += '<div class="zs-hours"><p>' + (what ? esc(what) + " za " : "Zakup za ") + Z.fmt(r.price) + " to</p><p class=\"zs-hours-n\">" + Z.fmtHours(r.hours) + "</p>" +
          "<p><strong>" + (r.days >= 1 ? "≈ " + String(Math.round(r.days * 10) / 10).replace(".", ",") + " " + (Math.round(r.days * 10) / 10 % 1 ? "dnia" : Z.plural(Math.round(r.days), "dzień", "dni", "dni")) + " pracy" : "część jednego dnia pracy") + "</strong>" +
          " · " + (r.shareOfMonth < 0.01 ? "mniej niż 1%" : Math.round(r.shareOfMonth * 100) + "%") + " miesięcznych zarobków</p>" +
          '<p class="zs-small" style="color:#cfe3d7">Twoja realna stawka: <b>' + Z.fmtRate(r.real) + "</b>" + (r.adjusted ? " (bez dojazdów: " + Z.fmtRate(r.nominal) + " – dojazd też jest Twoim czasem i pieniędzmi)" : "") + "</p>";
        var tiles = [];
        if (r.price >= 300) tiles.push("<div><b>" + Z.fmtHours(r.hours / 12) + "</b>co miesiąc przez rok, gdyby rozłożyć na 12 równych części</div>");
        var cups = Math.round(r.price / 15);
        if (r.price >= 45) tiles.push("<div><b>" + cups + "</b>" + Z.plural(cups, "kawa", "kawy", "kaw") + " na mieście po 15 zł</div>");
        var dd = Math.ceil(r.price / 20);
        if (r.price >= 100) tiles.push("<div><b>" + dd + " " + Z.plural(dd, "dzień", "dni", "dni") + "</b>odkładania po 20 zł, żeby kupić bez długu</div>");
        h += (tiles.length ? '<div class="zs-eq">' + tiles.join("") + "</div>" : "") + "</div>";
        h += '<div class="zs-actions"><button type="button" class="zs-btn" id="obrazek">📲 Grafika do udostępnienia</button><button type="button" class="zs-btn zs-ghost" id="udostepnij">🔗 Link do wyniku</button></div>';
      } else {
        h += '<div class="zs-info" role="status">Twoja realna stawka: <strong>' + Z.fmtRate(r.real) + "</strong>. Wpisz cenę rzeczy, którą chcesz kupić – albo kliknij jeden z przykładów.</div>";
      }
      h += '<h3>Małe rzeczy, duże sumy (rocznie)</h3><div class="zs-habits">' + r.habits.map(function (x) {
        return "<div><span>" + esc(x.nazwa) + "<small>" + esc(x.opis) + "</small></span><b>" + Z.fmtHours(x.godziny) + "<small>" + Z.fmt(x.rok) + "</small></b></div>";
      }).join("") + "</div>" +
        '<p class="zs-hint">To nie zakaz wydawania. Chodzi o świadomy wybór: czy ta rzecz jest warta tylu godzin Twojego życia?</p>';
      out.innerHTML = h;
      shareLink($("#udostepnij", out), function () { return root.location.href.split("#")[0] + "#" + Z.encode(formState(form)); }, "Ile godzin pracy to kosztuje?");
      var img = $("#obrazek", out);
      if (img) img.addEventListener("click", function () { track("godziny_obrazek"); shareImage(r, what); });
    }
    var timer;
    form.addEventListener("input", function (e) {
      if (e.target.name === "cena") $("[name=co]", form).value = "";   // własna cena = już nie ten przykład
      clearTimeout(timer); timer = setTimeout(render, 150);
    });
    form.addEventListener("change", render);
    form.addEventListener("submit", function (e) { e.preventDefault(); render(); track("godziny_licz"); var y = out.getBoundingClientRect().top + root.pageYOffset - 20; root.scrollTo({ top: y, behavior: "smooth" }); });
    $$("[data-cena]", form).forEach(function (b) {
      b.addEventListener("click", function () { $("[name=cena]", form).value = b.getAttribute("data-cena"); $("[name=co]", form).value = b.getAttribute("data-co"); render(); });
    });
    var per = function () { var st = formState(form); $("#zarobki-l", form).textContent = st.okres === "h" ? "Ile zarabiasz na rękę za godzinę?" : "Ile zarabiasz na rękę miesięcznie?"; };
    form.addEventListener("change", per); per();
    root.addEventListener("hashchange", function () { var hh = Z.decode(root.location.hash); if (Object.keys(hh).length) { fillForm(form, hh); render(true); } });
    render();
  }

  // grafika 1080×1920 do Instagram Stories – rysowana w przeglądarce, nic nie jest wysyłane
  function shareImage(r, what) {
    var c = doc.createElement("canvas"); c.width = 1080; c.height = 1920;
    var g = c.getContext("2d");
    g.fillStyle = "#113d34"; g.fillRect(0, 0, 1080, 1920);
    g.fillStyle = "#1b5246"; g.beginPath(); g.arc(1000, 120, 330, 0, 7); g.fill();
    g.textAlign = "center"; g.fillStyle = "#f7f1e2";
    g.font = "500 54px system-ui, sans-serif";
    var label = (what ? what : "Ta rzecz") + " (" + Z.fmt(r.price) + ") to";
    wrap(g, label, 540, 640, 900, 66);
    var hrs = r.hours < 1 ? Math.max(1, Math.round(r.hours * 60)) : Math.round(r.hours);
    g.fillStyle = "#e6c36a"; g.font = "900 300px Georgia, serif"; g.fillText(String(hrs), 540, 1010);
    g.fillStyle = "#f7f1e2"; g.font = "800 82px system-ui, sans-serif";
    g.fillText(r.hours < 1 ? Z.plural(hrs, "minuta", "minuty", "minut") + " mojej pracy" : Z.plural(hrs, "godzina", "godziny", "godzin") + " mojej pracy", 540, 1140);
    g.font = "400 50px system-ui, sans-serif"; g.globalAlpha = .88;
    var dr = Math.round(r.days * 10) / 10;
    if (r.days >= 1) g.fillText("≈ " + String(dr).replace(".", ",") + " " + (dr % 1 ? "dnia roboczego" : Z.plural(dr, "dzień roboczy", "dni robocze", "dni roboczych")), 540, 1260);
    g.fillText("A Ty? Policz swoje 👇", 540, 1340);
    g.globalAlpha = .75; g.font = "600 44px system-ui, sans-serif"; g.fillText("zlotestudio.pl/narzedzia", 540, 1800);
    c.toBlob(function (blob) {
      if (!blob) return;
      var file = null;
      try { file = new root.File([blob], "ile-godzin-pracy.png", { type: "image/png" }); } catch (e) { file = null; }
      if (file && root.navigator.canShare && root.navigator.canShare({ files: [file] })) {
        root.navigator.share({ files: [file], title: "Ile godzin pracy to kosztuje?" }).catch(function () {});
        return;
      }
      var a = doc.createElement("a"); a.href = root.URL.createObjectURL(blob); a.download = "ile-godzin-pracy.png";
      doc.body.appendChild(a); a.click(); setTimeout(function () { root.URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    }, "image/png");
  }
  function wrap(g, text, x, y, maxW, lh) {
    var words = text.split(" "), line = "", lines = [];
    words.forEach(function (w) { var t = line ? line + " " + w : w; if (g.measureText(t).width > maxW && line) { lines.push(line); line = w; } else line = t; });
    lines.push(line);
    lines.forEach(function (l, i) { g.fillText(l, x, y - (lines.length - 1 - i) * lh); });
  }

  function boot() {
    $$("[data-narzedzie]").forEach(function (box) {
      try {
        if (box.getAttribute("data-narzedzie") === "plan") initPlan(box);
        else if (box.getAttribute("data-narzedzie") === "poduszka") initCushion(box);
        else if (box.getAttribute("data-narzedzie") === "dlugi") initDebts(box);
        else if (box.getAttribute("data-narzedzie") === "godziny") initHours(box);
      } catch (e) {
        var o = $("#wynik", box);
        if (o) o.innerHTML = '<div class="zs-err">Coś poszło nie tak. Odśwież stronę – a jeśli to nie pomoże, napisz do nas: zlotestudio52@gmail.com</div>';
        if (root.console) root.console.error(e);
      }
    });
  }
  if (doc.readyState === "loading") doc.addEventListener("DOMContentLoaded", boot); else boot();
})(this);
