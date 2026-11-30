"""
Generador de reportes Excel con formato corporativo estándar.

Estilo "empresa" clásico de Excel: encabezado azul marino con texto blanco,
filas alternadas, bordes finos grises, títulos del informe arriba, paneles
inmovilizados, autofiltro, formatos numéricos/fecha reales y fila de totales.
Se usa openpyxl directamente para controlar cada detalle del formato.
"""
from datetime import date, datetime
from io import BytesIO

from django.http import HttpResponse
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

# ---- Paleta corporativa (tonos estándar de Office) ----
AZUL_MARINO = '1F3864'
AZUL_ENCABEZADO = '1F4E78'
AZUL_CEBRA = 'EAF1FB'
GRIS_BORDE = 'BFBFBF'
GRIS_TEXTO = '595959'
VERDE_OK = 'E2EFDA'
VERDE_TXT = '375623'
ROJO_ALERTA = 'FCE4E4'
ROJO_TXT = '9C0006'
AMARILLO = 'FFF2CC'
AMARILLO_TXT = '7F6000'

FUENTE = 'Calibri'
_borde = Side(style='thin', color=GRIS_BORDE)
BORDE = Border(left=_borde, right=_borde, top=_borde, bottom=_borde)

# Formatos por tipo de columna
FORMATOS = {
    'texto': None,
    'entero': '#,##0',
    'moneda': '"$"#,##0',
    'fecha': 'DD/MM/YYYY',
    'fecha_hora': 'DD/MM/YYYY HH:MM:SS',
    'centro': None,
}
ALINEACION = {
    'texto': Alignment(horizontal='left', vertical='center', wrap_text=False),
    'entero': Alignment(horizontal='right', vertical='center'),
    'moneda': Alignment(horizontal='right', vertical='center'),
    'fecha': Alignment(horizontal='center', vertical='center'),
    'fecha_hora': Alignment(horizontal='center', vertical='center'),
    'centro': Alignment(horizontal='center', vertical='center'),
}

# Estilos semánticos opcionales por celda (p. ej. estado "Agotado" o "Error")
RESALTES = {
    'ok': (VERDE_OK, VERDE_TXT),
    'alerta': (ROJO_ALERTA, ROJO_TXT),
    'aviso': (AMARILLO, AMARILLO_TXT),
}


class Columna:
    """Definición de una columna del reporte."""

    def __init__(self, titulo, ancho=14, tipo='texto', total=False, resaltar=None):
        self.titulo = titulo
        self.ancho = ancho
        self.tipo = tipo
        self.total = total            # suma la columna en la fila de totales
        self.resaltar = resaltar      # callable(valor) -> 'ok' | 'alerta' | 'aviso' | None


