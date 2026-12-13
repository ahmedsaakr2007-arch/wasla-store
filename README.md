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

## Licence

MIT, in [LICENSE](LICENSE).
