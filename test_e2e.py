# -*- coding: utf-8 -*-
"""اختبارات المتجر من الطرف للطرف: الشراء، الحجز، الإلغاء، الحالات، وقاعدة البيانات."""
import re, sqlite3, sys, threading
from testlib import Client, ok, summary, db, one, stock_of, product_id, place_order

# 1) الصفحات
c = Client()
st, home = c.get("/")
ok("الرئيسية تفتح وفيها منتجات", st == 200 and "شاحن سريع" in home)
st, prod = c.get("/p/fast-charger-33w")
ok("صفحة المنتج فيها مواصفات وسعر ومخزون", st == 200 and "المواصفات" in prod and "449" in prod)
st, pol = c.get("/policies")
ok("صفحة السياسات فيها الاستبدال وبيانات التواصل", st == 200 and "الاستبدال" in pol and "0100 000 0000" in pol)
ok("رقم التواصل مش لينك تليفون", "tel:" not in pol)
st, s = c.get("/api/search?q=%D8%B4%D8%A7%D8%AD%D9%86")
ok("البحث الفوري بيرجع نتايج", st == 200 and len(__import__("json").loads(s)["items"]) >= 2)

# 2) طلب كامل: حجز المخزون، والإجمالي = أصناف + شحن
before = stock_of("buds-air")
c2 = Client()
code, st, body = place_order(c2, "buds-air", 2)
ok("الطلب اتعمل وطلع كود", bool(code), code or body[:80])
row = one("SELECT * FROM orders WHERE code=?", (code,))
ok("المخزون اتحجز (نقص 2)", stock_of("buds-air") == before - 2, f"{before} → {stock_of('buds-air')}")
ok("الإجمالي = المنتجات + شحن القليوبية", row["items_total_cents"] + row["shipping_cents"] == row["total_cents"]
   and row["shipping_cents"] == 4500, f"{row['items_total_cents']}+{row['shipping_cents']}")
ok("الطلب بيبدأ pending وحجزه held", row["status"] == "pending" and row["stock_state"] == "held", str(dict(row)))
ok("للطلب ميعاد انتهاء حجز", bool(row["expires_at"]), row["expires_at"])

# 3) تأكيد الإدارة بيحوّل الحجز لبيع من غير خصم تاني
adm = Client(); adm.login()
st, dash = adm.get("/admin")
ok("دخول الإدارة شغال", st == 200 and "لوحة إدارة المتجر" in dash)
stock_after_order = stock_of("buds-air")
adm.post(f"/admin/orders/{row['id']}/status", {"status": "confirmed"})
r2 = one("SELECT status, stock_state FROM orders WHERE id=?", (row["id"],))
ok("التأكيد بيحوّل الحجز لبيع", r2["status"] == "confirmed" and r2["stock_state"] == "committed", str(dict(r2)))
ok("التأكيد مبيخصمش تاني", stock_of("buds-air") == stock_after_order, f"{stock_after_order} → {stock_of('buds-air')}")

# 4) الإلغاء يرجّع المخزون مرة واحدة
adm.post(f"/admin/orders/{row['id']}/status", {"status": "cancelled"})
ok("الإلغاء رجّع المخزون", stock_of("buds-air") == before, f"{stock_of('buds-air')} / {before}")
r3 = one("SELECT status, stock_state FROM orders WHERE id=?", (row["id"],))
ok("الطلب ملغي وحجزه released", r3["status"] == "cancelled" and r3["stock_state"] == "released", str(dict(r3)))
st, _ = adm.post(f"/admin/orders/{row['id']}/status", {"status": "cancelled"})
ok("إلغاء تاني مبيغيّرش المخزون", stock_of("buds-air") == before, str(stock_of("buds-air")))

