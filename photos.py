# -*- coding: utf-8 -*-
"""صور المنتجات: صور فوتوغرافية من Pexels برخصة Pexels المجانية.

كل صورة اتقارنت بصريًا مع المنتج اللي هي معروضة عليه، واتقصّت مربع 1200×1200.
الاعتمادات كاملة (الرابط والمصور والرخصة) في CREDITS.md.
"""

# slug المنتج -> ملفات الصور بالترتيب
PHOTOS = {
    "fast-charger-33w": ["fast-charger-33w-1.jpg", "fast-charger-33w-2.jpg", "fast-charger-33w-3.jpg"],
    "mini-charger-20w": ["mini-charger-20w-1.jpg", "mini-charger-20w-2.jpg", "mini-charger-20w-3.jpg"],
    "usbc-braid-1m": ["usbc-braid-1m-1.jpg", "usbc-braid-1m-3.jpg"],
    "lightning-2m": ["lightning-2m-1.jpg", "lightning-2m-3.jpg"],
    "powerbank-10000": ["powerbank-10000-1.jpg", "powerbank-10000-2.jpg"],
    "powerbank-20000": ["powerbank-20000-1.jpg", "powerbank-20000-3.jpg"],
    "buds-air": ["buds-air-1.jpg", "buds-air-2.jpg", "buds-air-3.jpg"],
    "wired-earphones": ["wired-earphones-1.jpg", "wired-earphones-2.jpg", "wired-earphones-3.jpg"],
    "clear-case": ["clear-case-1.jpg"],
    "glass-9h": ["glass-9h-1.jpg"],
    "car-magnet": ["car-magnet-1.jpg", "car-magnet-2.jpg", "car-magnet-3.jpg"],
    "wireless-pad-15w": ["wireless-pad-15w-1.jpg", "wireless-pad-15w-2.jpg", "wireless-pad-15w-3.jpg"],
}

# صور مشتركة: الهيرو وبلاطات الأقسام (من نفس المجموعة المعتمدة)
HERO = "/static/img/photos/wireless-pad-15w-3.jpg"
CATEGORY_IMAGES = {
    "chargers": "/static/img/photos/fast-charger-33w-3.jpg",
    "cables": "/static/img/photos/usbc-braid-1m-1.jpg",
    "banks": "/static/img/photos/powerbank-10000-1.jpg",
    "audio": "/static/img/photos/buds-air-2.jpg",
    "protect": "/static/img/photos/clear-case-1.jpg",
    "car": "/static/img/photos/car-magnet-1.jpg",
}


def images_for(slug):
    """مسارات صور المنتج زي ما بتتخزن في product_images.path."""
    return ["/static/img/photos/" + name for name in PHOTOS.get(slug, [])]
