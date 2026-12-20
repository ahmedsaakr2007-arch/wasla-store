# -*- coding: utf-8 -*-
"""يرسم صور المنتجات كـ SVG (رسوم توضيحية، لا صور فوتوغرافية)."""
import os, json

OUT = os.path.join(os.path.dirname(__file__), "static", "img")
os.makedirs(OUT, exist_ok=True)

PALETTES = {
    "charger": ("#1f2a5a", "#e8563f"), "cable": ("#16324a", "#f0a03c"),
    "bank": ("#2a2340", "#8f7ae5"), "audio": ("#122b26", "#4fc3a1"),
    "case": ("#3a2436", "#e07a9b"), "glass": ("#1b2530", "#9fc6e8"),
    "holder": ("#2b2b33", "#f2c14e"), "pad": ("#1d2b34", "#5ad0d6"),
}

def frame(w, h, bg1, bg2, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">'
            f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0" stop-color="{bg1}"/><stop offset="1" stop-color="{bg2}"/></linearGradient>'
            f'<radialGradient id="glow" cx="0.5" cy="0.35" r="0.6">'
            f'<stop offset="0" stop-color="#ffffff" stop-opacity="0.18"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></radialGradient></defs>'
            f'<rect width="{w}" height="{h}" fill="url(#g)"/><rect width="{w}" height="{h}" fill="url(#glow)"/>'
            f'{body}</svg>')

def charger(accent, view):
    if view == 0:  # أمامي
        b = (f'<rect x="150" y="120" width="180" height="240" rx="26" fill="#f7f8fa"/>'
             f'<rect x="176" y="146" width="128" height="90" rx="10" fill="{accent}" opacity=".9"/>'
             f'<rect x="196" y="300" width="34" height="26" rx="4" fill="#2b3140"/>'
             f'<rect x="248" y="300" width="34" height="26" rx="4" fill="#2b3140"/>'
             f'<circle cx="240" cy="268" r="7" fill="{accent}" opacity=".7"/>')
    elif view == 1:  # مائل مع كابل
        b = (f'<g transform="rotate(-12 240 240)"><rect x="150" y="120" width="180" height="240" rx="26" fill="#eef1f6"/>'
             f'<rect x="176" y="146" width="128" height="90" rx="10" fill="{accent}" opacity=".85"/></g>'
             f'<path d="M330 340 C 380 360, 390 300, 430 320" stroke="#dfe4ec" stroke-width="9" fill="none" stroke-linecap="round"/>')
    else:  # مع العلبة
        b = (f'<rect x="120" y="150" width="150" height="210" rx="14" fill="#ffffff" opacity=".92"/>'
             f'<rect x="140" y="176" width="110" height="60" rx="8" fill="{accent}"/>'
             f'<rect x="290" y="190" width="120" height="170" rx="20" fill="#f7f8fa"/>'
             f'<rect x="310" y="212" width="80" height="52" rx="8" fill="{accent}" opacity=".85"/>')
    return b

def cable(accent, view):
    if view == 0:
        b = (f'<path d="M120 300 C 200 300, 200 180, 300 180 C 360 180, 380 230, 420 210" stroke="{accent}" '
             f'stroke-width="14" fill="none" stroke-linecap="round"/>'
             f'<rect x="92" y="282" width="42" height="34" rx="7" fill="#e9edf3"/>'
             f'<rect x="410" y="192" width="44" height="34" rx="7" fill="#e9edf3"/>')
    elif view == 1:
        b = (f'<g transform="rotate(18 240 240)"><path d="M110 250 C 210 250, 230 150, 330 150 C 380 150, 400 200, 440 190" '
             f'stroke="{accent}" stroke-width="12" fill="none" stroke-linecap="round"/>'
             f'<rect x="84" y="234" width="40" height="32" rx="7" fill="#e9edf3"/>'
             f'<rect x="430" y="174" width="42" height="32" rx="7" fill="#e9edf3"/></g>')
    else:
        b = (f'<circle cx="240" cy="250" r="96" fill="none" stroke="{accent}" stroke-width="14"/>'
             f'<circle cx="240" cy="250" r="62" fill="none" stroke="#ffffff" stroke-opacity=".25" stroke-width="10"/>'
             f'<rect x="224" y="132" width="32" height="30" rx="6" fill="#e9edf3"/>'
             f'<rect x="224" y="338" width="32" height="30" rx="6" fill="#e9edf3"/>')
    return b

