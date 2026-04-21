"""Lógica de OCR: preprocesamiento de imagen y lectura de valores numéricos."""

import cv2
import numpy as np
import pytesseract

_CFGS = [
    r"--oem 3 --psm 13 -c tessedit_char_whitelist=0123456789.",
    r"--oem 3 --psm 7  -c tessedit_char_whitelist=0123456789.",
    r"--oem 3 --psm 6  -c tessedit_char_whitelist=0123456789.",
]


def preprocess_images(crop: np.ndarray) -> list[np.ndarray]:
    """Genera variantes binarizadas del recorte para maximizar la tasa de éxito del OCR.

    Estrategias (en orden de menos a más agresivo):
      1. Gaussian blur 3×3 + OTSU  (ideal para texto nítido)
      2. Gaussian blur 7×7 + OTSU  (reduce ruido de compresión)
      3. Median blur 5   + OTSU    (elimina textura de pantalla)
      4. CLAHE + blur 3  + OTSU    (realce adaptativo de contraste)
    Cada estrategia produce dos imágenes: polaridad normal e invertida.
    """
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)

    # Escalar al menos a 120 px de alto — Tesseract funciona mejor con texto grande
    h = gray.shape[0]
    scale = max(3.0, 120 / max(h, 1))
    gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)

    # Padding con extensión de bordes (REPLICATE): evita que OTSU se confunda
    # con un borde blanco/negro constante que sesgaría el histograma
    gray = cv2.copyMakeBorder(gray, 14, 14, 14, 14, cv2.BORDER_REPLICATE)

    k = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))

    def _pair(img: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        _, th = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        normal   = cv2.morphologyEx(th,                   cv2.MORPH_OPEN, k)
        inverted = cv2.morphologyEx(cv2.bitwise_not(th),  cv2.MORPH_OPEN, k)
        return normal, inverted

    g3  = cv2.GaussianBlur(gray, (3, 3), 0)
    g7  = cv2.GaussianBlur(gray, (7, 7), 0)
    med = cv2.medianBlur(gray, 5)
    clahe = cv2.createCLAHE(clipLimit=1.5, tileGridSize=(6, 6))
    enh = clahe.apply(g3)

    images: list[np.ndarray] = []
    for src in (g3, g7, med, enh):
        a, b = _pair(src)
        images += [a, b]
    return images


def read_candidates(crop: np.ndarray) -> list[tuple[float, float]]:
    """Lee el recorte con múltiples estrategias y devuelve todos los valores numéricos
    únicos encontrados como lista de (valor, confianza_media_0-100).

    Se detiene en la primera estrategia que produce al menos un resultado."""
    results: list[tuple[float, float]] = []
    seen: set[float] = set()

    for img in preprocess_images(crop):
        for cfg in _CFGS:
            try:
                data = pytesseract.image_to_data(
                    img, config=cfg, output_type=pytesseract.Output.DICT)
                texts, confs = [], []
                for i, txt in enumerate(data["text"]):
                    c = int(data["conf"][i])
                    if c >= 0 and txt.strip():
                        texts.append(txt.strip())
                        confs.append(c)
                if not texts:
                    continue
                raw   = "".join(texts).replace(",", ".").replace(" ", "")
                clean = "".join(ch for ch in raw if ch in "0123456789.-")
                val   = float(clean)
                conf  = sum(confs) / len(confs)
                if val not in seen:
                    seen.add(val)
                    results.append((val, conf))
            except (ValueError, Exception):
                pass
        if results:
            return results   # primera estrategia exitosa — no seguir probando

    return results


def debug_read(crop: np.ndarray) -> tuple[float | None, str, np.ndarray]:
    """Versión diagnóstica: devuelve (valor, texto_raw, imagen_preprocesada_usada).
    Útil para la ventana de previsualización de OCR."""
    imgs = preprocess_images(crop)
    best_raw, best_img = "", imgs[0]

    for img in imgs:
        for cfg in _CFGS:
            try:
                data = pytesseract.image_to_data(
                    img, config=cfg, output_type=pytesseract.Output.DICT)
                texts, confs = [], []
                for i, txt in enumerate(data["text"]):
                    c = int(data["conf"][i])
                    if c >= 0 and txt.strip():
                        texts.append(txt.strip())
                        confs.append(c)
                if not texts:
                    continue
                raw   = "".join(texts).replace(",", ".").replace(" ", "")
                clean = "".join(ch for ch in raw if ch in "0123456789.-")
                val   = float(clean)
                conf  = sum(confs) / len(confs) if confs else 0
                return val, f"{raw} [conf={conf:.0f}%]", img
            except (ValueError, Exception):
                raw_fallback = "".join(texts) if "texts" in dir() else ""
                if raw_fallback and not best_raw:
                    best_raw, best_img = raw_fallback, img

    return None, best_raw, best_img