def construir_libro(titulo, columnas, filas, hoja='Reporte', subtitulo='', usuario=None):
    """
    Crea un ``Workbook`` con formato corporativo.

    :param titulo: título principal del informe.
    :param columnas: lista de ``Columna``.
    :param filas: iterable de listas/tuplas con los valores en el orden de ``columnas``.
    :param hoja: nombre de la hoja.
    :param subtitulo: línea descriptiva bajo el título (filtros, alcance, etc.).
    :param usuario: ``User`` que genera el reporte (se muestra en la cabecera).
    """
    wb = Workbook()
    ws = wb.active
    ws.title = hoja[:31]
    ws.sheet_view.showGridLines = False
    n_cols = len(columnas)
    ultima_col = get_column_letter(n_cols)

    # ---- Cabecera del informe ----
    ws.merge_cells(f'A1:{ultima_col}1')
    ws['A1'] = 'CLÍNICA DENTAL MARÓ'
    ws['A1'].font = Font(name=FUENTE, size=10, bold=True, color=AZUL_ENCABEZADO)

    ws.merge_cells(f'A2:{ultima_col}2')
    ws['A2'] = titulo
    ws['A2'].font = Font(name=FUENTE, size=16, bold=True, color=AZUL_MARINO)
    ws.row_dimensions[2].height = 24

    generado = timezone.localtime().strftime('%d/%m/%Y %H:%M')
    autor = ''
    if usuario is not None and getattr(usuario, 'pk', None):
        autor = f' · Generado por: {usuario.get_full_name() or usuario.username}'
    ws.merge_cells(f'A3:{ultima_col}3')
    ws['A3'] = f'{subtitulo + " · " if subtitulo else ""}Fecha de emisión: {generado}{autor}'
    ws['A3'].font = Font(name=FUENTE, size=9, italic=True, color=GRIS_TEXTO)

    # Línea separadora bajo la cabecera
    for c in range(1, n_cols + 1):
        ws.cell(row=3, column=c).border = Border(bottom=Side(style='medium', color=AZUL_ENCABEZADO))

    # ---- Encabezados de columnas ----
    fila_enc = 5
    relleno_enc = PatternFill('solid', fgColor=AZUL_ENCABEZADO)
    for i, col in enumerate(columnas, start=1):
        celda = ws.cell(row=fila_enc, column=i, value=col.titulo)
        celda.font = Font(name=FUENTE, size=11, bold=True, color='FFFFFF')
        celda.fill = relleno_enc
        celda.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        celda.border = BORDE
        ws.column_dimensions[get_column_letter(i)].width = col.ancho
    ws.row_dimensions[fila_enc].height = 30

    # ---- Datos ----
    relleno_cebra = PatternFill('solid', fgColor=AZUL_CEBRA)
    fila = fila_enc
    for idx, valores in enumerate(filas):
        fila = fila_enc + 1 + idx
        for i, (col, valor) in enumerate(zip(columnas, valores), start=1):
            if isinstance(valor, datetime) and timezone.is_aware(valor):
                valor = timezone.localtime(valor).replace(tzinfo=None)
            celda = ws.cell(row=fila, column=i, value=valor)
            celda.font = Font(name=FUENTE, size=10, color='000000')
            celda.border = BORDE
            celda.alignment = ALINEACION.get(col.tipo, ALINEACION['texto'])
            if FORMATOS.get(col.tipo):
                celda.number_format = FORMATOS[col.tipo]
            if idx % 2 == 1:
                celda.fill = relleno_cebra
            if col.resaltar:
                clave = col.resaltar(valor)
                if clave in RESALTES:
                    fondo, texto = RESALTES[clave]
                    celda.fill = PatternFill('solid', fgColor=fondo)
                    celda.font = Font(name=FUENTE, size=10, bold=True, color=texto)
        ws.row_dimensions[fila].height = 18

    hay_datos = fila > fila_enc

    # ---- Fila de totales ----
    if hay_datos and any(c.total for c in columnas):
        fila_tot = fila + 1
        primera, ultima = fila_enc + 1, fila
        relleno_tot = PatternFill('solid', fgColor='D9E1F2')
        for i, col in enumerate(columnas, start=1):
            celda = ws.cell(row=fila_tot, column=i)
            celda.fill = relleno_tot
            celda.font = Font(name=FUENTE, size=10, bold=True, color=AZUL_MARINO)
            celda.border = Border(left=_borde, right=_borde, bottom=_borde,
                                  top=Side(style='double', color=AZUL_ENCABEZADO))
            celda.alignment = ALINEACION.get(col.tipo, ALINEACION['texto'])
            if col.total:
                letra = get_column_letter(i)
                celda.value = f'=SUBTOTAL(9,{letra}{primera}:{letra}{ultima})'
                if FORMATOS.get(col.tipo):
                    celda.number_format = FORMATOS[col.tipo]
        ws.cell(row=fila_tot, column=1, value='TOTAL').alignment = Alignment(horizontal='left', vertical='center')

    # ---- Comodidades de Excel ----
    ws.freeze_panes = ws.cell(row=fila_enc + 1, column=1)
    if hay_datos:
        ws.auto_filter.ref = f'A{fila_enc}:{ultima_col}{fila}'
    else:
        ws.cell(row=fila_enc + 1, column=1, value='Sin registros para los filtros seleccionados.').font = Font(
            name=FUENTE, size=10, italic=True, color=GRIS_TEXTO)

    # Configuración de impresión: horizontal, ajustado al ancho, títulos repetidos
    ws.page_setup.orientation = 'landscape'
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = f'{fila_enc}:{fila_enc}'
    ws.print_options.horizontalCentered = True
    ws.oddFooter.center.text = 'Página &P de &N'
    ws.oddFooter.right.text = 'Clínica Dental Maró'

    wb.properties.creator = 'SGI Clínica Dental Maró'
    wb.properties.title = titulo
    return wb


def respuesta_excel(wb, nombre_archivo):
    """Serializa el libro a una ``HttpResponse`` descargable."""
    buffer = BytesIO()
    wb.save(buffer)
    response = HttpResponse(
        buffer.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = f'attachment; filename="{nombre_archivo}"'
    return response


def a_fecha(valor):
    """Normaliza date/datetime a ``date`` (o None)."""
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    return None
