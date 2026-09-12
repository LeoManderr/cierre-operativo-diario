#!/usr/bin/env python3
"""
cierre_diario.py
-----------------
Prototipo personal de automatización para el cierre operativo diario de una
pizzería ficticia. Lee pedidos_del_dia.csv, valida cada pedido, calcula la
facturación válida, agrupa las ventas por medio de pago, identifica los
productos más vendidos y separa los pedidos con problemas (pendientes,
cancelados o con datos inconsistentes/faltantes) para su revisión manual.

Datos completamente ficticios. No representa una implementación real para
ninguna empresa.

Salidas (en la carpeta outputs/):
- reporte_cierre_diario.md
- pedidos_para_revisar.csv
- registro_ejecucion.txt

Ejecución:
    python cierre_diario.py
"""

from __future__ import annotations

import csv
import sys
import traceback
from collections import defaultdict
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
INPUT_CSV = BASE_DIR / "pedidos_del_dia.csv"
OUTPUT_DIR = BASE_DIR / "outputs"
REPORTE_MD = OUTPUT_DIR / "reporte_cierre_diario.md"
REVISAR_CSV = OUTPUT_DIR / "pedidos_para_revisar.csv"
REGISTRO_TXT = OUTPUT_DIR / "registro_ejecucion.txt"

REQUIRED_FIELDS = [
    "id_pedido", "fecha", "hora", "cliente", "producto",
    "cantidad", "precio_unitario", "total", "medio_pago", "estado",
]
NUMERIC_FIELDS = ["cantidad", "precio_unitario", "total"]
VALID_ESTADOS = {"completado", "pendiente", "cancelado"}
VALID_MEDIOS = {"efectivo", "transferencia", "tarjeta"}
TOLERANCIA = 0.01  # tolerancia para redondeos de centavos


class ErrorDeDatos(Exception):
    """Error esperado relacionado con el contenido o formato del CSV."""


def leer_pedidos(path: Path) -> list[dict]:
    """Lee el CSV de pedidos y valida que existan las columnas requeridas."""
    if not path.exists():
        raise ErrorDeDatos(f"No se encontró el archivo de pedidos: {path}")

    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        columnas = reader.fieldnames or []
        faltantes = [c for c in REQUIRED_FIELDS if c not in columnas]
        if faltantes:
            raise ErrorDeDatos(
                f"El CSV no tiene las columnas requeridas: {', '.join(faltantes)}"
            )
        filas = list(reader)

    if not filas:
        raise ErrorDeDatos("El archivo de pedidos no contiene registros.")

    return filas


def parsear_numero(valor: str | None):
    """Convierte un string a float. Devuelve None si está vacío o no es numérico."""
    if valor is None:
        return None
    valor = valor.strip()
    if valor == "":
        return None
    try:
        return float(valor)
    except ValueError:
        return None


def validar_pedido(fila: dict):
    """
    Valida un pedido individual.
    Devuelve (es_valido_para_facturar, motivos, cantidad, precio, total).
    """
    motivos = []

    campos_vacios = [c for c in REQUIRED_FIELDS if (fila.get(c) or "").strip() == ""]
    if campos_vacios:
        motivos.append(f"Campos faltantes: {', '.join(campos_vacios)}")

    estado = (fila.get("estado") or "").strip().lower()
    if estado and estado not in VALID_ESTADOS:
        motivos.append(f"Estado desconocido: '{fila.get('estado')}'")

    medio = (fila.get("medio_pago") or "").strip().lower()
    if medio and medio not in VALID_MEDIOS:
        motivos.append(f"Medio de pago desconocido: '{fila.get('medio_pago')}'")

    cantidad = parsear_numero(fila.get("cantidad"))
    precio = parsear_numero(fila.get("precio_unitario"))
    total = parsear_numero(fila.get("total"))

    # Si el campo no estaba vacío pero no se pudo convertir, es un valor inválido
    for campo, valor_parseado, nombre in (
        ("cantidad", cantidad, "cantidad"),
        ("precio_unitario", precio, "precio_unitario"),
        ("total", total, "total"),
    ):
        crudo = (fila.get(campo) or "").strip()
        if crudo != "" and valor_parseado is None:
            motivos.append(f"Valor numérico inválido en '{nombre}': '{crudo}'")

    total_coincide = None
    if cantidad is not None and precio is not None and total is not None:
        esperado = round(cantidad * precio, 2)
        total_coincide = abs(round(total, 2) - esperado) <= TOLERANCIA
        if not total_coincide:
            motivos.append(
                f"Total inconsistente: {cantidad:g} x {precio:g} = {esperado:g}, "
                f"informado {total:g}"
            )

    if estado == "pendiente":
        motivos.append("Pedido pendiente (no se factura hasta confirmarse)")
    if estado == "cancelado":
        motivos.append("Pedido cancelado (no se factura)")

    es_valido = (
        not campos_vacios
        and estado == "completado"
        and medio in VALID_MEDIOS
        and total_coincide is True
    )

    return es_valido, motivos, cantidad, precio, total


