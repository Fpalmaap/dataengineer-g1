
import logging
from pathlib import Path

import pandas as pd


# ============================================================
# CONFIGURACIÓN
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

SILVER_FILE = PROJECT_ROOT / "data" / "silver" / "silver_indicadores.csv"
GOLD_DIR = PROJECT_ROOT / "data" / "gold"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


# ============================================================
# CONSTRUCCIÓN DEL DATA MART
# ============================================================

def main():

    logger.info("INICIO DE CONSTRUCCIÓN GOLD")

    if not SILVER_FILE.exists():
        raise FileNotFoundError(
            f"No se encontró la tabla Silver: {SILVER_FILE}"
        )

    GOLD_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(SILVER_FILE)

    df["fecha"] = pd.to_datetime(df["fecha"], errors="raise")

    # Comprobar que el grano indicador-mes sea único.
    if df.duplicated(["fecha", "indicador"]).any():
        raise ValueError(
            "Silver contiene duplicados por fecha e indicador"
        )

    # Transformar los indicadores de filas a columnas.
    gold = df.pivot(
        index="fecha",
        columns="indicador",
        values="valor"
    ).reset_index()

    gold.columns.name = None

    expected_columns = [
        "inflacion",
        "tipo_cambio",
        "tasa_referencia",
    ]

    for column in expected_columns:
        if column not in gold.columns:
            raise ValueError(
                f"No se encontró el indicador esperado: {column}"
            )

    # Ordenar y preparar campos temporales.
    gold = gold[
        ["fecha"] + expected_columns
    ].sort_values("fecha").reset_index(drop=True)

    gold["anio"] = gold["fecha"].dt.year
    gold["mes"] = gold["fecha"].dt.month

    # Verificar que cada mes tenga los tres indicadores.
    if gold[expected_columns].isna().any().any():
        raise ValueError(
            "Hay meses con indicadores faltantes en Gold"
        )

    # Exportar el data mart.
    output_file = GOLD_DIR / "mart_indicadores_macro.csv"

    gold.to_csv(
        output_file,
        index=False,
        encoding="utf-8-sig"
    )

    logger.info("CONSTRUCCIÓN GOLD FINALIZADA")
    logger.info("Filas del Data Mart: %s", len(gold))
    logger.info("Columnas: %s", list(gold.columns))
    logger.info("Primera fecha: %s", gold["fecha"].min())
    logger.info("Última fecha: %s", gold["fecha"].max())
    logger.info("Archivo generado: %s", output_file)


if __name__ == "__main__":
    main()
