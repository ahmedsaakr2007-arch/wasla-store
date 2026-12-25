(function () {
  "use strict";

  var csrfMeta = document.querySelector('meta[name="csrf-token"]');
  var CSRF = csrfMeta ? csrfMeta.getAttribute("content") : "";
  var $ = function (sel, root) { return (root || document).querySelector(sel); };
  var $$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };
  var fmt = function (cents) { return (cents / 100).toLocaleString("en-US", { maximumFractionDigits: 0 }) + " ج.م"; };
  var jsonHeaders = { Accept: "application/json", "X-Requested-With": "fetch" };

  function post(url, data) {
    var fd = new FormData();
    fd.append("csrf", CSRF);
    Object.keys(data || {}).forEach(function (k) { fd.append(k, data[k]); });
    return fetch(url, { method: "POST", body: fd, headers: jsonHeaders, credentials: "same-origin" })
      .then(function (r) { return r.json(); });
  }

  function setCount(n) {
    $$("[data-cart-count]").forEach(function (el) { el.textContent = n; });
  }

  var input = $("#q");
  var box = $("#suggest");
  if (input && box) {
    var timer = null, ctrl = null;
    var hide = function () { box.hidden = true; box.innerHTML = ""; };
    input.addEventListener("input", function () {
      var q = input.value.trim();
      clearTimeout(timer);
      if (q.length < 2) { hide(); return; }
      timer = setTimeout(function () {
        if (ctrl) ctrl.abort();
        ctrl = new AbortController();
        fetch("/api/search?q=" + encodeURIComponent(q), { headers: { Accept: "application/json" }, signal: ctrl.signal })
          .then(function (r) { return r.json(); })
          .then(function (data) {
            box.innerHTML = "";
            if (!data.items || !data.items.length) {
              var p = document.createElement("div");
              p.className = "none";
              p.textContent = "مفيش نتايج للكلمة دي.";
              box.appendChild(p);
            } else {
              data.items.forEach(function (it) {
                var a = document.createElement("a");
                a.href = "/p/" + it.slug;
                var img = document.createElement("img");
                img.src = it.img; img.alt = "";
                var name = document.createElement("span");
                name.textContent = it.name;
                var price = document.createElement("span");
                price.className = "sp";
                price.textContent = it.price;
                a.appendChild(img); a.appendChild(name); a.appendChild(price);
                box.appendChild(a);
              });
            }
            box.hidden = false;
          })
          .catch(function () {});
      }, 180);
    });
    document.addEventListener("click", function (e) {
      if (!box.contains(e.target) && e.target !== input) hide();
    });
    input.addEventListener("keydown", function (e) { if (e.key === "Escape") hide(); });
  }

  var drawer = $("#cart-drawer");
  var overlay = $("#overlay");
  var drawerBody = $("#drawer-body");
  var drawerFoot = $("#drawer-foot");

  function openDrawer() {
    if (!drawer) return;
    drawer.classList.add("show");
    drawer.setAttribute("aria-hidden", "false");
    if (overlay) { overlay.hidden = false; overlay.classList.add("show"); }
    document.documentElement.style.overflow = "hidden";
    loadCart();
  }
  function closeDrawer() {
    if (!drawer) return;
    drawer.classList.remove("show");
    drawer.setAttribute("aria-hidden", "true");
    if (overlay) { overlay.classList.remove("show"); overlay.hidden = true; }
    document.documentElement.style.overflow = "";
  }

  function renderDrawer(cart) {
    if (!drawerBody) return;
    drawerBody.innerHTML = "";
    if (!cart.items || !cart.items.length) {
      var p = document.createElement("p");
      p.className = "d-empty";
      p.textContent = "السلة فاضية. لسه مفيش حاجة فيها.";
      drawerBody.appendChild(p);
      if (drawerFoot) drawerFoot.hidden = true;
      return;
    }
    cart.items.forEach(function (it) {
      var row = document.createElement("div");
      row.className = "d-item";
      var img = document.createElement("img");
      img.src = it.img; img.alt = "";
      var mid = document.createElement("div");
      var nm = document.createElement("a");
      nm.className = "dn"; nm.href = "/p/" + it.slug; nm.textContent = it.name;
      var pr = document.createElement("span");
      pr.className = "dp"; pr.textContent = it.price + " × " + it.qty;
      mid.appendChild(nm); mid.appendChild(pr);
      var del = document.createElement("button");
      del.className = "cr-remove"; del.type = "button"; del.textContent = "امسح";
      del.addEventListener("click", function () { post("/cart/update", { product_id: it.id, qty: 0 }).then(function (d) { afterCart(d); }); });
      row.appendChild(img); row.appendChild(mid); row.appendChild(del);
      drawerBody.appendChild(row);
    });
    if (drawerFoot) {
      drawerFoot.hidden = false;
      var t = $("[data-drawer-total]", drawerFoot);
      if (t) t.textContent = cart.total;
    }
  }

  function loadCart() {
    fetch("/api/cart", { headers: { Accept: "application/json" }, credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (cart) { setCount(cart.count); renderDrawer(cart); })
      .catch(function () {});
  }

  function afterCart(d) {
    if (!d) return;
    if (typeof d.count === "number") setCount(d.count);
    if (d.total) {
      var t = $("[data-drawer-total]");
      if (t) t.textContent = d.total;
      var it = $("[data-items-total]");
      if (it) it.textContent = d.total;
    }
    if (typeof d.line === "string") {
      var row = $('[data-row="' + d.product_id + '"]');
      if (row) {
        var lt = $("[data-line-total]", row);
        if (lt) lt.textContent = d.line;
      }
    }
    if (d.removed) {
      var gone = $('[data-row="' + d.product_id + '"]');
      if (gone) gone.remove();
      if (d.empty) {
        var list = $(".cart-list");
        if (list) { location.reload(); }
      }
    }
    loadCart();
  }

  $$("[data-open-cart]").forEach(function (b) { b.addEventListener("click", function (e) { e.preventDefault(); openDrawer(); }); });
  $$("[data-close-cart]").forEach(function (b) { b.addEventListener("click", closeDrawer); });
  if (overlay) overlay.addEventListener("click", closeDrawer);
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") closeDrawer(); });

  function addToCart(id, qty) {
    return post("/cart/add", { product_id: id, qty: qty || 1 }).then(function (d) {
      if (d && d.ok) { setCount(d.count); openDrawer(); }
      return d;
    });
  }

  document.addEventListener("click", function (e) {
    var add = e.target.closest("[data-add]");
    if (add) {
      e.preventDefault();
      add.disabled = true;
      addToCart(add.getAttribute("data-add"), 1).then(function () { add.disabled = false; });
      return;
    }
    var sa = e.target.closest("[data-sticky-add]");
    if (sa) {
      e.preventDefault();
      addToCart(sa.getAttribute("data-sticky-add"), 1);
    }
  });

  var addForm = $("[data-add-form]");
  if (addForm) {
    addForm.addEventListener("submit", function (e) {
      e.preventDefault();
      var qtySel = addForm.querySelector('select[name="qty"]');
      addToCart(addForm.getAttribute("data-product-id"), qtySel ? qtySel.value : 1);
    });
  }

  $$("[data-cart-form]").forEach(function (form) {
    var qty = form.querySelector('input[name="qty"]');
    var pid = form.querySelector('input[name="product_id"]').value;
    var max = parseInt(qty.getAttribute("max") || "20", 10);
    var push = function () {
      var v = Math.max(0, Math.min(max, parseInt(qty.value || "0", 10) || 0));
      qty.value = v;
      post("/cart/update", { product_id: pid, qty: v }).then(afterCart);
    };
    $$("[data-step]", form).forEach(function (b) {
      b.addEventListener("click", function () {
        var cur = parseInt(qty.value || "1", 10) || 1;
        qty.value = Math.max(0, Math.min(max, cur + parseInt(b.getAttribute("data-step"), 10)));
        push();
      });
    });
    qty.addEventListener("change", push);
    var rem = form.querySelector("[data-remove]");
    if (rem) rem.addEventListener("click", function () { qty.value = 0; push(); });
    form.addEventListener("submit", function (e) { e.preventDefault(); push(); });
  });

  var grid = $("#grid");

  function cardHTML(p) {
    var badge = p.old ? '<span class="card-badge">−' + p.off + '%</span>' : '';
    var media = p.img
      ? '<img class="card-photo" src="' + p.img + '" alt="' + p.name + '" width="800" height="1000" loading="lazy" decoding="async">'
      : '<span class="ph-card"><b>' + p.name + '</b></span>';
    var old = p.old ? '<s>' + p.old + '</s>' : '';
    var add = p.stock > 0
      ? '<button class="card-add" type="button" data-add="' + p.id + '" data-name="' + p.name + '" aria-label="أضف ' + p.name + ' للسلة">' +
        '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path d="M12 5v14M5 12h14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg></button>'
      : '<span class="card-out">خلص</span>';
    return '<article class="card" data-product="' + p.slug + '">' +
      '<a class="card-media" href="/p/' + p.slug + '" aria-label="' + p.name + '">' + media +
      '<span class="card-scrim" aria-hidden="true"></span>' + badge +
      '<span class="card-body"><span class="card-name">' + p.name + '</span>' +
      '<span class="card-meta">' + p.stock_label + '</span>' +
      '<span class="card-price"><b>' + p.price + '</b>' + old + '</span></span></a>' + add + '</article>';
  }

  function applyFilters(params) {
    var qs = new URLSearchParams(params);
    fetch("/api/products?" + qs.toString(), { headers: { Accept: "application/json" } })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (grid) grid.innerHTML = data.items.map(cardHTML).join("");
        $$("[data-count]").forEach(function (el) { el.textContent = data.count + " منتج"; });
        var empty = $("#empty");
        if (empty) empty.hidden = data.count > 0;
        history.replaceState(null, "", "/" + (qs.toString() ? "?" + qs.toString() : ""));
      })
      .catch(function () {});
  }

  function currentFilters() {
    var f = $("#filters");
    var params = {};
    if (f) {
      ["cat", "min", "max", "sort", "q"].forEach(function (k) {
        var el = f.querySelector('[name="' + k + '"]');
        if (el && el.value) params[k] = el.value;
      });
    }
    return params;
  }

  $$(".chips [data-cat]").forEach(function (a) {
    a.addEventListener("click", function (e) {
      e.preventDefault();
      $$(".chips [data-cat]").forEach(function (x) { x.classList.remove("on"); });
      a.classList.add("on");
      var params = currentFilters();
      var cat = a.getAttribute("data-cat");
      if (cat) params.cat = cat; else delete params.cat;
      var hidden = $("[data-cat-input]");
      if (hidden) hidden.value = cat;
      applyFilters(params);
    });
  });

  var sortSel = $("#sort");
  if (sortSel) {
    sortSel.addEventListener("change", function () {
      var params = currentFilters();
      params.sort = sortSel.value;
      var hs = $("[data-sort-input]");
      if (hs) hs.value = sortSel.value;
      applyFilters(params);
    });
  }

  var filters = $("#filters");
  if (filters) {
    filters.addEventListener("submit", function (e) {
      e.preventDefault();
      applyFilters(currentFilters());
      filters.classList.remove("open");
    });
  }

  var toggle = $("[data-toggle-filters]");
  if (toggle && filters) {
    toggle.addEventListener("click", function () {
      var open = filters.classList.toggle("open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  var main = $("#main-img");
  var thumbs = $$(".thumb");
  if (main && thumbs.length) {
    thumbs.forEach(function (t) {
      t.addEventListener("click", function () {
        main.src = t.getAttribute("data-src");
        thumbs.forEach(function (x) { x.classList.remove("on"); });
        t.classList.add("on");
      });
    });
  }

  var gov = $("#gov");
  var ship = $("#ship");
  var grand = $("#grand");
  var co = $("[data-checkout]");
  if (gov && ship && grand && co) {
    var itemsCents = parseInt(co.getAttribute("data-items-cents") || "0", 10);
    var update = function () {
      var opt = gov.options[gov.selectedIndex];
      var cost = opt ? parseInt(opt.getAttribute("data-cost") || "0", 10) : 0;
      var btnTotal = $("#btn-total");
      if (!opt || !opt.value) {
        ship.textContent = "—";
        grand.textContent = fmt(itemsCents);
        if (btnTotal) btnTotal.textContent = fmt(itemsCents);
        return;
      }
      ship.textContent = fmt(cost);
      grand.textContent = fmt(itemsCents + cost);
      if (btnTotal) btnTotal.textContent = fmt(itemsCents + cost);
    };
    gov.addEventListener("change", update);
    update();
  }

  var sticky = $("#sticky-buy");
  var addFormEl = $("[data-add-form]");
  var galleryEl = $(".gallery");
  if (sticky && addFormEl && "IntersectionObserver" in window) {
    var seen = { form: true, gal: true };
    var sync = function () { sticky.classList.toggle("show", !seen.form && !seen.gal); };
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { seen.form = en.isIntersecting; sync(); });
    }, { threshold: 0 });
    io.observe(addFormEl);
    if (galleryEl) {
      var io2 = new IntersectionObserver(function (entries) {
        entries.forEach(function (en) { seen.gal = en.isIntersecting; sync(); });
      }, { threshold: 0 });
      io2.observe(galleryEl);
    }
  }

  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!reduce && "IntersectionObserver" in window) {
    document.documentElement.classList.add("motion");
    requestAnimationFrame(function () { document.documentElement.classList.add("hero-ready"); });
    var rev = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) { en.target.classList.add("in"); rev.unobserve(en.target); }
      });
    }, { threshold: 0.06, rootMargin: "0px 0px -6% 0px" });
    $$("[data-rv]").forEach(function (el, i) {
      el.style.setProperty("--d", ((i % 3) * 90) + "ms");
      rev.observe(el);
    });
    var heroImg = $("#hero-img");
    if (heroImg) {
      var ticking = false;
      window.addEventListener("scroll", function () {
        if (ticking) return;
        ticking = true;
        requestAnimationFrame(function () {
          var y = Math.min(window.scrollY, window.innerHeight);
          heroImg.style.transform = "translate3d(0," + (y * 0.09).toFixed(1) + "px,0)";
          ticking = false;
        });
      }, { passive: true });
    }
    setTimeout(function () {
      $$("[data-rv]:not(.in)").forEach(function (el) { el.classList.add("in"); });
      document.documentElement.classList.add("hero-ready");
    }, 2600);
  }

  var chipOn = $(".chip.on");
  var chipRow = $(".chips");
  if (chipOn && chipRow && chipRow.scrollWidth > chipRow.clientWidth) {
    var chipMid = chipOn.offsetLeft + chipOn.offsetWidth / 2;
    chipRow.scrollLeft = Math.max(0, chipMid - chipRow.clientWidth / 2);
  }

  /* header hides on scroll down, returns on scroll up */
  var siteHead = $(".site-head");
  if (siteHead) {
    var lastY = window.pageYOffset || 0, headTick = false;
    var setHeadVar = function () {
      document.documentElement.style.setProperty("--head-h", siteHead.offsetHeight + "px");
    };
    setHeadVar();
    window.addEventListener("resize", setHeadVar, { passive: true });
    window.addEventListener("orientationchange", setHeadVar);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(setHeadVar);
    var jumpUntil = location.hash ? Date.now() + 1200 : 0;
    var keepHead = function () {
      jumpUntil = Date.now() + 1000;
      siteHead.classList.remove("is-hidden");
    };
    var headScroll = function () {
      var y = window.pageYOffset || 0;
      if (Date.now() < jumpUntil) { lastY = y; headTick = false; return; }
      if (y > lastY + 6 && y > 150) siteHead.classList.add("is-hidden");
      else if (y < lastY - 6 || y < 90) siteHead.classList.remove("is-hidden");
      lastY = y;
      headTick = false;
    };
    window.addEventListener("scroll", function () {
      if (headTick) return;
      headTick = true;
      window.requestAnimationFrame(headScroll);
    }, { passive: true });
    document.addEventListener("click", function (e) {
      var a = e.target && e.target.closest ? e.target.closest('a[href*="#"]') : null;
      if (!a) return;
      var u = new URL(a.href, location.href);
      if (u.pathname !== location.pathname || u.search !== location.search) return;
      keepHead();
    });
    window.addEventListener("hashchange", keepHead);
  }

  /* mobile menu drawer: opens from the left, page stays visible behind */
  var menu = $("#menu-drawer");
  var menuBtn = $("[data-open-menu]");
  if (menu && menuBtn) {
    var openMenu = function () {
      menu.classList.add("show");
      menu.setAttribute("aria-hidden", "false");
      menuBtn.setAttribute("aria-expanded", "true");
      document.body.classList.add("menu-open");
      if (overlay) { overlay.hidden = false; overlay.classList.add("show"); }
      var first = menu.querySelector("a,button");
      if (first) first.focus({ preventScroll: true });
    };
    var closeMenu = function () {
      menu.classList.remove("show");
      menu.setAttribute("aria-hidden", "true");
      menuBtn.setAttribute("aria-expanded", "false");
      document.body.classList.remove("menu-open");
      if (overlay && !(drawer && drawer.classList.contains("show"))) { overlay.classList.remove("show"); overlay.hidden = true; }
    };
    menuBtn.addEventListener("click", openMenu);
    $$("[data-close-menu]").forEach(function (b) { b.addEventListener("click", closeMenu); });
    menu.addEventListener("click", function (e) { if (e.target.closest("a")) closeMenu(); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") closeMenu(); });
    if (overlay) overlay.addEventListener("click", closeMenu);
  }
})();