def procesar(filas: list[dict]) -> dict:
    """Aplica la validación a todas las filas y agrega los resultados."""
    validos = []
    incidencias = []
    ventas_por_medio = defaultdict(float)
    unidades_por_producto = defaultdict(float)
    facturacion_valida = 0.0

    for fila in filas:
        es_valido, motivos, cantidad, precio, total = validar_pedido(fila)
        if es_valido:
            validos.append(fila)
            medio = fila["medio_pago"].strip().lower()
            producto = fila["producto"].strip()
            ventas_por_medio[medio] += total
            unidades_por_producto[producto] += cantidad
            facturacion_valida += total
        else:
            fila_revision = dict(fila)
            fila_revision["motivo_revision"] = (
                "; ".join(motivos) if motivos else "No cumple los criterios de cierre"
            )
            incidencias.append(fila_revision)

    ranking_productos = sorted(
        unidades_por_producto.items(), key=lambda item: item[1], reverse=True
    )

    return {
        "total_filas": len(filas),
        "validos": validos,
        "incidencias": incidencias,
        "ventas_por_medio": dict(ventas_por_medio),
        "ranking_productos": ranking_productos,
        "facturacion_valida": facturacion_valida,
    }


def formatear_moneda(valor: float) -> str:
    return f"${valor:,.2f}"


def escribir_reporte_md(resultado: dict, path: Path) -> None:
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    validos = resultado["validos"]
    incidencias = resultado["incidencias"]

    lineas = []
    lineas.append("# Reporte de Cierre Diario — Pizzería (prototipo, datos ficticios)")
    lineas.append("")
    lineas.append(f"Generado: {ahora}")
    lineas.append("")
    lineas.append("## Resumen general")
    lineas.append("")
    lineas.append(f"- Pedidos procesados: {resultado['total_filas']}")
    lineas.append(f"- Pedidos válidos (facturables): {len(validos)}")
    lineas.append(f"- Pedidos con incidencias (revisar): {len(incidencias)}")
    lineas.append(f"- **Facturación válida del día: {formatear_moneda(resultado['facturacion_valida'])}**")
    lineas.append("")
    lineas.append(
        "> La facturación válida incluye únicamente pedidos completados, "
        "con todos los datos presentes y cuyo total coincide con "
        "cantidad × precio_unitario. Los pedidos pendientes, cancelados o "
        "con errores no se incluyen."
    )
    lineas.append("")

    lineas.append("## Ventas por medio de pago (solo pedidos válidos)")
    lineas.append("")
    lineas.append("| Medio de pago | Total |")
    lineas.append("|---|---|")
    if resultado["ventas_por_medio"]:
        for medio, total in sorted(
            resultado["ventas_por_medio"].items(), key=lambda x: x[1], reverse=True
        ):
            lineas.append(f"| {medio.capitalize()} | {formatear_moneda(total)} |")
    else:
        lineas.append("| (sin datos válidos) | - |")
    lineas.append("")

    lineas.append("## Productos más vendidos (unidades, solo pedidos válidos)")
    lineas.append("")
    lineas.append("| Producto | Unidades vendidas |")
    lineas.append("|---|---|")
    if resultado["ranking_productos"]:
        for producto, unidades in resultado["ranking_productos"]:
            lineas.append(f"| {producto} | {unidades:g} |")
    else:
        lineas.append("| (sin datos válidos) | - |")
    lineas.append("")

    lineas.append("## Pedidos con incidencias")
    lineas.append("")
    if incidencias:
        lineas.append("| id_pedido | estado | motivo |")
        lineas.append("|---|---|---|")
        for fila in incidencias:
            lineas.append(
                f"| {fila.get('id_pedido', '(sin id)')} | "
                f"{fila.get('estado', '(vacío)')} | {fila['motivo_revision']} |"
            )
        lineas.append("")
        lineas.append(
            "Ver detalle completo en `pedidos_para_revisar.csv`."
        )
    else:
        lineas.append("No se detectaron incidencias en el día.")
    lineas.append("")

    path.write_text("\n".join(lineas), encoding="utf-8")


