
import os
import math
import unittest
from pathlib import Path

import pandas as pd
import psycopg
from dotenv import load_dotenv


PROJECT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_DIR / ".env")

EXPECTED_INDICATORS = {
    "inflacion",
    "tipo_cambio",
    "tasa_referencia",
}

DB_CONFIG = {
    "host": os.getenv("POSTGRES_HOST", "localhost"),
    "port": int(os.getenv("POSTGRES_PORT", "5432")),
    "dbname": os.getenv("POSTGRES_DB", "bcrp_db"),
    "user": os.getenv("POSTGRES_USER", "bcrp_user"),
    "password": os.getenv("POSTGRES_PASSWORD"),
}


class TestDataQuality(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.bronze_files = sorted(
            (PROJECT_DIR / "data" / "bronze").glob("*.csv")
        )
        if not cls.bronze_files:
            raise FileNotFoundError(
                "No se encontraron archivos CSV en data/bronze/. "
                "Ejecuta primero el pipeline (extract.py, transform.py, build_gold.py, load.py)."
            )

        silver_path = PROJECT_DIR / "data" / "silver" / "silver_indicadores.csv"
        if not silver_path.exists():
            raise FileNotFoundError(
                f"No existe {silver_path}. Ejecuta primero transform.py."
            )

        gold_path = PROJECT_DIR / "data" / "gold" / "mart_indicadores_macro.csv"
        if not gold_path.exists():
            raise FileNotFoundError(
                f"No existe {gold_path}. Ejecuta primero build_gold.py."
            )

        cls.bronze = pd.concat(
            [pd.read_csv(file, encoding="utf-8-sig") for file in cls.bronze_files],
            ignore_index=True
        )

        cls.silver = pd.read_csv(silver_path, encoding="utf-8-sig")

        cls.gold = pd.read_csv(gold_path, encoding="utf-8-sig")

    # TEST 1: cantidad esperada de registros Bronze
    def test_bronze_record_count(self):
        self.assertEqual(len(self.bronze), 834)

    # TEST 2: las tres series deben estar presentes
    def test_bronze_expected_indicators(self):
        self.assertEqual(
            set(self.bronze["indicador"].unique()),
            EXPECTED_INDICATORS
        )

    # TEST 3: los valores Bronze deben ser numéricos
    def test_bronze_numeric_values(self):
        values = pd.to_numeric(
            self.bronze["valor"],
            errors="coerce"
        )
        self.assertTrue(values.notna().all())

    # TEST 4: cantidad esperada de registros Silver
    def test_silver_record_count(self):
        self.assertEqual(len(self.silver), 834)

    # TEST 5: no debe haber valores nulos en campos esenciales
    def test_silver_no_nulls(self):
        required = ["fecha", "indicador", "valor"]
        self.assertTrue(
            self.silver[required].notna().all().all()
        )

    # TEST 6: no debe haber duplicados por fecha e indicador
    def test_silver_no_duplicates(self):
        duplicates = self.silver.duplicated(
            subset=["fecha", "indicador"]
        )
        self.assertEqual(int(duplicates.sum()), 0)

    # TEST 7: los indicadores Silver deben ser los esperados
    def test_silver_expected_indicators(self):
        self.assertEqual(
            set(self.silver["indicador"].unique()),
            EXPECTED_INDICATORS
        )

    # TEST 8: Gold debe tener 278 meses
    def test_gold_record_count(self):
        self.assertEqual(len(self.gold), 278)

    # TEST 9: Gold no debe tener fechas duplicadas
    def test_gold_unique_dates(self):
        self.assertEqual(
            int(self.gold["fecha"].duplicated().sum()),
            0
        )

    # TEST 10: Gold no debe tener valores nulos
    def test_gold_no_nulls(self):
        required = [
            "fecha",
            "inflacion",
            "tipo_cambio",
            "tasa_referencia",
            "anio",
            "mes",
        ]
        self.assertTrue(
            self.gold[required].notna().all().all()
        )

    # TEST 11: las fechas Gold deben tener continuidad mensual
    def test_gold_monthly_continuity(self):
        dates = pd.to_datetime(self.gold["fecha"]).sort_values()

        expected_dates = pd.date_range(
            start="2003-09-01",
            end="2026-10-01",
            freq="MS"
        )

        self.assertTrue(
            dates.reset_index(drop=True).equals(
                pd.Series(expected_dates)
            )
        )

    # TEST 12: año y mes deben coincidir con la fecha
    def test_gold_year_and_month(self):
        dates = pd.to_datetime(self.gold["fecha"])

        self.assertTrue(
            (self.gold["anio"].astype(int).to_numpy()
             == dates.dt.year.to_numpy()).all()
        )

        self.assertTrue(
            (self.gold["mes"].astype(int).to_numpy()
             == dates.dt.month.to_numpy()).all()
        )

    # TEST 13: todos los valores Gold deben ser finitos
    def test_gold_finite_values(self):
        columns = [
            "inflacion",
            "tipo_cambio",
            "tasa_referencia",
        ]

        for column in columns:
            values = pd.to_numeric(
                self.gold[column],
                errors="coerce"
            )

            self.assertTrue(
                values.notna().all()
                and all(math.isfinite(v) for v in values)
            )

    # TEST 14: verificar que PostgreSQL contiene los datos
    def test_postgresql_record_counts(self):
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT COUNT(*) FROM raw.respuestas_api"
                )
                self.assertEqual(cur.fetchone()[0], 3)

                cur.execute(
                    "SELECT COUNT(*) FROM bronze.indicadores"
                )
                self.assertEqual(cur.fetchone()[0], 834)

                cur.execute(
                    "SELECT COUNT(*) FROM silver.indicadores_mensuales"
                )
                self.assertEqual(cur.fetchone()[0], 834)

                cur.execute(
                    "SELECT COUNT(*) FROM gold.mart_indicadores_macro"
                )
                self.assertEqual(cur.fetchone()[0], 278)


if __name__ == "__main__":
    unittest.main(verbosity=2)
