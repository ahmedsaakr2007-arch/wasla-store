# -*- coding: utf-8 -*-
import os
from playwright.sync_api import sync_playwright
OUT="/downloads/store-shots"; BASE="http://127.0.0.1:5000"
os.makedirs(OUT, exist_ok=True)
bad=[]
def shot(pg,name,full=False):
    w=pg.evaluate("document.documentElement.scrollWidth"); iw=pg.evaluate("window.innerWidth")
    pg.screenshot(path=os.path.join(OUT,name+".png"), full_page=full)
    flag = w>iw
    if flag: bad.append((name,w))
    print(f"{name}: {'OVERFLOW '+str(w) if flag else 'ok'}")
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path="/opt/google/chrome/chrome",args=["--no-sandbox"])
    ctx=b.new_context(viewport={"width":390,"height":844},device_scale_factor=2,locale="ar-EG",timezone_id="Africa/Cairo")
    pg=ctx.new_page(); errs=[]
    pg.on("pageerror",lambda e:errs.append(str(e)))
    pg.on("console",lambda m: errs.append(m.text) if m.type=="error" else None)

    pg.goto(BASE+"/",wait_until="networkidle"); shot(pg,"01-home-top")
    pg.eval_on_selector("#products","el=>el.scrollIntoView({block:'start'})"); pg.wait_for_timeout(400)
    shot(pg,"02-home-catalog")
    pg.fill("#q","باور"); pg.wait_for_timeout(700); shot(pg,"03-instant-search")
    pg.fill("#q",""); pg.wait_for_timeout(200)
    pg.eval_on_selector(".filters","el=>el.scrollIntoView({block:'center'})"); pg.wait_for_timeout(300)
    shot(pg,"14-filters")

    pg.goto(BASE+"/p/buds-air",wait_until="networkidle"); shot(pg,"04-product",full=True)
    pg.select_option("select[name=qty]","2"); pg.click("form.add-form button[type=submit]")
    pg.wait_for_url("**/cart"); shot(pg,"05-cart",full=True)
    pg.click("text=كمّل الطلب"); pg.wait_for_url("**/checkout")
    pg.fill("input[name=name]","أحمد صقر"); pg.fill("input[name=phone]","01012345678")
    pg.select_option("#gov","القليوبية"); pg.fill("textarea[name=address]","12 شارع التحرير، الدور التاني، بنها")
    pg.fill("input[name=notes]","اتصل قبل الوصول"); pg.wait_for_timeout(300)
    shot(pg,"06-checkout",full=True)

    pg.goto(BASE+"/order/"+os.environ.get("ORDER_CODE","WS-YV8N98"),wait_until="networkidle"); shot(pg,"07-order-confirmation",full=True)
    pg.goto(BASE+"/policies",wait_until="networkidle"); shot(pg,"08-policies",full=True)
    pg.goto(BASE+"/p/does-not-exist",wait_until="networkidle"); shot(pg,"17-404")

    pg.goto(BASE+"/admin/login",wait_until="networkidle"); shot(pg,"09-admin-login")
    pg.fill("input[name=username]",os.environ.get("ADMIN_USERNAME","owner")); pg.fill("input[name=password]",os.environ.get("ADMIN_PASSWORD","StoreDemo#2026x"))
    pg.click("form[action$='/admin/login'] button[type=submit]")
    pg.wait_for_url(lambda u: u.rstrip("/").endswith("/admin"), timeout=10000)
    shot(pg,"10-admin-orders",full=True)
    pg.goto(BASE+"/admin/products",wait_until="networkidle"); shot(pg,"11-admin-products",full=True)
    pg.goto(BASE+"/admin",wait_until="networkidle")
    pg.click(".admin-item:first-child a.btn-mini"); pg.wait_for_url("**/admin/orders/**")
    shot(pg,"12-admin-order",full=True)
    oid=pg.url.rstrip("/").rsplit("/",1)[-1]
    pg.goto(f"{BASE}/admin/orders/{oid}/label",wait_until="networkidle"); shot(pg,"13-shipping-label",full=True)
    pg.goto(BASE+"/admin/products/1",wait_until="networkidle"); shot(pg,"15-admin-product-form",full=True)
    print("js errors:",errs or "none"); print("overflow:",bad or "none"); print("oid",oid)
    b.close()
