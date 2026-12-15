from flask import Flask, render_template, request, send_from_directory
import pickle
import pandas as pd
import plotly.graph_objs as go
import os
from datetime import datetime, timedelta
from data.descripciones_empresas import obtener_descripcion_empresa
from data.sectores_empresas import obtener_sector_empresa
from data.escalas_volumen import obtener_escala_volumen
import subprocess
from data_processing import procesar_datos_empresa
from data.resumen_dividendos import obtener_resumen_dividendos
from datetime import datetime
from pathlib import Path

app = Flask(__name__)


from math import isfinite
from pathlib import Path

from decimal import Decimal, DecimalException, ROUND_HALF_UP
from comisiones_nc import calcular_comisiones

ARCHIVO_MODELO_NC = Path(__file__).resolve().parent / "data" / "Modelo_NC.pkl"

TIPOS_NOTA = {
    "iva_renta": "IVA/Renta",
    "isd": "ISD",
}


def cargar_modelos_nc():
    with ARCHIVO_MODELO_NC.open("rb") as archivo:
        contenido = pickle.load(archivo)

    # El archivo nuevo contiene un cotizador por tipo de nota.
    if isinstance(contenido, dict):
        return contenido

    # La versión anterior del aplicativo solo cotizaba ordinarias.
    return {"iva_renta": contenido}


# Ruta de los archivos CSV
datos_actualizados_path = 'data/datos_actualizados.csv'
acciones_combinadas_path = 'data/acciones_combinadas.csv'  # Archivo de datos de empresas
rendimiento_sector_financiero_path = pd.read_csv('data/rendimiento_sector_financiero_2024.csv')
rendimiento_sector_real_path = pd.read_csv('data/rendimiento_bolsas_2024.csv')
rendimiento_bolsas_path = pd.read_csv('data/rendimiento_sector_real_2024.csv')


# Verifica si el archivo existe
if not os.path.exists(acciones_combinadas_path):
    raise FileNotFoundError(f"El archivo {acciones_combinadas_path} no se encuentra. Verifica que los datos están combinados correctamente.")

# Leer los datos desde el archivo combinado
df_empresas = pd.read_csv(acciones_combinadas_path)

# Limpiar los datos de empresas
df_empresas.columns = df_empresas.columns.str.strip().str.upper()  # Asegurarse de que las columnas estén en mayúsculas
if 'FECHA' not in df_empresas.columns or 'EMISOR' not in df_empresas.columns or 'VALOR' not in df_empresas.columns:
    raise KeyError("Las columnas 'FECHA', 'EMISOR' o 'VALOR' no se encuentran en los datos. Verifique que los datos estén en el formato correcto.")

df_empresas['FECHA'] = pd.to_datetime(df_empresas['FECHA'], errors='coerce')
df_empresas = df_empresas.dropna(subset=['FECHA'])

# Filtrar por precio de cierre y tipo de acción
df_empresas = df_empresas[(df_empresas['PRECIO'].notnull()) & (df_empresas['VALOR'] == 'ACCIONES')]

# Definir las rutas a los archivos de datos
rendimiento_sector_financiero_path = 'data/rendimiento_sector_financiero_2024.csv'
rendimiento_bolsas_path = 'data/rendimiento_bolsas_2024.csv'
rendimiento_sector_real_path = 'data/rendimiento_sector_real_2024.csv'

# Leer los datos de los archivos de rendimiento
df_financiero = pd.read_csv(rendimiento_sector_financiero_path)
df_bolsas = pd.read_csv(rendimiento_bolsas_path)
df_real = pd.read_csv(rendimiento_sector_real_path)

# Convertir la columna 'RENDIMIENTO' a valores numéricos (eliminar el símbolo % y convertir a flotante)
df_financiero.columns = df_financiero.columns.str.strip().str.upper()  # Normalizar las columnas a mayúsculas
df_bolsas.columns = df_bolsas.columns.str.strip().str.upper()  # Normalizar las columnas a mayúsculas
df_real.columns = df_real.columns.str.strip().str.upper()  # Normalizar las columnas a mayúsculas