def escribir_revisar_csv(incidencias: list[dict], path: Path) -> None:
    columnas = REQUIRED_FIELDS + ["motivo_revision"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columnas)
        writer.writeheader()
        for fila in incidencias:
            writer.writerow({c: fila.get(c, "") for c in columnas})


def escribir_registro(
    path: Path,
    inicio: datetime,
    total_filas: int,
    validos: int,
    incidencias: int,
    estado_final: str,
    detalle_error: str | None = None,
) -> None:
    fin = datetime.now()
    lineas = [
        "REGISTRO DE EJECUCIÓN — cierre_diario.py",
        "-----------------------------------------",
        f"Fecha y hora de ejecución: {inicio.strftime('%Y-%m-%d %H:%M:%S')}",
        f"Fecha y hora de finalización: {fin.strftime('%Y-%m-%d %H:%M:%S')}",
        f"Filas procesadas: {total_filas}",
        f"Registros válidos: {validos}",
        f"Incidencias detectadas: {incidencias}",
        f"Resultado del proceso: {estado_final}",
    ]
    if detalle_error:
        lineas.append(f"Detalle del error: {detalle_error}")
    path.write_text("\n".join(lineas) + "\n", encoding="utf-8")


def main() -> int:
    inicio = datetime.now()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    try:
        filas = leer_pedidos(INPUT_CSV)
        resultado = procesar(filas)

        escribir_reporte_md(resultado, REPORTE_MD)
        escribir_revisar_csv(resultado["incidencias"], REVISAR_CSV)
        escribir_registro(
            REGISTRO_TXT,
            inicio,
            total_filas=resultado["total_filas"],
            validos=len(resultado["validos"]),
            incidencias=len(resultado["incidencias"]),
            estado_final="OK - proceso finalizado correctamente",
        )

        print(f"Filas procesadas: {resultado['total_filas']}")
        print(f"Pedidos válidos: {len(resultado['validos'])}")
        print(f"Incidencias: {len(resultado['incidencias'])}")
        print(f"Facturación válida: {formatear_moneda(resultado['facturacion_valida'])}")
        print(f"Reporte generado en: {REPORTE_MD}")
        return 0

    except ErrorDeDatos as e:
        print(f"ERROR de datos: {e}", file=sys.stderr)
        escribir_registro(
            REGISTRO_TXT, inicio, total_filas=0, validos=0, incidencias=0,
            estado_final="ERROR - proceso interrumpido por error de datos",
            detalle_error=str(e),
        )
        return 1

    except Exception as e:  # noqa: BLE001 - error inesperado, se registra y se corta
        print(f"ERROR inesperado: {e}", file=sys.stderr)
        traceback.print_exc()
        escribir_registro(
            REGISTRO_TXT, inicio, total_filas=0, validos=0, incidencias=0,
            estado_final="ERROR - proceso interrumpido por error inesperado",
            detalle_error=f"{type(e).__name__}: {e}",
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
