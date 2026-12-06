
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


# ============================================================
# CONFIGURACIÓN
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BRONZE_DIR = PROJECT_ROOT / "data" / "bronze"
SILVER_DIR = PROJECT_ROOT / "data" / "silver"

FILES = {
    "inflacion": "inflacion_PN01271PM.csv",
    "tipo_cambio": "tipo_cambio_PN01216PM.csv",
    "tasa_referencia": "tasa_referencia_PD04722MM.csv",
}

MONTHS = {
    "ene": 1, "feb": 2, "mar": 3, "abr": 4,
    "may": 5, "jun": 6, "jul": 7, "ago": 8,
    "sep": 9, "set": 9, "oct": 10, "nov": 11,
    "dic": 12,
}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


# ============================================================
# NORMALIZACIÓN DE FECHAS
# ============================================================

def parse_period(period):

    if pd.isna(period):
        return pd.NaT

    value = str(period).strip().lower()

    # Formato esperado de la API: Ene.2025, Sep.2003, etc.
    match = re.search(
        r"([a-záéíóú]{3})\.?\s*(\d{4})",
        value
    )

    if not match:
        return pd.NaT

    month_text = match.group(1)
    year = int(match.group(2))

    month = MONTHS.get(month_text)

    if month is None:
        return pd.NaT

    return pd.Timestamp(year=year, month=month, day=1)


# ============================================================
# LECTURA Y LIMPIEZA
# ============================================================

def transform_file(indicator, filename):

    path = BRONZE_DIR / filename

    if not path.exists():
        raise FileNotFoundError(f"No existe el archivo: {path}")

    logger.info("Procesando %s", indicator)

    df = pd.read_csv(path, encoding="utf-8-sig")

    required_columns = [
        "periodo",
        "indicador",
        "codigo_serie",
        "nombre_serie",
        "valor_original",
        "valor",
        "fecha_extraccion",
    ]

    missing_columns = [
        col for col in required_columns if col not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Columnas faltantes en {filename}: {missing_columns}"
        )

    df["fecha"] = df["periodo"].apply(parse_period)
    df["valor"] = pd.to_numeric(df["valor"], errors="coerce")

    df["indicador"] = df["indicador"].astype(str).str.strip()
    df["codigo_serie"] = df["codigo_serie"].astype(str).str.strip()

    df["valor_original"] = df["valor_original"].astype(str).str.strip()

    # Detectar problemas antes de separar registros.
    invalid_date = df["fecha"].isna()
    missing_value = df["valor"].isna()

    rejected = df[invalid_date | missing_value].copy()

    rejected["motivo_rechazo"] = ""

    rejected.loc[
        rejected["fecha"].isna(),
        "motivo_rechazo"
    ] += "fecha_invalida;"

    rejected.loc[
        rejected["valor"].isna(),
        "motivo_rechazo"
    ] += "valor_faltante_o_no_numerico;"

    valid = df[~(invalid_date | missing_value)].copy()

    valid = valid[
        [
            "fecha",
            "indicador",
            "codigo_serie",
            "nombre_serie",
            "valor",
            "valor_original",
            "fecha_extraccion",
        ]
    ]

    valid["fecha"] = valid["fecha"].dt.strftime("%Y-%m-%d")

    return valid, rejected, {
        "indicador": indicator,
        "registros_recibidos": len(df),
        "registros_validos": len(valid),
        "registros_rechazados": len(rejected),
        "fechas_invalidas": int(invalid_date.sum()),
        "valores_faltantes_o_invalidos": int(missing_value.sum()),
    }


# ============================================================
# PROCESO PRINCIPAL
# ============================================================

def main():

    SILVER_DIR.mkdir(parents=True, exist_ok=True)

    valid_frames = []
    rejected_frames = []
    quality_results = []

    logger.info("INICIO DE TRANSFORMACIÓN SILVER")

    for indicator, filename in FILES.items():

        valid, rejected, report = transform_file(
            indicator,
            filename
        )

        valid_frames.append(valid)

        if not rejected.empty:
            rejected_frames.append(rejected)

        quality_results.append(report)

    silver = pd.concat(valid_frames, ignore_index=True)

    # Comprobar duplicados según el grano indicador-mes.
    duplicate_mask = silver.duplicated(
        subset=["fecha", "indicador"],
        keep="first"
    )

    duplicates = silver[duplicate_mask].copy()

    silver = silver[~duplicate_mask].copy()

    if not duplicates.empty:
        duplicates["motivo_rechazo"] = "registro_duplicado"
        rejected_frames.append(duplicates)

    silver = silver.sort_values(
        by=["fecha", "indicador"]
    ).reset_index(drop=True)

    rejected_columns = [
        "fecha",
        "indicador",
        "codigo_serie",
        "nombre_serie",
        "valor",
        "valor_original",
        "fecha_extraccion",
        "periodo",
        "motivo_rechazo",
    ]

    rejected_all = (
        pd.concat(rejected_frames, ignore_index=True)
        if rejected_frames
        else pd.DataFrame(columns=rejected_columns)
    )

    # Guardar tabla Silver.
    silver_path = SILVER_DIR / "silver_indicadores.csv"

    silver.to_csv(
        silver_path,
        index=False,
        encoding="utf-8-sig"
    )

    # Guardar registros rechazados para auditoría.
    rejected_path = SILVER_DIR / "silver_rechazados.csv"

    rejected_all.to_csv(
        rejected_path,
        index=False,
        encoding="utf-8-sig"
    )

    # Resumen de calidad.
    quality_report = {
        "fecha_proceso": datetime.now(timezone.utc).isoformat(),
        "total_registros_validos": len(silver),
        "total_registros_rechazados": len(rejected_all),
        "total_duplicados_detectados": int(duplicate_mask.sum()),
        "grano": "Un registro por indicador y mes",
        "resultados_por_indicador": quality_results,
    }

    report_path = SILVER_DIR / "silver_quality_report.json"

    with open(report_path, "w", encoding="utf-8") as file:
        json.dump(
            quality_report,
            file,
            ensure_ascii=False,
            indent=4
        )

    logger.info("TRANSFORMACIÓN FINALIZADA")
    logger.info("Registros Silver: %s", len(silver))
    logger.info("Registros rechazados: %s", len(rejected_all))
    logger.info("Duplicados detectados: %s", duplicate_mask.sum())
    logger.info("Archivo Silver: %s", silver_path)
    logger.info("Reporte de calidad: %s", report_path)


if __name__ == "__main__":
    main()
