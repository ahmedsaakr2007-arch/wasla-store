# -*- coding: utf-8 -*-
"""باب التجربة: نسخة مؤقتة من المتجر لكل زائر.

مفيش أي قراءة أو كتابة على قاعدة المتجر الحقيقية. أول زائر بيبني نسخة «قالب»
من seed.py (منتجات وأسعار ومحافظات وطلبات تجريبية)، وكل زائر بعد كده بياخد
نسخة جديدة منها. أي حاجة يعملها جوه — يغيّر حالة طلب، يضيف للسلة، يعمل طلب —
بتحصل في نسخته لوحده، والنسخة بتتمسح لما يقفل التجربة أو لما تنتهي مدتها.
"""
import os
import secrets
import shutil
import threading
import time

import seed

DIR = os.environ.get("STORE_DEMO_DIR") or "/tmp/wasla-demo"
LIFETIME = int(os.environ.get("STORE_DEMO_MINUTES", "120")) * 60
MAX_LIVE = int(os.environ.get("STORE_DEMO_MAX", "40"))
MAX_STARTS = int(os.environ.get("STORE_DEMO_STARTS", "10"))
START_WINDOW = 3600

_lock = threading.Lock()
_live = {}      # token -> (path, created_at)
_starts = {}    # client address -> [start times]
_template = {}  # "path" -> the seeded template database


def _sweep(now):
    for token, (path, created) in list(_live.items()):
        if now - created > LIFETIME:
            _live.pop(token, None)
            try:
                os.remove(path)
            except OSError:
                pass
    try:
        for name in os.listdir(DIR):
            full = os.path.join(DIR, name)
            try:
                if os.path.isfile(full) and name.startswith("demo-") and now - os.path.getmtime(full) > LIFETIME + 600:
                    os.remove(full)
            except OSError:
                pass
    except OSError:
        pass


def _allowed(addr, now):
    with _lock:
        hits = [t for t in _starts.get(addr, ()) if now - t < START_WINDOW]
        if len(hits) >= MAX_STARTS:
            _starts[addr] = hits
            return False
        hits.append(now)
        _starts[addr] = hits
        if len(_starts) > 500:
            for key in [k for k, v in _starts.items() if not v or now - v[-1] > START_WINDOW]:
                _starts.pop(key, None)
        return True


def _template_path():
    with _lock:
        existing = _template.get("path")
        if existing and os.path.exists(existing):
            return existing
        os.makedirs(DIR, exist_ok=True)
        path = os.path.join(DIR, "template.db")
        previous = seed.DB
        seed.DB = path
        try:
            seed.build()
        finally:
            seed.DB = previous
        _template["path"] = path
        return path


def start(addr):
    """نسخة جديدة للزائر، أو None لو الباب على آخره."""
    now = time.time()
    with _lock:
        _sweep(now)
        if len(_live) >= MAX_LIVE:
            return None
    if not _allowed(addr, now):
        return None
    template = _template_path()
    token = secrets.token_urlsafe(18)
    path = os.path.join(DIR, "demo-%s.db" % token)
    shutil.copyfile(template, path)
    with _lock:
        _live[token] = (path, now)
    return token


def path(token):
    with _lock:
        entry = _live.get(token)
    if not entry:
        return None
    file_path, created = entry
    if time.time() - created > LIFETIME or not os.path.exists(file_path):
        return None
    return file_path


def stop(token):
    with _lock:
        entry = _live.pop(token, None)
    if entry:
        try:
            os.remove(entry[0])
        except OSError:
            pass


def count():
    with _lock:
        return len(_live)
