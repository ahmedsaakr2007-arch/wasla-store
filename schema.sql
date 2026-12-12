-- وصلة | متجر إكسسوارات الموبايل — مخطط قاعدة البيانات (نسخة الإنتاج)
-- كل القواعد المهمة مفروضة هنا: المخزون كحجز مؤقت، الإجماليات، حالات الطلب، الشحن، القفل عند الدفع.
PRAGMA foreign_keys = ON;

CREATE TABLE categories (
  id        INTEGER PRIMARY KEY,
  slug      TEXT NOT NULL UNIQUE,
  name_ar   TEXT NOT NULL,
  position  INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE products (
  id              INTEGER PRIMARY KEY,
  slug            TEXT NOT NULL UNIQUE,
  name_ar         TEXT NOT NULL,
  category_id     INTEGER NOT NULL REFERENCES categories(id),
  price_cents     INTEGER NOT NULL CHECK (price_cents > 0),
  old_price_cents INTEGER CHECK (old_price_cents IS NULL OR old_price_cents > price_cents),
  summary_ar      TEXT NOT NULL,
  specs_json      TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(specs_json)),
  stock           INTEGER NOT NULL CHECK (stock >= 0),
  active          INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0,1)),
  featured        INTEGER NOT NULL DEFAULT 0 CHECK (featured IN (0,1)),
  created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE product_images (
  id         INTEGER PRIMARY KEY,
  product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
  path       TEXT NOT NULL,
  alt_ar     TEXT NOT NULL,
  position   INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE shipping_rates (
  governorate TEXT PRIMARY KEY,
  cost_cents  INTEGER NOT NULL CHECK (cost_cents >= 0)
);

CREATE TABLE orders (
  id               INTEGER PRIMARY KEY,
  code             TEXT NOT NULL UNIQUE,
  customer_name    TEXT NOT NULL CHECK (length(trim(customer_name)) BETWEEN 3 AND 60),
  phone            TEXT NOT NULL CHECK (phone GLOB '01[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]'),
  governorate      TEXT NOT NULL REFERENCES shipping_rates(governorate),
  address          TEXT NOT NULL CHECK (length(trim(address)) >= 8),
  notes            TEXT NOT NULL DEFAULT '',
  status           TEXT NOT NULL DEFAULT 'pending'
                     CHECK (status IN ('pending','confirmed','shipped','delivered','cancelled','expired')),
  -- حجز المخزون: held وقت الطلب، committed بعد تأكيد الإدارة (من غير خصم تاني)، released بعد الإلغاء/الانتهاء.
  stock_state      TEXT NOT NULL DEFAULT 'held' CHECK (stock_state IN ('held','committed','released')),
  items_total_cents INTEGER NOT NULL DEFAULT 0 CHECK (items_total_cents >= 0),
  shipping_cents    INTEGER NOT NULL DEFAULT 0 CHECK (shipping_cents >= 0),
  total_cents       INTEGER NOT NULL DEFAULT 0 CHECK (total_cents >= 0),
  expires_at        TEXT,   -- آخر ميعاد لحجز المخزون، بيحدده المتجر من ORDER_HOLD_MINUTES
  is_preview        INTEGER NOT NULL DEFAULT 0 CHECK (is_preview IN (0,1)),  -- طلب من وضع المعاينة العامة
  created_at        TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at        TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE order_items (
  id               INTEGER PRIMARY KEY,
  order_id         INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
  product_id       INTEGER NOT NULL REFERENCES products(id),
  name_snapshot    TEXT NOT NULL,
  unit_price_cents INTEGER NOT NULL CHECK (unit_price_cents > 0),
  qty              INTEGER NOT NULL CHECK (qty > 0 AND qty <= 20),
  UNIQUE (order_id, product_id)
);

CREATE TABLE admin_users (
  id            INTEGER PRIMARY KEY,
  username      TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE carts (
  id         INTEGER PRIMARY KEY,
  token      TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE cart_items (
  cart_id    INTEGER NOT NULL REFERENCES carts(id) ON DELETE CASCADE,
  product_id INTEGER NOT NULL REFERENCES products(id),
  qty        INTEGER NOT NULL CHECK (qty > 0 AND qty <= 20),
  PRIMARY KEY (cart_id, product_id)
);

-- مفتاح دفع لمرة واحدة: بيمنع إرسال نفس السلة مرتين
CREATE TABLE checkout_keys (
  token      TEXT PRIMARY KEY,
  cart_id    INTEGER NOT NULL REFERENCES carts(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  used_at    TEXT
);

-- محاولات دخول الإدارة (لتحديد المعدل)
CREATE TABLE login_attempts (
  id       INTEGER PRIMARY KEY,
  ip       TEXT NOT NULL,
  username TEXT NOT NULL DEFAULT '',
  ok       INTEGER NOT NULL CHECK (ok IN (0,1)),
  ts       TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX login_attempts_ip_ts ON login_attempts(ip, ts);
CREATE INDEX login_attempts_user_ts ON login_attempts(username, ts);

-- محاولات فتح تفاصيل طلب بكود + رقم (لتحديد المعدل)
CREATE TABLE order_unlock_attempts (
  id   INTEGER PRIMARY KEY,
  ip   TEXT NOT NULL,
  code TEXT NOT NULL,
  ok   INTEGER NOT NULL CHECK (ok IN (0,1)),
  ts   TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX order_unlock_ip_ts ON order_unlock_attempts(ip, ts);

-- 1) سعر الشحن من جدول المحافظات، وميعاد انتهاء الحجز من إعداد المتجر
CREATE TRIGGER orders_shipping_on_insert AFTER INSERT ON orders
BEGIN
  UPDATE orders
     SET shipping_cents = (SELECT cost_cents FROM shipping_rates WHERE governorate = NEW.governorate),
         total_cents    = items_total_cents + (SELECT cost_cents FROM shipping_rates WHERE governorate = NEW.governorate)
   WHERE id = NEW.id;
END;

-- 2) الحجز: الكمية بتتخصم مرة واحدة عند إدخال الصنف، والطلب بيترفض لو مش موجودة
CREATE TRIGGER order_items_stock_before_insert BEFORE INSERT ON order_items
BEGIN
  SELECT RAISE(ABORT, 'OUT_OF_STOCK')
   WHERE (SELECT stock FROM products WHERE id = NEW.product_id) < NEW.qty;
  UPDATE products SET stock = stock - NEW.qty WHERE id = NEW.product_id;
END;

-- 3) الأصناف مقفولة بعد خروج الطلب من الانتظار
CREATE TRIGGER order_items_locked BEFORE INSERT ON order_items
WHEN (SELECT status FROM orders WHERE id = NEW.order_id) <> 'pending'
BEGIN
  SELECT RAISE(ABORT, 'ORDER_LOCKED');
END;

CREATE TRIGGER order_items_locked_update BEFORE UPDATE ON order_items
WHEN (SELECT status FROM orders WHERE id = OLD.order_id) <> 'pending'
BEGIN
  SELECT RAISE(ABORT, 'ORDER_LOCKED');
END;

CREATE TRIGGER order_items_locked_delete BEFORE DELETE ON order_items
WHEN (SELECT status FROM orders WHERE id = OLD.order_id) <> 'pending'
BEGIN
  SELECT RAISE(ABORT, 'ORDER_LOCKED');
END;

-- 4) الإجمالي بيتحسب من الأصناف + الشحن، وأي رقم جاي من النموذج بيتجاهل
CREATE TRIGGER order_items_totals_insert AFTER INSERT ON order_items
BEGIN
  UPDATE orders SET
    items_total_cents = (SELECT COALESCE(SUM(unit_price_cents * qty),0) FROM order_items WHERE order_id = NEW.order_id),
    total_cents       = (SELECT COALESCE(SUM(unit_price_cents * qty),0) FROM order_items WHERE order_id = NEW.order_id) + shipping_cents,
    updated_at        = datetime('now')
  WHERE id = NEW.order_id;
END;

CREATE TRIGGER order_items_totals_delete AFTER DELETE ON order_items
BEGIN
  UPDATE orders SET
    items_total_cents = (SELECT COALESCE(SUM(unit_price_cents * qty),0) FROM order_items WHERE order_id = OLD.order_id),
    total_cents       = (SELECT COALESCE(SUM(unit_price_cents * qty),0) FROM order_items WHERE order_id = OLD.order_id) + shipping_cents,
    updated_at        = datetime('now')
  WHERE id = OLD.order_id;
END;

-- 5) مسار الحالات: الانتهاء من pending بس، والتسليم نهاية
CREATE TRIGGER orders_status_path BEFORE UPDATE OF status ON orders
WHEN NEW.status <> OLD.status
  AND NOT ( (OLD.status = 'pending'   AND NEW.status IN ('confirmed','cancelled','expired'))
         OR (OLD.status = 'confirmed' AND NEW.status IN ('shipped','cancelled'))
         OR (OLD.status = 'shipped'   AND NEW.status IN ('delivered','cancelled')) )
BEGIN
  SELECT RAISE(ABORT, 'BAD_TRANSITION');
END;

-- 6) مفيش تأكيد لطلب فاضي
CREATE TRIGGER orders_require_items BEFORE UPDATE OF status ON orders
WHEN NEW.status IN ('confirmed','shipped','delivered')
  AND (SELECT COUNT(*) FROM order_items WHERE order_id = NEW.id) = 0
BEGIN
  SELECT RAISE(ABORT, 'EMPTY_ORDER');
END;

-- 6ب) ممنوع تأكيد طلب حجزه انتهى، حتى لو الشاشة كانت مفتوحة قبل الميعاد
CREATE TRIGGER orders_confirm_before_expiry BEFORE UPDATE OF status ON orders
WHEN NEW.status = 'confirmed' AND OLD.status = 'pending'
     AND OLD.expires_at IS NOT NULL AND OLD.expires_at <= datetime('now')
