#!/bin/sh
# يشغّل كل الاختبارات على قاعدة نظيفة. الاستخدام: sh run_tests.sh
set -e
cd "$(dirname "$0")"
export STORE_SECRET="${STORE_SECRET:-$(python3 -c 'import secrets;print(secrets.token_hex(32))')}"
export ADMIN_USERNAME=tester ADMIN_PASSWORD='TestAdmin#2026x'
export ORDER_HOLD_MINUTES="${ORDER_HOLD_MINUTES:-1440}"
export ORDERS_SITE_KEY="${ORDERS_SITE_KEY:-wt_ccb12811877a6c5def2c62786a6e4cf5}"
python3 manage.py reset --yes >/dev/null
python3 manage.py demo-seed >/dev/null
ADMINS=$(python3 -c "import sqlite3;print(sqlite3.connect('instance/store.db').execute(\"select group_concat(username) from admin_users\").fetchone()[0] or '')")
if [ "$ADMINS" = "demo" ]; then echo "PASS قاعدة العرض فيها حساب العرض بس (demo)، ومفيش حساب إدارة حقيقي"; else echo "FAIL قاعدة العرض فيها حسابات إدارة غير حساب العرض: $ADMINS"; exit 1; fi
python3 manage.py create-admin --username "$ADMIN_USERNAME" --password "$ADMIN_PASSWORD" >/dev/null
python3 -m flask --app app run --port 5000 >/tmp/store-test.log 2>&1 &
SRV=$!
trap 'kill $SRV 2>/dev/null || true' EXIT
sleep 3
STRAY=$(ls *.html 2>/dev/null | wc -l | tr -d ' ')
if [ "$STRAY" = "0" ]; then echo "PASS مفيش قوالب مسربة بره templates/"; else echo "FAIL فيه ملفات HTML بره templates/: $(ls *.html)"; exit 1; fi
python3 test_e2e.py
python3 test_admin.py
python3 test_security.py
python3 test_design.py
# سيرفر تاني بوسيط موثوق، للتحقق من حدود X-Forwarded-For
STORE_URL=http://127.0.0.1:5001 TRUST_PROXY=1 python3 -m flask --app app run --port 5001 >/tmp/store-proxy.log 2>&1 &
SRV2=$!
trap 'kill $SRV $SRV2 2>/dev/null || true' EXIT
sleep 3
python3 test_proxy.py
# سيرفر بوضع المعاينة العامة
STORE_URL=http://127.0.0.1:5002 STORE_PREVIEW=1 python3 -m flask --app app run --port 5002 >/tmp/store-preview.log 2>&1 &
SRV3=$!
trap 'kill $SRV $SRV2 $SRV3 2>/dev/null || true' EXIT
sleep 3
python3 test_preview.py
python3 test_demo_door.py
