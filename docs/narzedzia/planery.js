/* Złote Studio – darmowe planery: obiady na tydzień z listą zakupów oraz przygotowanie do rozmowy kwalifikacyjnej.
   Bez bibliotek i bez wysyłania danych: wszystko liczy się w przeglądarce. Obliczenia (P.*) są testowane: tools/test_planery.js */
(function (root) {
  "use strict";
  var P = {};

  // =====================================================================================
  // Wspólne
  // =====================================================================================
  P.rng = function (seed) {
    var s = (Math.abs(Math.floor(Number(seed) || 1)) % 4294967295) || 1;
    return function () { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; };
  };
  P.plural = function (n, one, few, many) {
    n = Math.abs(Math.round(n));
    if (n === 1) return one;
    var d = n % 10, t = n % 100;
    return d >= 2 && d <= 4 && (t < 12 || t > 14) ? few : many;
  };
  P.num = function (x) { return String(x).replace(".", ","); };
  P.parsePrice = function (v) {
    if (typeof v === "number") return isFinite(v) && v >= 0 ? v : NaN;
    var s = String(v == null ? "" : v).replace(/zł|pln/gi, "").replace(/\s|\u00a0/g, "");
    if (!s) return NaN;
    if (/^\d+([.,]\d{1,2})?$/.test(s)) return parseFloat(s.replace(",", "."));
    return NaN;
  };
  P.money = function (n) {
    var r = Math.round(n * 100) / 100;
    var s = r.toFixed(2).replace(".", ",").replace(/,00$/, "");
    return s.replace(/\B(?=(\d{3})+(?!\d))/g, " ") + " zł";
  };

  // =====================================================================================
  // 1. Planer tanich obiadów na tydzień + lista zakupów
  // =====================================================================================
  P.DZIALY = [
    ["warzywa", "Warzywa i owoce"], ["mieso", "Mięso i wędliny"], ["nabial", "Nabiał i jajka"], ["pieczywo", "Pieczywo"],
    ["suche", "Makaron, kasze, ryż, mąka"], ["puszki", "Puszki, słoiki, przetwory"], ["mrozonki", "Mrożonki"]
  ];
  // klucz: [nazwa, dział, jednostka (g | ml | szt | zabek | peczek), opakowanie (opcjonalnie): [ile, opis]]
  P.ING = {
    ziemniaki: ["ziemniaki", "warzywa", "g"], marchew: ["marchew", "warzywa", "szt"], pietruszka: ["pietruszka (korzeń)", "warzywa", "szt"],
    seler: ["seler (korzeń)", "warzywa", "g"], por: ["por", "warzywa", "szt"], cebula: ["cebula", "warzywa", "szt"], czosnek: ["czosnek", "warzywa", "zabek"],
    papryka: ["papryka", "warzywa", "szt"], cukinia: ["cukinia", "warzywa", "szt"], kapusta_biala: ["kapusta biała", "warzywa", "g"],
    pieczarki: ["pieczarki", "warzywa", "g"], koperek: ["koperek", "warzywa", "peczek"], natka: ["natka pietruszki", "warzywa", "peczek"],
    kurczak_udka: ["udka z kurczaka", "mieso", "g"], kurczak_filet: ["filet z kurczaka", "mieso", "g"], mielone: ["mięso mielone", "mieso", "g"],
    kielbasa: ["kiełbasa", "mieso", "g"],
    jajka: ["jajka", "nabial", "szt", [10, "opakowanie 10 szt."]], smietana: ["śmietana 18%", "nabial", "ml"], twarog: ["twaróg półtłusty", "nabial", "g", [250, "kostka ok. 250 g"]],
    ser_zolty: ["ser żółty", "nabial", "g"], mleko: ["mleko", "nabial", "ml", [1000, "karton 1 l"]], maslo: ["masło", "nabial", "g"], jogurt: ["jogurt naturalny", "nabial", "g"],
    chleb: ["chleb", "pieczywo", "szt"],
    makaron: ["makaron krótki (np. świderki, penne)", "suche", "g", [500, "opakowanie 500 g"]], makaron_spaghetti: ["makaron spaghetti", "suche", "g", [500, "opakowanie 500 g"]],
    makaron_lazanki: ["makaron łazanki", "suche", "g", [500, "opakowanie 500 g"]], ryz: ["ryż", "suche", "g"], kasza_gryczana: ["kasza gryczana", "suche", "g"],
    kasza_jeczmienna: ["kasza jęczmienna (pęczak)", "suche", "g"], soczewica: ["soczewica czerwona", "suche", "g"], maka: ["mąka pszenna", "suche", "g", [1000, "opakowanie 1 kg"]],
    bulka_tarta: ["bułka tarta", "suche", "g"],
    pomidory_puszka: ["pomidory krojone (puszka ok. 400 g)", "puszki", "szt"], passata: ["przecier pomidorowy (passata)", "puszki", "ml"],
    fasola_czerwona: ["czerwona fasola (puszka ok. 400 g)", "puszki", "szt"], fasola_biala: ["biała fasola (puszka ok. 400 g)", "puszki", "szt"],
    ciecierzyca: ["ciecierzyca (puszka ok. 400 g)", "puszki", "szt"], kukurydza: ["kukurydza (puszka)", "puszki", "szt"],
    mleko_kokosowe: ["mleko kokosowe (puszka ok. 400 ml)", "puszki", "szt"], ogorki_kiszone: ["ogórki kiszone", "puszki", "g"], kapusta_kiszona: ["kapusta kiszona", "puszki", "g"],
    mieszanka: ["mrożona mieszanka warzyw", "mrozonki", "g"], brokul: ["brokuł mrożony", "mrozonki", "g"]
  };
  // Każde danie: 4 porcje obiadowe. typ: zupa | danie; baza – żeby dzień po dniu nie było tego samego; reheat – dobrze znosi odgrzanie następnego dnia.
  P.RECIPES = [
    { id: "soczewica", n: "Zupa z czerwonej soczewicy", typ: "zupa", mieso: false, baza: "straczki", tags: ["straczki"], reheat: true,
      ing: { soczewica: 250, cebula: 1, marchew: 2, czosnek: 2, pomidory_puszka: 1, chleb: 0.5 }, szafka: ["olej", "papryka słodka", "kmin rzymski (opcjonalnie)"] },
    { id: "kapusniak", n: "Kapuśniak z kiełbasą", typ: "zupa", mieso: true, baza: "ziemniaki", tags: ["kapusta"], reheat: true,
      ing: { kapusta_kiszona: 500, ziemniaki: 600, marchew: 1, cebula: 1, kielbasa: 200, chleb: 0.5 }, szafka: ["olej", "liść laurowy", "ziele angielskie", "majeranek"] },
    { id: "ogorkowa", n: "Zupa ogórkowa", typ: "zupa", mieso: false, baza: "ziemniaki", tags: ["nabial"], reheat: true,
      ing: { ogorki_kiszone: 400, ziemniaki: 600, marchew: 2, pietruszka: 1, smietana: 200, koperek: 1, chleb: 0.5 }, szafka: ["liść laurowy", "ziele angielskie"] },
    { id: "krupnik", n: "Krupnik", typ: "zupa", mieso: false, baza: "kasza", tags: [], reheat: true,
      ing: { kasza_jeczmienna: 150, ziemniaki: 400, marchew: 2, pietruszka: 1, seler: 150, por: 1, natka: 1, chleb: 0.5 }, szafka: ["olej", "liść laurowy", "ziele angielskie"] },
    { id: "krem_marchew", n: "Krem z marchewki z grzankami", typ: "zupa", mieso: false, baza: "pieczywo", tags: ["nabial"], reheat: true,
      ing: { marchew: 8, ziemniaki: 300, cebula: 1, czosnek: 2, smietana: 100, chleb: 0.5 }, szafka: ["olej", "imbir (opcjonalnie)"] },
    { id: "pomidorowa", n: "Zupa pomidorowa z ryżem", typ: "zupa", mieso: false, baza: "ryz", tags: ["nabial"], reheat: true,
      ing: { passata: 700, marchew: 2, pietruszka: 1, seler: 100, por: 1, ryz: 150, smietana: 150 }, szafka: ["olej", "liść laurowy", "ziele angielskie"] },
    { id: "leczo", n: "Leczo z kiełbasą i pieczywem", typ: "danie", mieso: true, baza: "pieczywo", tags: [], reheat: true,
      ing: { papryka: 3, cukinia: 1, cebula: 2, kielbasa: 300, pomidory_puszka: 1, chleb: 0.5 }, szafka: ["olej", "papryka słodka", "koncentrat pomidorowy"] },
    { id: "pulpety", n: "Pulpety w sosie pomidorowym z ziemniakami", typ: "danie", mieso: true, baza: "ziemniaki", tags: [], reheat: true,
      ing: { mielone: 500, jajka: 1, bulka_tarta: 40, cebula: 1, passata: 500, ziemniaki: 1000 }, szafka: ["majeranek", "olej"] },
    { id: "bolonska", n: "Spaghetti po bolońsku z soczewicą", typ: "danie", mieso: true, baza: "makaron", tags: ["straczki"], reheat: true,
      ing: { makaron_spaghetti: 400, mielone: 300, soczewica: 100, marchew: 1, cebula: 1, czosnek: 2, pomidory_puszka: 2 }, szafka: ["olej", "oregano lub bazylia"] },
    { id: "makaron_soczewica", n: "Makaron z sosem pomidorowym z soczewicą i serem", typ: "danie", mieso: false, baza: "makaron", tags: ["straczki", "nabial"], reheat: true,
      ing: { makaron: 400, soczewica: 200, pomidory_puszka: 2, marchew: 1, cebula: 1, czosnek: 2, ser_zolty: 100 }, szafka: ["olej", "oregano lub bazylia"] },
    { id: "chili", n: "Chili z fasolą i ryżem", typ: "danie", mieso: false, baza: "ryz", tags: ["ostre", "straczki"], reheat: true, ryzOsobno: true,
      ing: { fasola_czerwona: 2, kukurydza: 1, pomidory_puszka: 2, papryka: 1, cebula: 1, czosnek: 2, ryz: 250 }, szafka: ["olej", "chili w proszku", "kmin rzymski", "papryka słodka"] },
    { id: "curry", n: "Kurczak curry z warzywami i ryżem", typ: "danie", mieso: true, baza: "ryz", tags: [], reheat: true, ryzOsobno: true,
      ing: { kurczak_filet: 500, mieszanka: 450, mleko_kokosowe: 1, cebula: 1, czosnek: 2, ryz: 250 }, szafka: ["olej", "przyprawa curry"] },
    { id: "leniwe", n: "Pierogi leniwe", typ: "danie", mieso: false, baza: "maka", tags: ["nabial"], reheat: true,
      ing: { twarog: 500, jajka: 2, maka: 200, maslo: 40, bulka_tarta: 30 }, szafka: ["sól", "cukier lub cynamon do podania"] },
    { id: "placki", n: "Placki ziemniaczane ze śmietaną", typ: "danie", mieso: false, baza: "ziemniaki", tags: ["nabial"], reheat: false,
      ing: { ziemniaki: 1500, cebula: 1, jajka: 2, maka: 50, smietana: 200 }, szafka: ["olej do smażenia"] },
    { id: "kasza_pieczarki", n: "Kasza gryczana z sosem pieczarkowym", typ: "danie", mieso: false, baza: "kasza", tags: ["grzyby", "nabial"], reheat: true,
      ing: { kasza_gryczana: 300, pieczarki: 500, cebula: 1, smietana: 200, maka: 15 }, szafka: ["olej", "majeranek"] },
    { id: "ryz_smazony", n: "Ryż smażony z jajkiem i warzywami", typ: "danie", mieso: false, baza: "ryz", tags: [], reheat: false,
      ing: { ryz: 300, jajka: 4, mieszanka: 450, cebula: 1 }, szafka: ["olej", "sos sojowy"] },
    { id: "golabki", n: "Leniwe gołąbki z patelni", typ: "danie", mieso: true, baza: "ryz", tags: ["kapusta"], reheat: true,
      ing: { mielone: 400, kapusta_biala: 800, ryz: 150, cebula: 1, passata: 500 }, szafka: ["olej", "majeranek", "papryka słodka"] },
    { id: "lazanki", n: "Łazanki z kapustą i kiełbasą", typ: "danie", mieso: true, baza: "makaron", tags: ["kapusta"], reheat: true,
      ing: { makaron_lazanki: 400, kapusta_biala: 800, kielbasa: 250, cebula: 1 }, szafka: ["olej", "majeranek"] },
    { id: "nalesniki", n: "Naleśniki z twarogiem", typ: "danie", mieso: false, baza: "maka", tags: ["nabial"], reheat: false,
      ing: { maka: 250, mleko: 500, jajka: 2, twarog: 400 }, szafka: ["olej", "cukier lub cynamon"] },
    { id: "udka", n: "Udka z blachy z ziemniakami i warzywami", typ: "danie", mieso: true, baza: "ziemniaki", tags: [], reheat: true,
      ing: { kurczak_udka: 1000, ziemniaki: 1000, marchew: 3, cebula: 2, czosnek: 4 }, szafka: ["olej", "papryka słodka", "zioła prowansalskie"] },
    { id: "zapiekanka", n: "Zapiekanka makaronowa z brokułem", typ: "danie", mieso: false, baza: "makaron", tags: ["nabial"], reheat: true,
      ing: { makaron: 400, brokul: 450, ser_zolty: 150, jajka: 2, mleko: 250 }, szafka: ["masło lub olej do formy"] },
    { id: "ciecierzyca", n: "Pieczone warzywa z ciecierzycą i sosem jogurtowym", typ: "danie", mieso: false, baza: "ziemniaki", tags: ["straczki", "nabial"], reheat: true,
      ing: { ciecierzyca: 2, ziemniaki: 800, marchew: 3, papryka: 1, cebula: 2, czosnek: 2, jogurt: 400 }, szafka: ["olej", "papryka słodka", "zioła"] },
    { id: "kaszotto", n: "Kaszotto z pieczarkami i porem", typ: "danie", mieso: false, baza: "kasza", tags: ["grzyby", "nabial"], reheat: true,
      ing: { kasza_jeczmienna: 300, pieczarki: 400, por: 1, ser_zolty: 80, cebula: 1 }, szafka: ["olej", "tymianek (opcjonalnie)"] },
    { id: "szakszuka", n: "Szakszuka z pieczywem", typ: "danie", mieso: false, baza: "pieczywo", tags: [], reheat: false,
      ing: { jajka: 8, pomidory_puszka: 2, cebula: 1, papryka: 1, chleb: 1 }, szafka: ["olej", "papryka słodka", "kmin rzymski (opcjonalnie)"] },
    { id: "jarzynowa", n: "Zupa jarzynowa", typ: "zupa", mieso: false, baza: "ziemniaki", tags: [], reheat: true,
      ing: { ziemniaki: 500, marchew: 2, pietruszka: 1, seler: 150, por: 1, mieszanka: 300, natka: 1, chleb: 0.5 }, szafka: ["olej", "liść laurowy", "ziele angielskie"] },
    { id: "makaron_warzywa", n: "Makaron z warzywami w sosie pomidorowym", typ: "danie", mieso: false, baza: "makaron", tags: [], reheat: true,
      ing: { makaron: 400, cukinia: 1, papryka: 1, cebula: 1, czosnek: 2, pomidory_puszka: 2 }, szafka: ["olej", "oregano lub bazylia"] },
    { id: "tortilla", n: "Omlet ziemniaczany (tortilla) z surówką z marchewki", typ: "danie", mieso: false, baza: "jajka", tags: [], reheat: true,
      ing: { ziemniaki: 800, jajka: 8, cebula: 2, marchew: 3 }, szafka: ["olej", "sok z cytryny lub ocet do surówki"] },
    { id: "gulasz_warzywny", n: "Gulasz warzywny z kaszą jęczmienną", typ: "danie", mieso: false, baza: "kasza", tags: [], reheat: true,
      ing: { kasza_jeczmienna: 300, cukinia: 1, papryka: 2, marchew: 2, cebula: 1, czosnek: 2, passata: 500 }, szafka: ["olej", "papryka słodka", "majeranek"] },
    { id: "fasolka", n: "Fasolka po bretońsku", typ: "danie", mieso: true, baza: "straczki", tags: ["straczki"], reheat: true,
      ing: { fasola_biala: 2, kielbasa: 250, passata: 500, cebula: 1, chleb: 0.5 }, szafka: ["olej", "majeranek", "papryka słodka", "liść laurowy"] }
  ];
  P.TAGS = { grzyby: "grzyby", kapusta: "kapusta", ostre: "ostre", straczki: "strączki (soczewica, fasola, ciecierzyca)", nabial: "nabiał" };
  P.DNI = ["poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota", "niedziela"];
  P.MAX_SOUPS = 2;
  var byId = {};
  P.RECIPES.forEach(function (r) { byId[r.id] = r; });
  P.recipe = function (id) { return byId[id] || null; };

  function int(v, def, lo, hi) { var n = parseInt(v, 10); if (isNaN(n)) n = def; return Math.max(lo, Math.min(hi, n)); }

  P.mealOptions = function (o) {
    o = o || {};
    var bez = o.bez;
    if (typeof bez === "string") bez = bez ? bez.split(",") : [];
    return {
      osoby: int(o.osoby, 2, 1, 8), dni: int(o.dni, 7, 3, 7), start: int(o.start, 0, 0, 6),
      tryb: o.tryb === "codziennie" ? "codziennie" : "co2", mieso: ["tak", "malo", "nie"].indexOf(o.mieso) >= 0 ? o.mieso : "malo",
      bez: (bez || []).filter(function (t) { return P.TAGS[t]; }), resztki: o.resztki === true || o.resztki === "1",
      seed: Math.abs(parseInt(o.seed, 10)) || 1, zamiany: P.decodeSwaps(o.zamiany)
    };
  };
  P.decodeSwaps = function (z) {
    if (z && typeof z === "object") return z;
    var out = {};
    String(z || "").split(",").forEach(function (p) { var a = p.split(":"); if (a.length === 2 && byId[a[1]] && /^\d+$/.test(a[0])) out[a[0]] = a[1]; });
    return out;
  };
  P.encodeSwaps = function (z) { return Object.keys(z || {}).sort().map(function (k) { return k + ":" + z[k]; }).join(","); };

  // Sloty gotowania: w trybie „co drugi dzień” jedno gotowanie = obiad dziś + jutro (zawsze zjedzony najpóźniej następnego dnia).
  P.slots = function (o) {
    var out = [], d = 0;
    while (d < o.dni) {
      var span = o.tryb === "co2" ? Math.min(2, o.dni - d) : 1;
      out.push({ i: out.length, days: span === 2 ? [d, d + 1] : [d] });
      d += span;
    }
    if (o.resztki && out.length > 1 && out[out.length - 1].days.length === 1) out[out.length - 1].resztki = true;
    return out;
  };

  function allowed(r, o, slot) {
    if (o.mieso === "nie" && r.mieso) return false;
    for (var i = 0; i < o.bez.length; i++) if (r.tags.indexOf(o.bez[i]) >= 0) return false;
    if (slot.days.length > 1 && !r.reheat) return false;   // na dwa dni tylko dania, które dobrze znoszą odgrzanie
    return true;
  }
  P.candidates = function (o, slot) { return P.RECIPES.filter(function (r) { return allowed(r, o, slot); }); };

  P.mealPlan = function (input) {
    var o = P.mealOptions(input);
    var slots = P.slots(o), rnd = P.rng(o.seed), errors = [], warnings = [];
    var cookSlots = slots.filter(function (s) { return !s.resztki; });
    var meatMax = o.mieso === "nie" ? 0 : o.mieso === "malo" ? Math.min(2, Math.max(1, Math.floor(cookSlots.length / 2))) : cookSlots.length;
    var used = {}, soups = 0, meat = 0, prev = null, relaxed = {};
    // ręczne zamiany najpierw – liczą się do limitów
    cookSlots.forEach(function (s) {
      var id = o.zamiany[s.i], r = id && byId[id];
      if (r && allowed(r, o, s) && !used[id]) { s.r = r; s.fixed = true; used[id] = 1; if (r.typ === "zupa") soups++; if (r.mieso) meat++; }
    });
    cookSlots.forEach(function (s, k) {
      if (s.r) { prev = s.r; return; }
      var next = cookSlots[k + 1] && cookSlots[k + 1].r;
      var pool = P.candidates(o, s).filter(function (r) { return !used[r.id]; });
      var tiers = [
        function (r) { return (r.typ !== "zupa" || soups < P.MAX_SOUPS) && (!r.mieso || meat < meatMax) && (!prev || (r.baza !== prev.baza && !(r.typ === "zupa" && prev.typ === "zupa"))) && (!next || r.baza !== next.baza); },
        function (r) { return (r.typ !== "zupa" || soups < P.MAX_SOUPS) && (!r.mieso || meat < meatMax); },
        function (r) { return !r.mieso || meat < meatMax; },
        function () { return true; }
      ];
      var pick = null;
      for (var t = 0; t < tiers.length && !pick; t++) {
        var c = pool.filter(tiers[t]);
        if (c.length) pick = c[Math.floor(rnd() * c.length)];
      }
      if (pick && pick.typ === "zupa" && soups >= P.MAX_SOUPS) relaxed.zupy = 1;
      if (pick && pick.mieso && meat >= meatMax) relaxed.mieso = 1;
      if (!pick) { errors.push("Za mało dań przy tych wykluczeniach – odznacz któreś z nich albo wybierz mniej dni."); return; }
      s.r = pick; used[pick.id] = 1; if (pick.typ === "zupa") soups++; if (pick.mieso) meat++; prev = pick;
    });
    if (errors.length) return { ok: false, errors: errors.slice(0, 1), o: o };
    var days = [];
    slots.forEach(function (s) {
      s.porcje = o.osoby * s.days.length;
      s.skala = s.porcje / 4;
      s.days.forEach(function (d, j) {
        days.push({ d: d, dzien: P.DNI[(o.start + d) % 7], slot: s.i, r: s.resztki ? null : s.r,
                    rodzaj: s.resztki ? "resztki" : j === 0 ? "gotujesz" : "z wczoraj" });
      });
    });
    var cooks = slots.filter(function (s) { return !s.resztki; });
    if (relaxed.mieso) warnings.push("Przy tych wykluczeniach brakuje dań bez mięsa, więc w planie jest więcej dań mięsnych niż zwykle. Odznacz któreś wykluczenie albo wybierz gotowanie co drugi dzień.");
    if (relaxed.zupy) warnings.push("Przy tych wykluczeniach w planie są więcej niż dwie zupy. Odznacz któreś wykluczenie, jeśli wolisz więcej drugich dań.");
    if (cooks.some(function (s) { return s.r.ryzOsobno && s.days.length > 1; }))
      warnings.push("Ryż do dań na dwa dni najlepiej ugotuj na świeżo drugiego dnia (zajmuje 15 minut). Ugotowany ryż szybko ostudź i zjedz w ciągu doby.");
    return { ok: true, o: o, slots: slots, days: days, cooks: cooks, gotowania: cooks.length, obiady: o.osoby * o.dni,
             porcje: cooks.reduce(function (a, s) { return a + s.porcje; }, 0), warnings: warnings, relaxed: relaxed };
  };

  // ---------- lista zakupów ----------
  P.roundQty = function (q, unit) {
    if (unit === "g" || unit === "ml") return q <= 0 ? 0 : q < 1000 ? Math.ceil(q / 50 - 1e-9) * 50 : Math.ceil(q / 100 - 1e-9) * 100;
    return Math.ceil(q - 1e-9);
  };
  P.fmtQty = function (q, unit) {
    if (unit === "g") return q >= 1000 ? P.num(Math.round(q / 100) / 10) + " kg" : q + " g";
    if (unit === "ml") return q >= 1000 ? P.num(Math.round(q / 100) / 10) + " l" : q + " ml";
    if (unit === "zabek") return q + " " + P.plural(q, "ząbek", "ząbki", "ząbków") + (q >= 6 ? " (" + Math.ceil(q / 8) + " " + P.plural(Math.ceil(q / 8), "główka", "główki", "główek") + ")" : "");
    if (unit === "peczek") return q + " " + P.plural(q, "pęczek", "pęczki", "pęczków");
    if (unit === "szt") return q + " szt.";
    return q + " " + unit;
  };
  P.shopping = function (plan, mam) {
    mam = mam || {};
    var sum = {}, pantry = {};
    plan.cooks.forEach(function (s) {
      Object.keys(s.r.ing).forEach(function (k) { sum[k] = (sum[k] || 0) + s.r.ing[k] * s.skala; });
      s.r.szafka.forEach(function (x) { pantry[x] = 1; });
    });
    var groups = P.DZIALY.map(function (d) { return { id: d[0], name: d[1], items: [] }; });
    Object.keys(sum).forEach(function (k) {
      var ing = P.ING[k];
      var q = P.roundQty(sum[k], ing[2]);
      var item = { key: k, name: ing[0], qty: q, unit: ing[2], text: P.fmtQty(q, ing[2]), mam: !!mam[k] };
      if (ing[3]) { var n = Math.ceil(q / ing[3][0] - 1e-9); item.pack = n + " × " + ing[3][1]; }
      groups.filter(function (g) { return g.id === ing[1]; })[0].items.push(item);
    });
    groups.forEach(function (g) { g.items.sort(function (a, b) { return a.name.localeCompare(b.name, "pl"); }); });
    return { groups: groups.filter(function (g) { return g.items.length; }), pantry: Object.keys(pantry).sort(function (a, b) { return a.localeCompare(b, "pl"); }),
             count: Object.keys(sum).length, toBuy: Object.keys(sum).filter(function (k) { return !mam[k]; }).length };
  };
  P.cost = function (shop, prices, osoby, dni, budget) {
    var total = 0, priced = 0, missing = 0;
    shop.groups.forEach(function (g) { g.items.forEach(function (it) {
      if (it.mam) return;
      var p = P.parsePrice(prices && prices[it.key]);
      if (isNaN(p)) missing++; else { total += p; priced++; }
    }); });
    var b = P.parsePrice(budget);
    var meals = osoby * dni;
    return { total: Math.round(total * 100) / 100, priced: priced, missing: missing, perMeal: meals ? Math.round(total / meals * 100) / 100 : 0,
             budget: isNaN(b) ? null : b, diff: isNaN(b) ? null : Math.round((b - total) * 100) / 100 };
  };
  P.listText = function (plan, shop) {
    var lines = ["Lista zakupów – obiady na " + plan.o.dni + " dni dla " + plan.o.osoby + " " + P.plural(plan.o.osoby, "osoby", "osób", "osób"), ""];
    shop.groups.forEach(function (g) {
      var items = g.items.filter(function (it) { return !it.mam; });
      if (!items.length) return;
      lines.push(g.name.toUpperCase());
      items.forEach(function (it) { lines.push("☐ " + it.name + " – " + it.text); });
      lines.push("");
    });
    if (shop.pantry.length) lines.push("SPRAWDŹ W SZAFCE: " + shop.pantry.join(", "));
    return lines.join("\n").trim() + "\n\nzlotestudio.pl/narzedzia";
  };

  // =====================================================================================
  // 2. Przygotowanie do rozmowy kwalifikacyjnej: pytania, bank historii STAR, „opowiedz o sobie”
  // =====================================================================================
  P.STORIES = [
    ["sukces", "Sukces", "coś, z czego jesteś dumna lub dumny"],
    ["problem", "Problem", "trudna sytuacja, którą rozwiązałaś lub rozwiązałeś"],
    ["blad", "Błąd", "pomyłka, z której wyciągnęłaś lub wyciągnąłeś wnioski"],
    ["wspolpraca", "Współpraca", "sytuacja w zespole, także konfliktowa"],
    ["presja", "Presja", "dużo zadań naraz albo mało czasu"],
    ["nauka", "Nauka", "szybkie nauczenie się czegoś nowego"]
  ];
  P.ROLES = {
    biuro: "Biuro i administracja", klient: "Obsługa klienta i sprzedaż", magazyn: "Magazyn, produkcja, logistyka",
    gastro: "Gastronomia i hotelarstwo", opieka: "Opieka i edukacja", kierownik: "Kierowanie zespołem", inne: "Inne stanowisko"
  };
  // Kompetencje z ogłoszenia: słowa (rdzenie) → pytanie behawioralne i historia, której użyć
  P.COMPS = [
    { id: "klient", n: "Kontakt z klientem", re: /klient|obsług[aię] (klient|gości|pacjent)|gości|reklamac/i, story: "problem",
      q: "Proszę opowiedzieć o trudnym kliencie i o tym, jak Pan/Pani sobie z nim poradził(a).", why: "Czy zachowujesz spokój i szukasz rozwiązania, zamiast się bronić." },
    { id: "zespol", n: "Praca w zespole", re: /zesp[oó]ł|zespo[lł]|współprac|wspolprac|team/i, story: "wspolpraca",
      q: "Proszę opowiedzieć o sytuacji, w której musiał(a) Pan/Pani dogadać się z kimś z zespołu mimo różnicy zdań.", why: "Jak rozwiązujesz nieporozumienia i czy myślisz o wspólnym celu." },
    { id: "organizacja", n: "Organizacja i terminy", re: /organiz|terminow|priorytet|wielozadan|planowa|harmonogram/i, story: "presja",
      q: "Jak Pan/Pani ustala, co zrobić najpierw, gdy kilka spraw jest pilnych naraz? Proszę podać przykład.", why: "Czy masz sposób na priorytety, a nie tylko „staram się”." },
    { id: "stres", n: "Odporność na stres", re: /stres|presj|dynamicznym środowisku|szybkim tempie|intensywn/i, story: "presja",
      q: "Proszę opisać sytuację, w której pracował(a) Pan/Pani pod presją czasu. Co Pan/Pani zrobił(a)?", why: "Czy pod presją działasz konkretnie i dowozisz zadanie." },
    { id: "dokladnosc", n: "Dokładność", re: /dokładn|dokladn|skrupulat|precyz|rzetelnoś|rzetelnos|szczegół|szczegol|sumienn/i, story: "blad",
      q: "Proszę opowiedzieć o błędzie, który Pan/Pani popełnił(a) w pracy lub nauce. Co Pan/Pani zrobił(a) potem?", why: "Czy bierzesz odpowiedzialność i co zmieniasz, żeby błąd się nie powtórzył." },
    { id: "samodzielnosc", n: "Samodzielność", re: /samodziel|inicjatyw|proaktyw|odpowiedzialnoś|odpowiedzialnos/i, story: "sukces",
      q: "Proszę opowiedzieć o sytuacji, w której sam(a) wyszedł/wyszła Pan/Pani z inicjatywą, bez polecenia przełożonego.", why: "Czy widzisz, co trzeba zrobić, i nie czekasz na polecenia." },
    { id: "problemy", n: "Rozwiązywanie problemów", re: /problem|rozwiązyw|rozwiazyw|analityczn|wniosk/i, story: "problem",
      q: "Proszę opisać problem w pracy, którego rozwiązanie nie było oczywiste. Jak Pan/Pani do niego podszedł/podeszła?", why: "Jak myślisz krok po kroku i czy sprawdzasz efekty." },
    { id: "nauka", n: "Szybka nauka", re: /szybk\w* (nauk|uczeni|uczy|przysw)|chę\S* (do )?nauki|chec\w* (do )?nauki|gotowoś\S* do nauki|chęć uczenia|nowych umiejętności/i, story: "nauka",
      q: "Proszę opowiedzieć, jak nauczył(a) się Pan/Pani czegoś nowego w krótkim czasie.", why: "Jak szybko się wdrożysz i czy masz swój sposób na naukę." },
    { id: "sprzedaz", n: "Sprzedaż i cele", re: /sprzeda|target|prowizj|negocjac|realizacj\w* (cel|plan)/i, story: "sukces",
      q: "Proszę opowiedzieć o sytuacji, w której osiągnął/osiągnęła Pan/Pani wyznaczony cel albo wynik. Co dokładnie Pan/Pani zrobił(a)?", why: "Czy potrafisz pokazać swój wkład w wynik konkretami." },
    { id: "elastycznosc", n: "Elastyczność i grafik", re: /elastyczn|zmianow|na zmiany|grafik|weekend|nadgodzin|dyspozycyjn/i, story: "presja",
      q: "Jak reaguje Pan/Pani na nagłe zmiany planu, np. w grafiku albo w zadaniach? Proszę podać przykład.", why: "Czy zmiany wytrącają Cię z równowagi i czy realnie pasuje Ci tryb pracy." },
    { id: "komunikacja", n: "Komunikacja", re: /komunikatywn|komunikac|nawiązywani\w* kontakt|nawiazywani\w* kontakt|interpersonal/i, story: "wspolpraca",
      q: "Proszę opowiedzieć o sytuacji, w której musiał(a) Pan/Pani coś jasno wytłumaczyć osobie, która tego nie rozumiała.", why: "Czy mówisz prosto i sprawdzasz, czy druga osoba zrozumiała." },
    { id: "kierowanie", n: "Kierowanie ludźmi", re: /zarządz|zarzadz|kierowa|lider|koordyn|nadzór|nadzor|motywowa/i, story: "wspolpraca",
      q: "Proszę opowiedzieć o sytuacji, w której musiał(a) Pan/Pani zmotywować zespół albo porozmawiać z kimś o słabszych wynikach.", why: "Jak prowadzisz ludzi: jasne oczekiwania, rozmowa, konsekwencja." },
    { id: "komputer", n: "Obsługa komputera i programów", re: /pakiet\w* biurow|ms office|excel|arkusz\w* kalkulac|komputer|system\w* (erp|crm|wms|sap|magazynow)|\bsap\b/i, story: "nauka",
      q: "Z jakich programów korzysta Pan/Pani na co dzień i do czego? Proszę podać przykład zadania.", why: "Jaki jest Twój realny poziom – opowiedz, co w nich robisz, a nie tylko wymień nazwy." },
    { id: "jezyk", n: "Język obcy", re: /angielsk|niemieck|język\w* obc|jezyk\w* obc|komunikatywn\w* znajomo/i, story: null,
      q: "Czy możemy przez chwilę porozmawiać w języku obcym z ogłoszenia? Proszę opowiedzieć o swojej ostatniej pracy lub nauce.", why: "Sprawdzenie poziomu na żywo – przygotuj 3–4 zdania o sobie w tym języku." }
  ];
  var ROLE_COMPS = { biuro: ["organizacja", "dokladnosc", "komputer"], klient: ["klient", "stres", "sprzedaz"], magazyn: ["dokladnosc", "zespol", "elastycznosc"],
                     gastro: ["klient", "stres", "zespol"], opieka: ["komunikacja", "problemy", "stres"], kierownik: ["kierowanie", "organizacja", "problemy"],
                     inne: ["problemy", "zespol", "organizacja"] };
  var ROLE_Q = {
    biuro: [["Jak dba Pan/Pani o to, żeby w dokumentach nie było błędów?", "Czy masz własny system sprawdzania, np. listę kontrolną.", "Opowiedz o konkretnym sposobie sprawdzania i o tym, jak pilnujesz terminów."]],
    klient: [["Co zrobi Pan/Pani, gdy klient się zdenerwuje, a Pan/Pani nie może spełnić jego prośby?", "Czy zachowasz spokój i zaproponujesz inne rozwiązanie.", "Pokaż kroki: wysłuchać, nazwać problem, zaproponować, co możesz zrobić."]],
    magazyn: [["Jak dba Pan/Pani o bezpieczeństwo i porządek na stanowisku pracy?", "Czy przestrzegasz zasad, gdy nikt nie patrzy.", "Podaj przykład zasady, której pilnujesz, i dlaczego jest ważna."]],
    gastro: [["Jak Pan/Pani działa, gdy jest duży ruch, a do obsłużenia jest kilka stolików lub zamówień naraz?", "Czy masz sposób na kolejność i nie tracisz uśmiechu.", "Opisz swoją kolejność działań i jak komunikujesz się wtedy z zespołem."]],
    opieka: [["Jak buduje Pan/Pani zaufanie z osobą, którą się Pan/Pani opiekuje albo którą uczy?", "Cierpliwość, uważność i granice.", "Podaj przykład z praktyk, wolontariatu albo życia rodzinnego."]],
    kierownik: [["Jak wygląda Pana/Pani pierwszy miesiąc w roli kierownika nowego zespołu?", "Czy najpierw słuchasz i poznajesz ludzi, a dopiero potem zmieniasz.", "Podziel odpowiedź na: rozmowy z zespołem, poznanie wyników, pierwsze małe zmiany."]],
    inne: [["Co według Pana/Pani będzie najtrudniejsze na tym stanowisku na początku?", "Czy realnie rozumiesz tę pracę.", "Nazwij jedną trudność i powiedz, jak się do niej przygotujesz."]]
  };
  // [id, etap, pytanie, co sprawdza rekruter, jak odpowiedzieć, historia]
  var CORE = [
    ["o_sobie", "start", "Proszę opowiedzieć coś o sobie.", "Czy w minutę pokażesz, że pasujesz do tej pracy.", "Formuła: teraz – wcześniej – dlaczego tu. 60–90 sekund, bez życiorysu od szkoły.", null],
    ["dlaczego_my", "motywacja", "Dlaczego interesuje Pana/Panią właśnie ta praca w naszej firmie?", "Czy wiesz, gdzie aplikujesz, i czy zostaniesz na dłużej.", "Połącz jedną rzecz z ogłoszenia lub strony firmy z tym, czego szukasz.", null],
    ["mocne", "motywacja", "Jakie są Pana/Pani mocne strony?", "Czy znasz siebie i czy Twoje mocne strony pasują do stanowiska.", "Wybierz 2 mocne strony z ogłoszenia i do każdej dodaj krótki dowód z życia.", "sukces"],
    ["slabe", "trudne", "Jaka jest Pana/Pani słaba strona?", "Szczerość i to, czy nad sobą pracujesz.", "Prawdziwa, ale niekluczowa dla stanowiska słabość + co już robisz, żeby ją poprawić.", "nauka"],
    ["porazka", "kompetencje", "Proszę opowiedzieć o sytuacji, która Panu/Pani nie wyszła.", "Odpowiedzialność i wyciąganie wniosków.", "Krótko o błędzie, dłużej o tym, co zrobił(a)ś potem i co zmieniłeś/zmieniłaś na stałe.", "blad"],
    ["za_5_lat", "motywacja", "Gdzie widzi się Pan/Pani za kilka lat?", "Czy Twoje plany pasują do tego, co firma może dać.", "Mów o kierunku rozwoju związanym z tą pracą, nie o konkretnym stołku.", null],
    ["pieniadze", "trudne", "Jakie są Pana/Pani oczekiwania finansowe?", "Czy jesteście w podobnych widełkach.", "Podaj widełki, ustal, czy mowa o brutto, czy netto, i zapytaj o cały pakiet. Sprawdź podobne ogłoszenia przed rozmową.", null],
    ["dlaczego_ty", "koniec", "Dlaczego powinniśmy wybrać właśnie Pana/Panią?", "Czy umiesz podsumować swoją wartość.", "3 zdania: co umiesz, dowód, co dasz od pierwszych tygodni.", "sukces"],
    ["pytania", "koniec", "Czy ma Pan/Pani do nas jakieś pytania?", "Zaangażowanie – brak pytań wygląda na brak zainteresowania.", "Zadaj 2–3 pytania z listy niżej. Zawsze zapytaj o dalsze kroki.", null]
  ];
  var SITUATIONS = {
    brak: ["bez_dosw", "trudne", "Nie ma Pan/Pani doświadczenia na takim stanowisku. Dlaczego mamy dać Panu/Pani szansę?", "Czy masz coś w zamian: naukę, praktyki, postawę.",
           "Pokaż doświadczenia zastępcze: praktyki, wolontariat, dorywcze prace, projekty w szkole – i chęć nauki z przykładem.", "nauka"],
    przerwa: ["przerwa", "trudne", "Co robił(a) Pan/Pani w okresie przerwy w pracy?", "Czy przerwa ma wpływ na Twoją gotowość teraz.",
              "Jedno spokojne zdanie o powodzie (bez szczegółów osobistych) i co robisz, żeby wrócić w formie.", null],
    zmiana: ["zmiana_branzy", "trudne", "Dlaczego chce Pan/Pani zmienić branżę?", "Czy to przemyślana decyzja, czy ucieczka.",
             "Mów o tym, do czego idziesz, a nie od czego uciekasz. Pokaż umiejętności, które przeniesiesz.", "nauka"],
    odejscie: ["odejscie", "trudne", "Dlaczego szuka Pan/Pani nowej pracy?", "Czy nie przeniesiesz problemów z poprzedniej pracy.",
               "Bez krytyki poprzedniego pracodawcy. Powiedz, czego szukasz i dlaczego ta praca to daje.", null]
  };
  var ASK_BACK = {
    wspolne: ["Jak wygląda typowy dzień na tym stanowisku?", "Po czym poznam po trzech miesiącach, że dobrze sobie radzę?", "Jak wygląda wdrożenie nowej osoby?",
              "Jakie są kolejne kroki w procesie rekrutacji i kiedy mogę spodziewać się odpowiedzi?"],
    klient: "Z jakimi sprawami klienci przychodzą najczęściej?", gastro: "Jak wygląda grafik i podział zmian?", magazyn: "Jak wygląda grafik i podział zmian?",
    biuro: "Z kim będę najczęściej współpracować na co dzień?", opieka: "Jak wygląda wsparcie dla nowej osoby w pierwszych tygodniach?",
    kierownik: "Jakie największe wyzwanie stoi teraz przed zespołem?", inne: "Co jest teraz największym wyzwaniem w tym zespole?"
  };
  var CHECK = {
    wspolne: ["Przeczytaj ogłoszenie jeszcze raz i zaznacz 5 najważniejszych wymagań.", "Przygotuj 6 historii (sukces, problem, błąd, współpraca, presja, nauka).",
              "Przećwicz na głos „opowiedz o sobie” – 60–90 sekund.", "Sprawdź widełki płacowe w podobnych ogłoszeniach.", "Zapisz 3 pytania do rekrutera.",
              "Po rozmowie: 10 minut notatek i krótki mail z podziękowaniem."],
    stacjonarna: ["Sprawdź dojazd i wyjdź tak, żeby być 10 minut wcześniej.", "Przygotuj wydrukowane CV, długopis i notes.", "Zapisz imię i nazwisko osoby, z którą masz rozmowę."],
    online: ["Dzień wcześniej sprawdź link, kamerę, mikrofon i internet.", "Ustaw kamerę na wysokości oczu i światło przed sobą, nie za plecami.",
             "Wycisz powiadomienia i zamknij zbędne karty.", "Miej pod ręką CV i ściągę – ale patrz w kamerę, kiedy mówisz."],
    telefon: ["Znajdź ciche miejsce i naładuj telefon.", "Miej przed sobą CV, ogłoszenie i ściągę.", "Mów wolniej niż zwykle i uśmiechaj się – słychać to w głosie."]
  };

  P.detect = function (text) {
    var t = String(text || "");
    if (!t.trim()) return [];
    return P.COMPS.map(function (c) {
      var m = t.match(new RegExp(c.re.source, "gi"));
      return { id: c.id, n: c.n, hits: m ? m.length : 0 };
    }).filter(function (c) { return c.hits; }).sort(function (a, b) { return b.hits - a.hits; });
  };

  P.interviewOptions = function (o) {
    o = o || {};
    return { rola: P.ROLES[o.rola] ? o.rola : "inne", staz: ["brak", "mlody", "dosw"].indexOf(o.staz) >= 0 ? o.staz : "mlody",
             forma: ["stacjonarna", "online", "telefon"].indexOf(o.forma) >= 0 ? o.forma : "stacjonarna",
             przerwa: o.przerwa === true || o.przerwa === "1", zmiana: o.zmiana === true || o.zmiana === "1", odejscie: o.odejscie === true || o.odejscie === "1",
             ogloszenie: String(o.ogloszenie || "").slice(0, 8000) };
  };

  P.interview = function (input) {
    var o = P.interviewOptions(input);
    var found = P.detect(o.ogloszenie);
    var compIds = found.map(function (c) { return c.id; }).slice(0, 5);
    ROLE_COMPS[o.rola].forEach(function (id) { if (compIds.length < 5 && compIds.indexOf(id) < 0) compIds.push(id); });
    var qs = [];
    function add(id, etap, q, why, tip, story, src) { if (!qs.some(function (x) { return x.id === id; })) qs.push({ id: id, etap: etap, q: q, why: why, tip: tip, story: story, src: src || "" }); }
    CORE.slice(0, 3).forEach(function (c) { add(c[0], c[1], c[2], c[3], c[4], c[5]); });
    if (o.odejscie || o.staz === "dosw") { var s = SITUATIONS.odejscie; add(s[0], s[1], s[2], s[3], s[4], s[5]); }
    compIds.forEach(function (id) {
      var c = P.COMPS.filter(function (x) { return x.id === id; })[0];
      add("k_" + c.id, "kompetencje", c.q, c.why, c.story ? "Użyj historii „" + P.STORIES.filter(function (s) { return s[0] === c.story; })[0][1] + "” z banku – metodą STAR." : "Przygotuj kilka zdań o sobie w tym języku i przećwicz je na głos.",
          c.story, found.some(function (f) { return f.id === id; }) ? "z ogłoszenia" : "typowe dla stanowiska");
    });
    ROLE_Q[o.rola].forEach(function (r, i) { add("r_" + o.rola + i, "kompetencje", r[0], r[1], r[2], null, "typowe dla stanowiska"); });
    if (!qs.some(function (q) { return q.story === "blad"; })) add.apply(null, CORE[4]);   // bez dwóch pytań o tę samą historię „Błąd”
    if (o.staz === "brak") add.apply(null, SITUATIONS.brak);
    if (o.przerwa) add.apply(null, SITUATIONS.przerwa);
    if (o.zmiana) add.apply(null, SITUATIONS.zmiana);
    add.apply(null, CORE[3]);
    add.apply(null, CORE[5]);
    add.apply(null, CORE[6]);
    add.apply(null, CORE[7]);
    add.apply(null, CORE[8]);
    var order = { start: 0, motywacja: 1, kompetencje: 2, trudne: 3, koniec: 4 };
    qs.forEach(function (q, i) { q.k = i; });
    qs.sort(function (a, b) { return order[a.etap] - order[b.etap] || a.k - b.k; });
    qs.forEach(function (q, i) { q.nr = i + 1; delete q.k; });
    var ask = ASK_BACK.wspolne.slice(0, 3).concat([ASK_BACK[o.rola], ASK_BACK.wspolne[3]]);
    var used = {};
    qs.forEach(function (q) { if (q.story) used[q.story] = (used[q.story] || 0) + 1; });
    return { o: o, comps: found, focus: compIds, questions: qs, askBack: ask, checklist: CHECK.wspolne.concat(CHECK[o.forma]), storyUse: used };
  };

  // ---------- samodzielna kontrola odpowiedzi ----------
  P.words = function (t) { var m = String(t || "").trim().match(/[^\s]+/g); return m ? m.length : 0; };
  P.speakSeconds = function (t) { return Math.round(P.words(t) / 130 * 60); };   // spokojne tempo mówienia: ok. 130 słów na minutę
  P.pitch = function (p) {
    p = p || {};
    var parts = [p.teraz, p.wczesniej, p.dlaczego].map(function (x) { return String(x || "").trim(); });
    var text = parts.filter(Boolean).map(function (x) { return /[.!?…]$/.test(x) ? x : x + "."; }).join(" ");
    var sec = P.speakSeconds(text), tips = [];
    if (!parts[0]) tips.push("Dopisz, czym zajmujesz się teraz (1–2 zdania).");
    if (!parts[1]) tips.push("Dodaj jedno–dwa doświadczenia, które pasują do tej pracy, z jednym konkretem.");
    if (!parts[2]) tips.push("Zakończ tym, dlaczego aplikujesz właśnie tutaj – to zdanie zapamięta rekruter.");
    if (text && sec < 40) tips.push("To mniej niż 40 sekund – dodaj konkret: liczbę, efekt albo przykład.");
    if (sec > 100) tips.push("To ponad 1,5 minuty – skróć. Rekruter i tak dopyta o to, co go zainteresuje.");
    if (/urodzi|lat temu skończy|moje hobby|mam \d+ lat/i.test(text)) tips.push("Pomiń życiorys od urodzenia, wiek i hobby niezwiązane z pracą.");
    return { text: text, words: P.words(text), seconds: sec, ok: !!(parts[0] && parts[1] && parts[2]) && sec >= 40 && sec <= 100, tips: tips };
  };
  P.starCheck = function (s) {
    s = s || {};
    var parts = ["s", "t", "a", "r"].map(function (k) { return String(s[k] || "").trim(); });
    var all = parts.join(" "), tips = [], filled = parts.filter(Boolean).length;
    if (!filled) return { filled: 0, ok: false, tips: [], seconds: 0 };
    var names = ["Sytuacja", "Zadanie", "Działanie", "Rezultat"];
    parts.forEach(function (p, i) { if (!p) tips.push("Uzupełnij: " + names[i] + "."); });
    if (parts[2] && P.words(parts[2]) < P.words(parts[0]) && parts[0]) tips.push("Działanie powinno być najdłuższą częścią – opisz kroki, które zrobiłaś/zrobiłeś.");
    if (/\S(liśmy|łyśmy)(?=[\s.,;:!?]|$)/i.test(parts[2]) && !/\S(łam|łem)(?=[\s.,;:!?]|$)/i.test(parts[2])) tips.push("W „Działaniu” mów o sobie: „zrobiłam / zrobiłem”, a nie tylko „zrobiliśmy”.");
    if (parts[3] && !/\d|udało|zmniejsz|zwiększ|skróci|popraw|zadowol|podziękow|pochwal|wnios|nauczy|od tamtej pory|teraz zawsze/i.test(parts[3]))
      tips.push("Dodaj konkretny efekt w „Rezultacie”: liczbę, czas, reakcję klienta albo wniosek na przyszłość.");
    var sec = P.speakSeconds(all);
    if (parts[2] && P.words(parts[2]) < 8) tips.push("Opisz działanie dokładniej – 2–3 konkretne kroki, które zrobiłaś/zrobiłeś.");
    if (sec > 150) tips.push("Historia trwa ponad 2,5 minuty – skróć sytuację i zadanie do 1–2 zdań.");
    return { filled: filled, ok: filled === 4 && !tips.length, tips: tips, seconds: sec };
  };
  P.practiceFeedback = function (sec) {
    if (sec < 20) return { level: "krotko", text: "Bardzo krótko. Dodaj przykład z życia albo konkretny efekt." };
    if (sec < 45) return { level: "ok-", text: "Zwięźle. Przy pytaniach o sytuacje dodaj więcej o tym, co zrobiłaś/zrobiłeś." };
    if (sec <= 120) return { level: "ok", text: "Dobra długość – rekruter ma konkret i czas na dopytanie." };
    return { level: "dlugo", text: "Ponad 2 minuty. Skróć wstęp i przejdź szybciej do działania i efektu." };
  };

  if (typeof module !== "undefined" && module.exports) { module.exports = P; return; }
  root.ZP = P;

  // =====================================================================================
  // Interfejs (tylko w przeglądarce)
  // =====================================================================================
  var doc = root.document;
  function $(s, el) { return (el || doc).querySelector(s); }
  function $$(s, el) { return Array.prototype.slice.call((el || doc).querySelectorAll(s)); }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function store(k, v) { try { if (v === undefined) return JSON.parse(root.localStorage.getItem(k) || "null"); root.localStorage.setItem(k, JSON.stringify(v)); } catch (e) { return null; } }
  function track(name) { try { if (root.gtag) root.gtag("event", name); } catch (e) { /* brak analityki */ } }
  function enc(obj) { return Object.keys(obj).filter(function (k) { return obj[k] !== "" && obj[k] != null && obj[k] !== false; }).map(function (k) { return k + "=" + encodeURIComponent(obj[k] === true ? "1" : obj[k]); }).join("&"); }
  function dec(s) { var o = {}; String(s || "").replace(/^#/, "").split("&").forEach(function (p) { if (!p) return; var i = p.indexOf("="); try { o[decodeURIComponent(i < 0 ? p : p.slice(0, i))] = i < 0 ? "1" : decodeURIComponent(p.slice(i + 1)); } catch (e) { /* zły link */ } }); return o; }
  function formState(form) {
    var o = {};
    $$("input,select,textarea", form).forEach(function (el) {
      if (!el.name) return;
      if (el.type === "radio") { if (el.checked) o[el.name] = el.value; }
      else if (el.type === "checkbox") { if (el.hasAttribute("data-multi")) { o[el.name] = (o[el.name] || []); if (el.checked) o[el.name].push(el.value); } else o[el.name] = el.checked; }
      else o[el.name] = el.value;
    });
    Object.keys(o).forEach(function (k) { if (Array.isArray(o[k])) o[k] = o[k].join(","); });
    return o;
  }
  function fillForm(form, st) {
    $$("input,select,textarea", form).forEach(function (el) {
      if (!el.name || !(el.name in st)) return;
      if (el.type === "radio") el.checked = el.value === st[el.name];
      else if (el.type === "checkbox") el.checked = el.hasAttribute("data-multi") ? String(st[el.name]).split(",").indexOf(el.value) >= 0 : (st[el.name] === "1" || st[el.name] === true);
      else el.value = st[el.name];
    });
  }
  function copy(btn, text, label) {
    var done = function () { var t = btn.textContent; btn.textContent = label || "Skopiowano ✓"; setTimeout(function () { btn.textContent = t; }, 1800); };
    if (root.navigator.clipboard && root.navigator.clipboard.writeText) root.navigator.clipboard.writeText(text).then(done, function () { root.prompt("Skopiuj:", text); });
    else root.prompt("Skopiuj:", text);
  }
  function share(btn, url, title) {
    if (root.navigator.share) { root.navigator.share({ title: title, url: url }).catch(function () {}); return; }
    copy(btn, url, "Skopiowano link ✓");
  }
  function scrollTo(el) { var y = el.getBoundingClientRect().top + root.pageYOffset - 20; root.scrollTo({ top: y, behavior: "smooth" }); }

  // ---------- planer obiadów ----------
  function initMeals(box) {
    var form = $("form", box), out = $("#wynik", box), sheet = $("#arkusz", box);
    var h = dec(root.location.hash);
    if (Object.keys(h).length) fillForm(form, h); else { var sv = store("zs-obiady-form"); if (sv) fillForm(form, sv); }
    var seedEl = $("[name=seed]", form), swapEl = $("[name=zamiany]", form);
    if (!seedEl.value) seedEl.value = String(Math.floor(Math.random() * 1e6) + 1);
    var last = null;
    function render(force) {
      var st = formState(form), sig = JSON.stringify(st);
      if (sig === last && force !== true) return;
      last = sig;
      store("zs-obiady-form", st);
      var plan = P.mealPlan(st);
      if (!plan.ok) { out.innerHTML = '<div class="zs-err" role="alert">' + esc(plan.errors[0]) + "</div>"; sheet.innerHTML = ""; sheet.hidden = true; return; }
      var o = plan.o, k = "zs-obiady-" + enc({ o: o.osoby, d: o.dni, s: o.start, t: o.tryb, m: o.mieso, b: o.bez.join(","), r: o.resztki, x: o.seed, z: P.encodeSwaps(o.zamiany) });
      var saved = store(k) || {}, mam = saved.mam || {}, prices = saved.ceny || {};
      var shop = P.shopping(plan, mam);
      var html = '<div class="zs-sum"><p class="zs-big"><strong>' + plan.obiady + " " + P.plural(plan.obiady, "obiad", "obiady", "obiadów") + "</strong> (" + o.osoby + " " +
        P.plural(o.osoby, "osoba", "osoby", "osób") + " × " + o.dni + " dni) · gotujesz <strong>" + plan.gotowania + " " + P.plural(plan.gotowania, "raz", "razy", "razy") + "</strong></p>" +
        "<p>Lista zakupów: " + shop.count + " " + P.plural(shop.count, "produkt", "produkty", "produktów") + " w " + shop.groups.length + " " + P.plural(shop.groups.length, "dziale", "działach", "działach") +
        " sklepu. Danie, które Ci nie pasuje, zmienisz przyciskiem 🔄.</p>" +
        plan.warnings.map(function (w) { return '<p class="zs-warn">' + esc(w) + "</p>"; }).join("") +
        '<div class="zs-actions"><button type="button" class="zs-btn" id="drukuj">🖨️ Drukuj plan i listę</button>' +
        '<button type="button" class="zs-btn zs-ghost" id="kopiuj">📋 Kopiuj listę zakupów</button>' +
        '<button type="button" class="zs-btn zs-ghost" id="link">🔗 Link do planu</button>' +
        '<button type="button" class="zs-btn zs-ghost" id="nowy">🎲 Inny zestaw dań</button></div></div>';
      out.innerHTML = html;
      var rows = plan.days.map(function (d) {
        var badge = { gotujesz: '<span class="zs-badge zs-b-cook">gotujesz</span>', "z wczoraj": '<span class="zs-badge">z wczoraj</span>', resztki: '<span class="zs-badge zs-b-left">dzień resztek</span>' }[d.rodzaj];
        var name = d.r ? esc(d.r.n) : "Obiad z tego, co zostało w lodówce i zamrażarce";
        var extra = d.rodzaj === "gotujesz" ? '<small>' + (plan.slots[d.slot].porcje) + " " + P.plural(plan.slots[d.slot].porcje, "porcja", "porcje", "porcji") +
          (plan.slots[d.slot].days.length > 1 ? " – połowa na jutro, do lodówki po ostudzeniu" : "") + (d.r.mieso ? "" : " · bez mięsa") + "</small>" : "";
        var btn = d.rodzaj === "gotujesz" ? '<button type="button" class="zs-swap zs-noprint" data-slot="' + d.slot + '" aria-label="Zmień danie: ' + name + '">🔄</button>' : "";
        return '<tr class="zs-r-' + d.rodzaj.replace(" ", "-") + '"><th>' + esc(d.dzien) + "</th><td>" + badge + "<b>" + name + "</b>" + extra + "</td><td>" + btn + "</td></tr>";
      }).join("");
      var list = shop.groups.map(function (g) {
        return '<div class="zs-shop-g"><h4>' + esc(g.name) + "</h4>" + g.items.map(function (it) {
          return '<div class="zs-item' + (it.mam ? " zs-have" : "") + '"><label><input type="checkbox" data-mam="' + it.key + '"' + (it.mam ? " checked" : "") + '><span class="zs-in"><b>' + esc(it.name) + "</b> " +
            esc(it.text) + (it.pack ? ' <small>(' + esc(it.pack) + ")</small>" : "") + '</span></label><span class="zs-price zs-noprint"><input type="text" inputmode="decimal" placeholder="cena" data-cena="' + it.key +
            '" value="' + esc(prices[it.key] || "") + '" aria-label="Cena: ' + esc(it.name) + '"></span></div>';
        }).join("") + "</div>";
      }).join("");
      sheet.innerHTML = '<div class="zs-sheet-head"><div><h3>Obiady na ' + o.dni + " dni</h3><p>" + o.osoby + " " + P.plural(o.osoby, "osoba", "osoby", "osób") +
        " · " + (o.tryb === "co2" ? "gotujesz co drugi dzień" : "gotujesz codziennie") + "</p></div></div>" +
        '<table class="zs-week">' + rows + "</table>" +
        '<h3 class="zs-shop-h">Lista zakupów</h3><p class="zs-hint zs-noprint">Zaznacz to, co już masz w domu – zniknie z kopiowanej listy. Ceny są opcjonalne: wpisz je w sklepie albo z paragonu, a policzymy koszt obiadu.</p>' +
        '<div class="zs-shop">' + list + "</div>" +
        (shop.pantry.length ? '<p class="zs-pantry"><b>Sprawdź w szafce:</b> ' + esc(shop.pantry.join(", ")) + "</p>" : "") +
        '<div class="zs-costbox zs-noprint"><div class="zs-row"><div><label class="zs-l" for="f-budzet">Twój budżet na te obiady (opcjonalnie)</label><div class="zs-money"><input type="text" inputmode="decimal" id="f-budzet" placeholder="np. 200" value="' +
        esc(saved.budzet || "") + '"></div></div><div id="koszt" aria-live="polite"></div></div></div>' +
        '<div class="zs-storage"><b>Bezpiecznie:</b> ugotowane danie ostudź i schowaj do lodówki w ciągu 2 godzin, zjedz w ciągu 2–3 dni. Jeśli plan się przesunie – zamroź porcję od razu po ostudzeniu. ' +
        "Rozmrożonego jedzenia nie zamrażaj ponownie.</div>" +
        '<p class="zs-foot">Plan z darmowego planera obiadów · zlotestudio.pl/narzedzia</p>';
      sheet.hidden = false;
      function costs() {
        var c = P.cost(shop, prices, o.osoby, o.dni, saved.budzet);
        var el = $("#koszt", sheet);
        if (!c.priced) { el.innerHTML = '<p class="zs-hint">Wpisz ceny przy produktach, żeby zobaczyć koszt tygodnia i jednego obiadu.</p>'; return; }
        el.innerHTML = (c.missing ? '<p class="zs-big">Wpisane ceny: <strong>' + P.money(c.total) + "</strong></p><p>Brakuje cen przy " + c.missing + " " +
            P.plural(c.missing, "produkcie", "produktach", "produktach") + " – uzupełnij je albo zaznacz „mam”, a policzymy koszt jednego obiadu.</p>"
          : '<p class="zs-big">Razem: <strong>' + P.money(c.total) + "</strong></p><p>Jeden obiad: <strong>" + P.money(c.perMeal) + "</strong></p>") +
          (c.budget != null && !c.missing ? (c.diff >= 0 ? '<p class="zs-ok">Mieścisz się w budżecie – zostaje ' + P.money(c.diff) + ".</p>" : '<p class="zs-warn">Przekraczasz budżet o ' + P.money(-c.diff) + ". Zamień jedno danie mięsne na bezmięsne (🔄) albo sprawdź, co już masz w domu.</p>") : "");
      }
      costs();
      function save() { store(k, { mam: mam, ceny: prices, budzet: saved.budzet }); }
      $$("[data-mam]", sheet).forEach(function (c) {
        c.addEventListener("change", function () { var key = c.getAttribute("data-mam"); if (c.checked) mam[key] = 1; else delete mam[key]; c.closest(".zs-item").classList.toggle("zs-have", c.checked); shop = P.shopping(plan, mam); save(); costs(); });
      });
      $$("[data-cena]", sheet).forEach(function (inp) {
        inp.addEventListener("input", function () { var key = inp.getAttribute("data-cena"); if (inp.value.trim()) prices[key] = inp.value; else delete prices[key]; save(); costs(); });
      });
      $("#f-budzet", sheet).addEventListener("input", function (e) { saved.budzet = e.target.value; save(); costs(); });
      $$("[data-slot]", sheet).forEach(function (b) {
        b.addEventListener("click", function () {
          var slot = plan.slots[+b.getAttribute("data-slot")];
          var taken = plan.cooks.filter(function (s) { return s !== slot; }).map(function (s) { return s.r.id; });
          var c = P.candidates(o, slot).filter(function (r) { return taken.indexOf(r.id) < 0; });
          var i = c.map(function (r) { return r.id; }).indexOf(slot.r.id);
          var next = c[(i + 1) % c.length];
          if (!next || next.id === slot.r.id) return;
          var z = P.decodeSwaps(swapEl.value); z[slot.i] = next.id; swapEl.value = P.encodeSwaps(z);
          track("obiady_zamiana"); render(true);
        });
      });
      $("#drukuj", out).addEventListener("click", function () { track("obiady_druk"); root.print(); });
      $("#kopiuj", out).addEventListener("click", function (e) { track("obiady_kopiuj"); copy(e.target, P.listText(plan, P.shopping(plan, mam)), "Skopiowano listę ✓"); });
      $("#link", out).addEventListener("click", function (e) { share(e.target, root.location.href.split("#")[0] + "#" + enc(formState(form)), "Mój plan obiadów"); });
      $("#nowy", out).addEventListener("click", function () { seedEl.value = String(Math.floor(Math.random() * 1e6) + 1); swapEl.value = ""; track("obiady_losuj"); render(true); });
    }
    var timer;
    form.addEventListener("change", function () { render(); });
    form.addEventListener("input", function () { clearTimeout(timer); timer = setTimeout(render, 150); });
    form.addEventListener("submit", function (e) { e.preventDefault(); render(true); track("obiady_generuj"); scrollTo(out); });
    root.addEventListener("hashchange", function () { var x = dec(root.location.hash); if (Object.keys(x).length) { fillForm(form, x); render(true); } });
    render();
  }

  // ---------- przygotowanie do rozmowy ----------
  function initInterview(box) {
    var form = $("form", box), out = $("#wynik", box), sheet = $("#arkusz", box);
    var h = dec(root.location.hash);
    if (Object.keys(h).length) fillForm(form, h); else { var sv = store("zs-rozmowa-form"); if (sv) fillForm(form, sv); }
    var notes = store("zs-rozmowa-notatki") || { stories: {}, pitch: {}, done: {} };
    notes.stories = notes.stories || {}; notes.pitch = notes.pitch || {}; notes.done = notes.done || {};
    function save() { store("zs-rozmowa-notatki", notes); }
    var data = null, lastSig = null;

    function render(force) {
      var st = formState(form), sig = JSON.stringify(st);
      if (sig === lastSig && force !== true) return;   // np. „change” po opuszczeniu pola – nie przebudowuj (zamknęłoby otwarte pytania)
      lastSig = sig;
      store("zs-rozmowa-form", st);
      data = P.interview(st);
      var comps = data.comps.length ? '<p>W ogłoszeniu widać: ' + data.comps.map(function (c) { return '<span class="zs-pill">' + esc(c.n) + "</span>"; }).join(" ") + "</p>"
        : (data.o.ogloszenie.trim() ? '<p class="zs-hint">Nie rozpoznaliśmy wymagań w tekście ogłoszenia – pytania dobraliśmy do rodzaju stanowiska.</p>' : "");
      var etapy = { start: "Na początek", motywacja: "Motywacja i dopasowanie", kompetencje: "Twoje doświadczenie i umiejętności", trudne: "Pytania trudniejsze", koniec: "Na koniec" };
      var lastEtap = "", qhtml = "";
      data.questions.forEach(function (q) {
        if (q.etap !== lastEtap) { qhtml += "<h4>" + etapy[q.etap] + "</h4>"; lastEtap = q.etap; }
        var story = q.story ? P.STORIES.filter(function (s) { return s[0] === q.story; })[0] : null;
        qhtml += '<details class="zs-q" data-q="' + q.id + '"><summary><span class="zs-qn">' + q.nr + "</span>" + esc(q.q) + (q.src === "z ogłoszenia" ? ' <span class="zs-pill zs-pill-s">z ogłoszenia</span>' : "") +
          (notes.done[q.id] ? ' <span class="zs-ok-tick" title="przećwiczone">✓</span>' : "") + "</summary>" +
          '<p><b>Co sprawdza rekruter:</b> ' + esc(q.why) + "</p><p><b>Jak odpowiedzieć:</b> " + esc(q.tip) + "</p>" +
          (story ? '<p><a href="#historia-' + story[0] + '" class="zs-link">→ Twoja historia „' + story[1] + "”</a></p>" : "") +
          (q.id === "o_sobie" ? '<p><a href="#o-sobie" class="zs-link">→ Ułóż swoje „opowiedz o sobie”</a></p>' : "") +
          '<label class="zs-check"><input type="checkbox" data-done="' + q.id + '"' + (notes.done[q.id] ? " checked" : "") + "><span>Przećwiczone na głos</span></label></details>";
      });
      var stories = P.STORIES.map(function (s) {
        var v = notes.stories[s[0]] || {};
        var uses = data.storyUse[s[0]] || 0;
        return '<details class="zs-story" id="historia-' + s[0] + '"><summary><b>' + s[1] + "</b> – " + esc(s[2]) + (uses ? ' <span class="zs-pill zs-pill-s">' + uses + " " + P.plural(uses, "pytanie", "pytania", "pytań") + "</span>" : "") +
          '<span class="zs-st" data-st="' + s[0] + '"></span></summary>' +
          [["s", "Sytuacja", "Gdzie i kiedy? 1–2 zdania."], ["t", "Zadanie", "Co było do zrobienia albo jaki był problem?"], ["a", "Działanie", "Co TY zrobiłaś / zrobiłeś – krok po kroku. Najdłuższa część."], ["r", "Rezultat", "Jak się skończyło? Liczba, efekt, reakcja albo wniosek."]].map(function (f) {
            return '<label class="zs-l" for="st-' + s[0] + f[0] + '">' + f[1] + ' <small>' + f[2] + '</small></label><textarea id="st-' + s[0] + f[0] + '" rows="2" data-story="' + s[0] + '" data-part="' + f[0] + '">' + esc(v[f[0]] || "") + "</textarea>";
          }).join("") + '<div class="zs-feedback" data-fb="' + s[0] + '" aria-live="polite"></div></details>';
      }).join("");
      out.innerHTML = '<div class="zs-sum"><p class="zs-big"><strong>' + data.questions.length + " pytań</strong>, które najpewniej usłyszysz – " + esc(P.ROLES[data.o.rola].toLowerCase()) + ".</p>" + comps +
        '<div class="zs-actions"><button type="button" class="zs-btn" id="cwicz">🎤 Tryb ćwiczeń</button><button type="button" class="zs-btn zs-ghost" id="drukuj">🖨️ Drukuj ściągę</button></div>' +
        '<p class="zs-small">Twoje notatki zapisują się tylko w tej przeglądarce. Nic nie wysyłamy.</p></div>' +
        '<div id="trening" hidden></div>' +
        '<h3>1. Pytania – kliknij, żeby zobaczyć wskazówki</h3><div class="zs-qs">' + qhtml + "</div>" +
        '<h3 id="o-sobie">2. „Proszę opowiedzieć o sobie” – Twoja odpowiedź</h3><p class="zs-hint" style="margin-top:0">Formuła: teraz – wcześniej – dlaczego tu. Cel: 60–90 sekund.</p>' +
        [["teraz", "Teraz", "Czym się zajmujesz obecnie? 1–2 zdania."], ["wczesniej", "Wcześniej", "1–2 doświadczenia pasujące do tej pracy, z jednym konkretem."], ["dlaczego", "Dlaczego tu", "Czego szukasz i dlaczego ta praca do tego pasuje?"]].map(function (f) {
          return '<label class="zs-l" for="p-' + f[0] + '">' + f[1] + " <small>" + f[2] + '</small></label><textarea id="p-' + f[0] + '" rows="2" data-pitch="' + f[0] + '">' + esc(notes.pitch[f[0]] || "") + "</textarea>";
        }).join("") + '<div id="pitch" aria-live="polite"></div>' +
        '<h3>3. Bank sześciu historii (metoda STAR)</h3><p class="zs-hint" style="margin-top:0">Sześć dobrze przygotowanych historii wystarcza na większość pytań o sytuacje z pracy. Jedna historia pasuje do kilku pytań.</p>' + stories +
        '<h3>4. Twoje pytania do rekrutera</h3><ul class="zs-list">' + data.askBack.map(function (q) { return "<li>" + esc(q) + "</li>"; }).join("") + "</ul>" +
        '<h3>5. Lista kontrolna</h3><div class="zs-checks">' + data.checklist.map(function (c, i) { var id = "c" + i + "_" + c.length; return '<label class="zs-check"><input type="checkbox" data-chk="' + id + '"' + (notes.done[id] ? " checked" : "") + "><span>" + esc(c) + "</span></label>"; }).join("") + "</div>";

      function pitchUpd() {
        var p = P.pitch(notes.pitch), el = $("#pitch", out);
        el.innerHTML = p.text ? '<div class="zs-sum zs-pitch"><p>' + esc(p.text) + '</p><p class="zs-small">' + p.words + " słów · ok. " + p.seconds + " s mówienia" + (p.ok ? " · ✓ dobra długość" : "") + "</p>" +
          (p.tips.length ? '<ul class="zs-tips">' + p.tips.map(function (t) { return "<li>" + esc(t) + "</li>"; }).join("") + "</ul>" : "") + "</div>" : "";
      }
      function storyUpd(id) {
        var c = P.starCheck(notes.stories[id]), fb = $('[data-fb="' + id + '"]', out), stEl = $('[data-st="' + id + '"]', out);
        stEl.textContent = c.filled ? (c.ok ? " ✓ gotowa" : " · " + c.filled + "/4") : "";
        fb.innerHTML = c.filled ? (c.ok ? '<p class="zs-ok">Gotowa historia, ok. ' + c.seconds + " s mówienia.</p>" : '<ul class="zs-tips">' + c.tips.map(function (t) { return "<li>" + esc(t) + "</li>"; }).join("") + "</ul>") : "";
      }
      pitchUpd(); P.STORIES.forEach(function (s) { storyUpd(s[0]); });
      $$("[data-pitch]", out).forEach(function (t) { t.addEventListener("input", function () { notes.pitch[t.getAttribute("data-pitch")] = t.value; save(); pitchUpd(); sheetUpd(); }); });
      $$("[data-story]", out).forEach(function (t) { t.addEventListener("input", function () { var id = t.getAttribute("data-story"); notes.stories[id] = notes.stories[id] || {}; notes.stories[id][t.getAttribute("data-part")] = t.value; save(); storyUpd(id); sheetUpd(); }); });
      $$("[data-done],[data-chk]", out).forEach(function (c) { c.addEventListener("change", function () { var id = c.getAttribute("data-done") || c.getAttribute("data-chk"); if (c.checked) notes.done[id] = 1; else delete notes.done[id]; save(); }); });
      $$("a.zs-link", out).forEach(function (a) { a.addEventListener("click", function (e) { var t = $(a.getAttribute("href"), out); if (!t) return; e.preventDefault(); if (t.tagName === "DETAILS") t.open = true; scrollTo(t); }); });
      $("#drukuj", out).addEventListener("click", function () { track("rozmowa_druk"); sheetUpd(); root.print(); });
      $("#cwicz", out).addEventListener("click", function () { track("rozmowa_cwicz"); practice(); });
      sheetUpd();
    }
    function sheetUpd() {
      if (!data) return;
      var p = P.pitch(notes.pitch);
      var st = P.STORIES.filter(function (s) { return P.starCheck(notes.stories[s[0]]).filled; }).map(function (s) {
        var v = notes.stories[s[0]];
        return "<div class=\"zs-print-story\"><b>" + s[1] + ":</b> " + ["s", "t", "a", "r"].map(function (k, i) { return v[k] ? "<i>" + "STAR"[i] + "</i> " + esc(v[k]) : ""; }).filter(Boolean).join(" · ") + "</div>";
      }).join("");
      sheet.innerHTML = '<div class="zs-sheet-head"><div><h3>Ściąga na rozmowę</h3><p>' + esc(P.ROLES[data.o.rola]) + "</p></div></div>" +
        (p.text ? "<h4>Opowiedz o sobie</h4><p>" + esc(p.text) + "</p>" : "") + (st ? "<h4>Moje historie</h4>" + st : "") +
        "<h4>Pytania, których się spodziewam</h4><ol class=\"zs-print-q\">" + data.questions.map(function (q) { return "<li>" + esc(q.q) + (q.story ? " <small>→ " + P.STORIES.filter(function (s) { return s[0] === q.story; })[0][1] + "</small>" : "") + "</li>"; }).join("") + "</ol>" +
        "<h4>Moje pytania do rekrutera</h4><ul>" + data.askBack.map(function (q) { return "<li>" + esc(q) + "</li>"; }).join("") + "</ul>" +
        "<h4>Lista kontrolna</h4><ul class=\"zs-print-c\">" + data.checklist.map(function (c) { return "<li>☐ " + esc(c) + "</li>"; }).join("") + "</ul>" +
        '<p class="zs-foot">Ściąga z darmowego narzędzia · zlotestudio.pl/narzedzia</p>';
    }
    function practice() {
      var el = $("#trening", out), qs = data.questions.filter(function (q) { return q.id !== "pytania"; });
      var order = qs.map(function (q) { return q; }), idx = -1, t0 = 0, tick = null;
      for (var i = order.length - 1; i > 0; i--) { var j = Math.floor(Math.random() * (i + 1)); var tmp = order[i]; order[i] = order[j]; order[j] = tmp; }
      el.hidden = false;
      function stop() { if (tick) { clearInterval(tick); tick = null; } }
      function next() {
        stop(); idx = (idx + 1) % order.length;
        var q = order[idx];
        el.innerHTML = '<div class="zs-train"><p class="zs-label">Pytanie ' + (idx + 1) + " z " + order.length + '</p><p class="zs-train-q">' + esc(q.q) + "</p>" +
          '<p class="zs-timer" id="zegar">0:00</p><div class="zs-actions"><button type="button" class="zs-btn" id="start">▶ Odpowiadam na głos</button>' +
          '<button type="button" class="zs-btn zs-ghost" id="dalej">Następne pytanie</button><button type="button" class="zs-btn zs-ghost" id="koniec">Zakończ</button></div><div id="ocena" aria-live="polite"></div></div>';
        $("#start", el).addEventListener("click", function (e) {
          if (tick) {
            stop(); var sec = Math.round((Date.now() - t0) / 1000), f = P.practiceFeedback(sec);
            e.target.textContent = "▶ Jeszcze raz";
            $("#ocena", el).innerHTML = '<p class="' + (f.level === "ok" ? "zs-ok" : "zs-warn") + '">' + esc(f.text) + '</p><p class="zs-small">Sprawdź: czy był konkretny przykład? Czy powiedziałaś/powiedziałeś, co TY zrobiłaś/zrobiłeś? Czy był efekt?</p>';
            notes.done[q.id] = 1; save(); return;
          }
          t0 = Date.now(); e.target.textContent = "■ Skończyłam / skończyłem"; $("#ocena", el).innerHTML = "";
          tick = setInterval(function () { var s = Math.floor((Date.now() - t0) / 1000); $("#zegar", el).textContent = Math.floor(s / 60) + ":" + ("0" + s % 60).slice(-2); $("#zegar", el).className = "zs-timer" + (s > 120 ? " zs-late" : ""); }, 250);
        });
        $("#dalej", el).addEventListener("click", next);
        $("#koniec", el).addEventListener("click", function () { stop(); el.hidden = true; el.innerHTML = ""; });
      }
      next(); scrollTo(el);
    }
    var timer;
    form.addEventListener("input", function () { clearTimeout(timer); timer = setTimeout(render, 400); });
    form.addEventListener("change", render);
    form.addEventListener("submit", function (e) { e.preventDefault(); render(); track("rozmowa_generuj"); scrollTo(out); });
    render();
  }

  function boot() {
    $$("[data-planer]").forEach(function (box) {
      try {
        if (box.getAttribute("data-planer") === "obiady") initMeals(box);
        else if (box.getAttribute("data-planer") === "rozmowa") initInterview(box);
      } catch (e) {
        var o = $("#wynik", box);
        if (o) o.innerHTML = '<div class="zs-err" role="alert">Coś poszło nie tak w tej przeglądarce. Odśwież stronę albo spróbuj w innej przeglądarce.</div>';
        if (root.console) root.console.error(e);
      }
    });
  }
  if (doc.readyState === "loading") doc.addEventListener("DOMContentLoaded", boot); else boot();
})(typeof window !== "undefined" ? window : this);