# Verificar que las columnas requeridas existan en cada DataFrame
required_columns = ['AÑO', 'EMISOR', 'RENDIMIENTO']

for df_name, df in [('Financiero', df_financiero), ('Bolsas', df_bolsas), ('Real', df_real)]:
    if not all(column in df.columns for column in required_columns):
        raise KeyError(f"Las columnas 'AÑO', 'EMISOR' o 'RENDIMIENTO' no se encuentran en los datos de {df_name}. Verifique que los datos estén en el formato correcto.")

# Limpiar y convertir la columna 'RENDIMIENTO' a valores numéricos
df_financiero['RENDIMIENTO'] = df_financiero['RENDIMIENTO'].str.replace('%', '', regex=False).astype(float) / 100
df_bolsas['RENDIMIENTO'] = df_bolsas['RENDIMIENTO'].str.replace('%', '', regex=False).astype(float) / 100
df_real['RENDIMIENTO'] = df_real['RENDIMIENTO'].str.replace('%', '', regex=False).astype(float) / 100

def format_date(date_obj):
    return date_obj.strftime('%d/%m/%Y')

def format_price(price):
    return "{:.2f}".format(price)

@app.route('/')
def home():
    # Mismos identificadores que en el directorio de empresas.
    emisores = {
        'CORPORACION FAVORITA C.A.': 'Corporación Favorita',
        'BANCO BOLIVARIANO C.A.': 'Banco Bolivariano',
        'BANCO DEL AUSTRO': 'Banco del Austro',
        'BANCO GUAYAQUIL S.A.': 'Banco Guayaquil',
        'BANCO PICHINCHA C.A.': 'Banco Pichincha',
        'BEVERAGE BRAND PATENTS SA': 'Beverage Brand Patents',
        'BOLSA DE VALORES DE GUAYAQUIL': 'Bolsa de Guayaquil',
        'BOLSA DE VALORES DE QUITO': 'Bolsa de Quito',
        'BRIKAPITAL SA': 'Brikapital',
        'CERVECERIA NACIONAL CN S A': 'Cervecería Nacional',
        'CONCLINA C A  CIA CONJU CLINICO NACIONAL': 'Conclina',
        'CONTINENTAL TIRE ANDINA S A': 'Continental Tire Andina',
        'CRIDESA': 'Cridesa',
        'HOLCIM ECUADOR S.A.': 'Holcim Ecuador',
        'INDUSTRIAS ALES': 'Industrias Ales',
        'INVERSANCARLOS': 'Inversancarlos',
        'BANCO DE LA PRODUCCION S.A . PRODUBANCO': 'Produbanco',
        'SAN CARLOS SOC. AGR. IND.': 'San Carlos',
    }
    fichas = []
    for nombre, etiqueta in emisores.items():
        ficha = ficha_portada(nombre)
        if ficha:
            fichas.append(dict(ficha, nombre=nombre, etiqueta=etiqueta))
    return render_template('index.html', fichas=fichas)


def ficha_portada(nombre):
    """Hasta 90 fechas de negociación por emisor."""
    serie = df_empresas.loc[(df_empresas.EMISOR == nombre) & (df_empresas.PRECIO > 0), ['FECHA', 'PRECIO']].sort_values('FECHA')
    serie = serie.drop_duplicates('FECHA', keep='last').tail(90)
    ficha = None
    if len(serie) > 1:
        fechas, precios = serie.FECHA, serie.PRECIO
        minimo, maximo = precios.min(), precios.max()
        rango = maximo - minimo
        puntos = []
        for fecha, precio in zip(fechas, precios):
            x = 440 * ((fecha - fechas.iloc[0]) / (fechas.iloc[-1] - fechas.iloc[0]))
            y = 110 - 100 * (precio - minimo) / rango if rango else 60
            puntos.append(f'{x:.2f},{y:.2f}')
        ficha = dict(serie=' '.join(puntos), y=y, precio=f'{precios.iloc[-1]:.2f}'.replace('.', ','),
                     inicio=fechas.iloc[0].strftime('%d/%m/%Y'), fin=fechas.iloc[-1].strftime('%d/%m/%Y'),
                     bajo=f'{minimo:.2f}'.replace('.', ','), alto=f'{maximo:.2f}'.replace('.', ','))
    return ficha
    

