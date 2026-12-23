# -*- coding: utf-8 -*-
"""نقطة الدخول على Vercel: التطبيق بيشتغل كدالة، والقرص للقراءة فقط.

قاعدة العرض بتتنسخ من seed.db اللي جوه الريبو إلى /tmp عند أول تشغيل، وبعد كده
كل الطلبات على نفس النسخة. مفيش كتابة على الريبو، ومفيش حساب إدارة في seed.db.
"""
import os, shutil, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

os.environ.setdefault("STORE_DB", "/tmp/wasla-store.db")

_db = os.environ["STORE_DB"]
if not os.path.exists(_db):
    shutil.copyfile(os.path.join(ROOT, "seed.db"), _db)

from app import app  # noqa: E402  (Vercel يلتقط المتغير app)
