"""Draws the janitor rat and the app icon into assets/.

Only needed if you want to change the artwork:
    pip install cairosvg pillow
    python tools/draw_art.py
"""

import io
import math
from pathlib import Path

import cairosvg
from PIL import Image, ImageOps

ASSETS = Path(__file__).resolve().parent.parent / "assets"
WIDTH, HEIGHT, FRAMES = 130, 150, 8  # rat.py uses the same numbers

FUR, FUR_DARK, PINK, PINK_DARK = "#9aa0ab", "#7d838f", "#f2a9b4", "#d98593"
SUIT, SUIT_DARK, SHIRT, INK = "#2f6fb3", "#245a94", "#b9d3ec", "#2b2d33"


def limb(x1, y1, x2, y2, colour, width):
    return (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{colour}" stroke-width="{width}" stroke-linecap="round"/>')


def leg(angle, colour):
    a = math.radians(angle)
    x, y = 56 + 27 * math.sin(a), 107 + 27 * math.cos(a)
    lift = max(0, -math.sin(a)) * 3
    return (limb(56, 107, x, y - lift, colour, 15)
            + f'<path d="M{x-8:.1f} {y+8-lift:.1f} q0 -10 9 -10 q13 1 14 10 z" fill="{INK}"/>')


def head(blink=False):
    eye = (f'<path d="M80 41 q4 3 8 0" stroke="{INK}" stroke-width="2" fill="none"/>' if blink else
           f'<ellipse cx="84" cy="40" rx="4.2" ry="5.2" fill="{INK}"/><circle cx="85.5" cy="38" r="1.6" fill="#fff"/>')
    return f'''
    <circle cx="73" cy="21" r="12" fill="{FUR_DARK}"/>
    <path d="M44 45 C42 24 62 17 78 23 C94 29 108 42 117 50 C120 54 116 58 110 59
             C96 64 82 68 66 66 C52 64 45 57 44 45 Z" fill="{FUR}"/>
    <path d="M78 64 C90 65 104 61 113 57 C104 55 92 56 78 64 Z" fill="#c9cdd5"/>
    <path d="M101 60 l1 7 l5 -1 l-1 -7 z" fill="#fff" stroke="#c9cdd5" stroke-width=".8"/>
    <circle cx="117" cy="51" r="5" fill="{PINK}"/><circle cx="118" cy="49.5" r="1.4" fill="#fff"/>
    <g stroke="{FUR_DARK}" stroke-width="1.3" stroke-linecap="round" fill="none">
      <path d="M101 52 q-8 -1 -15 -4"/><path d="M101 54 q-8 2 -16 1"/><path d="M102 56 q-7 4 -14 6"/></g>
    <circle cx="88" cy="52" r="5" fill="{PINK}" opacity=".45"/>
    {eye}
    <path d="M47 33 C47 12 66 6 81 13 C89 17 92 23 92 28 C78 22 60 24 47 33 Z" fill="{SUIT}"/>
    <path d="M80 23 C92 21 104 25 109 32 C98 31 88 31 78 28 Z" fill="{SUIT_DARK}"/>
    <circle cx="76" cy="17.5" r="4.5" fill="#ffd45c"/>
    <circle cx="49" cy="29" r="16" fill="{FUR}" stroke="{FUR_DARK}" stroke-width="1.5"/>
    <circle cx="50" cy="30" r="10.5" fill="{PINK}"/>'''


def rat(pose, frame):
    phase = 2 * math.pi * frame / FRAMES
    walking = pose != "mop"
    swing = 32 * math.sin(phase) if walking else 0
    bob = -3 * abs(math.cos(phase)) if walking else math.sin(phase)
    sway = 8 * math.sin(phase + 1)
    tail = (f'<path d="M42 104 C22 112 16 {96+sway:.1f} 12 {82+sway:.1f} S 18 {60-sway:.1f} 8 {54-sway:.1f}" '
            f'fill="none" stroke="{PINK_DARK}" stroke-width="5" stroke-linecap="round"/>')
    legs = (leg(-swing, SUIT_DARK), leg(swing, SUIT)) if walking else (leg(14, SUIT_DARK), leg(-10, SUIT))

    back, front, mop = "", "", ""
    if pose == "carry":  # both arms forward; rat.py draws the file between the paws
        back = limb(66, 76, 92, 88, SHIRT, 9) + f'<circle cx="96" cy="88" r="5" fill="{PINK_DARK}"/>'
        front = limb(57, 76, 84, 95, "#a5c4e3", 10) + f'<circle cx="89" cy="97" r="5.5" fill="{PINK}"/>'
    elif pose == "walk":
        a = math.radians(-swing)
        x, y = 58 + 25 * math.sin(a), 76 + 25 * math.cos(a)
        front = limb(58, 76, x, y, "#a5c4e3", 10) + f'<circle cx="{x:.1f}" cy="{y+4:.1f}" r="5.5" fill="{PINK}"/>'
    else:
        push = 7 * math.sin(phase)
        top, foot = (88 + push * .4, 62), (102 + push, 134)

        def on_handle(t):
            return top[0] + (foot[0] - top[0]) * t, top[1] + (foot[1] - top[1]) * t
        (x1, y1), (x2, y2) = on_handle(.22), on_handle(.48)
        mop = limb(*top, *foot, "#c08a4e", 4) + "".join(
            f'<path d="M{foot[0]:.1f} 131 Q{foot[0]+d*.7:.1f} 134 {foot[0]+d-push*.6:.1f} 143" stroke="{c}" '
            f'stroke-width="4.5" fill="none" stroke-linecap="round"/>'
            for d, c in ((-14, "#d5dbe3"), (14, "#d5dbe3"), (-7, "#eef1f5"), (7, "#eef1f5"), (0, "#fff")))
        back = limb(66, 76, x1, y1, SHIRT, 9) + f'<circle cx="{x1:.1f}" cy="{y1:.1f}" r="5" fill="{PINK_DARK}"/>'
        front = limb(57, 76, x2 - 4, y2, "#a5c4e3", 10) + f'<circle cx="{x2:.1f}" cy="{y2:.1f}" r="5.5" fill="{PINK}"/>'

    body = f'''
    <path d="M40 72 C40 62 74 62 76 72 C80 88 80 104 74 114 L40 114 C34 102 35 86 40 72 Z" fill="{SHIRT}"/>
    <path d="M37 89 L46 87 L46 78 L74 78 L75 87 L79 89 C80 100 79 108 74 116 L40 116 C35 108 35 98 37 89 Z" fill="{SUIT}"/>
    <path d="M47 80 L45 66 M72 80 L68 66" stroke="{SUIT}" stroke-width="5"/>
    <circle cx="47.5" cy="81" r="2" fill="#ffd45c"/><circle cx="72" cy="81" r="2" fill="#ffd45c"/>
    <path d="M36 103 Q57 108 79 102" stroke="{SUIT_DARK}" stroke-width="4" fill="none"/>
    <circle cx="43" cy="110" r="4" fill="none" stroke="#ffd45c" stroke-width="1.6"/>
    <path d="M42 114 l-2 7 M44 114 l2 6" stroke="#ffd45c" stroke-width="2" stroke-linecap="round"/>'''
    return f'{tail}{legs[0]}{legs[1]}<g transform="translate(0 {bob:.1f})">{back}{mop}{body}{head(pose == "mop" and frame == 5)}{front}</g>'


def render(inner, width, height, scale, view=None):
    view = view or f"0 0 {width} {height}"
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view}">{inner}</svg>'
    png = cairosvg.svg2png(svg.encode(), output_width=width * scale, output_height=height * scale)
    return Image.open(io.BytesIO(png)).convert("RGBA")


def main():
    for scale, name in ((1, "rat.png"), (2, "rat@2x.png")):
        sheet = Image.new("RGBA", (WIDTH * FRAMES * scale, HEIGHT * 6 * scale))
        for row, pose in enumerate(("walk", "carry", "mop")):
            for frame in range(FRAMES):
                cell = render(rat(pose, frame), WIDTH, HEIGHT, scale)
                x = frame * WIDTH * scale
                sheet.paste(cell, (x, row * HEIGHT * scale))
                sheet.paste(ImageOps.mirror(cell), (x, (row + 3) * HEIGHT * scale))
        sheet.save(ASSETS / name, optimize=True)
    icon = f'<rect x="0" y="0" width="100" height="100" rx="22" fill="#ffe3a3"/><g transform="translate(-19 15) scale(.88)">{head()}</g>'
    render(icon, 512, 512, 1, "0 0 100 100").save(ASSETS / "icon.png", optimize=True)


if __name__ == "__main__":
    main()
