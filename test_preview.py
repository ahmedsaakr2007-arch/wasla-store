# -*- coding: utf-8 -*-
"""وضع المعاينة العامة: بيانات ثابتة من السيرفر، مفيش PII قابلة للتعديل، مفيش كتابة في القاعدة."""
import re, sys, urllib.parse, urllib.request
from testlib import Client, ok, summary, db, one, product_id

BASE = "http://127.0.0.1:5002"
BANNED = ("بنكلمك", "للمندوب", "هيوصلك", "هنتصل", "المندوب", "بيتبعت لأي حد", "اتصل قبل الوصول",
          "تليفون:", "من السبت للخميس", "معلومات التواصل")


class PClient(Client):
    def get(self, path):
        try:
            with self.op.open(BASE + path) as r:
                self.last = r.read().decode(); return r.status, self.last
        except urllib.error.HTTPError as e:
            self.last = e.read().decode(); return e.code, self.last

    def post(self, path, data, csrf=True):
        d = dict(data)
        if csrf:
            d.setdefault("csrf", self.token())
        req = urllib.request.Request(BASE + path, data=urllib.parse.urlencode(d).encode(), method="POST")
        try:
            with self.op.open(req) as r:
                self.last = r.read().decode(); return r.status, self.last
        except urllib.error.HTTPError as e:
            self.last = e.read().decode(); return e.code, self.last


def count(sql, a=()):
    return one(sql, a)[0]


c = PClient()
pid = product_id("buds-air")
c.get("/p/buds-air")
c.post("/cart/add", {"product_id": pid, "qty": 2})
st, page = c.get("/checkout")
ok("صفحة الدفع بتفتح في المعاينة", st == 200)

# 1) مفيش حقول PII قابلة للتعديل
for field in ("name", "phone", "address", "notes"):
    ok(f"مفيش حقل {field} قابل للتعديل في المعاينة", f'name="{field}"' not in page)
ok("البيانات بتظهر كنص ثابت", "مريم عبد الرحمن" in page and "وسط البلد، بنها" in page)
ok("الموبايل مقنّع مش كامل", "01012345678" not in page and "0101****678" in page)
ok("مفيش autocomplete لبيانات شخصية", "autocomplete=\"tel\"" not in page and "autocomplete=\"name\"" not in page)

# 2) سطر المعاينة فوق الحقول
i_note = page.find("معاينة الطلب دي مش هتتشحن")
i_fields = page.find("بيانات التوصيل")
ok("سطر المعاينة فوق الحقول", 0 <= i_note < i_fields, f"{i_note} / {i_fields}")

# 3) الزرار
ok("الزرار بيقول اعرض تأكيد الطلب", "اعرض تأكيد الطلب" in page and "أكّد الطلب" not in page)

# 4) المحافظة قابلة للتغيير
ok("المحافظة لسه قابلة للاختيار", 'name="governorate"' in page and "<select" in page)

# 5) الضغط: تأكيد من غير كتابة، ومن غير أي صف جديد
orders_before = count("SELECT COUNT(*) FROM orders")
stock_before = one("SELECT stock FROM products WHERE id=?", (pid,))["stock"]
st, conf = c.post("/checkout", {"governorate": "القاهرة", "name": "اسم متسلل", "phone": "01099999999",
                                "address": "عنوان متسلل في القاهرة", "notes": "ملاحظة متسللة"})
orders_after = count("SELECT COUNT(*) FROM orders")
stock_after = one("SELECT stock FROM products WHERE id=?", (pid,))["stock"]
ok("التأكيد بيعرض صفحة معاينة", st == 200 and "تأكيد الطلب (معاينة)" in conf)
ok("مفيش طلب اتسجل في القاعدة", orders_before == orders_after, f"{orders_before} -> {orders_after}")
ok("المخزون متغيّرش", stock_before == stock_after, f"{stock_before} -> {stock_after}")
ok("القيم اللي جت من النموذج اتجاهلت", "اسم متسلل" not in conf and "01099999999" not in conf and "عنوان متسلل" not in conf)
ok("الشحن اتغير حسب المحافظة المختارة", "القاهرة" in conf and "50" in conf)
ok("صياغة «مفيش أي طلب بيتم» موجودة", "مفيش أي طلب بيتم" in conf)

# 6) مفيش كلام مندوب/مكالمة في أي صفحة من صفحات المعاينة
pages = {"الرئيسية": "/", "المنتج": "/p/buds-air", "السلة": "/cart", "الدفع": "/checkout", "السياسات": "/policies"}
pol = PClient().get("/policies")[1]
ok("صفحة السياسة فيها سطر المعاينة", "المعاينة مش بتستقبل طلبات" in pol)
for name, path in pages.items():
    body = PClient().get(path)[1]
    hits = [b for b in BANNED if b in body]
    ok(f"صفحة {name}: مفيش كلام مندوب أو مكالمة", not hits, hits)
hits = [b for b in BANNED if b in conf]
ok("صفحة التأكيد: مفيش كلام مندوب أو مكالمة", not hits, hits)

# 7) الإدارة مقفولة
ok("الإدارة مقفولة في المعاينة", PClient().get("/admin")[0] == 404)
ok("دخول الإدارة مقفول", PClient().get("/admin/login")[0] == 404)
ok("رابط الإدارة مش ظاهر", "دخول إدارة المتجر" not in PClient().get("/")[1])

# 8) التشغيل العادي زي ما هو
real = Client()
real.get("/p/buds-air")
real.post("/cart/add", {"product_id": pid, "qty": 1})
st, page = real.get("/checkout")
ok("بدون الفلاج: الحقول موجودة وقابلة للكتابة",
   all(f'name="{f}"' in page for f in ("name", "phone", "address", "notes")))
ok("بدون الفلاج: الزرار بيقول أكّد الطلب", "أكّد الطلب" in page and "اعرض تأكيد الطلب" not in page)
ok("بدون الفلاج: مفيش سطر معاينة", "معاينة" not in page)

sys.exit(0 if summary() else 1)
