
import json
import os
from pathlib import Path

import pandas as pd
import psycopg
from dotenv import load_dotenv
from psycopg.types.json import Jsonb


# ---------------------------------------------------------
# CONFIGURACIÓN
# ---------------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_DIR / ".env")

DATA_DIR = PROJECT_DIR / "data"

RAW_DIR = DATA_DIR / "raw"
BRONZE_DIR = DATA_DIR / "bronze"
SILVER_DIR = DATA_DIR / "silver"
GOLD_DIR = DATA_DIR / "gold"

DB_CONFIG = {
    "host": os.getenv("POSTGRES_HOST", "localhost"),
    "port": int(os.getenv("POSTGRES_PORT", "5432")),
    "dbname": os.getenv("POSTGRES_DB", "bcrp_db"),
    "user": os.getenv("POSTGRES_USER", "bcrp_user"),
    "password": os.getenv("POSTGRES_PASSWORD"),
}


# ---------------------------------------------------------
# CONEXIÓN Y CREACIÓN DE TABLAS
# ---------------------------------------------------------

def create_tables(conn):
    with conn.cursor() as cur:
        cur.execute("""
            CREATE SCHEMA IF NOT EXISTS raw;
            CREATE SCHEMA IF NOT EXISTS bronze;
            CREATE SCHEMA IF NOT EXISTS silver;
            CREATE SCHEMA IF NOT EXISTS gold;

            CREATE TABLE IF NOT EXISTS raw.respuestas_api (
                archivo TEXT PRIMARY KEY,
                codigo_serie TEXT NOT NULL,
                payload JSONB NOT NULL,
                fecha_carga TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS bronze.indicadores (
                periodo TEXT NOT NULL,
                indicador TEXT NOT NULL,
                codigo_serie TEXT NOT NULL,
                nombre_serie TEXT,
                valor_original TEXT,
                valor DOUBLE PRECISION,
                fecha_extraccion TIMESTAMP,
                PRIMARY KEY (periodo, indicador)
            );

            CREATE TABLE IF NOT EXISTS silver.indicadores_mensuales (
                fecha DATE NOT NULL,
                indicador TEXT NOT NULL,
                codigo_serie TEXT,
                nombre_serie TEXT,
                valor DOUBLE PRECISION NOT NULL,
                PRIMARY KEY (fecha, indicador)
            );

            CREATE TABLE IF NOT EXISTS gold.mart_indicadores_macro (
                fecha DATE PRIMARY KEY,
                inflacion DOUBLE PRECISION NOT NULL,
                tipo_cambio DOUBLE PRECISION NOT NULL,
                tasa_referencia DOUBLE PRECISION NOT NULL,
                anio INTEGER NOT NULL,
                mes INTEGER NOT NULL
            );
        """)

    conn.commit()


# ---------------------------------------------------------
# CARGA RAW: RESPUESTAS JSON ORIGINALES
# ---------------------------------------------------------

def load_raw(conn):
    files = [
        path for path in RAW_DIR.glob("*.json")
        if path.name != "extraction_summary.json"
    ]

    if not files:
        raise FileNotFoundError("No se encontraron archivos JSON en data/raw.")

    records = []

    for path in files:
        with path.open("r", encoding="utf-8") as file:
            payload = json.load(file)

        codigo = path.stem.split("_")[-1]

        records.append((
            path.name,
            codigo,
            Jsonb(payload)
        ))

    with conn.cursor() as cur:
        cur.executemany("""
            INSERT INTO raw.respuestas_api
                (archivo, codigo_serie, payload)
            VALUES (%s, %s, %s)
            ON CONFLICT (archivo)
            DO UPDATE SET
                codigo_serie = EXCLUDED.codigo_serie,
                payload = EXCLUDED.payload,
                fecha_carga = CURRENT_TIMESTAMP;
        """, records)

    conn.commit()
    print(f"RAW: {len(records)} archivos JSON cargados.")


# ---------------------------------------------------------
# CARGA BRONZE: DATOS EXTRAÍDOS EN CSV
# ---------------------------------------------------------

