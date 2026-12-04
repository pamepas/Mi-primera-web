# -*- coding: utf-8 -*-
"""
Actualiza el valor del JUS de Catamarca en la pagina web.

Lee la tabla oficial del Poder Judicial de Catamarca
(https://juscatamarca.gob.ar/valores-h-jus/), toma el valor mas reciente,
y actualiza:
  - jus.json   (lo que lee la pagina en el navegador)
  - index.html (valor de respaldo, para cuando se abre el archivo local)

Uso:  python actualizar_jus.py
Salida: 0 si todo bien (haya cambiado o no), 1 si no se pudo leer la fuente.
"""

import json
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

URL = "https://juscatamarca.gob.ar/valores-h-jus/"
BASE = Path(__file__).resolve().parent
JUS_JSON = BASE / "jus.json"
INDEX = BASE / "index.html"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) EstudioJuridicoJAAQ/1.0"
ART = timezone(timedelta(hours=-3))  # hora de Argentina

MESES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]

FILA = re.compile(
    r'<div class="row">\s*<div class="date">\s*(\d{2}/\d{2}/\d{4})\s*</div>'
    r'\s*<div class="value">\s*\$?\s*([\d.,]+)\s*</div>'
)


def bajar_pagina() -> str:
    req = urllib.request.Request(URL, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=45) as r:
        return r.read().decode("utf-8", "replace")


def a_numero(texto: str) -> float:
    """Convierte '133.065,50' o '107,021.56' a 133065.5 / 107021.56."""
    limpio = texto.strip().replace("$", "").strip()
    # El ultimo separador seguido de 1 o 2 digitos es el decimal.
    m = re.search(r"[.,](\d{1,2})$", limpio)
    if not m:
        return float(re.sub(r"[.,]", "", limpio))
    decimal = m.group(1)
    entero = limpio[: m.start()]
    entero = re.sub(r"[.,]", "", entero)
    return float(entero + "." + decimal)


def formato_pesos(valor: float) -> str:
    s = f"{valor:,.2f}"  # 133,065.50
    return "$" + s.replace(",", "X").replace(".", ",").replace("X", ".")


def formato_fecha(iso: str) -> str:
    d = datetime.strptime(iso, "%Y-%m-%d")
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}"


def extraer_valor(html: str):
    filas = []
    for fecha, valor in FILA.findall(html):
        try:
            filas.append((datetime.strptime(fecha, "%d/%m/%Y"), a_numero(valor)))
        except ValueError:
            continue
    if not filas:
        return None
    filas.sort(key=lambda x: x[0])
    return filas[-1]


def leer_texto(ruta: Path) -> str:
    """Lee respetando los saltos de linea del archivo (CRLF en Windows, LF en Linux)."""
    with open(ruta, "r", encoding="utf-8", newline="") as f:
        return f.read()


def escribir_texto(ruta: Path, texto: str) -> None:
    with open(ruta, "w", encoding="utf-8", newline="") as f:
        f.write(texto)


def main() -> int:
    try:
        html = bajar_pagina()
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        print(f"ERROR: no se pudo bajar la pagina oficial: {e}")
        return 1

    ultimo = extraer_valor(html)
    if not ultimo:
        print("ERROR: no se encontro la tabla de valores del JUS en la pagina.")
        return 1

    fecha, valor = ultimo
    vigente_desde = fecha.strftime("%Y-%m-%d")
    hoy = datetime.now(ART).strftime("%Y-%m-%d")

    datos = {
        "valor": round(valor, 2),
        "vigente_desde": vigente_desde,
        "actualizado": hoy,
        "fuente": URL,
    }

    anterior = None
    if JUS_JSON.exists():
        try:
            anterior = json.loads(leer_texto(JUS_JSON))
        except json.JSONDecodeError:
            anterior = None

    escribir_texto(JUS_JSON, json.dumps(datos, ensure_ascii=False, indent=2) + "\n")

    texto_valor = formato_pesos(valor)
    texto_fecha = formato_fecha(vigente_desde)
    html_web = leer_texto(INDEX)
    nuevo = re.sub(
        r'(<div class="jus-valor" id="jus-valor">)([^<]*)(</div>)',
        lambda m: m.group(1) + texto_valor + m.group(3),
        html_web,
        count=1,
    )
    nuevo = re.sub(
        r'(<strong id="jus-desde">)([^<]*)(</strong>)',
        lambda m: m.group(1) + texto_fecha + m.group(3),
        nuevo,
        count=1,
    )

    # Montos calculados en JUS (consulta verbal = 1 JUS, escrita = 3 JUS, etc.)
    nuevo = re.sub(
        r'(<span class="monto" data-jus="([\d.]+)">)([^<]*)(</span>)',
        lambda m: m.group(1) + formato_pesos(valor * float(m.group(2))) + m.group(4),
        nuevo,
    )
    cambio_html = nuevo != html_web
    if cambio_html:
        escribir_texto(INDEX, nuevo)

    cambio = not anterior or anterior.get("valor") != datos["valor"] or anterior.get(
        "vigente_desde"
    ) != vigente_desde

    print("Valor del JUS leido de la fuente oficial")
    print(f"  fecha de vigencia : {fecha.strftime('%d/%m/%Y')}  ->  {vigente_desde}")
    print(f"  valor             : {texto_valor}")
    print(f"  actualizado       : {hoy}")
    if anterior:
        print(f"  valor anterior    : {formato_pesos(anterior.get('valor', 0))}")
    print(f"  jus.json          : {'actualizado' if cambio else 'sin cambios'}")
    print(f"  index.html        : {'actualizado' if cambio_html else 'sin cambios'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
