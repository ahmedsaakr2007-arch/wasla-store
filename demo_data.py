# -*- coding: utf-8 -*-
"""يزرع 3 طلبات تجريبية عبر مسار الشراء الحقيقي (مش كتابة مباشرة في القاعدة)."""
import os, re
from testlib import Client, one, place_order, ADMIN_USER, ADMIN_PASS


def main():
    a = Client(); a.login()
    c1, _, _ = place_order(Client(), "buds-air", 2, name="أحمد صقر", phone="01012345678",
                           gov="القليوبية", addr="وسط البلد، بنها")
    c2, _, _ = place_order(Client(), "powerbank-10000", 1, name="منى عبد الله", phone="01198765432",
                           gov="القاهرة", addr="مدينة نصر، القاهرة")
    c3, _, _ = place_order(Client(), "usbc-short-05m", 2, name="كريم فتحي", phone="01234567890",
                           gov="الإسكندرية", addr="العطارين، الإسكندرية")
    o2 = one("SELECT id FROM orders WHERE code=?", (c2,))["id"]
    o3 = one("SELECT id FROM orders WHERE code=?", (c3,))["id"]
    a.post(f"/admin/orders/{o2}/status", {"status": "confirmed"})
    a.post(f"/admin/orders/{o3}/status", {"status": "confirmed"})
    a.post(f"/admin/orders/{o3}/status", {"status": "shipped"})
    print("demo orders:", c1, c2, c3)


if __name__ == "__main__":
    main()
