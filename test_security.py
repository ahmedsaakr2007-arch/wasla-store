# -*- coding: utf-8 -*-
"""اختبارات الحماية: CSRF، حدود الدخول، خصوصية صفحة الطلب، الإرسال المكرر، انتهاء الحجز."""
import os, re, subprocess, sys, urllib.parse, urllib.request
from testlib import Client, ok, summary, db, one, stock_of, place_order, checkout_page, product_id

BASE = "http://127.0.0.1:5000"


def raw_post(client, path, data, headers=None):
    d = dict(data); d.setdefault("csrf", client.token())
    req = urllib.request.Request(BASE + path, data=urllib.parse.urlencode(d).encode(), method="POST")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with client.op.open(req) as r:
            client.last = r.read().decode(); return r.status, r.geturl()
    except urllib.error.HTTPError as e:
        client.last = e.read().decode(); return e.code, BASE + path


def clear_login_attempts():
    con = db(); con.execute("DELETE FROM login_attempts"); con.commit(); con.close()


# 0) كل فورم POST في القوالب فيه توكن
import glob
missing = []
for f in sorted(glob.glob("templates/*.html")):
    body = open(f, encoding="utf-8").read()
    for m in re.finditer(r'<form[^>]*method="post"[^>]*>', body):
        if "csrf_field" not in body[m.end():m.end() + 200]:
            missing.append(f)
ok("كل فورم POST في القوالب فيه توكن CSRF", not missing, missing)

# 1) CSRF
c = Client(); c.get("/p/buds-air")
st, _ = c.post("/cart/add", {"product_id": product_id("buds-air"), "qty": 1}, csrf=False)
ok("POST من غير توكن CSRF بيترفض", st == 400, st)

# 2) خصوصية صفحة الطلب: كود لوحده مبيوريش لا أصناف ولا إجمالي ولا عنوان
owner = Client()
code, _, _ = place_order(owner, "wired-earphones", 1, name="منى عبد الله", phone="01198765432",
                         addr="مدينة نصر، القاهرة")
stranger = Client()
st, page = stranger.get("/order/" + code)
ok("العنوان مش ظاهر لكود لوحده", "مدينة نصر" not in page)
ok("الرقم مش ظاهر لكود لوحده", "01198765432" not in page and "0119" not in page)
ok("أصناف الطلب والإجمالي مش ظاهرين", "سماعة سلكية" not in page and "إجمالي المنتجات" not in page)
ok("صاحب الطلب بيشوف تفاصيله", "مدينة نصر" in owner.get("/order/" + code)[1])
stranger.post(f"/order/{code}/unlock", {"phone": "01000000000"})
ok("رقم غلط مبيفتحش التفاصيل", "مدينة نصر" not in stranger.get("/order/" + code)[1])
stranger.post(f"/order/{code}/unlock", {"phone": "01198765432"})
ok("الرقم الصح بيفتح التفاصيل", "مدينة نصر" in stranger.get("/order/" + code)[1])

# 3) تحديد معدل فتح التفاصيل
victim = Client()
vcode, _, _ = place_order(victim, "usbc-short-05m", 1)
attacker = Client()
attacker.get("/order/" + vcode)
codes = [attacker.post(f"/order/{vcode}/unlock", {"phone": "01000000000"})[0] for _ in range(7)]
ok("محاولات فتح التفاصيل محدودة المعدل", 429 in codes or "محاولات كتير" in attacker.last, codes)

# 4) إرسال نفس السلة مرتين
buyer = Client()
key = checkout_page(buyer, "clear-case", 1)
before = stock_of("clear-case")
data = {"name": "عميل مكرر", "phone": "01000000001", "governorate": "الجيزة",
        "address": "10 شارع الهرم، الجيزة", "checkout_key": key}
buyer.post("/checkout", data)
st2, b2 = buyer.post("/checkout", data)
n = one("SELECT COUNT(*) n FROM orders WHERE customer_name='عميل مكرر'")["n"]
ok("الضغط مرتين مبيعملش طلبين", n == 1 and "اتبعت خلاص" in b2, f"orders={n}")
ok("المخزون اتحجز مرة واحدة", stock_of("clear-case") == before - 1)

