# -*- coding: utf-8 -*-
"""أدوات مشتركة للاختبارات: عميل HTTP بيتعامل مع الكوكيز و CSRF، وقاعدة البيانات."""
import os, re, sqlite3, urllib.request, urllib.parse, http.cookiejar

BASE = os.environ.get("STORE_URL", "http://127.0.0.1:5000")
DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "instance", "store.db")
ADMIN_USER = os.environ.get("ADMIN_USERNAME", "tester")
ADMIN_PASS = os.environ.get("ADMIN_PASSWORD", "TestAdmin#2026x")
RES = []


def ok(name, cond, detail=""):
    RES.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name + ((" — " + str(detail)) if detail else ""))


def summary():
    passed = sum(1 for _, c in RES if c)
    print("\n=== %d/%d ===" % (passed, len(RES)))
    return passed == len(RES)


def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


def one(sql, args=()):
    con = db()
    r = con.execute(sql, args).fetchone()
    con.close()
    return r


class Client:
    def __init__(self):
        self.jar = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        self.last = ""

    def get(self, path):
        try:
            with self.op.open(BASE + path) as r:
                self.last = r.read().decode()
                return r.status, self.last
        except urllib.error.HTTPError as e:
            self.last = e.read().decode()
            return e.code, self.last

    def post(self, path, data, csrf=True):
        d = dict(data)
        if csrf:
            d.setdefault("csrf", self.token())
        body = urllib.parse.urlencode(d).encode()
        req = urllib.request.Request(BASE + path, data=body, method="POST")
        try:
            with self.op.open(req) as r:
                self.last = r.read().decode()
                return r.status, self.last
        except urllib.error.HTTPError as e:
            self.last = e.read().decode()
            return e.code, self.last

    def token(self):
        if getattr(self, "_tok", None):
            return self._tok
        m = re.search(r'name="csrf" value="([^"]+)"', self.last or "")
        if not m:
            self.get("/admin/login")
            m = re.search(r'name="csrf" value="([^"]+)"', self.last or "")
        if m:
            self._tok = m.group(1)
        return self._tok or ""

    def login(self, user=None, pw=None):
        self.get("/admin/login")
        return self.post("/admin/login", {"username": user or ADMIN_USER, "password": pw or ADMIN_PASS})


def product_id(slug):
    return one("SELECT id FROM products WHERE slug=?", (slug,))["id"]


def stock_of(slug):
    return one("SELECT stock FROM products WHERE slug=?", (slug,))["stock"]


def checkout_page(client, slug, qty):
    """يضيف صنف للسلة ويفتح صفحة الدفع ويرجع مفتاح الدفع."""
    pid = product_id(slug)
    client.get("/p/" + slug)
    client.post("/cart/add", {"product_id": pid, "qty": qty})
    client.get("/checkout")
    m = re.search(r'name="checkout_key" value="([^"]+)"', client.last)
    return m.group(1) if m else ""


def place_order(client, slug, qty, name="عميل تجريبي", phone="01000000000",
                gov="القليوبية", addr="وسط البلد، بنها", key=None, extra=None):
    key = key if key is not None else checkout_page(client, slug, qty)
    data = {"name": name, "phone": phone, "governorate": gov, "address": addr,
            "notes": "اختبار", "checkout_key": key}
    if extra:
        data.update(extra)
    st, body = client.post("/checkout", data)
    m = re.search(r"WS-[A-Z0-9]{6}", body)
    return (m.group(0) if m else None), st, body