@app.route('/empresa/<company>')
def show_company(company):
    company = company.replace('-', ' ').upper()  # Asegurarse de que el formato del nombre sea correcto
    company_data = df_empresas[df_empresas['EMISOR'] == company]

    if company_data.empty:
        return render_template('empresa.html', company=company, profile={}, max_quotes=[], min_quotes=[], graph="")
    
    # Un punto por emisor y jornada, ya consolidado en combine_data.py.
    company_data_precio = company_data.sort_values('FECHA')
    diario = company_data_precio
    # Conservar las jornadas de volumen aun cuando su precio no sea válido.
    company_data = diario.loc[diario.PRECIO > 0]
    fechas_grafico = diario.FECHA.dt.strftime('%Y-%m-%d').tolist()
    precios_grafico = [float(v) if v > 0 else None for v in diario.PRECIO]
    # La ficha usa la misma serie consolidada del 05.2. Los controles y
    # las escalas por intervalo están en static/js/portal.js.
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=fechas_grafico, y=precios_grafico, connectgaps=False,
        mode='lines', name='Precio', line=dict(color='#07549C', width=2.4),
        hoverinfo='none'))
    if 'VALOR EFECTIVO DIARIO' in diario.columns:
        fig.add_trace(go.Bar(
            x=fechas_grafico, y=diario['ACCIONES'].astype(int).tolist(),
            yaxis='y2', name='Volumen diario', marker=dict(color='#70A9DF'),
            customdata=diario[['VALOR EFECTIVO DIARIO', 'OPERACIONES']].values.tolist(),
            hoverinfo='none'))
    else:
        fig.add_annotation(text='Ejecuta combine_data.py para consultar el volumen diario.',
                           xref='paper', yref='paper', x=0, y=0.1, showarrow=False)
    eje = dict(gridcolor='#E5ECF3', zeroline=False, fixedrange=True, nticks=5)
    fig.update_layout(
        height=415, margin=dict(l=60,r=22,t=12,b=42),
        plot_bgcolor='white', paper_bgcolor='white', showlegend=False,
        font=dict(family='Segoe UI, Arial, sans-serif',size=12,color='#45617B'),
        separators=',.', hovermode='x', hoverdistance=30, dragmode='pan',
        xaxis=dict(type='date', showgrid=False, showspikes=True, spikemode='across',
                   spikecolor='#7395B6',spikethickness=1,spikedash='dot',spikesnap='data'),
        yaxis=dict(**eje, domain=[0.32,1], tickformat=',.2f',automargin=True),
        yaxis2=dict(**eje, domain=[0,0.22], rangemode='tozero',tickformat='~s',automargin=True),
        bargap=0.12)
    config = dict(scrollZoom=True, responsive=True, displaylogo=False,
                  displayModeBar=False, doubleClick=False)
    graph = fig.to_html(full_html=False, config=config, div_id='serie-emisor')
    # Obtener la descripción y el sector de la empresa actual
    descripcion_empresa = obtener_descripcion_empresa(company)
    sector_empresa = obtener_sector_empresa(company)

    profile = {
        "Nombre": company,
        "Descripción": descripcion_empresa,
        "Sector": sector_empresa
    }
    # Calcular los índices financieros utilizando data_processing.py
    try:
        indices_financieros = procesar_datos_empresa(acciones_combinadas_path, company)
    except IndexError:
        indices_financieros = {}  # Manejar el caso donde no hay datos para procesar índices

    # Obtener las cotizaciones máximas y mínimas por año desde 2019 hasta 2024
    años = list(range(2020, 2026))
    max_quotes = []
    min_quotes = []

    for año in años:
        datos_año = company_data[company_data['FECHA'].dt.year == año]
        if not datos_año.empty:
            max_cotizacion = datos_año.loc[datos_año['PRECIO'].idxmax()]
            min_cotizacion = datos_año.loc[datos_año['PRECIO'].idxmin()]
            max_quotes.append({'AÑO': año, 'FECHA': format_date(max_cotizacion['FECHA']), 'PRECIO': format_price(max_cotizacion['PRECIO'])})
            min_quotes.append({'AÑO': año, 'FECHA': format_date(min_cotizacion['FECHA']), 'PRECIO': format_price(min_cotizacion['PRECIO'])})

    # Obtener la cotización máxima y mínima del último mes cerrado
    fecha_actual = datetime.now()
    año_actual = fecha_actual.year
    ultimo_mes_cerrado = (fecha_actual.replace(day=1) - timedelta(days=1)).month
    año_ultimo_mes_cerrado = fecha_actual.year if ultimo_mes_cerrado != 12 else fecha_actual.year - 1

    # Mapeo de los nombres de los meses en inglés a español
    meses = {
        'January': 'enero', 'February': 'febrero', 'March': 'marzo',
        'April': 'abril', 'May': 'mayo', 'June': 'junio',
        'July': 'julio', 'August': 'agosto', 'September': 'septiembre',
        'October': 'octubre', 'November': 'noviembre', 'December': 'diciembre'
    }

    nombre_mes_ultimo_cerrado = datetime(2022, ultimo_mes_cerrado, 1).strftime('%B')
    nombre_mes_ultimo_cerrado_es = meses.get(nombre_mes_ultimo_cerrado)

    datos_ultimo_mes = company_data[(company_data['FECHA'].dt.month == ultimo_mes_cerrado) & (company_data['FECHA'].dt.year == año_ultimo_mes_cerrado)]
    if not datos_ultimo_mes.empty:
        max_cotizacion_mes = datos_ultimo_mes.loc[datos_ultimo_mes['PRECIO'].idxmax()]
        min_cotizacion_mes = datos_ultimo_mes.loc[datos_ultimo_mes['PRECIO'].idxmin()]
        max_quotes.append({'AÑO': f'{nombre_mes_ultimo_cerrado_es.capitalize()} {año_ultimo_mes_cerrado}', 'FECHA': format_date(max_cotizacion_mes['FECHA']), 'PRECIO': format_price(max_cotizacion_mes['PRECIO'])})
        min_quotes.append({'AÑO': f'{nombre_mes_ultimo_cerrado_es.capitalize()} {año_ultimo_mes_cerrado}', 'FECHA': format_date(min_cotizacion_mes['FECHA']), 'PRECIO': format_price(min_cotizacion_mes['PRECIO'])})

    return render_template('empresa.html', company=company, profile=profile, max_quotes=max_quotes, min_quotes=min_quotes, graph=graph, indices_financieros=indices_financieros, obtener_resumen_dividendos=obtener_resumen_dividendos)

