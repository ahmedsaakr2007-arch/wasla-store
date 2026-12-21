// وصلة — طبقة التفاعل: بحث فوري، سلة بدرج، فلترة من غير إعادة تحميل،
// نظرة سريعة، معرض صور، حساب الشحن، وشريط الشراء الثابت على الموبايل.
(function () {
  "use strict";

  var csrfMeta = document.querySelector('meta[name="csrf-token"]');
  var CSRF = csrfMeta ? csrfMeta.getAttribute("content") : "";
  var body = document.body;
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

  // ---------- بحث فوري ----------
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

  // ---------- درج السلة ----------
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

  // ---------- إضافة للسلة ----------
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

  // ---------- السلة: عدّاد الكمية ----------
  $$("[data-cart-form]").forEach(function (form) {
    var row = form.closest("[data-row]");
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

  // ---------- الفلترة والترتيب ----------
  var grid = $("#grid");
  function cardHTML(p) {
    var badge = p.old ? '<span class="off-badge">−' + p.off + '%</span>' : "";
    var alt = p.img2 ? '<img class="alt-img" src="' + p.img2 + '" alt="" aria-hidden="true" loading="lazy">' : "";
    var old = p.old ? "<s>" + p.old + "</s>" : "";
    var add = p.stock > 0
      ? '<button class="card-add" type="button" data-add="' + p.id + '">أضف للسلة</button>'
      : '<button class="card-add" type="button" disabled>خلص</button>';
    return '<article class="card" data-product="' + p.slug + '">' +
      '<a class="card-img" href="/p/' + p.slug + '" aria-label="' + p.name + '">' + badge +
      '<img src="' + p.img + '" alt="' + p.name + '" loading="lazy">' + alt + '</a>' +
      '<button class="qv-btn" type="button" data-qv="' + p.slug + '" aria-label="نظرة سريعة على ' + p.name + '">' +
      '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M2 12s3.6-6.5 10-6.5S22 12 22 12s-3.6 6.5-10 6.5S2 12 2 12Z" fill="none" stroke="currentColor" stroke-width="1.8"/><circle cx="12" cy="12" r="2.6" fill="currentColor"/></svg></button>' +
      '<div class="card-body"><span class="stock ' + p.stock_cls + '">' + p.stock_label + '</span>' +
      '<a class="card-name" href="/p/' + p.slug + '">' + p.name + '</a>' +
      '<span class="card-price"><b>' + p.price + '</b>' + old + '</span>' + add + '</div></article>';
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
        var url = "/" + (qs.toString() ? "?" + qs.toString() : "");
        history.replaceState(null, "", url);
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
      var hidden = $('[data-cat-input]');
      if (hidden) hidden.value = cat;
      applyFilters(params);
    });
  });

  var sortSel = $("#sort");
  if (sortSel) {
    sortSel.addEventListener("change", function () {
      var params = currentFilters();
      params.sort = sortSel.value;
      var hs = $('[data-sort-input]');
      if (hs) hs.value = sortSel.value;
      applyFilters(params);
    });
  }

  var filters = $("#filters");
  if (filters) {
    filters.addEventListener("submit", function (e) {
      e.preventDefault();
      applyFilters(currentFilters());
      var f = $("#filters");
      if (f) f.classList.remove("open");
    });
  }

  var toggle = $("[data-toggle-filters]");
  if (toggle && filters) {
    toggle.addEventListener("click", function () {
      var open = filters.classList.toggle("open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  // ---------- نظرة سريعة ----------
  var qv = $("#qv");
  var qvCard = $("#qv-card");

  function closeQV() {
    if (!qv) return;
    qv.classList.remove("show");
    qv.setAttribute("aria-hidden", "true");
    document.documentElement.style.overflow = "";
  }

  document.addEventListener("click", function (e) {
    var btn = e.target.closest("[data-qv]");
    if (!btn) return;
    e.preventDefault();
    fetch("/api/product/" + btn.getAttribute("data-qv"), { headers: { Accept: "application/json" } })
      .then(function (r) { return r.json(); })
      .then(function (p) {
        var price = '<b>' + p.price + '</b>' + (p.old ? " <s>" + p.old + "</s>" : "");
        var add = p.stock > 0
          ? '<button class="btn" type="button" data-add="' + p.id + '">أضف للسلة</button>'
          : '<span class="stock out">خلص</span>';
        qvCard.innerHTML =
          '<button class="qv-close" type="button" data-close-qv aria-label="اقفل">✕</button>' +
          '<div class="qv-media"><img src="' + p.imgs[0] + '" alt="' + p.name + '"></div>' +
          '<div class="qv-info"><span class="stock ' + p.stock_cls + '">' + p.stock_label + '</span>' +
          "<h3>" + p.name + "</h3><p>" + p.summary + "</p>" +
          '<div class="qv-price">' + price + "</div>" +
          '<div class="qv-actions">' + add + '<a class="btn btn-ghost" href="/p/' + p.slug + '">الصفحة الكاملة</a></div>' +
          '<p class="hint">الشحن بيتحسب حسب المحافظة عند إتمام الطلب.</p></div>';
        qv.classList.add("show");
        qv.setAttribute("aria-hidden", "false");
        document.documentElement.style.overflow = "hidden";
      })
      .catch(function () {});
  });

  document.addEventListener("click", function (e) {
    if (e.target.closest("[data-close-qv]") || e.target === qv) closeQV();
  });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") closeQV(); });

  // ---------- معرض صور المنتج ----------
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

  // ---------- حساب الشحن ----------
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

  // ---------- شريط الشراء الثابت ----------
  var sticky = $("#sticky-buy");
  var addFormEl = $("[data-add-form]");
  var galleryEl = $(".gallery");
  if (sticky && addFormEl && "IntersectionObserver" in window) {
    // الشريط يظهر بس بعد ما المعرض والشكل الأساسي يخرجوا من الشاشة،
    // عشان ما يغطّيش الصور المصغّرة في أي وضع تمرير.
    var seen = { form: true, gal: true };
    var sync = function () {
      sticky.classList.toggle("show", !seen.form && !seen.gal);
    };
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

  // ---------- ظهور تدريجي ----------
  if ("IntersectionObserver" in window && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    document.documentElement.classList.add("motion");
    var rev = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) { en.target.classList.add("in", "reveal"); rev.unobserve(en.target); }
      });
    }, { threshold: 0.08, rootMargin: "0px 0px -40px 0px" });
    $$(".card, .cat-tile, .sec-head").forEach(function (el) { rev.observe(el); });
    // شبكة أمان: لو المراقب ما اشتغلش لأي سبب، المحتوى يظهر على أي حال
    setTimeout(function () {
      $$(".card:not(.in), .cat-tile:not(.in), .sec-head:not(.in)").forEach(function (el) { el.classList.add("in"); });
    }, 2500);
  }

  // ---------- صف الأقسام: ودّي القسم المختار لنص الشاشة ----------
  var chipOn = $(".chip.on");
  var chipRow = $(".chips");
  if (chipOn && chipRow && chipOn.scrollIntoView) {
    var y0 = window.scrollY;
    try { chipOn.scrollIntoView({ block: "nearest", inline: "center" }); } catch (e) { /* ignore */ }
    if (window.scrollY !== y0) window.scrollTo(0, y0);
  }
})();
