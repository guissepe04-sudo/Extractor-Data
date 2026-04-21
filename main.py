"""Punto de entrada de la aplicación."""

import tkinter as tk
from app.ui.main_window import MainWindow

if __name__ == "__main__":
    root = tk.Tk()
    MainWindow(root)
    root.mainloop()
