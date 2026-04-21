"""Seguimiento de posición mediante template matching (anchor)."""

import cv2
import numpy as np

_MIN_CONFIDENCE = 0.4   # score mínimo de cv2.matchTemplate para aceptar el resultado


def find_offset(
    frame: np.ndarray,
    template: np.ndarray,
    orig_pos: tuple[int, int, int, int],
    last_offset: tuple[int, int],
) -> tuple[int, int]:
    """Busca el template en el frame y devuelve el desplazamiento (dy, dx) respecto
    a la posición original.

    Args:
        frame:       Frame BGR actual.
        template:    Recorte BGR tomado en el frame de referencia.
        orig_pos:    (y1, y2, x1, x2) del anchor en el frame de referencia.
        last_offset: Último offset válido — se devuelve cuando la confianza es baja.

    Returns:
        (dy, dx) en píxeles. (0, 0) si no hay template definido.
    """
    if template is None or orig_pos is None:
        return 0, 0

    result = cv2.matchTemplate(frame, template, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(result)

    if max_val < _MIN_CONFIDENCE:
        return last_offset

    cx, cy = max_loc
    oy1, _y2, ox1, _x2 = orig_pos
    return cy - oy1, cx - ox1
