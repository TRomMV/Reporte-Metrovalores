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
    return render_template('index.html')
    

@app.route('/empresa/<company>')
def show_company(company):
    company = company.replace('-', ' ').upper()  # Asegurarse de que el formato del nombre sea correcto
    company_data = df_empresas[df_empresas['EMISOR'] == company]

    if company_data.empty:
        return render_template('empresa.html', company=company, profile={}, max_quotes=[], min_quotes=[], graph="")
    
    # Filtrar por precio de cierre
    company_data_precio = company_data[company_data['PRECIO'].notnull()]

    # Resamplear para mostrar barras de volumen cada 5 días
    company_data_volumen = company_data.set_index('FECHA').resample('5D').sum().reset_index()

    # Crear gráfico de precios con barras de volumen
    fig = go.Figure()

    # Línea de precios
    fig.add_trace(go.Scatter(x=company_data_precio['FECHA'], y=company_data_precio['PRECIO'], mode='lines', name='Precio', line=dict(color='blue')))
    # Inicializar y2_range con un valor predeterminado
    y2_range = [0, 100]

    
    if 'ACCIONES' in company_data.columns:
        # Barras de volumen ajustadas según la empresa
        max_acciones = obtener_escala_volumen(company)
        y2_range = [0, max_acciones * 1.1]  # Ajustar el rango con un 10% más para mejorar la visibilidad
        fig.add_trace(go.Bar(x=company_data_volumen['FECHA'], y=company_data_volumen['ACCIONES'], name='Volumen', yaxis='y2', marker=dict(color='rgba(255, 99, 71, 0.25)')))  # Color suavizado


    # Configuración de la escala de tiempo
    # Configuración de la escala de tiempo: Por defecto un año y medio (18 meses) hacia atrás desde la fecha final
    fecha_fin = company_data_precio['FECHA'].max()
    fecha_inicio_auto = fecha_fin - timedelta(days=547)

    if company == "BANCO DEL AUSTRO":
        fecha_inicio_auto = max(fecha_inicio_auto, datetime(2024, 1, 1))
    elif company == "BEVERAGE BRAND PATENTS SA":
        fecha_inicio_auto = max(fecha_inicio_auto, datetime(2021, 1, 1))



    fig.update_layout(
        title=f'Precio y Volumen de {company}',
        xaxis_title='Fecha',
        yaxis_title='Precio',
        yaxis2=dict(
            title='Volumen',
            overlaying='y',
            side='right',
            showgrid=False,
            range=y2_range  # Aplicar el rango ajustado
        ),
        xaxis=dict(
            range=[fecha_inicio_auto, fecha_fin]
        ),
        hovermode='x unified',
        legend=dict(x=0, y=1.2),
        barmode='overlay',
        dragmode='pan'  # Permitir arrastrar el gráfico con el mouse
    )

    # Configuración del gráfico para habilitar el zoom con el scroll del mouse
    config = dict(
        scrollZoom=True,
        displayModeBar=True,
        modeBarButtonsToRemove=['zoom2d', 'select2d', 'lasso2d', 'zoomIn2d', 'zoomOut2d', 'autoScale2d', 'resetScale2d'],
        displaylogo=False
    )

    graph = fig.to_html(full_html=False, config=config)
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


@app.route('/update-data') 
def update_data(): 
    os.system('python update_data.py') 
    os.system('python combine_data.py') 
    os.system('python actualizar_variacion.py') 
    return "Data updated successfully!"


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)

@app.route('/')
def index():
    return render_template('index.html')