from flask import send_from_directory

@app.route('/js/scripts.js')
def servir_scripts_js():
    return send_from_directory('static/js', 'scripts.js')


from flask import render_template
from datetime import datetime

@app.route('/renta-variable')
def renta_variable():
    return render_template('renta_variable.html', fecha_actual=datetime.now().strftime("%d/%m/%Y"))


@app.route('/informacion-individual-por-empresa')
def informacion_individual_por_empresa():
    return render_template('Informacion_individual_por_empresa.html')


colores = {
    'BANCO PICHINCHA C.A.': '#F7B600',
    'BANCO BOLIVARIANO C.A.': '#004B87',
    'BANCO GUAYAQUIL S.A.': '#E12D84',
    'BANCO DE LA PRODUCCION S.A . PRODUBANCO': '#006B3F',
    'HOLCIM ECUADOR S.A.': '#0072C6',
    'SAN CARLOS SOC. AGR. IND.': '#006B3F',
    'CERVECERIA NACIONAL CN S A': '#E12D39',
    'BEVERAGE BRAND PATENTS SA': '#9E9E9E',
    'BOLSA DE VALORES DE QUITO': '#E12D2D',
    'BOLSA DE VALORES DE GUAYAQUIL': '#6EC2E8'
}

@app.route('/grafico-tres-empresas')
def grafico_tres_empresas():
    empresas = ['BANCO PICHINCHA C.A.', 'BANCO BOLIVARIANO C.A.', 'BANCO GUAYAQUIL S.A.', 'BANCO DE LA PRODUCCION S.A . PRODUBANCO']
    fig = go.Figure()

    for empresa in empresas:
        datos_empresa = df_financiero[df_financiero['EMISOR'] == empresa]
        fig.add_trace(go.Scatter(
            x=datos_empresa['AÑO'],
            y=datos_empresa['RENDIMIENTO'],
            mode='lines+markers',
            name=empresa,
            line=dict(color=colores[empresa])
        ))

    fig.update_layout(
        title='Tendencias de Rendimiento: Pichincha, Bolivariano y Guayaquil',
        xaxis_title='Año',
        yaxis_title='Rendimiento (%)',
        hovermode='x unified',
        legend=dict(x=0, y=1.2),
        xaxis=dict(
            tickmode='array',
            tickvals=[2020, 2021, 2022, 2023, 2024, 2025],
            ticktext=['2020', '2021', '2022', '2023', '2024']
        ),
        yaxis=dict(tickformat=".1%")
    )

    config = dict(
        scrollZoom=True,
        displayModeBar=True,
        modeBarButtonsToRemove=['zoom2d', 'select2d', 'lasso2d', 'zoomIn2d', 'zoomOut2d'],
        displaylogo=False
    )

    return fig.to_html(full_html=False, config=config)

