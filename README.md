# وصلة — Wasla Store

متجر إكسسوارات موبايل عربي (RTL) مبني بـ Flask و SQLite: كتالوج، سلة، دفع عند الاستلام مع شحن حسب المحافظة، متابعة الطلب بكود ورقم، ولوحة إدارة للمنتجات والطلبات. المخزون محجوز بتريجرات في قاعدة البيانات، فمفيش طلب بيبيع أكتر من المتاح.

Arabic mobile-accessories store built with Flask and SQLite. Setup, design decisions and the test suite are described in NOTES.md (Arabic).

Quick start:

    pip install flask
    export STORE_SECRET=$(python3 -c "import secrets;print(secrets.token_hex(32))")
    python3 manage.py init
    python3 manage.py demo-seed
    python3 -m flask --app app run --port 5000
    sh run_tests.sh

The demo is not hosted yet, so there is no public link.

## Orders service

Checkout writes every order to a small shared orders service (Cloudflare Worker + D1), so an order survives the visitor closing the tab and shows on the shop's orders board. The site identifies itself with `ORDERS_SITE_KEY`, read from the environment; the production value lives in Vercel's environment settings and is not in this repository. With no key set the site behaves exactly as before and writes nothing.

The test suite exports its own key for the test site (`wasla-test`), which is meant to be public and is not a secret: it only routes test orders away from the real board. Do not silence or narrow the secret scanner for it.
