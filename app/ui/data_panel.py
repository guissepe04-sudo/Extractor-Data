"""Panel derecho: gráfica en tiempo real y tabla de datos extraídos."""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg


class DataPanel(tk.Frame):
    """Contiene la gráfica matplotlib y la tabla Treeview de datos."""

    def __init__(self, parent, **kwargs):
        super().__init__(parent, bg="#1e1e1e", **kwargs)
        self._build()

    # ─────────────────────────── construcción ────────────────────────────────

    def _build(self):
        # ── Gráfica ──────────────────────────────────────────────────────────
        chart_box = tk.LabelFrame(self, text=" Gráfica en tiempo real ",
                                   fg="white", bg="#1e1e1e",
                                   font=("Segoe UI", 9, "bold"),
                                   bd=1, relief=tk.GROOVE)
        chart_box.pack(fill=tk.BOTH, expand=True, padx=6, pady=4)

        self.fig, self.ax = plt.subplots(figsize=(5, 3), facecolor="#1e1e1e")
        self._style_ax()

        self.chart_canvas = FigureCanvasTkAgg(self.fig, chart_box)
        self.chart_canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        # ── Tabla ─────────────────────────────────────────────────────────────
        tbl_box = tk.LabelFrame(self, text=" Tabla de datos extraídos ",
                                 fg="white", bg="#1e1e1e",
                                 font=("Segoe UI", 9, "bold"),
                                 bd=1, relief=tk.GROOVE)
        tbl_box.pack(fill=tk.BOTH, expand=True, padx=6, pady=4)

        style = ttk.Style()
        style.configure("D.Treeview", background="#2a2a2a", foreground="white",
                         fieldbackground="#2a2a2a", rowheight=22, font=("Segoe UI", 9))
        style.configure("D.Treeview.Heading", background="#333", foreground="white",
                         font=("Segoe UI", 9, "bold"))
        style.map("D.Treeview", background=[("selected", "#3a7bd5")])

        self.tree = ttk.Treeview(tbl_box, show="headings", height=10,
                                   style="D.Treeview")
        vsb = ttk.Scrollbar(tbl_box, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)

    # ──────────────────────────── API pública ────────────────────────────────

    def set_columns(self, rois: list[dict]) -> None:
        cols = ["tiempo_s"] + [r["name"] for r in rois]
        self.tree["columns"] = cols
        for col in cols:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=max(90, len(col) * 10), anchor="center")

    def clear(self) -> None:
        for row in self.tree.get_children():
            self.tree.delete(row)
        self.ax.clear()
        self._style_ax()
        self.chart_canvas.draw()

    def add_row(self, row: dict, rois: list[dict]) -> None:
        cols = ["tiempo_s"] + [r["name"] for r in rois]
        values = ["—" if row.get(c) is None else str(row[c]) for c in cols]
        self.tree.insert("", 0, values=values)

    def update_chart(self, data: dict[str, list], rois: list[dict]) -> None:
        self.ax.clear()
        self._style_ax()
        for roi in rois:
            pts = [(t, v) for t, v in data.get(roi["name"], []) if v is not None]
            if pts:
                ts, vs = zip(*pts)
                r, g, b = roi["color"]
                self.ax.plot(ts, vs,
                              color=(r / 255, g / 255, b / 255),
                              label=roi["name"], linewidth=1.5,
                              marker=".", markersize=3)
        if any(len(v) > 0 for v in data.values()):
            self.ax.legend(facecolor="#2a2a2a", labelcolor="white",
                            fontsize=7, framealpha=0.8)
        self.fig.tight_layout()
        self.chart_canvas.draw()

    def export(self, data: dict[str, list], parent) -> None:
        if not data or all(len(v) == 0 for v in data.values()):
            messagebox.showwarning("Sin datos", "No hay datos para exportar.",
                                    parent=parent)
            return

        path = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel", "*.xlsx"), ("CSV", "*.csv")],
            initialfile="log_extraido.xlsx",
            parent=parent)
        if not path:
            return

        all_times, all_vals = None, {}
        for name, pts in data.items():
            if pts:
                ts, vs = zip(*pts)
                if all_times is None:
                    all_times = list(ts)
                all_vals[name] = list(vs)

        if all_times is None:
            return

        df = pd.DataFrame({"tiempo_s": all_times})
        for name, vals in all_vals.items():
            df[name] = (vals + [None] * len(df))[: len(df)]

        if path.endswith(".csv"):
            df.to_csv(path, index=False)
        else:
            df.to_excel(path, index=False)

        messagebox.showinfo("Exportado", f"Guardado en:\n{path}", parent=parent)

    # ─────────────────────────── helpers ─────────────────────────────────────

    def _style_ax(self) -> None:
        self.ax.set_facecolor("#2a2a2a")
        self.ax.tick_params(colors="#aaa", labelsize=7)
        for sp in self.ax.spines.values():
            sp.set_edgecolor("#444")
        self.ax.set_xlabel("Tiempo (s)", color="#aaa", fontsize=8)
        self.ax.set_ylabel("Valor", color="#aaa", fontsize=8)
        self.ax.grid(True, color="#3a3a3a", linestyle="--", linewidth=0.6)