@app.route('/grafico-bolsas')
def grafico_bolsas():
    empresas = ['BOLSA DE VALORES DE QUITO', 'BOLSA DE VALORES DE GUAYAQUIL']
    fig = go.Figure()

    for empresa in empresas:
        datos_empresa = df_bolsas[df_bolsas['EMISOR'] == empresa]
        fig.add_trace(go.Scatter(
            x=datos_empresa['AÑO'],
            y=datos_empresa['RENDIMIENTO'],
            mode='lines+markers',
            name=empresa,
            line=dict(color=colores[empresa])
        ))

    fig.update_layout(
        title='Tendencias de Rendimiento: Bolsas de Quito y Guayaquil',
        xaxis_title='Año',
        yaxis_title='Rendimiento (%)',
        hovermode='x unified',
        legend=dict(x=0, y=1.2),
        xaxis=dict(
            tickmode='array',
            tickvals=[2020, 2021, 2022, 2023, 2024],
            ticktext=['2020', '2021', '2022', '2023', '2024']
        ),
        yaxis=dict(tickformat=".1%")
    )

    config = dict(
        scrollZoom=True,
        displayModeBar=True,
        modeBarButtonsToRemove=['zoom2d', 'select2d', 'lasso2d', 'zoomIn2d', 'zoomOut2d'],
        displaylogo=False
    )

    return fig.to_html(full_html=False, config=config)


@app.route('/grafico-sector-real')
def grafico_sector_real():
    empresas = [
        'HOLCIM ECUADOR S.A.', 
        'SAN CARLOS SOC. AGR. IND.', 
        'CERVECERIA NACIONAL CN S A', 
        'BEVERAGE BRAND PATENTS SA',
        'CORPORACION FAVORITA C.A.',
        'CRIDESA'
    ]

    # Colores actualizados para cada empresa
    colores = {
        'HOLCIM ECUADOR S.A.': '#5BC0EB',  # Azul claro
        'SAN CARLOS SOC. AGR. IND.': '#00A859',  # Verde
        'CERVECERIA NACIONAL CN S A': '#FFD700',  # Amarillo
        'BEVERAGE BRAND PATENTS SA': '#A9A9A9',  # Gris
        'CORPORACION FAVORITA C.A.': '#FF0000',  # Rojo
        'CRIDESA': "#1E0341"  # Azul oscuro
    }

    fig = go.Figure()

    for empresa in empresas:
        datos_empresa = df_real[df_real['EMISOR'] == empresa]
        fig.add_trace(go.Scatter(
            x=datos_empresa['AÑO'],
            y=datos_empresa['RENDIMIENTO'],
            mode='lines+markers',
            name=empresa,
            line=dict(color=colores[empresa], width=2),
            marker=dict(color=colores[empresa], size=6)
        ))

    fig.update_layout(
        title='Tendencias de Rendimiento: Sector Real',
        xaxis_title='Año',
        yaxis_title='Rendimiento (%)',
        hovermode='x unified',
        legend=dict(x=0, y=1.2),
        xaxis=dict(
            tickmode='array',
            tickvals=[2020, 2021, 2022, 2023, 2024, 2025],
            ticktext=['2020', '2021', '2022', '2023', '2024']
        ),
        yaxis=dict(tickformat=".1%")
    )

    config = dict(
        scrollZoom=True,
        displayModeBar=True,
        modeBarButtonsToRemove=['zoom2d', 'select2d', 'lasso2d', 'zoomIn2d', 'zoomOut2d'],
        displaylogo=False
    )

    return fig.to_html(full_html=False, config=config)



