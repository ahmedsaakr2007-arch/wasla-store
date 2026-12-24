# -*- coding: utf-8 -*-
"""وصلة — متجر إكسسوارات موبايل.
Flask + SQLite. القواعد المهمة (المخزون كحجز، الإجماليات، حالات الطلب، الشحن،
مفتاح الدفع لمرة واحدة) مفروضة في قاعدة البيانات في schema.sql، والواجهة
بتتعامل مع رفض القاعدة كرد عادي.
"""
import os, re, sqlite3, secrets, json
from urllib.parse import urlsplit, urljoin
from datetime import datetime, timedelta
from functools import wraps
from flask import (Flask, g, session, request, redirect, url_for, render_template,
                   flash, abort, jsonify, make_response)
from markupsafe import Markup
from itsdangerous import BadSignature, URLSafeSerializer
import demo
from photos import HERO, CATEGORY_IMAGES
from werkzeug.security import check_password_hash

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("STORE_DB") or os.path.join(BASE, "instance", "store.db")
UPLOAD_DIR = os.path.join(BASE, "static", "uploads")

# مفتاح الجلسة إلزامي: مفيش مفتاح افتراضي في البيلد، والسيرفر بيرفض يشتغل من غيره.
SECRET = os.environ.get("STORE_SECRET", "")
if not SECRET:
    raise RuntimeError("STORE_SECRET مطلوب. ولّد مفتاح بـ: python3 -c \"import secrets;print(secrets.token_hex(32))\"")
if len(SECRET) < 32:
    raise RuntimeError("STORE_SECRET قصير: لازم 32 حرف على الأقل.")

HOLD_MINUTES = int(os.environ.get("ORDER_HOLD_MINUTES", "1440"))
LOGIN_MAX_ATTEMPTS = int(os.environ.get("LOGIN_MAX_ATTEMPTS", "5"))
LOGIN_WINDOW_MIN = int(os.environ.get("LOGIN_WINDOW_MIN", "15"))
TRUST_PROXY = os.environ.get("TRUST_PROXY", "0") == "1"
# وضع المعاينة العامة: بيتفعّل بـ STORE_PREVIEW=1، والافتراضي مقفول لأي تشغيل حقيقي.
PREVIEW = os.environ.get("STORE_PREVIEW", "0") == "1"
UNLOCK_MAX_ATTEMPTS = int(os.environ.get("UNLOCK_MAX_ATTEMPTS", "5"))

app = Flask(__name__)
app.secret_key = SECRET
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("STORE_HTTPS", "0") == "1"
app.config["MAX_CONTENT_LENGTH"] = 4 * 1024 * 1024
app.config["PREVIEW"] = PREVIEW

ORDER_STATUS = {
    "pending": "قيد المراجعة", "confirmed": "تم التأكيد", "shipped": "خرج للتوصيل",
    "delivered": "تم التسليم", "cancelled": "ملغي", "expired": "انتهى حجزه",
}
STATUS_NEXT = {"pending": ["confirmed", "cancelled"], "confirmed": ["shipped", "cancelled"],
               "shipped": ["delivered", "cancelled"], "delivered": [], "cancelled": [], "expired": []}
PREVIEW_DEFAULTS = {
    "name": "مريم عبد الرحمن",
    "phone": "01012345678",
    "governorate": "القليوبية",
    "address": "وسط البلد، بنها، القليوبية",
    "notes": "اتصل قبل الوصول",
}
UPLOAD_TYPES = {"png": b"\x89PNG\r\n\x1a\n", "jpg": b"\xff\xd8\xff", "webp": b"RIFF"}


