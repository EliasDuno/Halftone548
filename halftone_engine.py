"""Motor de semitonos para Halftone 548."""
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
    return math.sqrt(sum((_linear_channel(x) - _linear_channel(y)) ** 2
                         for x, y in zip(a, b)) / 3.0) * 255.0


def _smoothstep(edge0: float, edge1: float, value: float) -> float:
    t = max(0.0, min(1.0, (value - edge0) / max(1e-9, edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def _draw_dot(draw, x, y, radius, color, shape, scale=3):
    r = max(0.5, float(radius)) * scale
    cx, cy = x * scale, y * scale
    bounds = (round(cx-r), round(cy-r), round(cx+r), round(cy+r))
    if shape == "Cuadrado":
        draw.rectangle(bounds, fill=(*color, 255))
    else:
        draw.ellipse(bounds, fill=(*color, 255))


def make_halftone(image, shirt_rgb=(17, 17, 17), shape="Circular", size=8,
                  method="Tamaño variable", contrast=60, angle=45,
                  tolerance=35, mode="integrado", profile="Estándar"):
    """Genera semitonos RGBA con perfil estándar o trama optimizada para DTF."""
    if image is None:
        raise ValueError("No se recibió ninguna imagen.")
    if shape not in ("Circular", "Cuadrado"):
        raise ValueError("Forma de punto no reconocida.")
    if mode not in ("integrado", "eliminar"):
        raise ValueError("Modo de procesamiento no reconocido.")
    if profile not in ("Estándar", "Serigrafía DTF"):
        raise ValueError("Perfil de impresión no reconocido.")

    src = image.convert("RGBA")
    w, h = src.size
    if w < 1 or h < 1:
        raise ValueError("La imagen no tiene dimensiones válidas.")

    pixels = src.load()
    pitch = max(3, int(round(float(size))))
    shirt = tuple(max(0, min(255, int(c))) for c in shirt_rgb)
    tolerance = max(1.0, float(tolerance))
    contrast = max(10.0, min(150.0, float(contrast)))
    gamma = 1.20 - ((contrast - 10.0) / 140.0) * 0.45

    # DTF: trama más limpia, puntos con separación y menos puntos residuales.
    if profile == "Serigrafía DTF":
        max_radius = pitch * 0.43
        min_coverage = 0.075
        sample_scale = 3
        low_factor, high_factor = (0.55, 1.45) if mode == "integrado" else (0.75, 1.25)
        min_radius = 0.78
    else:
        max_radius = pitch * 0.47
        min_coverage = 0.025
        sample_scale = 2
        low_factor, high_factor = (0.45, 1.65) if mode == "integrado" else (0.70, 1.30)
        min_radius = 0.65

    out_hi = Image.new("RGBA", (w * sample_scale, h * sample_scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(out_hi)
    rad = math.radians(float(angle))
    ca, sa = math.cos(rad), math.sin(rad)
    cx, cy = w / 2.0, h / 2.0
    extent = int(math.hypot(w, h) / 2) + pitch
    sample_step = max(1, pitch // 4)
    low, high = tolerance * low_factor, tolerance * high_factor

    bayer = ((0, 8, 2, 10), (12, 4, 14, 6),
             (3, 11, 1, 9), (15, 7, 13, 5))

    for gy in range(-extent, extent + pitch, pitch):
        for gx in range(-extent, extent + pitch, pitch):
            x = int(round(cx + gx * ca - gy * sa))
            y = int(round(cy + gx * sa + gy * ca))
            if not (0 <= x < w and 0 <= y < h):
                continue

            x0, x1 = max(0, x - pitch // 2), min(w, x + pitch // 2 + 1)
            y0, y1 = max(0, y - pitch // 2), min(h, y + pitch // 2 + 1)
            coverage_sum = 0.0
            sample_count = 0
            cr = cg = cb = color_weight = 0.0

            for yy in range(y0, y1, sample_step):
                for xx in range(x0, x1, sample_step):
                    r, g, b, a = pixels[xx, yy]
                    sample_count += 1
                    if a < 48:
                        continue
                    alpha = a / 255.0
                    tone = _smoothstep(low, high, _distance_rgb((r, g, b), shirt))
                    contribution = tone * alpha
                    coverage_sum += contribution
                    if contribution > 0:
                        weight = contribution * alpha
                        cr += r * weight
                        cg += g * weight
                        cb += b * weight
                        color_weight += weight

            if sample_count == 0 or color_weight <= 0:
                continue

            coverage = (coverage_sum / sample_count) ** gamma
            if coverage < min_coverage:
                continue

            if method != "Tamaño variable":
                bx = (gx // pitch) % 4
                by = (gy // pitch) % 4
                if coverage <= (bayer[int(by)][int(bx)] + 0.5) / 16.0:
                    continue
                radius = max_radius * (0.52 if profile == "Serigrafía DTF" else 0.43)
            else:
                # Remapea la cobertura para evitar puntos microscópicos en DTF.
                if profile == "Serigrafía DTF":
                    normalized = (coverage - min_coverage) / (1.0 - min_coverage)
                    radius = max_radius * math.sqrt(max(0.0, normalized))
                else:
                    radius = max_radius * math.sqrt(coverage)
                if radius < min_radius:
                    continue

            color = (int(round(cr / color_weight)),
                     int(round(cg / color_weight)),
                     int(round(cb / color_weight)))
            _draw_dot(draw, x, y, radius, color, shape, scale=sample_scale)

    return out_hi.resize((w, h), Image.Resampling.LANCZOS)