BEGIN
  SELECT RAISE(ABORT, 'HOLD_EXPIRED');
END;

-- 7) تأكيد الإدارة بيحوّل الحجز لبيع من غير خصم تاني
CREATE TRIGGER orders_confirm_commits AFTER UPDATE OF status ON orders
WHEN NEW.status = 'confirmed' AND OLD.status = 'pending' AND OLD.stock_state = 'held'
BEGIN
  UPDATE orders SET stock_state = 'committed', updated_at = datetime('now') WHERE id = NEW.id;
END;

-- 8) الإلغاء أو الانتهاء بيرجّع الحجز للمخزون مرة واحدة بس
CREATE TRIGGER orders_release_hold AFTER UPDATE OF status ON orders
WHEN NEW.status IN ('cancelled','expired') AND OLD.status NOT IN ('cancelled','expired')
     AND OLD.stock_state IN ('held','committed')
BEGIN
  UPDATE products SET stock = stock + (
      SELECT COALESCE(SUM(qty),0) FROM order_items WHERE order_id = NEW.id AND product_id = products.id)
   WHERE id IN (SELECT product_id FROM order_items WHERE order_id = NEW.id);
  UPDATE orders SET stock_state = 'released', updated_at = datetime('now') WHERE id = NEW.id;
END;

-- 9) المنتج المستخدم مبيتحذفش
CREATE TRIGGER products_no_delete_when_used BEFORE DELETE ON products
WHEN EXISTS (SELECT 1 FROM order_items WHERE product_id = OLD.id)
BEGIN
  SELECT RAISE(ABORT, 'PRODUCT_IN_USE');
END;