@app.route('/submenu_renta_variable')
def submenu_renta_variable():
    return render_template('submenu_renta_variable.html')

@app.route('/calculadora-de-rendimientos')
def calculadora_de_rendimientos():
    return render_template('calculadora_de_rendimientos.html')


@app.route('/juntas-de-accionistas')
def juntas_de_accionistas():
    # Leer los datos desde el archivo combinado
    df_empresas = pd.read_csv(acciones_combinadas_path)

    df_empresas.columns = df_empresas.columns.str.strip().str.upper()
    if 'FECHA' not in df_empresas.columns or 'EMISOR' not in df_empresas.columns or 'VALOR' not in df_empresas.columns:
        raise KeyError("Las columnas necesarias no existen en los datos.")

    df_empresas['FECHA'] = pd.to_datetime(df_empresas['FECHA'], errors='coerce')
    df_empresas = df_empresas.dropna(subset=['FECHA'])

    df_empresas = df_empresas[(df_empresas['PRECIO'].notnull()) & (df_empresas['VALOR'] == 'ACCIONES')]

    # Leer los datos de rendimiento para el sector financiero
    df_rendimiento = pd.read_csv(rendimiento_sector_financiero_path)
    df_rendimiento.columns = df_rendimiento.columns.str.strip().str.upper()
    df_rendimiento['RENDIMIENTO'] = df_rendimiento['RENDIMIENTO'].str.replace('%', '', regex=False).astype(float) / 100

    # Generar los gráficos para cada sector
    grafico_tres_empresas_html = grafico_tres_empresas()
    grafico_bolsas_html = grafico_bolsas()
    grafico_sector_real_html = grafico_sector_real()

    # Renderizar el template de Juntas de Accionistas
    return render_template(
        'juntas_de_accionistas.html',
        grafico_tres_empresas=grafico_tres_empresas_html,
        grafico_bolsas=grafico_bolsas_html,
        grafico_sector_real=grafico_sector_real_html
    )


@app.route('/submenu_juntas_de_accionistas')
def submenu_juntas_de_accionistas():
    return render_template('submenu_juntas_de_accionistas.html')

@app.route('/junta_de_accionistas_2024')
def junta_de_accionistas_2024():
    # copia la lógica de la función original o llama a una función común que devuelva los gráficos
    grafico_tres_empresas_html = grafico_tres_empresas()
    grafico_bolsas_html = grafico_bolsas()
    grafico_sector_real_html = grafico_sector_real()
    return render_template(
        'juntas_de_accionistas_2024.html',
        grafico_tres_empresas=grafico_tres_empresas_html,
        grafico_bolsas=grafico_bolsas_html,
        grafico_sector_real=grafico_sector_real_html
    )

@app.route('/junta_de_accionistas_2025')
def junta_de_accionistas_2025():
    # copia la lógica de la función original o llama a una función común que devuelva los gráficos
    grafico_tres_empresas_html = grafico_tres_empresas()
    grafico_bolsas_html = grafico_bolsas()
    grafico_sector_real_html = grafico_sector_real()
    return render_template(
        'juntas_de_accionistas_2025.html',
        grafico_tres_empresas=grafico_tres_empresas_html,
        grafico_bolsas=grafico_bolsas_html,
        grafico_sector_real=grafico_sector_real_html
    )




@app.route('/data/<path:filename>')
def serve_data_file(filename):
    if filename != 'notas_credito_operaciones.csv':
        return '', 404
    return send_from_directory('data', filename)

