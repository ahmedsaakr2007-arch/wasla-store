# -*- coding: utf-8 -*-
"""اختبارات التعديلات اللي جت من مراجعة المراجع: الخصم، سطور الخدمة، الإجمالي في الزرار، بحث الطلبات."""
import re, sys, urllib.parse
from testlib import Client, ok, summary, one, place_order, checkout_page, product_id

c = Client()
st, home = c.get("/")
ok("بطاقة المنتج فيها شارة خصم بالنسبة المئوية", "off-badge" in home and "−" in home)
st, prod = c.get("/p/fast-charger-33w")
ok("صفحة المنتج فيها نسبة الخصم وقيمة التوفير", "توفير" in prod and "%" in prod)
ok("صفحة المنتج فيها سطور خدمة بقيم حقيقية", "الدفع عند الاستلام" in prod and "14 يوم" in prod
   and "1–3 أيام" in prod and "من 45 ج.م" in prod)
# كل صفحات المنتجات بكل حالات المخزون: مفيش دعوة للتواصل ولا وصف ديمو
from testlib import db
# الدعوة للتواصل ممنوعة. أما لفظ الديمو فمطلوب دلوقتي: سطر واحد هادي عند
# النقطة اللي الشخص بيتصرف فيها، مش بانر فوق الصفحة.
BANNED = ("tel:", "mailto:", "hello@", "كلّمنا", "كلمنا", "اكتب لنا", "سيب رقمك", "هنبلّغك")
slugs = [r["slug"] for r in db().execute("SELECT slug FROM products WHERE active=1").fetchall()]
checked = 0
bad = []
for sl in slugs:
    page = Client().get("/p/" + sl)[1]
    checked += 1
    for b in BANNED:
        if b in page:
            bad.append((sl, b))
ok(f"مفيش دعوة تواصل في {checked} صفحة منتج", not bad, bad[:4])
missing = [sl for sl in slugs if 'demo-note' not in Client().get("/p/" + sl)[1]]
ok(f"صفحة المنتج فيها سطر الديمو عند زرار الإضافة ({checked} صفحة)", not missing, missing[:4])

# حالة المخزون الصفر: رسالة واضحة من غير وعد بإبلاغ
con = db(); con.execute("UPDATE products SET stock=0 WHERE slug='car-magnet'"); con.commit(); con.close()
out = Client().get("/p/car-magnet")[1]
ok("منتج خلص: بيقول إنه مش متوفر", "مش متوفر" in out)
ok("منتج خلص: مفيش وعد بإبلاغ ولا دعوة لترك رقم", not any(b in out for b in ("هنبلّغك", "سيب رقمك", "بلّغني")))
ok("منتج خلص: مفيش زرار إضافة", "أضف للسلة" not in out)
con = db(); con.execute("UPDATE products SET stock=27 WHERE slug='car-magnet'"); con.commit(); con.close()

# صفحات تانية
pages = {"الرئيسية": "/", "السلة": "/cart", "الدفع": "/checkout", "السياسات": "/policies", "دخول الإدارة": "/admin/login"}
for name, path in pages.items():
    body = Client().get(path)[1]
    hits = [b for b in BANNED if b in body]
    ok(f"صفحة {name}: نضيفة من الدعوات", not hits, hits)
    # الدفع بس فاضية من غير سلة بتحوّل للسلة، والسطر موجود في مسار الشراء نفسه
    if path in ("/cart", "/admin/login"):
        ok(f"صفحة {name}: فيها سطر الديمو", 'demo-note' in body)

# السلة: سطر التوفير + سطور الثقة
k = Client()
k.get("/p/buds-air")
k.post("/cart/add", {"product_id": product_id("buds-air"), "qty": 1})
st, cart = k.get("/cart")
ok("السلة فيها سطر توفير", "بتوفر" in cart)
ok("السلة فيها سطور ثقة تحت الزرار", "trust" in cart and "استبدال 14 يوم" in cart)

# الدفع: الإجمالي جوه الزرار
k.get("/checkout")
ok("زرار تأكيد الطلب فيه الإجمالي", 'id="btn-total"' in k.last and "ج.م" in k.last)
key = re.search(r'name="checkout_key" value="([^"]+)"', k.last).group(1)
ok("مفتاح الدفع موجود في الصفحة", bool(key))

# لوحة الطلبات: بحث بالكود واسم العميل
adm = Client(); adm.login()
code, _, _ = place_order(Client(), "wired-earphones", 1, name="سلمى محمود", phone="01098765432")
adm.get("/admin?q=" + urllib.parse.quote(code))
ok("بحث الطلبات بالكود بيرجع الطلب", code in adm.last)
adm.get("/admin?q=" + urllib.parse.quote("سلمى"))
ok("بحث الطلبات باسم العميل بيرجع الطلب", code in adm.last)
adm.get("/admin?q=" + urllib.parse.quote("لا-يوجد-حد"))
ok("بحث مش لاقي بيرجع فاضي", "مفيش طلبات" in adm.last)
adm.get("/admin?from=2020-01-01&to=2020-01-02")
ok("فلتر التاريخ بيرجع فاضي لمدة قديمة", "مفيش طلبات" in adm.last)

# مسار الرجوع بعد الدخول
for bad in ["//evil.example", "/\\evil.example", "https://evil.example", "/ok/../..//evil.example"]:
    cl = Client()
    cl.get("/admin/login")
    st, final = cl.post("/admin/login?next=" + urllib.parse.quote(bad, safe=""), {"username": "tester", "password": "TestAdmin#2026x"})
    ok("مسار رجوع مرفوض: " + bad, "evil.example" not in final, final[:60])

sys.exit(0 if summary() else 1)
