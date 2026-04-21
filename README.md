# Extractor de Log de Video

Herramienta de escritorio para extraer datos numéricos de videos grabados con celular
mediante OCR (reconocimiento óptico de caracteres). Exporta los datos a Excel o CSV.

---

## Características

- Carga cualquier video (MP4, AVI, MOV, MKV, WMV)
- Navegación frame a frame con scrubber
- Definición visual de **ROIs** (regiones de interés) arrastrando el mouse
- **Anchor de seguimiento**: compensa el movimiento de cámara mediante template matching
- OCR robusto con múltiples estrategias de preprocesamiento
- Expansión automática del ROI cuando no se detecta un valor
- Selección del candidato más cercano al último valor válido
- Filtro de rango por ROI (min / max opcionales)
- Gráfica en tiempo real y tabla de datos durante la extracción
- Exportación a `.xlsx` o `.csv`
- Ventana de diagnóstico OCR para ajustar ROIs

---

## Requisitos del sistema

| Componente | Versión mínima |
|---|---|
| Python | 3.11 |
| Tesseract OCR | 5.x |

### Instalar Tesseract OCR (Windows)

Descarga el instalador desde:
**https://github.com/UB-Mannheim/tesseract/wiki**

> La aplicación detecta automáticamente la ruta de instalación.
> Si no la encuentra, abre un diálogo para ubicar `tesseract.exe` manualmente
> y guarda la ruta en `config.json`.

---

## Instalación

```bash
# 1. Clonar o descomprimir el proyecto
cd video

# 2. Crear entorno virtual (recomendado)
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Linux / macOS

# 3. Instalar dependencias
pip install -r requirements.txt

# 4. Ejecutar
python main.py
```

---

## Uso rápido

1. **Abrir video** — botón 📂 o `Ctrl+O`
2. **Navegar** al frame donde se vea claramente el valor
3. *(Opcional)* Cambiar a modo **🟡 ANCHOR** y arrastrar sobre un área estática
   reconocible (borde de pantalla, ícono, etiqueta) para compensar el movimiento de cámara
4. Cambiar a modo **🔵 ROI**, escribir el nombre del valor, definir min/max si se conoce
   el rango, y arrastrar sobre el número en el video
5. Repetir el paso 4 para cada valor que se quiera registrar
6. Pulsar **▶ Iniciar** — los datos aparecen en la tabla y la gráfica en tiempo real
7. Al terminar, pulsar **💾 Exportar Excel**

### Botón 🔍 Probar OCR

Abre una ventana que muestra el recorte original y la imagen binarizada enviada
a Tesseract para cada ROI en el frame actual. Útil para ajustar la posición del ROI
si los resultados no son correctos.

---

## Estructura del proyecto

```
video/
├── main.py                  Punto de entrada
├── requirements.txt         Dependencias Python
├── README.md                Este archivo
├── config.json              Generado automáticamente (ruta de Tesseract)
└── app/
    ├── constants.py         Constantes globales (colores, tamaños, parámetros)
    ├── core/
    │   ├── config.py        Detección de Tesseract y configuración persistente
    │   ├── ocr.py           Preprocesamiento de imagen y lectura OCR
    │   └── tracker.py       Template matching para seguimiento del anchor
    └── ui/
        ├── main_window.py   Ventana principal — estado y coordinación
        ├── video_panel.py   Panel izquierdo — canvas, scrubber, ROI/anchor
        ├── data_panel.py    Panel derecho — gráfica y tabla
        └── ocr_preview.py  Diálogo de diagnóstico OCR
```

---

## Parámetros ajustables (`app/constants.py`)

| Parámetro | Valor por defecto | Descripción |
|---|---|---|
| `MAX_W` | 640 | Ancho máximo del canvas de video |
| `MAX_H` | 480 | Alto máximo del canvas de video |
| `EXPAND_STEP` | 6 px | Píxeles que se expande el ROI por intento |
| `EXPAND_MAX` | 4 | Número máximo de expansiones por frame |

---

## Solución de problemas

| Síntoma | Causa probable | Solución |
|---|---|---|
| `TesseractNotFoundError` | Tesseract no instalado o no en PATH | Instalar desde el enlace de arriba |
| Muchos `—` en la tabla | ROI mal posicionado o imagen borrosa | Usar 🔍 Probar OCR para diagnosticar |
| Valores incorrectos | Dígitos visualmente similares (8↔0) | Definir rango min/max en el ROI |
| Tracking perdido | Anchor poco distintivo | Elegir una zona con más contraste/textura |