def load_bronze(conn):
    files = list(BRONZE_DIR.glob("*.csv"))

    if not files:
        raise FileNotFoundError("No se encontraron CSV en data/bronze.")

    total = 0

    with conn.cursor() as cur:
        for path in files:
            df = pd.read_csv(path, encoding="utf-8-sig")

            expected = [
                "periodo",
                "indicador",
                "codigo_serie",
                "nombre_serie",
                "valor_original",
                "valor",
                "fecha_extraccion",
            ]

            missing = [col for col in expected if col not in df.columns]
            if missing:
                raise ValueError(
                    f"Faltan columnas en {path.name}: {missing}"
                )

            records = []

            for row in df[expected].itertuples(index=False, name=None):
                records.append((
                    str(row[0]),
                    str(row[1]),
                    str(row[2]),
                    None if pd.isna(row[3]) else str(row[3]),
                    None if pd.isna(row[4]) else str(row[4]),
                    None if pd.isna(row[5]) else float(row[5]),
                    None if pd.isna(row[6])
                    else pd.to_datetime(row[6]).to_pydatetime(),
                ))

            cur.executemany("""
                INSERT INTO bronze.indicadores (
                    periodo, indicador, codigo_serie,
                    nombre_serie, valor_original, valor,
                    fecha_extraccion
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (periodo, indicador)
                DO UPDATE SET
                    codigo_serie = EXCLUDED.codigo_serie,
                    nombre_serie = EXCLUDED.nombre_serie,
                    valor_original = EXCLUDED.valor_original,
                    valor = EXCLUDED.valor,
                    fecha_extraccion = EXCLUDED.fecha_extraccion;
            """, records)

            total += len(records)

    conn.commit()
    print(f"BRONZE: {total} registros cargados.")


# ---------------------------------------------------------
# CARGA SILVER: DATOS LIMPIOS Y NORMALIZADOS
# ---------------------------------------------------------

def load_silver(conn):
    path = SILVER_DIR / "silver_indicadores.csv"

    if not path.exists():
        raise FileNotFoundError(f"No existe el archivo: {path}")

    df = pd.read_csv(path, encoding="utf-8-sig")

    required = ["fecha", "indicador", "valor"]
    missing = [col for col in required if col not in df.columns]

    if missing:
        raise ValueError(f"Faltan columnas en Silver: {missing}")

    records = []

    for _, row in df.iterrows():
        fecha = pd.to_datetime(row["fecha"]).date()
        indicador = str(row["indicador"])
        valor = float(row["valor"])

        codigo = (
            None if "codigo_serie" not in df.columns
            or pd.isna(row.get("codigo_serie"))
            else str(row["codigo_serie"])
        )

        nombre = (
            None if "nombre_serie" not in df.columns
            or pd.isna(row.get("nombre_serie"))
            else str(row["nombre_serie"])
        )

        records.append((fecha, indicador, codigo, nombre, valor))

    with conn.cursor() as cur:
        cur.executemany("""
            INSERT INTO silver.indicadores_mensuales (
                fecha, indicador, codigo_serie, nombre_serie, valor
            )
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (fecha, indicador)
            DO UPDATE SET
                codigo_serie = EXCLUDED.codigo_serie,
                nombre_serie = EXCLUDED.nombre_serie,
                valor = EXCLUDED.valor;
        """, records)

    conn.commit()
    print(f"SILVER: {len(records)} registros cargados.")


# ---------------------------------------------------------
# CARGA GOLD: DATA MART ANALÍTICO
# ---------------------------------------------------------

def load_gold(conn):
    path = GOLD_DIR / "mart_indicadores_macro.csv"

    if not path.exists():
        raise FileNotFoundError(f"No existe el archivo: {path}")

    df = pd.read_csv(path, encoding="utf-8-sig")

    required = [
        "fecha",
        "inflacion",
        "tipo_cambio",
        "tasa_referencia",
        "anio",
        "mes",
    ]

    missing = [col for col in required if col not in df.columns]

    if missing:
        raise ValueError(f"Faltan columnas en Gold: {missing}")

    records = []

    for row in df[required].itertuples(index=False, name=None):
        records.append((
            pd.to_datetime(row[0]).date(),
            float(row[1]),
            float(row[2]),
            float(row[3]),
            int(row[4]),
            int(row[5]),
        ))

    with conn.cursor() as cur:
        cur.executemany("""
            INSERT INTO gold.mart_indicadores_macro (
                fecha, inflacion, tipo_cambio,
                tasa_referencia, anio, mes
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (fecha)
            DO UPDATE SET
                inflacion = EXCLUDED.inflacion,
                tipo_cambio = EXCLUDED.tipo_cambio,
                tasa_referencia = EXCLUDED.tasa_referencia,
                anio = EXCLUDED.anio,
                mes = EXCLUDED.mes;
        """, records)

    conn.commit()
    print(f"GOLD: {len(records)} registros cargados.")


# ---------------------------------------------------------
# EJECUCIÓN PRINCIPAL
# ---------------------------------------------------------

def main():
    print("=" * 55)
    print("CARGA DE DATOS A POSTGRESQL")
    print("=" * 55)

    if not DB_CONFIG["password"]:
        raise ValueError("No se encontró POSTGRES_PASSWORD en el archivo .env.")

    with psycopg.connect(**DB_CONFIG) as conn:
        print("Conexión a PostgreSQL establecida.")

        create_tables(conn)
        print("Esquemas y tablas verificados.")

        load_raw(conn)
        load_bronze(conn)
        load_silver(conn)
        load_gold(conn)

    print("=" * 55)
    print("CARGA COMPLETADA CORRECTAMENTE")
    print("=" * 55)


if __name__ == "__main__":
    main()
