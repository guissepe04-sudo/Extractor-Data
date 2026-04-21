"""Panel izquierdo: canvas de video, scrubber, controles de anchor y ROI."""

import tkinter as tk
from tkinter import ttk

import cv2
import numpy as np
from PIL import Image, ImageTk

from app.constants import MAX_W, MAX_H, ANCHOR_COLOR


class VideoPanel(tk.Frame):
    """Contiene el canvas de video, el scrubber, el panel de anchor y el panel de ROI."""

    def __init__(self, parent, callbacks: dict, **kwargs):
        """
        callbacks esperados:
            on_anchor_drawn(y1, y2, x1, x2)
            on_roi_drawn(y1, y2, x1, x2, name, min_val, max_val)
            on_scrub(frame_idx)
        """
        super().__init__(parent, bg="#1e1e1e", **kwargs)
        self._cb = callbacks

        # Estado interno del panel
        self.frame_scale = 1.0
        self.disp_w = MAX_W
        self.disp_h = MAX_H
        self._current_frame: np.ndarray | None = None
        self._photo = None          # referencia para el GC

        # Estado de dibujo
        self.draw_mode = "roi"      # "roi" | "anchor"
        self._drawing = False
        self._roi_start: tuple | None = None
        self._roi_end:   tuple | None = None

        self._build()

    # ─────────────────────────── construcción ────────────────────────────────

    def _build(self):
        # Canvas de video
        self.canvas = tk.Canvas(
            self, bg="#111", cursor="crosshair",
            width=MAX_W, height=MAX_H,
            highlightthickness=1, highlightbackground="#444")
        self.canvas.pack(pady=(4, 2))
        self.canvas.bind("<ButtonPress-1>",  self._on_press)
        self.canvas.bind("<B1-Motion>",       self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)

        # Scrubber
        sc = tk.Frame(self, bg="#1e1e1e")
        sc.pack(fill=tk.X, padx=8)
        tk.Label(sc, text="Frame:", fg="#aaa", bg="#1e1e1e",
                 font=("Segoe UI", 9)).pack(side=tk.LEFT)
        self.slider = ttk.Scale(sc, from_=0, to=100, orient=tk.HORIZONTAL,
                                 command=self._on_scrub_internal)
        self.slider.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=6)
        self.lbl_time = tk.Label(sc, text="0.0 s", fg="white", bg="#1e1e1e",
                                  font=("Segoe UI", 9), width=8)
        self.lbl_time.pack(side=tk.LEFT)

        # Barra de progreso
        self.progress_var = tk.DoubleVar()
        ttk.Progressbar(self, variable=self.progress_var,
                         maximum=100).pack(fill=tk.X, padx=8, pady=4)

        self._build_anchor_panel()
        self._build_roi_panel()

    def _build_anchor_panel(self):
        box = tk.LabelFrame(
            self,
            text=" 🎯  Punto de referencia (Anchor)  —  para video movido con celular ",
            fg="white", bg="#1e1e1e", font=("Segoe UI", 9, "bold"),
            bd=1, relief=tk.GROOVE)
        box.pack(fill=tk.X, padx=8, pady=(4, 2))

        row = tk.Frame(box, bg="#1e1e1e")
        row.pack(fill=tk.X, padx=6, pady=6)

        self.btn_mode_anchor = tk.Button(
            row, text="🟡  Dibujar ANCHOR",
            command=lambda: self.set_draw_mode("anchor"),
            bg="#7d6608", fg="white", font=("Segoe UI", 9, "bold"),
            relief=tk.FLAT, padx=8, pady=5)
        self.btn_mode_anchor.pack(side=tk.LEFT, padx=(0, 6))

        self.btn_mode_roi = tk.Button(
            row, text="🔵  Dibujar ROI",
            command=lambda: self.set_draw_mode("roi"),
            bg="#1a5276", fg="white", font=("Segoe UI", 9, "bold"),
            relief=tk.FLAT, padx=8, pady=5)
        self.btn_mode_roi.pack(side=tk.LEFT)

        tk.Button(row, text="✕  Limpiar anchor",
                   command=lambda: self._cb.get("on_clear_anchor", lambda: None)(),
                   bg="#4a4a4a", fg="#ccc", font=("Segoe UI", 9),
                   relief=tk.FLAT, padx=6, pady=5).pack(side=tk.LEFT, padx=10)

        self.lbl_mode = tk.Label(box, text="Modo activo: ROI",
                                  fg="#aaa", bg="#1e1e1e", font=("Segoe UI", 8))
        self.lbl_mode.pack(padx=6, pady=(0, 4))

        self.lbl_anchor_status = tk.Label(
            box, text="Sin anchor — los ROI usarán posición fija",
            fg="#888", bg="#1e1e1e", font=("Segoe UI", 8, "italic"))
        self.lbl_anchor_status.pack(padx=6, pady=(0, 6))

    def _build_roi_panel(self):
        box = tk.LabelFrame(self, text=" Regiones de Interés (valores a extraer) ",
                             fg="white", bg="#1e1e1e", font=("Segoe UI", 9, "bold"),
                             bd=1, relief=tk.GROOVE)
        box.pack(fill=tk.X, padx=8, pady=(2, 4))

        row = tk.Frame(box, bg="#1e1e1e")
        row.pack(fill=tk.X, padx=6, pady=(4, 2))

        tk.Label(row, text="Nombre:", fg="white", bg="#1e1e1e",
                 font=("Segoe UI", 9)).pack(side=tk.LEFT)
        self.var_name = tk.StringVar(value="valor_1")
        tk.Entry(row, textvariable=self.var_name, width=12,
                 font=("Segoe UI", 9)).pack(side=tk.LEFT, padx=5)

        tk.Label(row, text="Min:", fg="#aaa", bg="#1e1e1e",
                 font=("Segoe UI", 9)).pack(side=tk.LEFT, padx=(6, 2))
        self.var_min = tk.StringVar(value="")
        tk.Entry(row, textvariable=self.var_min, width=7,
                 font=("Segoe UI", 9)).pack(side=tk.LEFT)

        tk.Label(row, text="Max:", fg="#aaa", bg="#1e1e1e",
                 font=("Segoe UI", 9)).pack(side=tk.LEFT, padx=(6, 2))
        self.var_max = tk.StringVar(value="")
        tk.Entry(row, textvariable=self.var_max, width=7,
                 font=("Segoe UI", 9)).pack(side=tk.LEFT)

        tk.Label(row, text="(opcional)", fg="#555", bg="#1e1e1e",
                 font=("Segoe UI", 8)).pack(side=tk.LEFT, padx=4)

        self.roi_list = tk.Listbox(box, bg="#2a2a2a", fg="white",
                                    selectbackground="#3a7bd5", height=3,
                                    font=("Segoe UI", 9))
        self.roi_list.pack(fill=tk.X, padx=6, pady=(0, 4))

        tk.Button(box, text="🗑  Eliminar ROI seleccionado",
                   command=lambda: self._cb.get("on_delete_roi",
                                                lambda i: None)(self.roi_list.curselection()),
                   bg="#922b21", fg="white", font=("Segoe UI", 9),
                   relief=tk.FLAT, padx=8, pady=4).pack(pady=(0, 4))

        self.lbl_ocr_raw = tk.Label(box, text="OCR raw: —", fg="#aaa",
                                     bg="#1e1e1e", font=("Courier", 8))
        self.lbl_ocr_raw.pack(padx=6, pady=(0, 6))

    # ──────────────────────────── API pública ────────────────────────────────

    def load_video(self, fps: float, total_frames: int, w: int, h: int) -> None:
        self.frame_scale = min(MAX_W / w, MAX_H / h)
        self.disp_w = int(w * self.frame_scale)
        self.disp_h = int(h * self.frame_scale)
        self.canvas.config(width=self.disp_w, height=self.disp_h)
        self.slider.config(to=total_frames - 1)
        self._fps = fps

    def render(self, frame: np.ndarray, rois: list[dict],
               anchor_orig: tuple | None, tracked_offset: tuple[int, int] = (0, 0)) -> None:
        self._current_frame = frame
        dy, dx = tracked_offset
        s = self.frame_scale

        disp = cv2.resize(frame, (self.disp_w, self.disp_h))
        disp = cv2.cvtColor(disp, cv2.COLOR_BGR2RGB)

        if anchor_orig is not None:
            ay1, ay2, ax1, ax2 = anchor_orig
            cv2.rectangle(disp,
                          (int((ax1 + dx) * s), int((ay1 + dy) * s)),
                          (int((ax2 + dx) * s), int((ay2 + dy) * s)),
                          ANCHOR_COLOR, 2)
            cv2.putText(disp, "ANCHOR",
                        (int((ax1 + dx) * s) + 2, max(int((ay1 + dy) * s) - 4, 12)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, ANCHOR_COLOR, 1, cv2.LINE_AA)

        for roi in rois:
            y1, y2, x1, x2 = roi["coords"]
            r, g, b = roi["color"]
            cv2.rectangle(disp,
                          (int((x1 + dx) * s), int((y1 + dy) * s)),
                          (int((x2 + dx) * s), int((y2 + dy) * s)),
                          (r, g, b), 2)
            cv2.putText(disp, roi["name"],
                        (int((x1 + dx) * s) + 2, max(int((y1 + dy) * s) - 4, 12)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, (r, g, b), 1, cv2.LINE_AA)

        self._photo = ImageTk.PhotoImage(Image.fromarray(disp))
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self._photo)

        if self._drawing and self._roi_start and self._roi_end:
            x0, y0 = self._roi_start
            x1, y1 = self._roi_end
            color = "#ffd700" if self.draw_mode == "anchor" else "#00cfff"
            self.canvas.create_rectangle(x0, y0, x1, y1,
                                          outline=color, width=2, dash=(6, 3))

    def set_draw_mode(self, mode: str) -> None:
        self.draw_mode = mode
        if mode == "anchor":
            self.btn_mode_anchor.config(bg="#d4ac0d", relief=tk.SUNKEN)
            self.btn_mode_roi.config(bg="#1a5276", relief=tk.FLAT)
            self.lbl_mode.config(
                text="Modo activo: ANCHOR — arrastra un área estática cerca del número",
                fg="#f1c40f")
        else:
            self.btn_mode_roi.config(bg="#2471a3", relief=tk.SUNKEN)
            self.btn_mode_anchor.config(bg="#7d6608", relief=tk.FLAT)
            self.lbl_mode.config(
                text="Modo activo: ROI — arrastra sobre el número que quieres leer",
                fg="#7fb3d3")

    def set_anchor_status(self, text: str, color: str = "#f1c40f") -> None:
        self.lbl_anchor_status.config(text=text, fg=color)

    def set_time_label(self, text: str) -> None:
        self.lbl_time.config(text=text)

    def update_ocr_raw(self, text: str) -> None:
        self.lbl_ocr_raw.config(text=f"OCR raw: {text[:70]}")

    def add_roi_entry(self, label: str, hex_color: str) -> None:
        self.roi_list.insert(tk.END, f"  {label}")
        self.roi_list.itemconfig(tk.END, fg=hex_color)

    def remove_roi_entry(self, idx: int) -> None:
        self.roi_list.delete(idx)

    def suggest_next_roi_name(self, current_name: str, total: int) -> None:
        try:
            num = int(current_name.split("_")[-1]) + 1
            self.var_name.set(f"valor_{num}")
        except ValueError:
            self.var_name.set(f"valor_{total + 1}")

    # ──────────────────────── eventos de ratón ───────────────────────────────

    def _on_press(self, e):
        if self._current_frame is not None:
            self._drawing = True
            self._roi_start = (e.x, e.y)
            self._roi_end   = (e.x, e.y)

    def _on_drag(self, e):
        if self._drawing:
            self._roi_end = (e.x, e.y)
            cb = self._cb.get("get_render_args")
            if cb and self._current_frame is not None:
                rois, anchor_orig = cb()
                self.render(self._current_frame, rois, anchor_orig)

    def _on_release(self, e):
        if not self._drawing or not self._roi_start:
            return
        self._drawing = False
        x0, y0 = self._roi_start
        x1, y1 = e.x, e.y

        if abs(x1 - x0) < 5 or abs(y1 - y0) < 5:
            return

        s = self.frame_scale
        oy1, oy2 = sorted([int(y0 / s), int(y1 / s)])
        ox1, ox2 = sorted([int(x0 / s), int(x1 / s)])

        def _parse(val: str) -> float | None:
            try:
                return float(val.strip())
            except ValueError:
                return None

        if self.draw_mode == "anchor":
            self._cb.get("on_anchor_drawn", lambda *_: None)(oy1, oy2, ox1, ox2)
        else:
            self._cb.get("on_roi_drawn", lambda *_: None)(
                oy1, oy2, ox1, ox2,
                self.var_name.get().strip(),
                _parse(self.var_min.get()),
                _parse(self.var_max.get()),
            )

    def _on_scrub_internal(self, val):
        self._cb.get("on_scrub", lambda _: None)(int(float(val)))
