
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv
from tenacity import retry, stop_after_attempt, wait_exponential


# ============================================================
# CONFIGURACIÓN
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

load_dotenv(PROJECT_ROOT / ".env")

BASE_URL = os.getenv(
    "BCRP_BASE_URL",
    "https://estadisticas.bcrp.gob.pe/estadisticas/series/api"
)

START_DATE = os.getenv("BCRP_START_DATE", "2003-9")
END_DATE = os.getenv("BCRP_END_DATE", "2026-10")

RAW_DIR = PROJECT_ROOT / "data" / "raw"
BRONZE_DIR = PROJECT_ROOT / "data" / "bronze"

SERIES = {
    "inflacion": "PN01271PM",
    "tipo_cambio": "PN01216PM",
    "tasa_referencia": "PD04722MM",
}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

logger = logging.getLogger(__name__)


# ============================================================
# CONSULTA A LA API CON REINTENTOS
# ============================================================

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=2, min=2, max=10),
    reraise=True,
)
def request_bcrp(url):
    response = requests.get(url, timeout=(10, 60))
    response.raise_for_status()
    return response.json()


# ============================================================
# EXTRACCIÓN Y ALMACENAMIENTO
# ============================================================

def extract_series(indicator_name, series_code):

    url = (
        f"{BASE_URL.rstrip('/')}/{series_code}/json/"
        f"{START_DATE}/{END_DATE}"
    )

    logger.info(
        "Consultando %s (%s)", indicator_name, series_code
    )

    response_data = request_bcrp(url)

    if "config" not in response_data or "periods" not in response_data:
        raise ValueError(
            f"Respuesta inesperada de la API para {series_code}"
        )

    if not response_data["periods"]:
        raise ValueError(
            f"La serie {series_code} no devolvió observaciones"
        )

    series_metadata = response_data["config"]["series"][0]
    series_name = series_metadata["name"]

    # Guardar la respuesta original sin modificarla.
    raw_path = RAW_DIR / f"{indicator_name}_{series_code}.json"

    with open(raw_path, "w", encoding="utf-8") as file:
        json.dump(
            response_data,
            file,
            ensure_ascii=False,
            indent=4
        )

    # Convertir la respuesta a registros tabulares.
    extracted_at = datetime.now(timezone.utc).isoformat()

    records = []

    for period in response_data["periods"]:
        raw_value = period["values"][0]

        records.append({
            "periodo": period["name"],
            "indicador": indicator_name,
            "codigo_serie": series_code,
            "nombre_serie": series_name,
            "valor_original": raw_value,
            "valor": pd.to_numeric(raw_value, errors="coerce"),
            "fecha_extraccion": extracted_at,
        })

    dataframe = pd.DataFrame(records)

    # Guardar datos en Bronze.
    bronze_path = BRONZE_DIR / f"{indicator_name}_{series_code}.csv"

    dataframe.to_csv(
        bronze_path,
        index=False,
        encoding="utf-8-sig"
    )

    logger.info(
        "%s: %s observaciones guardadas",
        indicator_name,
        len(dataframe)
    )

    logger.info("Archivo RAW: %s", raw_path)
    logger.info("Archivo BRONZE: %s", bronze_path)

    return {
        "indicador": indicator_name,
        "codigo": series_code,
        "nombre_serie": series_name,
        "observaciones": len(dataframe),
        "primera_observacion": dataframe["periodo"].iloc[0],
        "ultima_observacion": dataframe["periodo"].iloc[-1],
        "archivo_raw": str(raw_path.relative_to(PROJECT_ROOT)),
        "archivo_bronze": str(bronze_path.relative_to(PROJECT_ROOT)),
    }


# ============================================================
# EJECUCIÓN PRINCIPAL
# ============================================================

def main():

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    BRONZE_DIR.mkdir(parents=True, exist_ok=True)

    results = []

    logger.info("INICIO DE EXTRACCIÓN BCRP")
    logger.info("Periodo solicitado: %s a %s", START_DATE, END_DATE)

    for indicator_name, series_code in SERIES.items():
        result = extract_series(indicator_name, series_code)
        results.append(result)

    summary = {
        "fecha_ejecucion": datetime.now(timezone.utc).isoformat(),
        "periodo_solicitado": {
            "inicio": START_DATE,
            "fin": END_DATE,
        },
        "total_series": len(results),
        "total_observaciones": sum(
            item["observaciones"] for item in results
        ),
        "resultados": results,
    }

    summary_path = RAW_DIR / "extraction_summary.json"

    with open(summary_path, "w", encoding="utf-8") as file:
        json.dump(summary, file, ensure_ascii=False, indent=4)

    logger.info("RESUMEN DE EXTRACCIÓN")
    logger.info("Series procesadas: %s", len(results))
    logger.info(
        "Observaciones totales: %s",
        summary["total_observaciones"]
    )
    logger.info("Resumen guardado en: %s", summary_path)
    logger.info("EXTRACCIÓN FINALIZADA CORRECTAMENTE")


if __name__ == "__main__":
    main()
