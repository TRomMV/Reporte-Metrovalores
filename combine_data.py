from decimal import Decimal
from pathlib import Path
from shutil import copy2
import pandas as pd

# Definir los nombres de las columnas esperados para todos los archivos
column_names = [
    'FECHA', 'EMISOR', 'VALOR', 'VALOR NOMINAL', 'PRECIO', 'NUMERO ACCIONES', 'VALOR EFECTIVO', 'PROCEDENCIA'
]

# Leer el archivo .csv con los datos de 2019 a 2022 usando skiprows para evitar filas innecesarias
file_path_2019_2024 = 'data/BVG-acciones.csv'
df_2019_2024 = pd.read_csv(file_path_2019_2024, encoding='latin1', skiprows=9, names=column_names)

# Eliminar columnas innecesarias (si existen)
df_2019_2024 = df_2019_2024.loc[:, ~df_2019_2024.columns.str.contains('^Unnamed')]

# Leer los archivos .csv con los datos de 2024 y 2025 sin skiprows
file_path_2025 = 'data/acciones_2025.csv'
file_path_2026 = 'data/acciones_2026.csv'
df_2025 = pd.read_csv(file_path_2025, encoding='latin1')
df_2026 = pd.read_csv(file_path_2026, encoding='latin1')

# Eliminar columnas innecesarias (si existen)
df_2025 = df_2025.loc[:, ~df_2025.columns.str.contains('^Unnamed')]
df_2026 = df_2026.loc[:, ~df_2026.columns.str.contains('^Unnamed')]

# Limpiar los datos
def clean_data(df, date_column):
    df.columns = df.columns.str.strip().str.upper()  # Asegurarse de que las columnas estén en mayúsculas
        # Unificar denominaciones históricas de Conclina
    df['EMISOR'] = df['EMISOR'].replace({
        'CONCLINA C A  CONJU CLINICO NACIONAL':
            'CONCLINA C A  CIA CONJU CLINICO NACIONAL',
        'CONCLINA C A CIA CONJU CLINICO NACIONAL':
            'CONCLINA C A  CIA CONJU CLINICO NACIONAL'
    })
    df[date_column] = pd.to_datetime(df[date_column], errors='coerce')
    df = df.dropna(subset=[date_column]).copy()
    df['PRECIO'] = df['PRECIO'].apply(lambda x: str(x).replace(',', '')).astype(float, errors='ignore')
    return df

# Limpiar los DataFrames
df_2019_2024 = clean_data(df_2019_2024, 'FECHA')
df_2025 = clean_data(df_2025, 'FECHA')
df_2026 = clean_data(df_2026, 'FECHA')

# Verificar que las columnas esperadas existen después de limpiar los datos
for df in [df_2019_2024, df_2025, df_2026]:
    if not all(col in df.columns for col in ['FECHA', 'EMISOR', 'VALOR']):
        raise KeyError("Las columnas 'FECHA', 'EMISOR' o 'VALOR' no se encuentran en los datos. Verifique que los datos estén en el formato correcto.")

# Filtrar los datos para incluir solo las filas con 'ACCIONES' en la columna 'VALOR'
df_2019_2024 = df_2019_2024[df_2019_2024['VALOR'].str.strip().str.upper() == 'ACCIONES']
df_2025 = df_2025[df_2025['VALOR'].str.strip().str.upper() == 'ACCIONES']
df_2026 = df_2026[df_2026['VALOR'].str.strip().str.upper() == 'ACCIONES']

# Renombrar columnas para que coincidan en todos los DataFrames
df_2019_2024 = df_2019_2024.rename(columns={'NUMERO ACCIONES': 'ACCIONES'})
df_2025 = df_2025.rename(columns={'NUMERO ACCIONES': 'ACCIONES'})
df_2026 = df_2026.rename(columns={'NUMERO ACCIONES': 'ACCIONES'})

# Seleccionar columnas comunes
common_columns = ['FECHA', 'EMISOR', 'VALOR', 'VALOR NOMINAL', 'PRECIO', 'ACCIONES', 'VALOR EFECTIVO', 'PROCEDENCIA']
df_2019_2024 = df_2019_2024[common_columns]
df_2025 = df_2025[common_columns]
df_2026 = df_2026[common_columns]

# Filtrar empresas de interés para 2019 a 2023
empresas_interes_2019_2024 = df_2019_2024['EMISOR'].unique()

# Filtrar empresas de interés para 2024 y 2025, incluyendo INDUSTRIAS CONTINENTAL TIRE ANDINA S.A.
empresas_interes = list(empresas_interes_2019_2024)
if 'CONTINENTAL TIRE ANDINA S.A.' not in empresas_interes:
    empresas_interes.append('CONTINENTAL TIRE ANDINA S A')
