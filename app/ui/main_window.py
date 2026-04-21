"""Ventana principal: coordina el estado, los paneles y el hilo de extracción."""

import threading

import cv2
import numpy as np
import tkinter as tk
from tkinter import filedialog, messagebox

from app.constants import MAX_W, MAX_H, ROI_COLORS, EXPAND_STEP, EXPAND_MAX
from app.core.config  import setup_tesseract
from app.core.ocr     import read_candidates
from app.core.tracker import find_offset
from app.ui.video_panel  import VideoPanel
from app.ui.data_panel   import DataPanel
from app.ui.ocr_preview  import show_ocr_preview


class MainWindow:
    """Orquesta todos los componentes de la aplicación."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Extractor de Log de Video")
        self.root.configure(bg="#1e1e1e")
        self.root.geometry("1380x860")

        # ── Estado de video ───────────────────────────────────────────────────
        self.video_path:   str | None             = None
        self.cap:          cv2.VideoCapture | None = None
        self.fps           = 30.0
        self.total_frames  = 1
        self.current_frame: np.ndarray | None     = None

        # ── Estado de anchor ──────────────────────────────────────────────────
        self.anchor_template: np.ndarray | None = None
        self.anchor_orig:     tuple | None      = None
        self.anchor_offset    = (0, 0)

        # ── Estado de ROIs ────────────────────────────────────────────────────
        self.rois: list[dict] = []

        # ── Estado de extracción ──────────────────────────────────────────────
        self.running    = False
        self.data:       dict[str, list]  = {}
        self.last_valid: dict[str, float] = {}
        self._thread:    threading.Thread | None = None
        self._tess_ready = False

        self._build_ui()

    # ═══════════════════════════════════ UI ══════════════════════════════════

    def _build_ui(self):
        self._build_toolbar()
        self._build_body()

    def _build_toolbar(self):
        bar = tk.Frame(self.root, bg="#2a2a2a", height=52)
        bar.pack(fill=tk.X)

        def _btn(text, cmd, color, state=tk.NORMAL):
            return tk.Button(bar, text=text, command=cmd, bg=color, fg="white",
                             font=("Segoe UI", 10, "bold"), padx=10, pady=6,
                             relief=tk.FLAT, activebackground=color, state=state)

        _btn("📂  Abrir video",     self.open_video,       "#3a7bd5").pack(side=tk.LEFT, padx=8, pady=6)

        self.lbl_file = tk.Label(bar, text="Sin video cargado", fg="#777",
                                  bg="#2a2a2a", font=("Segoe UI", 9))
        self.lbl_file.pack(side=tk.LEFT)

        self.btn_start  = _btn("▶  Iniciar",        self.start_extraction, "#27ae60", tk.DISABLED)
        self.btn_start.pack(side=tk.LEFT, padx=8, pady=6)

        self.btn_stop   = _btn("■  Detener",         self.stop_extraction,  "#c0392b", tk.DISABLED)
        self.btn_stop.pack(side=tk.LEFT, pady=6)

        self.btn_export = _btn("💾  Exportar Excel", self._export,          "#8e44ad", tk.DISABLED)
        self.btn_export.pack(side=tk.LEFT, padx=8, pady=6)

        _btn("🔍  Probar OCR", self._test_ocr, "#555").pack(side=tk.LEFT, pady=6)

        self.lbl_status = tk.Label(bar, text="", fg="#f1c40f", bg="#2a2a2a",
                                    font=("Segoe UI", 9))
        self.lbl_status.pack(side=tk.RIGHT, padx=12)

    def _build_body(self):
        body = tk.PanedWindow(self.root, orient=tk.HORIZONTAL, bg="#1e1e1e",
                              sashwidth=5, sashrelief=tk.FLAT)
        body.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

        self.video_panel = VideoPanel(body, callbacks={
            "on_anchor_drawn":  self._on_anchor_drawn,
            "on_roi_drawn":     self._on_roi_drawn,
            "on_delete_roi":    self._on_delete_roi,
            "on_clear_anchor":  self._on_clear_anchor,
            "on_scrub":         self._on_scrub,
            "get_render_args":  lambda: (self.rois, self.anchor_orig),
        })
        body.add(self.video_panel, minsize=660)

        self.data_panel = DataPanel(body)
        body.add(self.data_panel, minsize=420)

    # ═══════════════════════════════ Video ═══════════════════════════════════

    def open_video(self):
        path = filedialog.askopenfilename(
            title="Seleccionar video",
            filetypes=[("Videos", "*.mp4 *.avi *.mov *.mkv *.wmv"), ("Todos", "*.*")])
        if not path:
            return

        if self.cap:
            self.cap.release()

        self.cap = cv2.VideoCapture(path)
        if not self.cap.isOpened():
            messagebox.showerror("Error", "No se pudo abrir el video.")
            return

        self.video_path   = path
        self.fps          = self.cap.get(cv2.CAP_PROP_FPS) or 30.0
        self.total_frames = max(1, int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT)))
        w = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        self.video_panel.load_video(self.fps, self.total_frames, w, h)
        fname = path.replace("\\", "/").split("/")[-1]
        self.lbl_file.config(text=fname)
        self.lbl_status.config(
            text=f"{self.total_frames} frames  •  {self.fps:.1f} fps  •  {w}×{h}")
        self.btn_start.config(state=tk.NORMAL)
        self._show_frame(0)

    def _show_frame(self, idx: int):
        if not self.cap:
            return
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ret, frame = self.cap.read()
        if not ret:
            return
        self.current_frame = frame
        self.video_panel.render(frame, self.rois, self.anchor_orig)
        self.video_panel.set_time_label(f"{idx / self.fps:.1f} s")

    def _on_scrub(self, idx: int):
        if self.cap and not self.running:
            self._show_frame(idx)

    # ═══════════════════════════════ Anchor ══════════════════════════════════

    def _on_anchor_drawn(self, y1, y2, x1, x2):
        if self.current_frame is None:
            return
        crop = self.current_frame[y1:y2, x1:x2]
        if crop.size == 0:
            return
        self.anchor_template = crop.copy()
        self.anchor_orig     = (y1, y2, x1, x2)
        self.anchor_offset   = (0, 0)
        self.video_panel.set_anchor_status(
            f"✅ Anchor definido  [{x1},{y1}]→[{x2},{y2}]  ({x2-x1}×{y2-y1} px)")
        self.video_panel.render(self.current_frame, self.rois, self.anchor_orig)

    def _on_clear_anchor(self):
        self.anchor_template = None
        self.anchor_orig     = None
        self.anchor_offset   = (0, 0)
        self.video_panel.set_anchor_status(
            "Sin anchor — los ROI usarán posición fija", color="#888")
        if self.current_frame is not None:
            self.video_panel.render(self.current_frame, self.rois, self.anchor_orig)

    # ════════════════════════════════ ROI ════════════════════════════════════

    def _on_roi_drawn(self, y1, y2, x1, x2, name, min_val, max_val):
        name = name or f"roi_{len(self.rois) + 1}"
        existing = {r["name"] for r in self.rois}
        base, n = name, 1
        while name in existing:
            n += 1
            name = f"{base}_{n}"

        color = ROI_COLORS[len(self.rois) % len(ROI_COLORS)]
        self.rois.append({"name": name, "coords": (y1, y2, x1, x2),
                          "color": color, "min_val": min_val, "max_val": max_val})

        r, g, b = color
        self.video_panel.add_roi_entry(
            f"{name}   [{x1},{y1}]→[{x2},{y2}]", f"#{r:02x}{g:02x}{b:02x}")
        self.video_panel.suggest_next_roi_name(name, len(self.rois))
        self.data_panel.set_columns(self.rois)

        if self.current_frame is not None:
            self.video_panel.render(self.current_frame, self.rois, self.anchor_orig)

    def _on_delete_roi(self, selection):
        if not selection:
            return
        idx = selection[0]
        self.rois.pop(idx)
        self.video_panel.remove_roi_entry(idx)
        self.data_panel.set_columns(self.rois)
        if self.current_frame is not None:
            self.video_panel.render(self.current_frame, self.rois, self.anchor_orig)

    # ══════════════════════════ Extracción ═══════════════════════════════════

    def start_extraction(self):
        if not self.cap:
            messagebox.showwarning("Sin video", "Carga un video primero.")
            return
        if not self.rois:
            messagebox.showwarning("Sin ROI", "Dibuja al menos una región de interés.")
            return

        if not self._tess_ready:
            self._tess_ready = setup_tesseract(self.root)
        if not self._tess_ready:
            messagebox.showerror("Tesseract requerido",
                                  "Instala Tesseract OCR y vuelve a intentarlo.")
            return

        self.running    = True
        self.data       = {r["name"]: [] for r in self.rois}
        self.last_valid = {}
        self.anchor_offset = (0, 0)

        self.data_panel.clear()
        self.data_panel.set_columns(self.rois)
        self.video_panel.progress_var.set(0)

        self.btn_start.config(state=tk.DISABLED)
        self.btn_stop.config(state=tk.NORMAL)
        self.btn_export.config(state=tk.DISABLED)

        self._thread = threading.Thread(target=self._extract_loop, daemon=True)
        self._thread.start()

    def stop_extraction(self):
        self.running = False
        self.btn_start.config(state=tk.NORMAL)
        self.btn_stop.config(state=tk.DISABLED)
        if any(len(v) > 0 for v in self.data.values()):
            self.btn_export.config(state=tk.NORMAL)

    def _extract_loop(self):
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        interval  = max(1, int(self.fps))
        frame_idx = 0
        sec       = 0

        while self.running:
            ret, frame = self.cap.read()
            if not ret:
                break

            if frame_idx % interval == 0:
                self.anchor_offset = find_offset(
                    frame, self.anchor_template,
                    self.anchor_orig, self.anchor_offset)
                dy, dx = self.anchor_offset

                row: dict  = {"tiempo_s": sec}
                last_raw   = ""

                for roi in self.rois:
                    val, raw = self._best_value(frame, roi, dy, dx)
                    row[roi["name"]] = val
                    self.data[roi["name"]].append((sec, val))
                    last_raw = raw

                pct = (frame_idx / self.total_frames) * 100
                self.root.after(0, self._update_ui,
                                frame.copy(), row, pct, sec, (dy, dx), last_raw)
                sec += 1

            frame_idx += 1

        self.root.after(0, self.stop_extraction)
        self.root.after(0, lambda: self.lbl_status.config(text="✅ Extracción completa"))
        self.root.after(0, lambda: self.data_panel.update_chart(self.data, self.rois))

    def _best_value(self, frame: np.ndarray, roi: dict,
                    dy: int, dx: int) -> tuple[float | None, str]:
        """Busca el valor en el ROI; si falla, expande progresivamente y elige
        el candidato más cercano al último valor válido."""
        fh, fw = frame.shape[:2]
        y1, y2, x1, x2 = roi["coords"]
        mn, mx  = roi.get("min_val"), roi.get("max_val")
        last    = self.last_valid.get(roi["name"])
        found:  list[tuple[float, float]] = []

        for attempt in range(EXPAND_MAX + 1):
            e   = attempt * EXPAND_STEP
            crop = frame[
                max(0, y1 + dy - e): min(fh, y2 + dy + e),
                max(0, x1 + dx - e): min(fw, x2 + dx + e),
            ]
            if crop.size == 0:
                continue

            candidates = read_candidates(crop)
            if mn is not None or mx is not None:
                candidates = [(v, c) for v, c in candidates
                              if (mn is None or v >= mn) and (mx is None or v <= mx)]
            if candidates:
                found = candidates
                expand_note = f" +{e}px" if e else ""
                break

        if not found:
            return None, "sin lectura"

        if last is not None:
            found.sort(key=lambda vc: abs(vc[0] - last))
        else:
            found.sort(key=lambda vc: -vc[1])

        best_val, best_conf = found[0]
        self.last_valid[roi["name"]] = best_val
        return best_val, f"{best_val}  [conf={best_conf:.0f}%{expand_note}]"

    def _update_ui(self, frame, row: dict, pct: float,
                   sec: int, offset: tuple, raw_text: str):
        dy, dx = offset
        self.video_panel.render(frame, self.rois, self.anchor_orig,
                                 tracked_offset=offset)
        self.video_panel.slider.set(sec * self.fps)
        self.video_panel.set_time_label(f"{sec} s")
        self.video_panel.progress_var.set(pct)
        self.video_panel.update_ocr_raw(raw_text)

        offset_txt = f"  offset ({dx:+d},{dy:+d})" if (dx or dy) else ""
        self.lbl_status.config(
            text=f"Procesando  t={sec} s  ({pct:.1f} %){offset_txt}")

        self.data_panel.add_row(row, self.rois)
        if sec % 3 == 0:
            self.data_panel.update_chart(self.data, self.rois)

    # ═══════════════════════ Acciones de toolbar ═════════════════════════════

    def _export(self):
        self.data_panel.export(self.data, self.root)

    def _test_ocr(self):
        if self.current_frame is None:
            messagebox.showwarning("Sin frame",
                                    "Carga un video y navega al frame deseado.")
            return
        if not self.rois:
            messagebox.showwarning("Sin ROI", "Define al menos un ROI antes de probar.")
            return
        if not self._tess_ready:
            self._tess_ready = setup_tesseract(self.root)
        if not self._tess_ready:
            return
        show_ocr_preview(self.root, self.current_frame,
                          self.rois, self.anchor_offset)