# ---------- قاعدة البيانات ----------
def get_db():
    if "db" not in g:
        # زائر التجربة بيقرأ ويكتب على نسخته هو، مش على قاعدة المتجر.
        g.db = sqlite3.connect(g.get("db_path") or DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query(sql, args=(), one=False):
    cur = get_db().execute(sql, args)
    rows = cur.fetchall()
    return (rows[0] if rows else None) if one else rows


@app.after_request
def security_headers(resp):
    resp.headers["Content-Security-Policy"] = (
        "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "img-src 'self' data:; font-src https://fonts.gstatic.com; connect-src 'self'; "
        "base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return resp


# ---------- الحماية: CSRF ----------
def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def csrf_field():
    return Markup('<input type="hidden" name="csrf" value="%s">' % csrf_token())


app.jinja_env.globals["csrf_field"] = csrf_field
app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def demo_session():
    """توجيه زائر التجربة لنسخته، قبل أي قراءة من القاعدة."""
    g.demo = False
    token = session.get("demo")
    if not token:
        return None
    path = demo.path(token)
    if not path:
        session.pop("demo", None)
        session.pop("admin", None)
        flash("خلصت الجلسة التجريبية. تقدر تبدأ واحدة جديدة من الصفحة الرئيسية.", "warn")
        return redirect(url_for("home"))
    g.db_path = path
    g.demo = True
    return None


@app.before_request
def preview_locks_admin():
    if PREVIEW and not session.get("demo") and (request.path == "/admin" or request.path.startswith("/admin/")):
        abort(404)


@app.before_request
def csrf_protect():
    if request.method == "POST":
        sent = request.form.get("csrf") or request.headers.get("X-CSRF-Token", "")
        good = session.get("csrf", "")
        if not sent or not good or not secrets.compare_digest(sent, good):
            abort(400, description="CSRF")


# ---------- أدوات ----------
def egp(cents):
    s = f"{cents / 100:,.2f}".rstrip("0").rstrip(".")
    return s + " ج.م"


def cairo(ts):
    """يحوّل وقت القاعدة (UTC) لوقت القاهرة للعرض."""
    if not ts:
        return ""
    try:
        from datetime import timezone
        from zoneinfo import ZoneInfo
        dt = datetime.strptime(ts, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
        return dt.astimezone(ZoneInfo("Africa/Cairo")).strftime("%Y-%m-%d %H:%M")
    except Exception:
        try:
            return (datetime.strptime(ts, "%Y-%m-%d %H:%M:%S") + timedelta(hours=2)).strftime("%Y-%m-%d %H:%M")
        except Exception:
            return ts


def save_pct(price, old):
    if not old or old <= price:
        return 0
    return int(round((old - price) * 100 / old))


app.jinja_env.filters["save_pct"] = save_pct
app.jinja_env.filters["egp"] = egp
app.jinja_env.filters["cairo"] = cairo
app.jinja_env.globals["ORDER_STATUS"] = ORDER_STATUS


def stock_label(n):
    if n <= 0:
        return ("خلص", "out")
    if n <= 5:
        return (f"آخر {n} قطع", "low")
    return ("متوفر", "in")


app.jinja_env.globals["stock_label"] = stock_label


def client_ip():
    """هوية الشبكة: عنوان الاتصال الفعلي. رأس X-Forwarded-For بيتقرا بس لو TRUST_PROXY=1،
    وساعتها بناخد آخر عنوان في الرأس (اللي ضافه الوسيط بتاعنا)، مش أول واحد يكتبه العميل."""
    if TRUST_PROXY:
        xff = request.headers.get("X-Forwarded-For", "")
        parts = [p.strip() for p in xff.split(",") if p.strip()]
        if parts:
            return parts[-1]
    return request.remote_addr or "?"


def safe_next(target):
    """مسار رجوع داخلي بس. بنرفض أي حاجة ممكن تفلت للدومين التاني:
    //evil، /\\evil، مخطط أو دومين، أي حرف تحكم أو مسافة، وأي مسار بيتطبع برّه الأصل."""
    if not target:
        return None
    if any(ch in target for ch in ("\\", "\r", "\n", "\t", " ")):
        return None
    parts = urlsplit(target)
    if parts.scheme or parts.netloc:
        return None
    if not parts.path.startswith("/") or parts.path.startswith("//"):
        return None
    joined = urljoin("http://site.local/", target)
    if urlsplit(joined).netloc != "site.local":
        return None
    return target


def mask_phone(p):
    return (p[:4] + "*" * 4 + p[-3:]) if p and len(p) == 11 else "****"


def mask_name(n):
    parts = (n or "").split()
    if not parts:
        return "—"
    return parts[0] + (" " + parts[1][0] + "." if len(parts) > 1 else "")


app.jinja_env.globals["mask_phone"] = mask_phone
app.jinja_env.globals["mask_name"] = mask_name


CART_COOKIE = "wasla_cart"
ORDERS_COOKIE = "wasla_orders"
COOKIE_MAX_AGE = 60 * 60 * 24 * 30
CART_SIGNER = URLSafeSerializer(SECRET, salt="wasla-cart-v1")
ORDERS_SIGNER = URLSafeSerializer(SECRET, salt="wasla-orders-v1")


def signed_list(cookie, signer):
    raw = request.cookies.get(cookie)
    if not raw:
        return []
    try:
        data = signer.loads(raw)
    except BadSignature:
        return []
    return data if isinstance(data, list) else []


def load_cart():
    """السلة في كوكي موقّع: بتعيش مع الزائر على أي نسخة من التطبيق، من غير حساب ولا قاعدة بيانات."""
    items = []
    for it in signed_list(CART_COOKIE, CART_SIGNER):
        if not isinstance(it, dict):
            continue
        try:
            pid, qty = int(it.get("id")), int(it.get("qty", 1))
        except (TypeError, ValueError):
            continue
        if pid > 0 and 0 < qty <= 20:
            items.append({"id": pid, "qty": qty})
    return items[:20]


def write_cart(resp, items):
    if items:
        resp.set_cookie(CART_COOKIE, CART_SIGNER.dumps(items), httponly=True, samesite="Lax",
                        max_age=COOKIE_MAX_AGE)
    else:
        resp.delete_cookie(CART_COOKIE)
    return resp


def load_orders():
    return [o for o in signed_list(ORDERS_COOKIE, ORDERS_SIGNER) if isinstance(o, dict) and o.get("code")][-10:]


def write_orders(resp, orders):
    if orders:
        resp.set_cookie(ORDERS_COOKIE, ORDERS_SIGNER.dumps(orders[-10:]), httponly=True, samesite="Lax",
                        max_age=COOKIE_MAX_AGE)
    else:
        resp.delete_cookie(ORDERS_COOKIE)
    return resp


def cookie_order(code):
    for o in load_orders():
        if str(o.get("code", "")).upper() == code:
            return o
    return None


def cart_rows():
    items = load_cart()
    if not items:
        return [], 0
    ids = [i["id"] for i in items]
    found = {r["id"]: r for r in query(
        f"""SELECT p.id, p.slug, p.name_ar, p.price_cents, p.old_price_cents, p.stock, p.active,
                   (SELECT path FROM product_images WHERE product_id=p.id ORDER BY position LIMIT 1) AS img
            FROM products p WHERE p.id IN ({','.join('?' * len(ids))})""", tuple(ids))}
    rows = []
    for it in items:
        p = found.get(it["id"])
        if not p:
            continue
        rows.append({"product_id": p["id"], "qty": it["qty"], "slug": p["slug"], "name_ar": p["name_ar"],
                     "price_cents": p["price_cents"], "old_price_cents": p["old_price_cents"],
                     "stock": p["stock"], "active": p["active"], "img": p["img"]})
    rows.sort(key=lambda r: r["name_ar"])
    return rows, sum(r["price_cents"] * r["qty"] for r in rows)


@app.context_processor
def inject_globals():
    try:
        rows, total = cart_rows()
        count = sum(r["qty"] for r in rows)
    except sqlite3.Error:
        count, total = 0, 0
    try:
        cats = query("SELECT * FROM categories ORDER BY position")
    except sqlite3.Error:
        cats = []
    try:
        min_ship = query("SELECT MIN(cost_cents) c FROM shipping_rates", one=True)["c"] or 0
    except sqlite3.Error:
        min_ship = 0
    return {"cart_count": count, "cart_total": total, "now_year": datetime.now().year,
            "cats": cats, "min_ship": min_ship, "preview": PREVIEW,
            "demo_active": bool(session.get("demo")),
            "preview_defaults": PREVIEW_DEFAULTS}


def categories():
    return query("SELECT * FROM categories ORDER BY position")


def expire_holds():
    """يرجّع حجز الطلبات اللي عدّى ميعادها وهي لسه pending. الطلبات المؤكدة مابتنتهيش أبدًا."""
    db = get_db()
    ids = [r["id"] for r in db.execute(
        "SELECT id FROM orders WHERE status='pending' AND expires_at IS NOT NULL AND expires_at <= datetime('now')")]
    done = 0
    for oid in ids:
        try:
            cur = db.execute("UPDATE orders SET status='expired' WHERE id=? AND status='pending'", (oid,))
            done += cur.rowcount
        except sqlite3.IntegrityError:
            pass
    db.commit()
    return done


# ---------- الصفحة الرئيسية والأقسام ----------
def catalog_rows(q="", cat="", pmin="", pmax="", sort="featured"):
    """صفوف الكتالوج بعد الفلترة والترتيب. نفس الاستعلام بيخدم الصفحة والـ API."""
    where, args = ["p.active = 1"], []
    if q:
        where.append("(p.name_ar LIKE ? OR p.summary_ar LIKE ? OR c.name_ar LIKE ?)")
        args += [f"%{q}%"] * 3
    if cat:
        where.append("c.slug = ?")
        args.append(cat)
    if str(pmin).isdigit():
        where.append("p.price_cents >= ?")
        args.append(int(pmin) * 100)
    if str(pmax).isdigit():
        where.append("p.price_cents <= ?")
        args.append(int(pmax) * 100)
    order = {"price-asc": "p.price_cents ASC", "price-desc": "p.price_cents DESC",
             "new": "p.id DESC"}.get(sort, "p.featured DESC, p.id ASC")
    return query(f"""SELECT p.*, c.name_ar AS cat_name, c.slug AS cat_slug,
               (SELECT path FROM product_images WHERE product_id=p.id ORDER BY position LIMIT 1) AS img,
               (SELECT path FROM product_images WHERE product_id=p.id ORDER BY position LIMIT 1 OFFSET 1) AS img2
        FROM products p JOIN categories c ON c.id=p.category_id
        WHERE {' AND '.join(where)} ORDER BY {order}""", args)


@app.get("/__release")
def release_stamp():
    return jsonify(sha=os.environ.get("VERCEL_GIT_COMMIT_SHA", ""), deployment=os.environ.get("VERCEL_DEPLOYMENT_ID", ""))


@app.get("/")
def home():
    q = (request.args.get("q") or "").strip()
    cat = (request.args.get("cat") or "").strip()
    pmin = request.args.get("min", "").strip()
    pmax = request.args.get("max", "").strip()
    sort = request.args.get("sort", "featured")
    products = catalog_rows(q, cat, pmin, pmax, sort)
    cat_list = categories()
    cat_label = next((c["name_ar"] for c in cat_list if c["slug"] == cat), "")
    filtering = bool(q or cat or pmin or pmax)
    featured = [] if filtering else [p for p in products if p["featured"]][:4]
    return render_template("index.html", products=products, featured=featured,
                           cats=cat_list, cat_label=cat_label, q=q, cat=cat, pmin=pmin, pmax=pmax,
                           sort=sort, filtering=filtering,
                           hero_img=HERO, cat_imgs=CATEGORY_IMAGES)


def card_json(p):
    label, cls = stock_label(p["stock"])
    return dict(id=p["id"], slug=p["slug"], name=p["name_ar"], price=egp(p["price_cents"]),
                old=egp(p["old_price_cents"]) if p["old_price_cents"] else "",
                off=save_pct(p["price_cents"], p["old_price_cents"]),
                stock=p["stock"], stock_label=label, stock_cls=cls,
                img=p["img"] or "", img2=p["img2"] or "")


@app.get("/api/products")
def api_products():
    q = (request.args.get("q") or "").strip()
    cat = (request.args.get("cat") or "").strip()
    pmin = request.args.get("min", "").strip()
    pmax = request.args.get("max", "").strip()
    sort = request.args.get("sort", "featured")
    rows = catalog_rows(q, cat, pmin, pmax, sort)
    return jsonify(count=len(rows), items=[card_json(p) for p in rows])


@app.get("/api/search")
def api_search():
    q = (request.args.get("q") or "").strip()
    if len(q) < 2:
        return jsonify(items=[])
    rows = query("""SELECT p.slug, p.name_ar, p.price_cents, p.stock,
                (SELECT path FROM product_images WHERE product_id=p.id ORDER BY position LIMIT 1) AS img
                FROM products p WHERE p.active=1 AND (p.name_ar LIKE ? OR p.summary_ar LIKE ?)
                ORDER BY p.featured DESC, p.id LIMIT 6""", (f"%{q}%", f"%{q}%"))
    return jsonify(items=[dict(slug=r["slug"], name=r["name_ar"], price=egp(r["price_cents"]),
                               img=r["img"], stock=r["stock"]) for r in rows])


@app.get("/api/product/<slug>")
def api_product(slug):
    p = query("""SELECT p.*, c.name_ar AS cat_name, c.slug AS cat_slug FROM products p
                 JOIN categories c ON c.id=p.category_id WHERE p.slug=? AND p.active=1""", (slug,), one=True)
    if not p:
        return jsonify(error="not found"), 404
    imgs = [r["path"] for r in query("SELECT path FROM product_images WHERE product_id=? ORDER BY position", (p["id"],))]
    label, cls = stock_label(p["stock"])
    return jsonify(id=p["id"], slug=p["slug"], name=p["name_ar"], summary=p["summary_ar"],
                   price=egp(p["price_cents"]),
                   old=egp(p["old_price_cents"]) if p["old_price_cents"] else "",
                   stock=p["stock"], stock_label=label, stock_cls=cls,
                   imgs=imgs or [],
                   specs=json.loads(p["specs_json"] or "{}"))


@app.get("/api/cart")
def api_cart():
    rows, total = cart_rows()
    return jsonify(count=sum(r["qty"] for r in rows), total=egp(total),
                   items=[dict(id=r["product_id"], slug=r["slug"], name=r["name_ar"],
                               price=egp(r["price_cents"]), qty=r["qty"],
                               img=r["img"] or "") for r in rows])


@app.get("/p/<slug>")
def product(slug):
    p = query("""SELECT p.*, c.name_ar AS cat_name, c.slug AS cat_slug FROM products p
                 JOIN categories c ON c.id=p.category_id WHERE p.slug=? AND p.active=1""", (slug,), one=True)
    if not p:
        abort(404)
    images = query("SELECT * FROM product_images WHERE product_id=? ORDER BY position", (p["id"],))
    specs = json.loads(p["specs_json"] or "{}")
    related = query("""SELECT p.*, (SELECT path FROM product_images WHERE product_id=p.id ORDER BY position LIMIT 1) AS img
        FROM products p WHERE p.category_id=? AND p.id<>? AND p.active=1 ORDER BY p.featured DESC LIMIT 4""",
                    (p["category_id"], p["id"]))
    return render_template("product.html", p=p, images=images, specs=specs, related=related)


# ---------- السلة ----------
def wants_json():
    return (request.headers.get("X-Requested-With") == "fetch"
            or "application/json" in (request.headers.get("Accept") or ""))


def cart_summary():
    rows, total = cart_rows()
    return sum(r["qty"] for r in rows), total


@app.post("/cart/add")
def cart_add():
    pid = request.form.get("product_id", type=int)
    qty = max(1, min(request.form.get("qty", default=1, type=int) or 1, 20))
    p = query("SELECT * FROM products WHERE id=? AND active=1", (pid,), one=True)
    if not p:
        if wants_json():
            return jsonify(ok=False, message="المنتج مش موجود."), 404
        abort(404)
    items = load_cart()
    ok, message = True, ""
    line = next((i for i in items if i["id"] == pid), None)
    want = (line["qty"] if line else 0) + qty
    if want > p["stock"]:
        ok = False
        message = f"المخزون المتاح من «{p['name_ar']}» {p['stock']} قطعة بس."
        flash(message, "warn")
    else:
        if line:
            line["qty"] = min(20, want)
        else:
            items.append({"id": pid, "qty": min(20, qty)})
        message = f"تمت إضافة «{p['name_ar']}» للسلة."
        flash(message, "ok")
    if wants_json():
        count, total = cart_summary()
        resp = jsonify(ok=ok, message=message, count=count, total=egp(total), name=p["name_ar"])
    else:
        resp = redirect(url_for("cart_page"))
    return write_cart(resp, items)


@app.get("/cart")
def cart_page():
    rows, total = cart_rows()
    return render_template("cart.html", rows=rows, total=total)


@app.post("/cart/update")
def cart_update():
    pid = request.form.get("product_id", type=int)
    qty = request.form.get("qty", default=0, type=int)
    items = load_cart()
    line = next((i for i in items if i["id"] == pid), None)
    line_cents, removed, message = 0, False, ""
    if qty <= 0:
        items = [i for i in items if i["id"] != pid]
        message = "تم حذف الصنف من السلة."
        removed = True
        flash(message, "ok")
    else:
        p = query("SELECT * FROM products WHERE id=?", (pid,), one=True)
        if p and qty <= p["stock"]:
            if line:
                line["qty"] = min(qty, 20)
            else:
                items.append({"id": pid, "qty": min(qty, 20)})
            line_cents = p["price_cents"] * min(qty, 20)
        else:
            message = (f"المخزون المتاح من «{p['name_ar']}» {p['stock']} قطعة بس." if p else "الصنف غير موجود.")
            flash(message, "warn")
    if wants_json():
        count, total = cart_summary()
        resp = jsonify(ok=not message or not message.startswith("المخزون"), message=message, count=count,
                       total=egp(total), line=egp(line_cents), product_id=pid, removed=removed,
                       empty=count == 0)
    else:
        resp = redirect(url_for("cart_page"))
    return write_cart(resp, items)


# ---------- إتمام الشراء ----------
@app.get("/checkout")
def checkout():
    rows, total = cart_rows()
    if not rows:
        flash("السلة فاضية. اختار حاجة الأول.", "warn")
        return redirect(url_for("home"))
    govs = query("SELECT * FROM shipping_rates ORDER BY cost_cents, governorate")
    if PREVIEW:
        # المعاينة مابتكتبش أي حاجة في القاعدة: مفيش مفتاح دفع ولا طلب.
        return render_template("checkout.html", rows=rows, total=total, govs=govs, checkout_key="",
                               defaults=PREVIEW_DEFAULTS)
    key = secrets.token_urlsafe(24)
    session["checkout_key"] = key
    return render_template("checkout.html", rows=rows, total=total, govs=govs, checkout_key=key, defaults={})


def new_order_code():
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "WS-" + "".join(secrets.choice(alphabet) for _ in range(6))


@app.post("/checkout")
def checkout_post():
    if PREVIEW:
        return preview_confirm()
    name = (request.form.get("name") or "").strip()
    phone = re.sub(r"\D", "", request.form.get("phone") or "")
    gov = (request.form.get("governorate") or "").strip()
    address = (request.form.get("address") or "").strip()
    notes = (request.form.get("notes") or "").strip()[:300]
    key = (request.form.get("checkout_key") or "").strip()
    errors = []
    if len(name) < 3:
        errors.append("اكتب الاسم بالكامل.")
    if not re.fullmatch(r"01\d{9}", phone):
        errors.append("رقم الموبايل لازم يكون 11 رقم ويبدأ بـ 01.")
    if not query("SELECT 1 FROM shipping_rates WHERE governorate=?", (gov,), one=True):
        errors.append("اختار المحافظة.")
    if len(address) < 8:
        errors.append("اكتب العنوان بتفصيل أكتر (شارع وعلامة مميزة).")
    if not key:
        errors.append("الصفحة دي قديمة. افتح السلة وابدأ الطلب من جديد.")
    if errors:
        for e in errors:
            flash(e, "warn")
        return redirect(url_for("cart_page") if not key else url_for("checkout"))
    if key != (session.get("checkout_key") or ""):
        flash("الطلب ده اتبعت خلاص. لو محتاج طلب تاني ابدأ من السلة من جديد.", "warn")
        return redirect(url_for("cart_page"))
    session.pop("checkout_key", None)

    rows, items_total = cart_rows()
    if not rows:
        flash("السلة فاضية.", "warn")
        return redirect(url_for("home"))
    for r in rows:
        if not r["active"] or r["qty"] > r["stock"]:
            flash("حد الأصناف اللي في السلة خلص مخزونه قبل ما نأكد الطلب. راجع السلة وعدّل الكميات.", "warn")
            return redirect(url_for("cart_page"))
    rate = query("SELECT cost_cents FROM shipping_rates WHERE governorate=?", (gov,), one=True)
    shipping = rate["cost_cents"] if rate else 0
    code = new_order_code()
    try:
        record_order(code, name, phone, gov, address, notes, rows)
    except sqlite3.Error:
        pass  # القاعدة هنا محلية لكل نسخة؛ الطلب محفوظ في كوكي الزائر تحت
    snap = {"code": code, "status": "pending", "is_preview": 0, "created_at": datetime.now().isoformat(timespec="seconds"),
            "customer_name": name, "phone": phone, "governorate": gov, "address": address, "notes": notes,
            "items": [{"name_snapshot": r["name_ar"], "unit_price_cents": r["price_cents"], "qty": r["qty"]}
                      for r in rows],
            "items_total_cents": items_total, "shipping_cents": shipping, "total_cents": items_total + shipping,
            "expires_at": None}
    resp = redirect(url_for("order_page", code=code))
    write_orders(resp, load_orders() + [snap])
    resp.delete_cookie(CART_COOKIE)
    return resp


def record_order(code, name, phone, gov, address, notes, rows):
    """بنسجل الطلب في قاعدة النسخة اللي بتخدمني، وده اللي بيبان في لوحة الإدارة على النسخة دي."""
    db = get_db()
    db.execute("BEGIN IMMEDIATE")
    cur = db.execute("""INSERT INTO orders(code,customer_name,phone,governorate,address,notes,expires_at,is_preview)
                        VALUES (?,?,?,?,?,?,datetime('now', ?),0)""",
                     (code, name, phone, gov, address, notes, f"+{HOLD_MINUTES} minutes"))
    oid = cur.lastrowid
    for r in rows:
        db.execute("""INSERT INTO order_items(order_id,product_id,name_snapshot,unit_price_cents,qty)
                      VALUES (?,?,?,?,?)""", (oid, r["product_id"], r["name_ar"], r["price_cents"], r["qty"]))
    db.commit()


def preview_confirm():
    """تأكيد معاينة: بيتحسب من السلة الحالية ومن المحافظة، ومن غير أي كتابة في القاعدة.
    بيانات العميل بتتاخد من السيرفر بس، وأي حاجة في النموذج بتتجاهل."""
    rows, items_total = cart_rows()
    if not rows:
        flash("السلة فاضية. اختار حاجة الأول.", "warn")
        return redirect(url_for("home"))
    gov = (request.form.get("governorate") or "").strip()
    rate = query("SELECT cost_cents FROM shipping_rates WHERE governorate=?", (gov,), one=True)
    if not rate:
        gov = PREVIEW_DEFAULTS["governorate"]
        rate = query("SELECT cost_cents FROM shipping_rates WHERE governorate=?", (gov,), one=True)
    shipping = rate["cost_cents"] if rate else 0
    total = items_total + shipping
    code = "PREVIEW-" + "".join(secrets.choice("0123456789") for _ in range(4))
    return render_template("preview_confirm.html", rows=rows, items_total=items_total,
                           shipping=shipping, total=total, governorate=gov, code=code)


def order_access(code):
    return code in (session.get("order_access") or [])


@app.get("/order/<code>")
def order_page(code):
    code = code.upper()
    snap = cookie_order(code)
    if snap:
        items = snap.get("items") or []
        return render_template("order.html", o=snap, items=items, full=True,
                               next_status=STATUS_NEXT.get(snap.get("status"), []))
    o = query("SELECT * FROM orders WHERE code=?", (code,), one=True)
    if not o:
        abort(404)
    full = order_access(code)
    items = query("SELECT * FROM order_items WHERE order_id=?", (o["id"],)) if full else []
    return render_template("order.html", o=o, items=items, full=full,
                           next_status=STATUS_NEXT.get(o["status"], []))


@app.post("/order/<code>/unlock")
def order_unlock(code):
    code = code.upper()
    o = query("SELECT * FROM orders WHERE code=?", (code,), one=True)
    if not o:
        abort(404)
    ip = client_ip()
    recent = query("""SELECT COUNT(*) n FROM order_unlock_attempts
                      WHERE ip=? AND ts >= datetime('now', ?)""",
                   (ip, f"-{LOGIN_WINDOW_MIN} minutes"), one=True)["n"]
    if recent >= UNLOCK_MAX_ATTEMPTS:
        flash(f"محاولات كتير لفتح تفاصيل طلبات. جرّب تاني بعد {LOGIN_WINDOW_MIN} دقيقة.", "warn")
        return redirect(url_for("order_page", code=code))
    phone = re.sub(r"\D", "", request.form.get("phone") or "")
    db = get_db()
    db.execute("INSERT INTO order_unlock_attempts(ip,code,ok) VALUES (?,?,?)",
               (ip, code, 1 if (phone and phone == o["phone"]) else 0))
    db.commit()
    if phone and phone == o["phone"]:
        session["order_access"] = (session.get("order_access") or [])[-9:] + [code]
        flash("اتأكدنا من رقمك، التفاصيل كاملة تحت.", "ok")
    else:
        flash("الرقم مش مطابق لكود الطلب ده.", "warn")
    return redirect(url_for("order_page", code=code))


@app.get("/policies")
def policies():
    return render_template("policies.html", govs=query("SELECT * FROM shipping_rates ORDER BY governorate"))


# ---------- باب التجربة ----------
@app.post("/demo/start")
def demo_start():
    """دخول مباشر للوحة الإدارة على نسخة تجريبية، من غير تسجيل ولا كلمة سر."""
    token = demo.start(client_ip())
    if not token:
        return render_template("demo_busy.html"), 429
    session.clear()
    session.permanent = True
    session["demo"] = token
    session["admin"] = "demo"
    session["csrf"] = secrets.token_urlsafe(32)
    return redirect(url_for("admin_orders"))


@app.post("/demo/exit")
def demo_exit():
    demo.stop(session.get("demo"))
    session.clear()
    return redirect(url_for("home"))


# ---------- لوحة الإدارة ----------
def admin_required(view):
    @wraps(view)
    def wrapped(*a, **kw):
        if not session.get("admin"):
            return redirect(url_for("admin_login", next=request.path))
        return view(*a, **kw)
    return wrapped


def login_blocked(ip, username=""):
    by_ip = query("""SELECT COUNT(*) n FROM login_attempts
                     WHERE ip=? AND ok=0 AND ts >= datetime('now', ?)""",
                  (ip, f"-{LOGIN_WINDOW_MIN} minutes"), one=True)["n"]
    by_user = query("""SELECT COUNT(*) n FROM login_attempts
                       WHERE username=? AND ok=0 AND ts >= datetime('now', ?)""",
                    (username, f"-{LOGIN_WINDOW_MIN} minutes"), one=True)["n"] if username else 0
    return by_ip >= LOGIN_MAX_ATTEMPTS or by_user >= LOGIN_MAX_ATTEMPTS


@app.get("/admin/login")
def admin_login():
    return render_template("admin_login.html")


@app.post("/admin/login")
def admin_login_post():
    ip = client_ip()
    u = (request.form.get("username") or "").strip()
    if login_blocked(ip, u):
        return render_template("admin_login.html",
                               blocked=f"محاولات دخول كتير لنفس الحساب أو نفس المكان. جرّب تاني بعد {LOGIN_WINDOW_MIN} دقيقة."), 429
    p = request.form.get("password") or ""
    row = query("SELECT * FROM admin_users WHERE username=?", (u,), one=True)
    good = bool(row) and check_password_hash(row["password_hash"], p)
    db = get_db()
    db.execute("INSERT INTO login_attempts(ip,username,ok) VALUES (?,?,?)", (ip, u[:40], 1 if good else 0))
    db.commit()
    if good:
        session["admin"] = row["username"]
        session.permanent = True
        return redirect(safe_next(request.args.get("next")) or url_for("admin_orders"))
    flash("اسم المستخدم أو كلمة المرور غلط.", "warn")
    return redirect(url_for("admin_login"))


@app.post("/admin/logout")
def admin_logout():
    session.pop("admin", None)
    return redirect(url_for("home"))


@app.get("/admin")
@admin_required
def admin_orders():
    expire_holds()
    status = request.args.get("status", "")
    q = (request.args.get("q") or "").strip()
    dfrom = (request.args.get("from") or "").strip()
    dto = (request.args.get("to") or "").strip()
    where, args = [], []
    if status in ORDER_STATUS:
        where.append("status=?")
        args.append(status)
    if q:
        where.append("(o.code LIKE ? OR o.customer_name LIKE ? OR o.phone LIKE ?)")
        args += [f"%{q}%"] * 3
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", dfrom):
        where.append("date(o.created_at) >= date(?)")
        args.append(dfrom)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", dto):
        where.append("date(o.created_at) <= date(?)")
        args.append(dto)
    orders = query(f"""SELECT o.*, (SELECT COALESCE(SUM(qty),0) FROM order_items WHERE order_id=o.id) AS units
                       FROM orders o {'WHERE ' + ' AND '.join(where) if where else ''}
                       ORDER BY CASE status WHEN 'pending' THEN 0 WHEN 'confirmed' THEN 1
                                WHEN 'shipped' THEN 2 ELSE 3 END, o.id DESC""", args)
    counts = {r["status"]: r["n"] for r in query("SELECT status, COUNT(*) n FROM orders GROUP BY status")}
    low = query("SELECT * FROM products WHERE stock <= 5 ORDER BY stock LIMIT 6")
    revenue = query("""SELECT COALESCE(SUM(total_cents),0) t FROM orders
                       WHERE status IN ('confirmed','shipped','delivered') AND is_preview = 0""", one=True)["t"]
    return render_template("admin_orders.html", orders=orders, counts=counts, status=status,
                           low=low, revenue=revenue, total_orders=sum(counts.values()),
                           hold_minutes=HOLD_MINUTES, q=q, dfrom=dfrom, dto=dto)


@app.get("/admin/orders/<int:oid>")
@admin_required
def admin_order(oid):
    expire_holds()
    o = query("SELECT * FROM orders WHERE id=?", (oid,), one=True)
    if not o:
        abort(404)
    items = query("""SELECT oi.*, p.slug, p.stock FROM order_items oi JOIN products p ON p.id=oi.product_id
                     WHERE oi.order_id=?""", (oid,))
    return render_template("admin_order.html", o=o, items=items, next_status=STATUS_NEXT.get(o["status"], []))


@app.post("/admin/orders/<int:oid>/status")
@admin_required
def admin_order_status(oid):
    new = request.form.get("status", "")
    if new not in ORDER_STATUS:
        abort(400)
    db = get_db()
    try:
        db.execute("UPDATE orders SET status=?, updated_at=datetime('now') WHERE id=?", (new, oid))
        db.commit()
        flash(f"حالة الطلب بقت «{ORDER_STATUS[new]}».", "ok")
    except sqlite3.IntegrityError as e:
        db.rollback()
        msg = str(e)
        if "HOLD_EXPIRED" in msg:
            flash("مدة حجز المخزون للطلب ده انتهت، فمش ينفع يتأكد. سجّل الطلب من جديد لو العميل لسه عايزه.", "warn")
        elif "BAD_TRANSITION" in msg:
            flash("التغيير ده مش مسموح من الحالة الحالية للطلب.", "warn")
        elif "EMPTY_ORDER" in msg:
            flash("الطلب مفيهوش أصناف، مش ينفع يتأكد.", "warn")
        else:
            flash("قاعدة البيانات رفضت التغيير: " + msg, "warn")
    return redirect(url_for("admin_order", oid=oid))


@app.get("/admin/orders/<int:oid>/label")
@admin_required
def admin_label(oid):
    o = query("SELECT * FROM orders WHERE id=?", (oid,), one=True)
    if not o:
        abort(404)
    items = query("SELECT * FROM order_items WHERE order_id=?", (oid,))
    return render_template("label.html", o=o, items=items)


@app.get("/admin/products")
@admin_required
def admin_products():
    rows = query("""SELECT p.*, c.name_ar AS cat_name,
                    (SELECT COUNT(*) FROM product_images WHERE product_id=p.id) AS img_count
                    FROM products p JOIN categories c ON c.id=p.category_id
                    ORDER BY p.active DESC, p.stock ASC, p.id""")
    return render_template("admin_products.html", rows=rows, cats=categories())


def parse_specs(text):
    out = {}
    for line in (text or "").splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            if k.strip() and v.strip():
                out[k.strip()] = v.strip()
    return out


@app.get("/admin/products/new")
@admin_required
def admin_product_new():
    return render_template("admin_product_form.html", p=None, cats=categories(), specs_text="", images=[])


@app.get("/admin/products/<int:pid>")
@admin_required
def admin_product_edit(pid):
    p = query("SELECT * FROM products WHERE id=?", (pid,), one=True)
    if not p:
        abort(404)
    specs = json.loads(p["specs_json"] or "{}")
    specs_text = "\n".join(f"{k}: {v}" for k, v in specs.items())
    images = query("SELECT * FROM product_images WHERE product_id=? ORDER BY position", (pid,))
    return render_template("admin_product_form.html", p=p, cats=categories(), specs_text=specs_text, images=images)


@app.post("/admin/products/save")
@admin_required
def admin_product_save():
    if g.get("demo"):
        # صور المنتجات بتتكتب في مجلد الريبو نفسه، فمقفولة في التجربة.
        flash("حفظ المنتجات بالصور مقفول في النسخة التجريبية.", "warn")
        return redirect(url_for("admin_products"))
    f = request.form
    pid = f.get("id", type=int)
    name = (f.get("name_ar") or "").strip()
    slug = re.sub(r"[^a-z0-9-]+", "-", (f.get("slug") or "").strip().lower()).strip("-")
    cat = f.get("category_id", type=int)
    price = f.get("price", type=float)
    old = f.get("old_price", type=float)
    stock = f.get("stock", type=int)
    summary = (f.get("summary_ar") or "").strip()
    specs = parse_specs(f.get("specs"))
    active = 1 if f.get("active") else 0
    featured = 1 if f.get("featured") else 0
    if not name or not slug or not cat or price is None or stock is None:
        flash("الاسم والرابط والقسم والسعر والمخزون مطلوبين.", "warn")
        return redirect(request.referrer or url_for("admin_products"))
    price_c = int(round(price * 100))
    old_c = int(round(old * 100)) if old else None
    db = get_db()
    try:
        if pid:
            db.execute("""UPDATE products SET name_ar=?, slug=?, category_id=?, price_cents=?, old_price_cents=?,
                          summary_ar=?, specs_json=?, stock=?, active=?, featured=? WHERE id=?""",
                       (name, slug, cat, price_c, old_c, summary, json.dumps(specs, ensure_ascii=False),
                        stock, active, featured, pid))
        else:
            cur = db.execute("""INSERT INTO products(name_ar,slug,category_id,price_cents,old_price_cents,summary_ar,
                                specs_json,stock,active,featured) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                             (name, slug, cat, price_c, old_c, summary, json.dumps(specs, ensure_ascii=False),
                              stock, active, featured))
            pid = cur.lastrowid
        db.commit()
        flash("تم الحفظ.", "ok")
    except sqlite3.IntegrityError as e:
        db.rollback()
        msg = str(e)
        if "products.slug" in msg:
            flash("الرابط (slug) مستخدم لمنتج تاني.", "warn")
        elif "CHECK" in msg:
            flash("قاعدة البيانات رفضت القيم: السعر لازم يكون أكبر من صفر، والمخزون مش بالسالب.", "warn")
        else:
            flash("مش قادرين نحفظ: " + msg, "warn")
        return redirect(request.referrer or url_for("admin_products"))
    return redirect(url_for("admin_product_edit", pid=pid))


def sniff_ext(data):
    for ext, magic in UPLOAD_TYPES.items():
        if data.startswith(magic):
            if ext == "webp" and data[8:12] != b"WEBP":
                continue
            return ext
    return None


@app.post("/admin/products/<int:pid>/images")
@admin_required
def admin_image_upload(pid):
    p = query("SELECT * FROM products WHERE id=?", (pid,), one=True)
    if not p:
        abort(404)
    f = request.files.get("image")
    if not f or not f.filename:
        flash("اختار صورة الأول.", "warn")
        return redirect(url_for("admin_product_edit", pid=pid))
    data = f.read()
    if len(data) > 3 * 1024 * 1024:
        flash("الصورة كبيرة: الحد 3 ميجا.", "warn")
        return redirect(url_for("admin_product_edit", pid=pid))
    ext = sniff_ext(data)
    if not ext:
        flash("نوع الصورة مش مدعوم. المسموح: PNG أو JPG أو WEBP.", "warn")
        return redirect(url_for("admin_product_edit", pid=pid))
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    fname = secrets.token_hex(12) + "." + ext
    with open(os.path.join(UPLOAD_DIR, fname), "wb") as out:
        out.write(data)
    db = get_db()
    nxt = db.execute("SELECT COALESCE(MAX(position),-1)+1 FROM product_images WHERE product_id=?", (pid,)).fetchone()[0]
    db.execute("INSERT INTO product_images(product_id,path,alt_ar,position) VALUES (?,?,?,?)",
               (pid, "/static/uploads/" + fname, f"{p['name_ar']} — صورة {nxt + 1}", nxt))
    db.commit()
    flash("الصورة اتضافت.", "ok")
    return redirect(url_for("admin_product_edit", pid=pid))


@app.post("/admin/products/<int:pid>/images/<int:iid>/delete")
@admin_required
def admin_image_delete(pid, iid):
    db = get_db()
    row = db.execute("SELECT * FROM product_images WHERE id=? AND product_id=?", (iid, pid)).fetchone()
    if row:
        db.execute("DELETE FROM product_images WHERE id=?", (iid,))
        db.commit()
        path = os.path.join(BASE, row["path"].lstrip("/"))
        if row["path"].startswith("/static/uploads/") and os.path.exists(path):
            os.remove(path)
        flash("الصورة اتشالت.", "ok")
    return redirect(url_for("admin_product_edit", pid=pid))


@app.post("/admin/products/<int:pid>/stock")
@admin_required
def admin_stock(pid):
    delta = request.form.get("delta", type=int)
    absolute = request.form.get("stock", type=int)
    db = get_db()
    try:
        if delta is not None:
            db.execute("UPDATE products SET stock = stock + ? WHERE id=?", (delta, pid))
        elif absolute is not None:
            db.execute("UPDATE products SET stock = ? WHERE id=?", (absolute, pid))
        db.commit()
        flash("تم تحديث المخزون.", "ok")
    except sqlite3.IntegrityError:
        db.rollback()
        flash("المخزون مش ينفع يكون بالسالب.", "warn")
    return redirect(request.referrer or url_for("admin_products"))


@app.post("/admin/products/<int:pid>/toggle")
@admin_required
def admin_toggle(pid):
    db = get_db()
    db.execute("UPDATE products SET active = 1 - active WHERE id=?", (pid,))
    db.commit()
    flash("تم تغيير حالة العرض.", "ok")
    return redirect(request.referrer or url_for("admin_products"))


@app.get("/favicon.ico")
def favicon():
    return ("", 204)


@app.errorhandler(404)
def not_found(e):
    return render_template("404.html"), 404


@app.errorhandler(400)
def bad_request(e):
    return render_template("400.html", reason=getattr(e, "description", "")), 400


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)


import urllib.request
ORDERS_API_URL = os.environ.get("ORDERS_API_URL", "https://orders-api.asmaasakr1786.workers.dev/v1/orders")
ORDERS_SITE_KEY = os.environ.get("ORDERS_SITE_KEY", "")
ORDERS_BOARD_URL = os.environ.get("ORDERS_BOARD_URL", "https://orders-api.asmaasakr1786.workers.dev/admin?site=wasla")

_original_record_order = record_order


def push_order_to_service(code, name, phone, gov, address, notes, rows):
    if not ORDERS_SITE_KEY:
        return
    rate = query("SELECT cost_cents FROM shipping_rates WHERE governorate=?", (gov,), one=True)
    shipping = rate["cost_cents"] if rate else 0
    items_total = sum(r["price_cents"] * r["qty"] for r in rows)
    payload = {
        "site_key": ORDERS_SITE_KEY,
        "customer": {"name": name, "phone": phone, "address": address + "، " + gov, "notes": notes},
        "items": [{"id": str(r["product_id"]), "name": r["name_ar"], "qty": r["qty"],
                   "price": r["price_cents"]} for r in rows],
        "subtotal": items_total, "shipping": shipping, "total": items_total + shipping,
        "currency": "EGP", "meta": {"order_code": code, "governorate": gov},
        "source": "wasla-checkout",
    }
    req = urllib.request.Request(ORDERS_API_URL, data=json.dumps(payload).encode("utf-8"),
                                 headers={"content-type": "application/json",
                                          "user-agent": "wasla-store/1.0 (+https://wasla-store-weld.vercel.app)"},
                                 method="POST")
    with urllib.request.urlopen(req, timeout=4) as resp:
        resp.read()


def record_order(code, name, phone, gov, address, notes, rows):
    _original_record_order(code, name, phone, gov, address, notes, rows)
    try:
        push_order_to_service(code, name, phone, gov, address, notes, rows)
    except Exception:
        pass
