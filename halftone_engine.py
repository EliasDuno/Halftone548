"""Motor local de semitonos para Halftone 548.
Filtra transparencia residual y evita generar puntos cuando el color coincide
con el color de la prenda. Todo el procesamiento es local.
"""
from __future__ import annotations
import math
from PIL import Image, ImageDraw


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.strip().lstrip("#")
    if len(value) != 6:
        raise ValueError("El color debe tener formato HEX, por ejemplo #111111.")
    try:
        return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError as exc:
        raise ValueError("El color HEX contiene caracteres no válidos.") from exc


def _linear_channel(v: float) -> float:
    v /= 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def _distance_rgb(a, b) -> float:
    """Distancia perceptual aproximada en RGB lineal, rango 0..255."""
    diffs = [(_linear_channel(x) - _linear_channel(y)) ** 2 for x, y in zip(a, b)]
    return math.sqrt(sum(diffs) / 3.0) * 255.0


def _smoothstep(edge0: float, edge1: float, value: float) -> float:
    if edge1 <= edge0:
        return 1.0 if value >= edge1 else 0.0
    t = max(0.0, min(1.0, (value - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def _draw_point(draw, x, y, radius, color, shape):
    r = max(0.55, float(radius))
    bounds = (int(round(x-r)), int(round(y-r)), int(round(x+r)), int(round(y+r)))
    if shape == "Cuadrado":
        draw.rectangle(bounds, fill=(*color, 255))
    else:
        draw.ellipse(bounds, fill=(*color, 255))


def make_halftone(image, shirt_rgb=(17, 17, 17), shape="Circular", size=8,
                  method="Tamaño variable", contrast=60, angle=45,
                  tolerance=35, mode="integrado"):
    if image is None:
        raise ValueError("No se recibió ninguna imagen.")
    if shape not in ("Circular", "Cuadrado"):
        raise ValueError("Forma de punto no reconocida.")
    if mode not in ("integrado", "eliminar"):
        raise ValueError("Modo de procesamiento no reconocido.")

    src = image.convert("RGBA")
    w, h = src.size
    if w < 1 or h < 1:
        raise ValueError("La imagen no tiene dimensiones válidas.")

    pixels = src.load()
    cell = max(4, int(round(float(size) * 2.2)))
    max_radius = max(1.0, float(size) * 0.5)
    tolerance = max(1.0, float(tolerance))
    shirt = tuple(max(0, min(255, int(c))) for c in shirt_rgb)
    contrast = max(10.0, min(150.0, float(contrast)))
    # Modifica la distribución tonal sin crear cobertura artificial desde cero.
    gamma = 1.65 - ((contrast - 10.0) / 140.0) * 1.05

    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(out)
    rad = math.radians(float(angle))
    ca, sa = math.cos(rad), math.sin(rad)
    cx, cy = w / 2.0, h / 2.0
    extent = int(math.hypot(w, h) / 2) + cell
    sample_step = max(1, cell // 6)
    # Descarta píxeles de alfa residual producidos por recortes/antialiasing.
    alpha_cutoff = 48

    for gy in range(-extent, extent + cell, cell):
        for gx in range(-extent, extent + cell, cell):
            x = int(round(cx + gx * ca - gy * sa))
            y = int(round(cy + gx * sa + gy * ca))
            if x < 0 or y < 0 or x >= w or y >= h:
                continue

            x0, x1 = max(0, x - cell // 2), min(w, x + cell // 2 + 1)
            y0, y1 = max(0, y - cell // 2), min(h, y + cell // 2 + 1)
            sr = sg = sb = alpha_weight = 0.0
            sample_count = 0
            for yy in range(y0, y1, sample_step):
                for xx in range(x0, x1, sample_step):
                    sample_count += 1
                    r, g, b, a = pixels[xx, yy]
                    if a < alpha_cutoff:
                        continue
                    weight = a / 255.0
                    sr += r * weight
                    sg += g * weight
                    sb += b * weight
                    alpha_weight += weight

            if alpha_weight <= 0 or sample_count == 0:
                continue
            alpha_coverage = min(1.0, alpha_weight / sample_count)
            if alpha_coverage < 0.10:
                continue

            color = (int(round(sr / alpha_weight)),
                     int(round(sg / alpha_weight)),
                     int(round(sb / alpha_weight)))
            distance = _distance_rgb(color, shirt)

            if mode == "integrado":
                low, high = tolerance * 0.45, tolerance * 1.65
            else:
                low, high = tolerance * 0.70, tolerance * 1.30

            coverage = _smoothstep(low, high, distance)
            if coverage <= 0.0:
                continue
            coverage = (coverage ** gamma) * alpha_coverage
            if coverage < 0.075:
                continue

            if method == "Tamaño variable":
                radius = max_radius * math.sqrt(coverage)
                if radius >= 0.65:
                    _draw_point(draw, x, y, radius, color, shape)
            else:
                # Matriz ordenada 4x4: densidad gradual y repetible, sin ruido aleatorio.
                radius = max(0.7, max_radius * 0.42)
                matrix = ((0, 8, 2, 10), (12, 4, 14, 6),
                          (3, 11, 1, 9), (15, 7, 13, 5))
                threshold = coverage * 16.0
                offset = cell * 0.27
                for iy in range(4):
                    for ix in range(4):
                        if matrix[iy][ix] >= threshold:
                            continue
                        px = int(round(x + (ix - 1.5) * offset))
                        py = int(round(y + (iy - 1.5) * offset))
                        if 0 <= px < w and 0 <= py < h:
                            _draw_point(draw, px, py, radius, color, shape)
    return out
