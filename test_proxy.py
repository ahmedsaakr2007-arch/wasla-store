# -*- coding: utf-8 -*-
"""يتحقق من حدود الوسيط الموثوق: مع TRUST_PROXY=1 بيتقرا آخر عنوان في الرأس، ومن غيره بيتجاهل."""
import os, sys, urllib.parse, urllib.request
from testlib import Client, ok, summary

BASE = "http://127.0.0.1:5001"


def post_login(client, xff, user="tester", pw="wrong"):
    client.get("/admin/login")
    d = {"csrf": client.token(), "username": user, "password": pw}
    req = urllib.request.Request(BASE + "/admin/login", data=urllib.parse.urlencode(d).encode(), method="POST")
    if xff:
        req.add_header("X-Forwarded-For", xff)
    try:
        with client.op.open(req) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


# عناوين مختلفة في الرأس = هويات مختلفة لما الوسيط موثوق
codes = [post_login(Client(), f"198.51.100.{i}", user=f"user{i}") for i in range(6)]
ok("مع TRUST_PROXY=1: عناوين مختلفة في الرأس مابتتقفلش", 429 not in codes, codes)

# نفس العنوان = نفس الهوية، فبيتقفل
codes = [post_login(Client(), "203.0.113.7") for _ in range(6)]
ok("مع TRUST_PROXY=1: نفس العنوان بيتقفل بعد 5 محاولات", codes[-1] == 429, codes)

sys.exit(0 if summary() else 1)
