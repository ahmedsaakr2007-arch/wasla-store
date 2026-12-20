# -*- coding: utf-8 -*-
"""اختبارات لوحة الإدارة: منتجات، مخزون، صور، تحقق من المدخلات."""
import re, sqlite3, sys, time
from testlib import Client, ok, summary, db, one, ADMIN_USER, ADMIN_PASS

a = Client()
st, _ = a.login()
SLUG = "fast-cable-test-%d" % int(time.time() % 100000)

# إضافة منتج
a.post("/admin/products/save", {"name_ar": "كابل شحن سريع 2 متر", "slug": SLUG, "category_id": "2",
                                "price": "175.5", "old_price": "", "stock": "7",
                                "summary_ar": "كابل طويل للشحن السريع.",
                                "specs": "الطول: 2 متر\nالقدرة: 100 واط", "active": "on", "featured": ""})
row = one("SELECT * FROM products WHERE slug=?", (SLUG,))
ok("إضافة منتج من اللوحة", row is not None and row["price_cents"] == 17550 and row["stock"] == 7)
ok("المنتج الجديد ظاهر في المتجر", "كابل شحن سريع 2 متر" in Client().get("/")[1])

# تعديل
a.post("/admin/products/save", {"id": row["id"], "name_ar": "كابل شحن سريع 2 متر", "slug": SLUG,
                                "category_id": "2", "price": "199", "old_price": "250", "stock": "0",
                                "summary_ar": "كابل طويل للشحن السريع.", "specs": "الطول: 2 متر", "active": "on"})
r2 = one("SELECT * FROM products WHERE id=?", (row["id"],))
ok("تعديل السعر والخصم", r2["price_cents"] == 19900 and r2["old_price_cents"] == 25000)

# مخزون صفر
page = Client().get("/p/" + SLUG)[1]
ok("مخزون صفر: «خلص» ومفيش زرار إضافة للمنتج", "خلص" in page and "data-add-form" not in page
   and "data-sticky-add" not in page)

# رفع صورة
import struct, zlib
def tiny_png():
    def chunk(t, d):
        c = t + d
        return struct.pack(">I", len(d)) + c + struct.pack(">I", zlib.crc32(c) & 0xffffffff)
    raw = b"\x00\xff\x00\x00"  # صف واحد أحمر
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
def upload(client, pid, data, name="p.png"):
    boundary = "----testboundary123"
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"csrf\"\r\n\r\n{client.token()}\r\n"
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{name}\"\r\n"
            "Content-Type: image/png\r\n\r\n").encode() + data + f"\r\n--{boundary}--\r\n".encode()
    import urllib.request
    req = urllib.request.Request(f"http://127.0.0.1:5000/admin/products/{pid}/images", data=body, method="POST")
    req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
    try:
        with client.op.open(req) as r:
            client.last = r.read().decode(); return r.status
    except urllib.error.HTTPError as e:
        client.last = e.read().decode(); return e.code

a.get(f"/admin/products/{row['id']}")
st = upload(a, row["id"], tiny_png())
imgs = one("SELECT COUNT(*) n FROM product_images WHERE product_id=?", (row["id"],))["n"]
ok("رفع صورة من اللوحة", st == 200 and imgs == 1, f"status={st} images={imgs}")
ok("الصورة ظاهرة في صفحة المنتج", "/static/uploads/" in Client().get("/p/" + SLUG)[1])

st = upload(a, row["id"], b"not an image at all")
ok("رفض ملف مش صورة", "نوع الصورة مش مدعوم" in a.last, a.last[:80])

# إيقاف
a.post(f"/admin/products/{row['id']}/toggle", {})
ok("إيقاف المنتج بيخفيه من المتجر", "كابل شحن سريع 2 متر" not in Client().get("/")[1])

# تحقق المدخلات
c = Client(); c.get("/p/mini-charger-20w")
from testlib import product_id
c.post("/cart/add", {"product_id": product_id("mini-charger-20w"), "qty": 1})
c.get("/checkout")
key = re.search(r'name="checkout_key" value="([^"]+)"', c.last).group(1)
before = one("SELECT COUNT(*) n FROM orders")["n"]
st, page = c.post("/checkout", {"name": "أ", "phone": "12345", "governorate": "", "address": "قصير", "checkout_key": key})
after = one("SELECT COUNT(*) n FROM orders")["n"]
ok("بيانات غلط مابتتعملش طلب", before == after and "رقم الموبايل" in page, f"{before}->{after}")

# سلة
c.post("/cart/update", {"product_id": product_id("mini-charger-20w"), "qty": 3})
ok("تعديل كمية السلة", "كمّل الطلب" in c.get("/cart")[1])
c.post("/cart/update", {"product_id": product_id("mini-charger-20w"), "qty": 0})
ok("حذف صنف من السلة", "السلة فاضية" in c.get("/cart")[1])

bad = Client()
st, page = bad.login(pw="wrong-password")
ok("كلمة مرور غلط مابتفتحش اللوحة", "لوحة إدارة المتجر" not in page)

con = db(); con.execute("DELETE FROM products WHERE slug=?", (SLUG,)); con.commit(); con.close()
sys.exit(0 if summary() else 1)