def mostrar_cotizador_nc(cotizar=False):
    datos = request.form if cotizar else request.args
    tipo = datos.get("tipo_nota", "iva_renta")

    contexto = {
        "tipos_nota": TIPOS_NOTA,
        "tipo_nota": tipo,
        "fechas_cotizador": {},
        "resultado": None,
        "error": None,
        "prediction_text": None,
    }

    def responder_error(mensaje, estado):
        contexto["error"] = mensaje
        # La plantilla actual muestra los mensajes mediante prediction_text.
        contexto["prediction_text"] = mensaje
        return render_template("notas_de_credito.html", **contexto), estado

    if tipo not in TIPOS_NOTA:
        return responder_error("Selecciona IVA/Renta o ISD para cotizar.", 400)

    try:
        modelos = cargar_modelos_nc()
    except (OSError, EOFError, pickle.UnpicklingError):
        app.logger.exception("No se pudo cargar el modelo de notas de crédito.")
        return responder_error(
            "El cotizador está temporalmente fuera de servicio.", 503
        )

    contexto["fechas_cotizador"] = {
        clave: modelo.ultima_fecha.strftime("%d/%m/%Y")
        for clave, modelo in modelos.items()
        if clave in TIPOS_NOTA
    }

    if not cotizar:
        return render_template("notas_de_credito.html", **contexto)

    modelo = modelos.get(tipo)
    if modelo is None:
        return responder_error(
            f"El cotizador de {TIPOS_NOTA[tipo]} todavía no está disponible.",
            503,
        )

    try:
        nominal = float(datos.get("Valor_Nominal", ""))
    except ValueError:
        return responder_error("Ingresa un monto válido en dólares.", 400)

    if not isfinite(nominal) or nominal < 0.01:
        return responder_error("El monto debe ser de al menos USD 0,01.", 400)

    precio = float(modelo.predict([[nominal]])[0])
    valor_bruto = nominal * (precio / 100)

    if not isfinite(valor_bruto):
        return responder_error("El monto excede el rango de cálculo.", 400)

    fecha = contexto["fechas_cotizador"][tipo]
    contexto["resultado"] = {
        "valor_nominal": nominal,
        "precio_estimado": precio,
        "valor_bruto": valor_bruto,
        "fecha_datos": fecha,
    }

    resultado = contexto["resultado"]
    resultado["comisiones"] = None
    resultado["valor_neto_estimado"] = None
    resultado["aviso_comision"] = None

    try:
        cargos = calcular_comisiones(datos["Valor_Nominal"])
    except (OSError, KeyError, ValueError, DecimalException):
        app.logger.exception("No se pudo leer el tarifario de notas de crédito.")
        resultado["aviso_comision"] = (
            "El tarifario está temporalmente fuera de servicio."
        )
    else:
        if cargos is None:
            resultado["aviso_comision"] = (
                "Comisión por confirmar para este monto."
            )
        else:
            bruto_usd = Decimal(str(valor_bruto)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            resultado["valor_bruto"] = bruto_usd
            resultado["comisiones"] = cargos
            resultado["valor_neto_estimado"] = bruto_usd - cargos["total"]


    # Permite ver el resultado incluso con la plantilla anterior.
    def formatear_numero(valor):
        return f"{valor:,.2f}".translate(str.maketrans(",.", ".,"))

    contexto["prediction_text"] = (
        f"{TIPOS_NOTA[tipo]} · Precio estimado: {formatear_numero(precio)} %. "
        f"Valor estimado antes de comisiones: USD {formatear_numero(valor_bruto)}. "
        f"Datos de la BVQ hasta el {fecha}."
    )

    return render_template("notas_de_credito.html", **contexto)


@app.route("/notas-de-credito")
def notas_de_credito():
    return mostrar_cotizador_nc()


@app.route("/predict", methods=["POST"])
def predict():
    return mostrar_cotizador_nc(cotizar=True)


@app.cli.command("actualizar-acciones")
def actualizar_acciones_cli():
    import sys
    for script in ("update_data.py", "combine_data.py", "actualizar_variacion.py"):
        subprocess.run([sys.executable, script], cwd=Path(__file__).resolve().parent, check=True)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)

@app.route('/')
def index():
    return render_template('index.html')

