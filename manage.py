# -*- coding: utf-8 -*-
"""أوامر التشغيل: تجهيز قاعدة الإنتاج، إنشاء حساب الإدارة، وإرجاع الحجوزات المنتهية.

  python3 manage.py init            # ينشئ قاعدة فاضية بالمخطط بس (الإنتاج)
  python3 manage.py demo-seed       # يزرع بيانات العرض (منتجات ومحافظات) — للعرض فقط
  python3 manage.py create-admin    # ينشئ حساب إدارة (اسم من الأمر، والباسورد من غير ما يظهر)
  python3 manage.py expire          # يرجّع حجوزات الطلبات اللي عدّى ميعادها (شغّله من cron)
  python3 manage.py reset --yes     # يمسح القاعدة ويعيد بناءها (تطوير فقط)
"""
import argparse, getpass, os, sqlite3, sys

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "instance", "store.db")
SCHEMA = os.path.join(BASE, "schema.sql")


def connect():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def init(force=False):
    if os.path.exists(DB) and not force:
        print("القاعدة موجودة بالفعل. لو عايز تعيد بناءها استخدم reset --yes.")
        return 1
    con = connect()
    con.executescript(open(SCHEMA, encoding="utf-8").read())
    con.commit()
    print("المخطط اتعمل في", DB)
    con.close()
    return 0


def demo_seed():
    from seed import build
    build()
    return 0


def create_admin(username=None, password=None):
    from werkzeug.security import generate_password_hash
    username = username or input("اسم المستخدم: ").strip()
    if not username:
        print("اسم المستخدم مطلوب.")
        return 1
    if not password:
        password = getpass.getpass("كلمة المرور (12 حرف على الأقل): ")
        if password != getpass.getpass("تأكيد كلمة المرور: "):
            print("كلمتا المرور مش متطابقتين.")
            return 1
    if len(password) < 12:
        print("كلمة المرور قصيرة: 12 حرف على الأقل.")
        return 1
    con = connect()
    try:
        con.execute("INSERT INTO admin_users(username,password_hash) VALUES (?,?)",
                    (username, generate_password_hash(password)))
        con.commit()
    except sqlite3.IntegrityError:
        print("اسم المستخدم موجود بالفعل.")
        return 1
    finally:
        con.close()
    print("حساب الإدارة اتعمل:", username)
    return 0


def expire():
    con = connect()
    ids = [r["id"] for r in con.execute(
        "SELECT id FROM orders WHERE status='pending' AND expires_at IS NOT NULL AND expires_at <= datetime('now')")]
    done = 0
    for oid in ids:
        try:
            done += con.execute("UPDATE orders SET status='expired' WHERE id=? AND status='pending'", (oid,)).rowcount
        except sqlite3.IntegrityError:
            pass
    con.commit()
    con.close()
    print(f"طلبات انتهى حجزها: {done}")
    return 0


def reset(yes=False):
    if not yes:
        print("ده بيمسح كل البيانات. أضف --yes لو متأكد.")
        return 1
    if os.path.exists(DB):
        os.remove(DB)
    return init(force=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="أوامر متجر وصلة")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    sub.add_parser("demo-seed")
    ca = sub.add_parser("create-admin")
    ca.add_argument("--username", default=os.environ.get("ADMIN_USERNAME"))
    ca.add_argument("--password", default=os.environ.get("ADMIN_PASSWORD"))
    sub.add_parser("expire")
    rs = sub.add_parser("reset")
    rs.add_argument("--yes", action="store_true")
    a = ap.parse_args()
    sys.exit({"init": lambda: init(), "demo-seed": demo_seed,
              "create-admin": lambda: create_admin(a.username, a.password),
              "expire": expire, "reset": lambda: reset(a.yes)}[a.cmd]())
