"""Gestión de configuración persistente y detección automática de Tesseract OCR."""

import os
import json
import shutil

import pytesseract
from tkinter import filedialog, messagebox

_ROOT_DIR    = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_CONFIG_FILE = os.path.join(_ROOT_DIR, "config.json")

_TESSERACT_COMMON_PATHS = [
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    os.path.expanduser(r"~\AppData\Local\Programs\Tesseract-OCR\tesseract.exe"),
]


def load_config() -> dict:
    if os.path.exists(_CONFIG_FILE):
        with open(_CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_config(key: str, value) -> None:
    cfg = load_config()
    cfg[key] = value
    with open(_CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)


def find_tesseract() -> str | None:
    """Busca tesseract.exe en: config guardada → rutas comunes → PATH del sistema."""
    saved = load_config().get("tesseract_cmd", "")
    if saved and os.path.exists(saved):
        return saved
    for path in _TESSERACT_COMMON_PATHS:
        if os.path.exists(path):
            return path
    return shutil.which("tesseract")


def setup_tesseract(parent_widget) -> bool:
    """Configura pytesseract. Si no encuentra el ejecutable, abre un diálogo.
    Devuelve True si queda listo para usarse."""
    path = find_tesseract()
    if path:
        pytesseract.pytesseract.tesseract_cmd = path
        return True

    messagebox.showwarning(
        "Tesseract no encontrado",
        "No se encontró Tesseract OCR en rutas comunes.\n\n"
        "Ubica el archivo tesseract.exe manualmente.\n"
        "Si no lo tienes instalado, descárgalo desde:\n"
        "https://github.com/UB-Mannheim/tesseract/wiki",
        parent=parent_widget,
    )
    path = filedialog.askopenfilename(
        title="Seleccionar tesseract.exe",
        filetypes=[("Tesseract", "tesseract.exe"), ("Ejecutables", "*.exe")],
        parent=parent_widget,
    )
    if path and os.path.exists(path):
        pytesseract.pytesseract.tesseract_cmd = path
        save_config("tesseract_cmd", path)
        return True
    return False