if 'INDUSTRIAS ALES C.A.' not in empresas_interes:
    empresas_interes.append('INDUSTRIAS ALES')
if 'INVERSANCARLOS S.A.' not in empresas_interes:
    empresas_interes.append('INVERSANCARLOS')
if 'BANCO DEL AUSTRO' not in empresas_interes:
    empresas_interes.append('BANCO DEL AUSTRO')
if 'BRIKAPITAL SA' not in empresas_interes:
    empresas_interes.append('BRIKAPITAL SA')
if 'CRIDESA' not in empresas_interes:
    empresas_interes.append('CRIDESA')

df_2025 = df_2025[df_2025['EMISOR'].isin(empresas_interes)]
df_2026 = df_2026[df_2026['EMISOR'].isin(empresas_interes)]

def seleccionar_precio_diario(operaciones):
    """Una operación por fecha y emisor. En empate gana la primera fila de origen."""
    datos = operaciones.copy().reset_index(drop=True)
    datos['FECHA'] = pd.to_datetime(datos['FECHA'], errors='raise').dt.normalize()
    campos = ['VALOR EFECTIVO', 'PRECIO', 'ACCIONES']
    for campo in campos:
        datos[campo] = pd.to_numeric(datos[campo].astype(str).str.replace(',', '', regex=False),
                                     errors='raise')
    claves = ['FECHA', 'EMISOR']
    if (datos.empty or datos[claves + campos].isna().any().any()
            or datos[campos].isin([float('inf'), -float('inf')]).any().any()
            or (datos['ACCIONES'] % 1 != 0).any() or (datos['ACCIONES'] < 0).any()):
        raise ValueError('Datos incompletos o inválidos. Se conserva el CSV anterior.')
    datos['ACCIONES'] = datos['ACCIONES'].astype('int64')
    # Sumar el efectivo publicado por cada operación, sin aplicar el precio
    # representativo a todas las acciones. Decimal evita errores de suma binaria.
    datos['_usd'] = datos['VALOR EFECTIVO'].map(lambda x: Decimal(str(x)))
    grupos = datos.groupby(claves, sort=True)
    indices = grupos['VALOR EFECTIVO'].idxmax()
    diario = datos.loc[indices].set_index(claves).drop(columns='_usd')
    diario['ACCIONES OPERACION'] = diario['ACCIONES']
    diario['ACCIONES'] = grupos['ACCIONES'].sum()
    diario['VALOR EFECTIVO DIARIO'] = grupos['_usd'].sum()
    diario['OPERACIONES'] = grupos.size()
    # PRECIO, VALOR EFECTIVO y PROCEDENCIA siguen siendo de la fila ganadora.
    return diario.reset_index()


if __name__ == '__main__':
    operaciones = pd.concat([df_2019_2024, df_2025, df_2026], ignore_index=True)
    combined_df = seleccionar_precio_diario(operaciones)
    destino = Path('data/acciones_combinadas.csv')
    temporal = destino.with_suffix('.tmp')
    if destino.exists():
        anterior = pd.read_csv(destino, usecols=['FECHA', 'EMISOR'], parse_dates=['FECHA'])
                # Reconocer las denominaciones históricas de Conclina
        # antes de comprobar la integridad del consolidado
        anterior['EMISOR'] = anterior['EMISOR'].replace({
            'CONCLINA C A  CONJU CLINICO NACIONAL':
                'CONCLINA C A  CIA CONJU CLINICO NACIONAL',
            'CONCLINA C A CIA CONJU CLINICO NACIONAL':
                'CONCLINA C A  CIA CONJU CLINICO NACIONAL'
        })
        claves = ['FECHA', 'EMISOR']
        faltantes = pd.MultiIndex.from_frame(anterior[claves]).difference(
            pd.MultiIndex.from_frame(combined_df[claves]))
        if len(faltantes):
            raise ValueError(f'Faltan {len(faltantes)} registros diarios previos. Revisa los archivos de origen antes de reemplazar el CSV.')
        respaldo = Path('respaldo_acciones')
        respaldo.mkdir(exist_ok=True)
        copy2(destino, respaldo / 'acciones_combinadas_anterior.csv')
    combined_df.to_csv(temporal, index=False)
    temporal.replace(destino)
    print(f"Volumen consolidado: {combined_df['ACCIONES'].sum():,} acciones | Efectivo total: USD {combined_df['VALOR EFECTIVO DIARIO'].sum():,.2f}")
    print(f'{len(operaciones)} operaciones | {len(combined_df)} precios diarios por mayor valor efectivo | Hasta {combined_df.FECHA.max():%d/%m/%Y}')