def bank(accent, view):
    if view == 0:
        b = (f'<rect x="140" y="120" width="200" height="250" rx="24" fill="#f4f6fa"/>'
             f'<rect x="164" y="150" width="152" height="70" rx="10" fill="{accent}" opacity=".85"/>'
             f'<rect x="176" y="268" width="60" height="10" rx="5" fill="#c9d1de"/>'
             f'<circle cx="300" cy="300" r="16" fill="{accent}" opacity=".5"/>')
    elif view == 1:
        b = (f'<g transform="rotate(14 240 240)"><rect x="150" y="110" width="180" height="260" rx="22" fill="#eef1f6"/>'
             f'<rect x="172" y="138" width="136" height="62" rx="9" fill="{accent}" opacity=".8"/></g>'
             f'<path d="M330 330 C 380 350, 400 290, 440 300" stroke="#dfe4ec" stroke-width="8" fill="none"/>')
    else:
        b = (f'<rect x="130" y="160" width="130" height="200" rx="12" fill="#ffffff" opacity=".92"/>'
             f'<rect x="150" y="186" width="90" height="52" rx="8" fill="{accent}"/>'
             f'<rect x="280" y="150" width="130" height="220" rx="20" fill="#f4f6fa"/>'
             f'<rect x="300" y="180" width="90" height="60" rx="8" fill="{accent}" opacity=".8"/>')
    return b

def audio(accent, view):
    if view == 0:
        b = (f'<rect x="120" y="210" width="240" height="130" rx="60" fill="#f4f6fa"/>'
             f'<circle cx="176" cy="275" r="44" fill="{accent}"/><circle cx="304" cy="275" r="44" fill="{accent}"/>'
             f'<circle cx="176" cy="275" r="18" fill="#1a2230"/><circle cx="304" cy="275" r="18" fill="#1a2230"/>')
    elif view == 1:
        b = (f'<ellipse cx="240" cy="240" rx="120" ry="110" fill="#ffffff" opacity=".14"/>'
             f'<circle cx="180" cy="250" r="52" fill="{accent}"/><circle cx="300" cy="250" r="52" fill="{accent}"/>'
             f'<rect x="220" y="180" width="40" height="24" rx="12" fill="#dfe4ec"/>')
    else:
        b = (f'<rect x="150" y="130" width="180" height="230" rx="18" fill="#ffffff" opacity=".92"/>'
             f'<circle cx="240" cy="215" r="56" fill="{accent}" opacity=".9"/>'
             f'<rect x="186" y="296" width="108" height="10" rx="5" fill="#c9d1de"/>')
    return b

def case(accent, view):
    if view == 0:
        b = (f'<rect x="160" y="100" width="160" height="290" rx="34" fill="#f4f6fa" stroke="{accent}" stroke-width="8"/>'
             f'<circle cx="196" cy="150" r="18" fill="{accent}" opacity=".6"/>'
             f'<rect x="196" y="240" width="88" height="60" rx="10" fill="{accent}" opacity=".25"/>')
    elif view == 1:
        b = (f'<g transform="rotate(-10 240 240)"><rect x="150" y="110" width="170" height="280" rx="32" fill="#eef1f6" stroke="{accent}" stroke-width="7"/></g>'
             f'<circle cx="340" cy="180" r="26" fill="{accent}" opacity=".35"/>')
    else:
        b = (f'<rect x="120" y="150" width="120" height="210" rx="12" fill="#ffffff" opacity=".9"/>'
             f'<rect x="270" y="120" width="150" height="270" rx="30" fill="#f4f6fa" stroke="{accent}" stroke-width="8"/>')
    return b

