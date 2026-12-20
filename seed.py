# -*- coding: utf-8 -*-
"""بيانات العرض بس: يبني قاعدة البيانات من schema.sql ويزرع المنتجات والمحافظات.
فيه حساب إدارة واحد للتجربة بس، وباسورده مكتوب على صفحة الدخول عشان الزائر يجرب.
لحساب إدارة حقيقي استخدم: python3 manage.py create-admin"""
import os, sqlite3, json
from werkzeug.security import generate_password_hash
from seeddata import CATEGORIES, SHIPPING, PRODUCTS
from make_images import make

DEMO_ADMIN = "demo"
DEMO_ADMIN_PASSWORD = "demo1234"

DB = os.environ.get("STORE_DB") or os.path.join(os.path.dirname(__file__), "instance", "store.db")

def build():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    if os.path.exists(DB):
        os.remove(DB)
    # Build into a side file and swap it in at the end: if seeding fails, no
    # half-built database is left for the next request to find.
    tmp = DB + ".building"
    if os.path.exists(tmp):
        os.remove(tmp)
    con = sqlite3.connect(tmp)
    con.executescript(open(os.path.join(os.path.dirname(__file__), "schema.sql"), encoding="utf-8").read())
    con.executemany("INSERT INTO categories(slug,name_ar,position) VALUES (?,?,?)", CATEGORIES)
    con.executemany("INSERT INTO shipping_rates(governorate,cost_cents) VALUES (?,?)", SHIPPING)
    cats = {r[1]: r[0] for r in con.execute("SELECT id, slug FROM categories")}
    for p in PRODUCTS:
        cur = con.execute(
            "INSERT INTO products(slug,name_ar,category_id,price_cents,old_price_cents,summary_ar,specs_json,stock,featured)"
            " VALUES (?,?,?,?,?,?,?,?,?)",
            (p["slug"], p["name"], cats[p["cat"]], p["price"], p["old"], p["summary"],
             json.dumps(p["specs"], ensure_ascii=False), p["stock"], p["featured"]))
        pid = cur.lastrowid
        for i, path in enumerate(make(p["slug"], p["kind"])):
            con.execute("INSERT INTO product_images(product_id,path,alt_ar,position) VALUES (?,?,?,?)",
                        (pid, path, f'{p["name"]} — صورة {i+1}', i))
    # حساب إدارة للتجربة: الباسورد مكتوب على صفحة الدخول، والبيانات كلها وهمية
    # وقاعدة البيانات throwaway، فمفيش خطر حقيقي. أي حساب إدارة حقيقي بيتعمل بأمر
    #   python3 manage.py create-admin
    con.execute("INSERT INTO admin_users(username,password_hash) VALUES (?,?)",
                (DEMO_ADMIN, generate_password_hash(DEMO_ADMIN_PASSWORD)))
    con.commit()
    con.close()
    os.replace(tmp, DB)
    con = sqlite3.connect(DB)
    print("products", con.execute("SELECT COUNT(*) FROM products").fetchone()[0],
          "| images", con.execute("SELECT COUNT(*) FROM product_images").fetchone()[0],
          "| govs", con.execute("SELECT COUNT(*) FROM shipping_rates").fetchone()[0])
    con.close()

if __name__ == "__main__":
    build()
