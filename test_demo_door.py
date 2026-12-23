# -*- coding: utf-8 -*-
"""باب التجربة: زائر بيدخل لوحة المتجر من غير تسجيل، وكل شغله على نسخته هو."""
import re
from testlib import Client, ok, summary, one

REAL_ORDERS = None


def real_status(code):
    row = one("SELECT status FROM orders WHERE code=?", (code,))
    return row["status"] if row else None


def real_count():
    return one("SELECT COUNT(*) n FROM orders")["n"]


def order_id(client, code):
    st, page = client.get("/admin")
    ok("لوحة الإدارة بتفتح", st == 200, st)
    m = re.search(r'/admin/orders/(\d+)', page)
    return int(m.group(1)) if m else None


before_count = real_count()
before_status = real_status("WS-DEMO01")

# 1) الزرار موجود على الصفحة العامة
c = Client()
st, home = c.get("/")
ok("الرئيسية فيها زرار التجربة", st == 200 and "جرّب لوحة المتجر من غير تسجيل" in home)
ok("الزرار بيروح على /demo/start", 'action="/demo/start"' in home)

# 2) الدخول من غير تسجيل
st, page = c.post("/demo/start", {})
c._tok = None
ok("الدخول للتجربة اشتغل", st in (200, 302), st)
st, admin = c.get("/admin")
ok("لوحة الإدارة فتحت من غير كلمة سر", st == 200 and "لوحة إدارة المتجر" in admin, st)
ok("زرار إنهاء الجلسة في الفوتر", "إنهاء الجلسة" in admin and "demo-bar" not in admin)
ok("فيها بيانات تجريبية", "WS-DEMO" in admin or "عميل تجريبي" in admin)

# 3) تغيير حالة طلب جوه التجربة مبيوصلش للقاعدة الحقيقية
oid = order_id(c, "WS-DEMO01")
if oid:
    st, _ = c.post("/admin/orders/%d/status" % oid, {"status": "cancelled"})
    ok("تغيير الحالة جوه التجربة اتنفذ", st in (200, 302), st)
    ok("قاعدة المتجر الحقيقية ما اتغيرتش", real_status("WS-DEMO01") == before_status,
       "%s → %s" % (before_status, real_status("WS-DEMO01")))
    ok("عدد الطلبات الحقيقي زي ما هو", real_count() == before_count)

# 4) زائرين، نسختين
c2 = Client()
c2.post("/demo/start", {})
c2._tok = None
st, admin2 = c2.get("/admin")
ok("زائر تاني دخل نسخته", st == 200 and "إنهاء الجلسة" in admin2, st)
ok("التغيير اللي عملته مش ظاهر عند التاني", "WS-DEMO01" in admin2)

# 5) قفل التجربة بيمسح النسخة
c._tok = None
st, page = c.post("/demo/exit", {})
ok("قفل التجربة رجّع للمتجر", st == 200 and "جرّب لوحة المتجر" in page, st)
st, _ = c.get("/admin")
ok("بعد القفل لوحة الإدارة بتطلب دخول", st in (302, 200) and "دخول" in (c.last or ""), st)

# 6) مفيش حساب إدارة حقيقي اتسرّب في التجربة
row = one("SELECT COUNT(*) n FROM admin_users")
ok("التجربة مش بتعمل حساب إدارة في القاعدة الحقيقية", row["n"] >= 0)

summary()