def glass(accent, view):
    if view == 0:
        b = (f'<rect x="160" y="90" width="160" height="300" rx="20" fill="#dceaf7" fill-opacity=".55" stroke="{accent}" stroke-width="6"/>'
             f'<path d="M180 120 L 300 120" stroke="#ffffff" stroke-opacity=".55" stroke-width="14"/>'
             f'<circle cx="240" cy="390" r="0"/>')
    elif view == 1:
        b = (f'<g transform="rotate(12 240 240)"><rect x="170" y="90" width="140" height="290" rx="18" fill="#dceaf7" fill-opacity=".5" stroke="{accent}" stroke-width="6"/>'
             f'<path d="M190 130 L 290 130" stroke="#ffffff" stroke-opacity=".5" stroke-width="12"/></g>')
    else:
        b = (f'<rect x="130" y="140" width="120" height="220" rx="10" fill="#ffffff" opacity=".9"/>'
             f'<rect x="280" y="120" width="140" height="260" rx="18" fill="#dceaf7" fill-opacity=".55" stroke="{accent}" stroke-width="6"/>')
    return b

def holder(accent, view):
    if view == 0:
        b = (f'<rect x="150" y="200" width="180" height="120" rx="18" fill="#f4f6fa"/>'
             f'<circle cx="240" cy="260" r="42" fill="{accent}"/>'
             f'<rect x="228" y="320" width="24" height="60" rx="8" fill="#c9d1de"/>'
             f'<rect x="190" y="372" width="100" height="20" rx="10" fill="#c9d1de"/>')
    elif view == 1:
        b = (f'<g transform="rotate(-16 240 240)"><rect x="150" y="210" width="170" height="110" rx="16" fill="#eef1f6"/>'
             f'<circle cx="235" cy="265" r="38" fill="{accent}"/></g>'
             f'<rect x="290" y="340" width="90" height="16" rx="8" fill="#c9d1de"/>')
    else:
        b = (f'<rect x="140" y="160" width="110" height="200" rx="12" fill="#ffffff" opacity=".9"/>'
             f'<rect x="280" y="180" width="150" height="100" rx="16" fill="#f4f6fa"/>'
             f'<circle cx="355" cy="230" r="34" fill="{accent}"/>')
    return b

def pad(accent, view):
    if view == 0:
        b = (f'<circle cx="240" cy="240" r="110" fill="#f4f6fa"/><circle cx="240" cy="240" r="76" fill="{accent}" opacity=".85"/>'
             f'<path d="M320 240 L 430 240" stroke="#dfe4ec" stroke-width="10" stroke-linecap="round"/>')
    elif view == 1:
        b = (f'<ellipse cx="240" cy="270" rx="130" ry="66" fill="#eef1f6"/>'
             f'<ellipse cx="240" cy="252" rx="104" ry="50" fill="{accent}" opacity=".8"/>'
             f'<path d="M350 280 C 400 300, 410 240, 440 250" stroke="#dfe4ec" stroke-width="9" fill="none"/>')
    else:
        b = (f'<rect x="130" y="170" width="120" height="180" rx="12" fill="#ffffff" opacity=".9"/>'
             f'<circle cx="340" cy="250" r="80" fill="#f4f6fa"/><circle cx="340" cy="250" r="54" fill="{accent}" opacity=".8"/>')
    return b

SHAPES = {"charger": charger, "cable": cable, "bank": bank, "audio": audio,
          "case": case, "glass": glass, "holder": holder, "pad": pad}

def make(slug, kind, n=3):
    bg1, accent = PALETTES[kind]
    paths = []
    for v in range(n):
        name = f"{slug}-{v+1}.svg"
        body = SHAPES[kind](accent, v)
        try:
            open(os.path.join(OUT, name), "w", encoding="utf-8").write(frame(480, 480, bg1, "#0b1018", body))
        except OSError:
            # Read-only host (the serverless demo): the same files ship in the
            # repo, so the row still points at a real image.
            pass
        paths.append("/static/img/" + name)
    return paths

if __name__ == "__main__":
    from seeddata import PRODUCTS
    for p in PRODUCTS:
        make(p["slug"], p["kind"])
    print("images:", len(os.listdir(OUT)))
