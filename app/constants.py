MAX_W: int = 640
MAX_H: int = 480

ROI_COLORS: list[tuple[int, int, int]] = [
    (80, 200, 255),   # cian
    (80, 220, 80),    # verde
    (255, 100, 100),  # rojo
    (255, 180, 0),    # naranja
    (200, 80, 220),   # violeta
]

ANCHOR_COLOR: tuple[int, int, int] = (255, 200, 0)

EXPAND_STEP: int = 6    # px por lado en cada intento de expansión de ROI
EXPAND_MAX: int  = 4    # número máximo de expansiones