# 5) التأكيد على حد انتهاء الحجز: ثانية قبل، وثانية بعد
adm = Client(); adm.login()
c_before, _, _ = place_order(Client(), "lightning-2m", 1)
o_before = one("SELECT * FROM orders WHERE code=?", (c_before,))
con = db(); con.execute("UPDATE orders SET expires_at=datetime('now','+2 seconds') WHERE id=?", (o_before["id"],)); con.commit(); con.close()
adm.post(f"/admin/orders/{o_before['id']}/status", {"status": "confirmed"})
ok("تأكيد قبل انتهاء الحجز بثانية بينفع",
   one("SELECT status FROM orders WHERE id=?", (o_before["id"],))["status"] == "confirmed")

c_after, _, _ = place_order(Client(), "mini-charger-20w", 1)
o_after = one("SELECT * FROM orders WHERE code=?", (c_after,))
stock_held = stock_of("mini-charger-20w")
con = db(); con.execute("UPDATE orders SET expires_at=datetime('now','-2 seconds') WHERE id=?", (o_after["id"],)); con.commit(); con.close()
adm.post(f"/admin/orders/{o_after['id']}/status", {"status": "confirmed"})
r = one("SELECT status, stock_state FROM orders WHERE id=?", (o_after["id"],))
ok("تأكيد بعد انتهاء الحجز بثانية مبيعدّيش", r["status"] != "confirmed", str(dict(r)))
ok("ورسالة واضحة للإدارة", "انتهت" in adm.last, adm.last[adm.last.find("flash"):][:120] if "flash" in adm.last else "")
subprocess.run([sys.executable, "manage.py", "expire"], capture_output=True)
ok("الحجز المنتهي بيرجع المخزون", one("SELECT status FROM orders WHERE id=?", (o_after["id"],))["status"] == "expired"
   and stock_of("mini-charger-20w") == stock_held + 1)

# 6) رجوع الدخول داخلي بس
redir = Client(); redir.get("/admin/login?next=https://evil.example/steal")
st, final_url = raw_post(redir, "/admin/login?next=https://evil.example/steal",
                         {"username": os.environ.get("ADMIN_USERNAME", "tester"),
                          "password": os.environ.get("ADMIN_PASSWORD", "TestAdmin#2026x")})
ok("الدخول مبيرجعش لدومين برّه", final_url.startswith(BASE), final_url)
clear_login_attempts()

# 7) قفل الحساب: محاولات من عناوين مختلفة على نفس الحساب
con = db()
for i in range(5):
    con.execute("INSERT INTO login_attempts(ip,username,ok) VALUES (?,?,0)", (f"198.51.100.{i}", "owner"))
con.commit(); con.close()
att = Client(); att.get("/admin/login")
st, _ = att.post("/admin/login", {"username": "owner", "password": "whatever"})
ok("قفل على مستوى الحساب مش بس العنوان", st == 429, st)
clear_login_attempts()

# 8) X-Forwarded-For مش موثوق من غير TRUST_PROXY
codes = []
for i in range(6):
    cl = Client(); cl.get("/admin/login")
    st, _ = raw_post(cl, "/admin/login", {"username": "nobody", "password": "x%d" % i},
                     {"X-Forwarded-For": f"203.0.113.{i}"})
    codes.append(st)
ok("رأس X-Forwarded-For المزوّر مبيغيّرش هوية الشبكة", codes[-1] == 429, codes)
clear_login_attempts()

# 9) مفتاح الجلسة إلزامي
env = {k: v for k, v in os.environ.items() if k != "STORE_SECRET"}
p = subprocess.run([sys.executable, "-c", "import app"], capture_output=True, env=env, cwd=os.getcwd())
ok("السيرفر بيرفض يشتغل من غير STORE_SECRET", p.returncode != 0 and b"STORE_SECRET" in p.stderr)

sys.exit(0 if summary() else 1)