# 5) مسار الحالات
code2, _, _ = place_order(Client(), "usbc-braid-1m", 1)
o2 = one("SELECT * FROM orders WHERE code=?", (code2,))
adm.post(f"/admin/orders/{o2['id']}/status", {"status": "confirmed"})
adm.post(f"/admin/orders/{o2['id']}/status", {"status": "shipped"})
adm.post(f"/admin/orders/{o2['id']}/status", {"status": "delivered"})
ok("المسار pending→confirmed→shipped→delivered", one("SELECT status FROM orders WHERE id=?", (o2["id"],))["status"] == "delivered")

# 6) رفض القاعدة
con = db()
try:
    con.execute("UPDATE orders SET status='confirmed' WHERE id=?", (o2["id"],)); con.commit()
    ok("قاعدة البيانات بترفض delivered→confirmed", False, "عدّى!")
except sqlite3.IntegrityError as e:
    ok("قاعدة البيانات بترفض delivered→confirmed", "BAD_TRANSITION" in str(e), str(e))
con.close()

pid = product_id("usbc-short-05m"); stock = stock_of("usbc-short-05m")
con = db()
try:
    con.execute("UPDATE products SET stock=-1 WHERE id=?", (pid,)); con.commit()
    ok("قاعدة البيانات بترفض مخزون سالب", False, "عدّى!")
except sqlite3.IntegrityError as e:
    ok("قاعدة البيانات بترفض مخزون سالب", "CHECK" in str(e), str(e))
con.close()

con = db()
try:
    cur = con.execute("INSERT INTO orders(code,customer_name,phone,governorate,address) VALUES ('WS-TESTO1','عميل تجريبي','01000000000','القليوبية','وسط البلد، بنها')")
    con.execute("INSERT INTO order_items(order_id,product_id,name_snapshot,unit_price_cents,qty) VALUES (?,?,?,?,?)",
                (cur.lastrowid, pid, "حماية شاشة", 9900, stock + 1))
    con.commit(); ok("قاعدة البيانات بترفض كمية أكبر من المخزون", False, "عدّى!")
except sqlite3.IntegrityError as e:
    con.rollback(); ok("قاعدة البيانات بترفض كمية أكبر من المخزون", "OUT_OF_STOCK" in str(e), str(e))
con.close()

# 7) تلاعب في الإجمالي
c4 = Client()
tcode, _, _ = place_order(c4, "mini-charger-20w", 1, gov="القاهرة",
                          extra={"total_cents": "1", "items_total_cents": "1", "shipping_cents": "1"})
tr = one("SELECT * FROM orders WHERE code=?", (tcode,))
ok("حقول الإجمالي من النموذج بتتجاهل", tr["total_cents"] == tr["items_total_cents"] + tr["shipping_cents"]
   and tr["total_cents"] > 10000 and tr["shipping_cents"] == 5000, f"{tr['total_cents']}")

# 8) تسابق على آخر قطعة
con = db(); con.execute("UPDATE products SET stock=1 WHERE slug='car-magnet'"); con.commit(); con.close()
out = []
def race():
    code, _, _ = place_order(Client(), "car-magnet", 1, name="عميل سباق")
    out.append(code)
ts = [threading.Thread(target=race) for _ in range(2)]
[t.start() for t in ts]; [t.join() for t in ts]
n = one("""SELECT COUNT(*) n FROM orders o JOIN order_items i ON i.order_id=o.id
           JOIN products p ON p.id=i.product_id
           WHERE p.slug='car-magnet' AND o.status NOT IN ('cancelled','expired')
             AND o.code NOT LIKE 'WS-DEMO%'""")["n"]
ok("آخر قطعة: طلب واحد بس عدّى", stock_of("car-magnet") == 0 and n == 1, f"stock={stock_of('car-magnet')} orders={n}")

# 9) الشحن من الجدول
c3 = Client(); code3, _, _ = place_order(c3, "mini-charger-20w", 1, gov="أسوان")
o3 = one("SELECT * FROM orders WHERE code=?", (code3,))
ok("شحن أسوان 85 ج.م من الجدول", o3["shipping_cents"] == 8500, str(o3["shipping_cents"]))

sys.exit(0 if summary() else 1)
