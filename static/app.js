// وصلة — سكربت الواجهة: بحث فوري، معرض صور المنتج، حساب الشحن في إتمام الطلب.
(function () {
  "use strict";

  // بحث فوري
  var input = document.getElementById("q");
  var box = document.getElementById("suggest");
  if (input && box) {
    var timer = null;
    var hide = function () { box.hidden = true; box.innerHTML = ""; };
    input.addEventListener("input", function () {
      var q = input.value.trim();
      clearTimeout(timer);
      if (q.length < 2) { hide(); return; }
      timer = setTimeout(function () {
        fetch("/api/search?q=" + encodeURIComponent(q), { headers: { Accept: "application/json" } })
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
          .catch(hide);
      }, 180);
    });
    document.addEventListener("click", function (e) {
      if (!box.contains(e.target) && e.target !== input) hide();
    });
    input.addEventListener("keydown", function (e) { if (e.key === "Escape") hide(); });
  }

  // معرض صور المنتج
  var main = document.getElementById("main-img");
  var thumbs = document.querySelectorAll(".thumb");
  if (main && thumbs.length) {
    thumbs.forEach(function (t) {
      t.addEventListener("click", function () {
        main.src = t.getAttribute("data-src");
        thumbs.forEach(function (x) { x.classList.remove("on"); });
        t.classList.add("on");
      });
    });
  }

  // حساب الشحن في إتمام الطلب
  var gov = document.getElementById("gov");
  var ship = document.getElementById("ship");
  var grand = document.getElementById("grand");
  if (gov && ship && grand) {
    var itemsTotal = null;
    var itemsEl = document.querySelector(".co-side .line b");
    if (itemsEl) {
      var digits = itemsEl.textContent.replace(/[^\d.]/g, "");
      if (digits) itemsTotal = Math.round(parseFloat(digits) * 100);
    }
    var update = function () {
      var opt = gov.options[gov.selectedIndex];
      var cost = opt ? parseInt(opt.getAttribute("data-cost") || "0", 10) : 0;
      var fmt = function (c) { return (c / 100).toLocaleString("en-US", { maximumFractionDigits: 2 }) + " ج.م"; };
      var btnTotal = document.getElementById("btn-total");
      if (!opt || !opt.value) {
        ship.textContent = "—";
        if (itemsTotal !== null) { grand.textContent = fmt(itemsTotal); if (btnTotal) btnTotal.textContent = fmt(itemsTotal); }
        return;
      }
      ship.textContent = fmt(cost);
      if (itemsTotal !== null) {
        grand.textContent = fmt(itemsTotal + cost);
        if (btnTotal) btnTotal.textContent = fmt(itemsTotal + cost);
      }
    };
    gov.addEventListener("change", update);
    update();
  }
})();
