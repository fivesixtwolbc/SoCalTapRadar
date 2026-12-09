/* SoCal Tap Radar frontend. Reads data/taplist.json only; no build step. */
(function () {
  "use strict";

  var HOME = { lat: 33.8817, lng: -118.117, label: "Bellflower" };
  var REGIONS = ["Long Beach", "OC", "LA", "SD", "SLO"];
  var STYLE_TAGS = ["WCIPA", "Hazy", "Hoppy", "Pilsner / Lager", "Light & Crispy", "Sour / Wild",
    "Stout / Dark", "Dark & Heavy", "Dark & Malty", "Other / Specialty"];
  var ABV_RANGES = [
    { id: "lt5", label: "Under 5%", test: function (a) { return a < 5; } },
    { id: "5to7", label: "5–6.9%", test: function (a) { return a >= 5 && a < 7; } },
    { id: "7to10", label: "7–9.9%", test: function (a) { return a >= 7 && a < 10; } },
    { id: "10up", label: "10%+", test: function (a) { return a >= 10; } }
  ];
  var SAVED_KEY = "tr.saved.v1";

  var state = {
    data: null,
    origin: HOME,
    q: "",
    regions: new Set(),
    tags: new Set(),
    abv: new Set(),
    saved: false,
    house: false,
    guest: false,
    newOnly: false,
    dog: false,
    food: false,
    sort: "distance",
    savedIds: loadSaved()
  };

  // ---------- helpers ----------
  function $(id) { return document.getElementById(id); }

  function el(tag, props, kids) {
    var n = document.createElement(tag);
    if (props) {
      Object.keys(props).forEach(function (k) {
        if (k === "text") n.textContent = props[k];
        else if (k === "class") n.className = props[k];
        else if (k.slice(0, 2) === "on") n.addEventListener(k.slice(2), props[k]);
        else n.setAttribute(k, props[k]);
      });
    }
    (kids || []).forEach(function (c) { if (c) n.appendChild(c); });
    return n;
  }

  function loadSaved() {
    try { return new Set(JSON.parse(localStorage.getItem(SAVED_KEY) || "[]")); }
    catch (e) { return new Set(); }
  }
  function persistSaved() {
    try { localStorage.setItem(SAVED_KEY, JSON.stringify(Array.from(state.savedIds))); }
    catch (e) { /* private mode: keep in memory */ }
  }

  function miles(a, b) {
    var R = 3958.8, rad = Math.PI / 180;
    var dLat = (b.lat - a.lat) * rad, dLng = (b.lng - a.lng) * rad;
    var h = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.sin(dLng / 2) * Math.sin(dLng / 2);
    return 2 * R * Math.asin(Math.sqrt(h));
  }

  function ago(iso) {
    if (!iso) return "never";
    var mins = Math.round((Date.now() - Date.parse(iso)) / 60000);
    if (isNaN(mins)) return "unknown";
    if (mins < 2) return "just now";
    if (mins < 90) return mins + " min ago";
    var h = Math.round(mins / 60);
    if (h < 36) return h + " hr ago";
    return Math.round(h / 24) + " days ago";
  }

  // ---------- derived data ----------
  function prepare(data) {
    var windowMs = (data.new_window_hours || 72) * 3600 * 1000;
    var now = Date.now();
    data.venues.forEach(function (v) {
      var times = v.taps.map(function (t) { return Date.parse(t.first_seen); }).filter(isFinite);
      var earliest = times.length ? Math.min.apply(null, times) : now;
      v._latestFirstSeen = times.length ? Math.max.apply(null, times) : 0;
      v.taps.forEach(function (t) {
        var fs = Date.parse(t.first_seen);
        // A venue's first-ever scrape stamps every beer identically; that isn't "new".
        t._isNew = isFinite(fs) && fs > earliest && now - fs <= windowMs;
        t._hay = [t.beer, t.brewery, t.raw_style, t.normalized_style, (t.style_tags || []).join(" "), t.notes]
          .filter(Boolean).join(" ").toLowerCase();
      });
      v._hay = [v.name, v.branch, v.region].filter(Boolean).join(" ").toLowerCase();
    });
    return data;
  }

  function tapFiltersActive() {
    return !!(state.q || state.tags.size || state.abv.size || state.newOnly ||
      (state.house !== state.guest));
  }
  function anyFilterActive() {
    return tapFiltersActive() || state.regions.size || state.saved || state.dog || state.food;
  }

  function tapMatches(t, venue, tokens, venueMatchesAll) {
    if (state.house && !state.guest && t.is_guest) return false;
    if (state.guest && !state.house && !t.is_guest) return false;
    if (state.newOnly && !t._isNew) return false;
    if (state.tags.size) {
      var tags = t.style_tags || [];
      var hit = false;
      state.tags.forEach(function (g) { if (tags.indexOf(g) !== -1) hit = true; });
      if (!hit) return false;
    }
    if (state.abv.size) {
      if (t.abv === null || t.abv === undefined) return false;
      var ok = false;
      ABV_RANGES.forEach(function (r) { if (state.abv.has(r.id) && r.test(t.abv)) ok = true; });
      if (!ok) return false;
    }
    for (var i = 0; i < tokens.length; i++) {
      if (t._hay.indexOf(tokens[i]) === -1 && !venueMatchesAll[i]) return false;
    }
    return true;
  }

  function compute() {
    var tokens = state.q.toLowerCase().split(/\s+/).filter(Boolean);
    var out = [];
    state.data.venues.forEach(function (v) {
      if (state.regions.size && !state.regions.has(v.region)) return;
      if (state.saved && !state.savedIds.has(v.id)) return;
      if (state.dog && !v.dog_friendly) return;
      if (state.food && !v.has_food) return;
      var venueMatchesAll = tokens.map(function (tk) { return v._hay.indexOf(tk) !== -1; });
      var taps = v.taps.filter(function (t) { return tapMatches(t, v, tokens, venueMatchesAll); });
      if (tapFiltersActive() && !taps.length) return;
      out.push({ v: v, taps: taps, dist: miles(state.origin, v) });
    });
    out.sort(function (a, b) {
      if (state.sort === "name") return a.v.name.localeCompare(b.v.name);
      if (state.sort === "newest") return b.v._latestFirstSeen - a.v._latestFirstSeen || a.dist - b.dist;
      return a.dist - b.dist;
    });
    return out;
  }

  // ---------- rendering ----------
  function pill(label, pressed, onclick) {
    return el("button", { class: "pill", type: "button", "aria-pressed": String(!!pressed), text: label, onclick: onclick });
  }

  function renderPills() {
    var rp = $("regionPills"); rp.textContent = "";
    REGIONS.forEach(function (r) {
      rp.appendChild(pill(r, state.regions.has(r), function () { toggleSet(state.regions, r); }));
    });

    var tp = $("togglePills"); tp.textContent = "";
    [
      ["★ Saved", "saved"], ["Newly Tapped", "newOnly"], ["House", "house"], ["Guest", "guest"],
      ["🐶 Dog-Friendly", "dog"], ["🍴 Food", "food"]
    ].forEach(function (p) {
      tp.appendChild(pill(p[0], state[p[1]], function () { state[p[1]] = !state[p[1]]; update(); }));
    });

    var sp = $("stylePills"); sp.textContent = "";
    STYLE_TAGS.forEach(function (t) {
      sp.appendChild(pill(t, state.tags.has(t), function () { toggleSet(state.tags, t); }));
    });

    var ap = $("abvPills"); ap.textContent = "";
    ABV_RANGES.forEach(function (r) {
      ap.appendChild(pill(r.label, state.abv.has(r.id), function () { toggleSet(state.abv, r.id); }));
    });
  }

  function toggleSet(set, v) { if (set.has(v)) set.delete(v); else set.add(v); update(); }

  function tapRow(t) {
    var abv = (t.abv === null || t.abv === undefined) ? null : t.abv.toFixed(1) + "%";
    var sub = [];
    if (t._isNew) sub.push(el("span", { class: "tag new", text: "NEW" }));
    if (t.is_guest) sub.push(el("span", { class: "tag guest", text: "Guest" }));
    var line = [t.brewery, t.raw_style || (t.normalized_style !== "Other / Specialty" ? t.normalized_style : "")]
      .filter(Boolean).join(" · ");
    if (line) sub.push(el("span", { text: line }));
    (t.style_tags || []).forEach(function (g) {
      if (g !== "Other / Specialty") sub.push(el("span", { class: "tag", text: g }));
    });
    return el("li", { class: "tap" }, [
      el("span", { class: "t-name", text: t.beer }),
      el("span", { class: "t-abv" + (abv ? "" : " none"), text: abv || "—" }),
      el("div", { class: "t-sub" }, sub)
    ]);
  }

  function venueCard(r) {
    var v = r.v, saved = state.savedIds.has(v.id);
    var title = el("h2", { class: "v-name", text: v.name });
    if (v.branch) title.appendChild(el("span", { class: "v-branch", text: " · " + v.branch }));

    var star = el("button", {
      class: "star", type: "button", "aria-pressed": String(saved),
      "aria-label": (saved ? "Unsave " : "Save ") + v.name, text: saved ? "★" : "☆",
      onclick: function () {
        if (state.savedIds.has(v.id)) state.savedIds.delete(v.id); else state.savedIds.add(v.id);
        persistSaved(); update();
      }
    });

    var badges = [];
    if (v.dog_friendly) badges.push(el("span", { class: "badge", text: "🐶 Dog-friendly" }));
    if (v.has_food) badges.push(el("span", { class: "badge", text: "🍴 Food" }));
    if (v.is_taproom_only) badges.push(el("span", { class: "badge", text: "Taproom" }));
    if (v.status === "stale_error" || v.status === "stale_empty") {
      badges.push(el("span", { class: "badge warn", text: "Last good scrape " + ago(v.last_success) }));
    } else if (v.status === "empty") {
      badges.push(el("span", { class: "badge bad", text: "No taps found" }));
    }

    var actions = [];
    var maps = v.maps_url || ("https://maps.apple.com/?ll=" + v.lat + "," + v.lng + "&q=" + encodeURIComponent(v.name));
    actions.push(el("a", { class: "btn", href: maps, target: "_blank", rel: "noopener", text: "Directions" }));
    if (v.url) actions.push(el("a", { class: "btn", href: v.url, target: "_blank", rel: "noopener", text: "Source" }));

    var list = el("ul", { class: "taps" }, r.taps.map(tapRow));
    var body = r.taps.length ? list : el("p", { class: "empty", text: "No taps listed right now." });

    return el("section", { class: "venue" }, [
      el("div", { class: "v-head" }, [
        el("div", { class: "v-title" }, [title, star]),
        el("div", { class: "v-meta" }, [
          el("span", { text: r.dist.toFixed(1) + " mi" }),
          el("span", { text: v.region }),
          el("span", { text: r.taps.length + (r.taps.length === 1 ? " tap" : " taps") })
        ]),
        badges.length ? el("div", { class: "badges" }, badges) : null
      ]),
      el("div", { class: "v-actions" }, actions),
      body
    ]);
  }

  function update() {
    renderPills();
    var results = compute();
    var list = $("list"); list.textContent = "";
    if (!results.length) {
      list.appendChild(el("p", { class: "empty", text: anyFilterActive() ? "Nothing matches those filters." : "No venues yet." }));
    } else {
      results.forEach(function (r) { list.appendChild(venueCard(r)); });
    }
    var taps = results.reduce(function (n, r) { return n + r.taps.length; }, 0);
    $("count").textContent = results.length + (results.length === 1 ? " venue" : " venues") + " · " + taps + " taps";
    $("clearBtn").hidden = !anyFilterActive();
    $("locLabel").textContent = state.origin.label;
  }

  function clearAll() {
    state.q = ""; $("search").value = "";
    state.regions.clear(); state.tags.clear(); state.abv.clear();
    state.saved = state.house = state.guest = state.newOnly = state.dog = state.food = false;
    update();
  }

  // ---------- location ----------
  function toggleLocation() {
    if (state.origin !== HOME) { state.origin = HOME; update(); return; }
    if (!navigator.geolocation) return;
    $("locLabel").textContent = "Locating…";
    navigator.geolocation.getCurrentPosition(function (pos) {
      state.origin = { lat: pos.coords.latitude, lng: pos.coords.longitude, label: "My location" };
      update();
    }, function () { update(); }, { enableHighAccuracy: false, timeout: 8000, maximumAge: 300000 });
  }

  // ---------- boot ----------
  function load() {
    return fetch("data/taplist.json", { cache: "no-cache" }).then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    });
  }

  function boot() {
    $("search").addEventListener("input", function (e) { state.q = e.target.value; update(); });
    $("sort").addEventListener("change", function (e) { state.sort = e.target.value; update(); });
    $("clearBtn").addEventListener("click", clearAll);
    $("locBtn").addEventListener("click", toggleLocation);

    load().then(function (data) {
      state.data = prepare(data);
      $("updated").textContent = "Updated " + ago(data.generated_at);
      update();
    }).catch(function (err) {
      $("list").appendChild(el("p", { class: "empty", text: "Couldn't load tap data (" + err.message + "). Pull to refresh when online." }));
      $("updated").textContent = "";
    });

    if ("serviceWorker" in navigator) {
      window.addEventListener("load", function () {
        navigator.serviceWorker.register("sw.js").catch(function () { /* non-fatal */ });
      });
    }
  }

  boot();
})();
