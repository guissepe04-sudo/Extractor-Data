"""Ventana de diagnóstico: muestra el recorte original y la imagen binarizada
que recibe Tesseract para cada ROI en el frame actual."""

import tkinter as tk

import cv2
import numpy as np
from PIL import Image, ImageTk

from app.core.ocr import debug_read


def show_ocr_preview(
    parent: tk.Tk | tk.Toplevel,
    frame: np.ndarray,
    rois: list[dict],
    offset: tuple[int, int],
) -> None:
    """Abre una ventana que muestra, para cada ROI, el recorte original
    y la imagen preprocesada enviada al OCR junto con el resultado."""
    fh, fw = frame.shape[:2]
    dy, dx = offset

    win = tk.Toplevel(parent)
    win.title("Vista previa OCR — frame actual")
    win.configure(bg="#1e1e1e")
    win.resizable(True, True)
    win._photos: list = []   # evita que el GC elimine las imágenes

    container = tk.Frame(win, bg="#1e1e1e")
    container.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

    for roi in rois:
        y1, y2, x1, x2 = roi["coords"]
        y1c = max(0, min(fh - 1, y1 + dy))
        y2c = max(0, min(fh,     y2 + dy))
        x1c = max(0, min(fw - 1, x1 + dx))
        x2c = max(0, min(fw,     x2 + dx))
        crop = frame[y1c:y2c, x1c:x2c]

        if crop.size == 0:
            continue

        val, raw, dbg_img = debug_read(crop)

        r, g, b = roi["color"]
        section = tk.LabelFrame(
            container,
            text=(f"  {roi['name']}  →  "
                  f"{'(no reconocido)' if val is None else str(val)}"
                  f"    raw: {repr(raw[:50])}  "),
            fg=f"#{r:02x}{g:02x}{b:02x}", bg="#1e1e1e",
            font=("Segoe UI", 9, "bold"), bd=1, relief=tk.GROOVE)
        section.pack(fill=tk.X, pady=6)

        row_imgs = tk.Frame(section, bg="#1e1e1e")
        row_imgs.pack(padx=8, pady=8)

        panels = [
            ("Recorte original",        cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)),
            ("Imagen enviada al OCR",   dbg_img),
        ]

        for title, img_data in panels:
            col = tk.Frame(row_imgs, bg="#1e1e1e")
            col.pack(side=tk.LEFT, padx=12)
            tk.Label(col, text=title, fg="#aaa", bg="#1e1e1e",
                     font=("Segoe UI", 8)).pack()

            hi, wi = img_data.shape[:2]
            disp_w = max(200, min(500, wi))
            disp_h = max(40,  int(hi * disp_w / max(wi, 1)))
            resized = cv2.resize(img_data, (disp_w, disp_h),
                                  interpolation=cv2.INTER_NEAREST)

            pil_img = Image.fromarray(resized)
            photo = ImageTk.PhotoImage(pil_img)
            win._photos.append(photo)

            tk.Label(col, image=photo, bg="#000", relief=tk.SUNKEN).pack()
            tk.Label(col,
                     text=f"{wi}×{hi} px  (crop original: {x2c-x1c}×{y2c-y1c} px)",
                     fg="#666", bg="#1e1e1e", font=("Segoe UI", 7)).pack()

    tk.Button(win, text="Cerrar", command=win.destroy,
               bg="#444", fg="white", font=("Segoe UI", 9),
               relief=tk.FLAT, padx=12, pady=5).pack(pady=8)
