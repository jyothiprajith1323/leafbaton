"""Original dot-matrix lettering and logo, drawn as SVG."""

GLYPHS = {  # 5x7
    "A": "01110 10001 10001 11111 10001 10001 10001", "B": "11110 10001 10001 11110 10001 10001 11110",
    "E": "11111 10000 10000 11110 10000 10000 11111", "F": "11111 10000 10000 11110 10000 10000 10000",
    "L": "10000 10000 10000 10000 10000 10000 11111", "T": "11111 00100 00100 00100 00100 00100 00100",
    "O": "01110 10001 10001 10001 10001 10001 01110", "N": "10001 11001 10101 10011 10001 10001 10001",
}

# A leaf whose midrib is a baton; "r" dots are red.
LOGO = ("......ww.", "....wwww.", "...wwwrw.", "..wwwrww.", "..wwrwww.", "..wrwww..", "..rwww...", ".r.......",
        "r........")


def dots(text, step=10, radius=3.6, fill="currentColor", label=True):
    circles, x = [], 0
    for letter in text:
        for row, bits in enumerate(GLYPHS[letter].split()):
            for column, bit in enumerate(bits):
                if bit == "1":
                    circles.append(f'<circle cx="{x + column * step + radius}" cy="{row * step + radius}" r="{radius}"/>')
        x += 6 * step
    width, height = x - step + 2 * radius, 6 * step + 2 * radius
    role = f'role="img" aria-label="{text}"' if label else 'aria-hidden="true"'
    return (f'<svg class="dots" viewBox="0 0 {width} {height}" fill="{fill}" {role} xmlns="http://www.w3.org/2000/svg">'
            f'{"".join(circles)}</svg>')


def logo(size=32, background=None):
    circles = [f'<circle cx="{x * 10 + 5}" cy="{y * 10 + 5}" r="4.2" fill="{"#ff3b30" if c == "r" else "#f5f5f5"}"/>'
               for y, line in enumerate(LOGO) for x, c in enumerate(line) if c != "."]
    back = f'<rect x="-10" y="-10" width="110" height="110" rx="20" fill="{background}"/>' if background else ""
    box = "-10 -10 110 110" if background else "0 0 90 90"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="{box}" '
            f'aria-hidden="true">{back}{"".join(circles)}</svg>')
