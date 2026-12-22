# -*- coding: utf-8 -*-
"""صور الواجهة: صور فوتوغرافية من Pexels برخصة Pexels المجانية.

الهيرو وبلاطات الأقسام وشريط الشحن صور منفصلة عن صور المنتجات، ومفيش صورة بتتكرر
في الصفحة الواحدة. الاعتمادات كاملة (الرابط والمصور والرخصة) في CREDITS.md.
"""

PHOTOS = {
    "fast-charger-33w": ["fast-charger-33w-1.jpg"],
    "mini-charger-20w": ["mini-charger-20w-1.jpg", "mini-charger-20w-2.jpg"],
    "usbc-braid-1m": ["usbc-braid-1m-3.jpg"],
    "lightning-2m": ["lightning-2m-1.jpg", "lightning-2m-3.jpg"],
    "powerbank-10000": ["powerbank-10000-1.jpg"],
    "powerbank-20000": ["powerbank-20000-3.jpg"],
    "buds-air": ["buds-air-1.jpg"],
    "wired-earphones": ["wired-earphones-1.jpg"],
    "clear-case": ["clear-case-1.jpg"],
    "usbc-short-05m": ["usbc-short-1.jpg"],
    "car-magnet": ["car-magnet-1.jpg"],
    "wireless-pad-15w": ["wireless-pad-15w-2.jpg", "wireless-pad-15w-1.jpg"],
}

HERO = "/static/img/photos/hero.jpg"
BAND = "/static/img/photos/band-ship.jpg"
CATEGORY_IMAGES = {
    "chargers": "/static/img/photos/cat-chargers.jpg",
    "cables": "/static/img/photos/cat-cables.jpg",
    "banks": "/static/img/photos/cat-banks.jpg",
    "audio": "/static/img/photos/cat-audio.jpg",
    "protect": "/static/img/photos/cat-protect.jpg",
    "car": "/static/img/photos/cat-car.jpg",
}


def images_for(slug):
    """مسارات صور المنتج زي ما بتتخزن في product_image.path."""
    return ["/static/img/photos/" + name for name in PHOTOS.get(slug, [])]
