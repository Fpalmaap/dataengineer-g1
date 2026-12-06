# Desarrollo de un pipeline de Ingeniería de Datos para el análisis de indicadores macroeconómicos del Perú utilizando BCRPData

## 1. Descripción del proyecto

El presente proyecto consiste en el desarrollo de un pipeline de Ingeniería de Datos orientado a la extracción, transformación, almacenamiento y visualización de indicadores macroeconómicos del Perú, utilizando como fuente de información la plataforma estadística BCRPData del Banco Central de Reserva del Perú (BCRP).

El proceso obtiene información mediante la API del BCRP, almacena las respuestas originales, transforma los registros para obtener datos estructurados y realiza validaciones de calidad antes de consolidarlos en una base de datos PostgreSQL.

Finalmente, los datos procesados se utilizan para construir un dashboard interactivo en Power BI, que permite observar la evolución histórica de los indicadores seleccionados.

El periodo analizado comprende desde septiembre de 2003 hasta octubre de 2026.

## 2. Objetivos

- Obtener información macroeconómica mediante la API oficial del BCRP.
- Organizar los datos en las capas RAW, BRONZE, SILVER y GOLD.
- Transformar y validar los registros obtenidos para garantizar su consistencia.
- Almacenar la información procesada en PostgreSQL.
- Automatizar las etapas del pipeline mediante Apache Airflow.
- Desarrollar un dashboard interactivo para el análisis de los indicadores en Power BI.

## 3. Indicadores macroeconómicos

El proyecto trabaja con tres indicadores obtenidos desde BCRPData:

| Indicador | Código | Descripción |
|---|---|---|
| Inflación | PN01271PM | Índice de precios de Lima Metropolitana (variación porcentual mensual del IPC). |
| Tipo de cambio | PN01216PM | Tipo de cambio interbancario de fin de periodo (S/ por US$). |
| Tasa de referencia | PD04722MM | Tasa de referencia de la política monetaria del BCRP. |

Cada indicador contiene 278 observaciones mensuales, correspondientes al periodo de estudio. En conjunto, se obtienen 834 registros antes de su consolidación en la capa GOLD.

## 4. Arquitectura y procesamiento de datos

El pipeline se organiza en cuatro capas de procesamiento:

### 4.1. RAW

Almacena las respuestas originales obtenidas desde la API del BCRP en formato JSON. Esta capa conserva la información recibida de la fuente antes de aplicar las transformaciones.

### 4.2. BRONZE

Contiene los datos extraídos y organizados en archivos CSV independientes para cada indicador. En esta etapa, la información queda disponible en un formato estructurado para su posterior procesamiento.

### 4.3. SILVER

Contiene los registros normalizados y validados. Se realiza la conversión de fechas y valores numéricos, además de la identificación de fechas o valores inválidos y registros duplicados.

El resultado es una tabla con una fila por indicador y periodo mensual, que contiene 834 registros válidos.

### 4.4. GOLD

Consolida los tres indicadores en una única estructura mensual. Cada fila representa un mes y contiene las columnas correspondientes a inflación, tipo de cambio y tasa de referencia, además del año y el mes.

El resultado final es un conjunto de datos con 278 registros mensuales, preparado para consultas y visualización.

## 5. Tecnologías y herramientas utilizadas

- **Python:** desarrollo de los procesos de extracción, transformación y carga.
- **Pandas:** procesamiento y manipulación de los datos.
- **Requests:** consumo de la API del BCRP.
- **Tenacity:** gestión de reintentos ante errores de conexión.
- **PostgreSQL:** almacenamiento de los datos organizados por capas.
- **Docker y Docker Compose:** despliegue y administración de los servicios.
- **Apache Airflow:** orquestación y programación de las tareas del pipeline.
- **Power BI Desktop:** visualización y análisis de los indicadores.
- **Git:** control de versiones del proyecto.

## 6. Estructura del proyecto

La carpeta principal del proyecto contiene la siguiente organización:

```text
proyecto_bcrp/
│
├── data/
│   ├── raw/
│   ├── bronze/
│   ├── silver/
│   └── gold/
│
├── src/
│   ├── extract.py
│   ├── transform.py
│   ├── build_gold.py
│   └── load.py
│
├── sql/
│
├── tests/
│   └── test_quality.py
│
├── airflow/
│   └── dags/
│       └── bcrp_pipeline_dag.py
│
├── docs/
│
├── .env                    # Archivo local de entorno (no incluido en el repositorio)
├── .env                    # Archivo local de entorno (no incluido en el repositorio).example
├── .gitignore
├── requirements.txt
├── docker-compose.yml
├── Dockerfile.airflow
├── README.md
└── Dashboard_Indicadores_BCRP.pbix
```

Los archivos y directorios principales cumplen las siguientes funciones:

- `src/extract.py`: obtiene los indicadores desde la API y genera los archivos RAW y BRONZE.
- `src/transform.py`: normaliza y valida los datos para generar la capa SILVER y su reporte de calidad.
- `src/build_gold.py`: consolida la información de SILVER y genera el archivo final de GOLD.
- `src/load.py`: crea los esquemas y tablas necesarios en PostgreSQL y carga los registros.
- `tests/test_quality.py`: contiene las pruebas automatizadas de calidad.
- `airflow/dags/bcrp_pipeline_dag.py`: define las tareas y dependencias de la ejecución automatizada.
- `docker-compose.yml`: configura los servicios de PostgreSQL y Apache Airflow.
- `Dockerfile.airflow`: define la imagen de Airflow y las dependencias utilizadas por el pipeline.
- `Dashboard_Indicadores_BCRP.pbix`: archivo del dashboard desarrollado en Power BI.

El archivo `.env` contiene la configuración local y las credenciales de conexión. No debe compartirse ni incluirse en el repositorio.

## 7. Requisitos previos

Para ejecutar el proyecto se necesita:

- Windows, Linux o un sistema compatible con las herramientas utilizadas.
- Python y pip.
- Docker Desktop con Docker Compose.
- Git.
- Power BI Desktop para abrir y consultar el dashboard.

También se requiere conexión a Internet para obtener información desde la API del BCRP.

## 8. Configuración y ejecución del proyecto

### 8.1. Obtener el proyecto

Clonar el repositorio e ingresar a la carpeta del proyecto:

```bash
git clone https://github.com/Fpalmaap/dataengineer-g1.git
cd dataengineer-g1/proyecto_bcrp
```

Si la revisión se realiza sobre una rama específica antes de integrarse en `main`, cambiar primero a esa rama con `git checkout <nombre_rama>` dentro de `dataengineer-g1/`.

### 8.2. Configurar el entorno de Python

Crear un entorno virtual:

```bash
python -m venv .venv
```

Activarlo en Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

> Si PowerShell bloquea la ejecución de scripts en el entorno local, habilitar temporalmente con `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`. En Linux o macOS, activar con `source .venv/bin/activate`.

Instalar las dependencias:

```bash
pip install -r requirements.txt
```

Crear el archivo `.env` a partir de `.env.example` **antes** de iniciar los contenedores de Docker:

```powershell
Copy-Item .env.example .env
```

(En Linux/macOS: `cp .env.example .env`). Luego editar `.env` y definir `POSTGRES_PASSWORD` (por ejemplo, `BcrpLocal_2026` o una contraseña propia). Tanto Docker Compose como los scripts en Python leerán este archivo para mantener las credenciales sincronizadas.

### 8.3. Iniciar PostgreSQL y Airflow

Verificar que Docker Desktop esté en ejecución. Desde la carpeta `proyecto_bcrp/`, ejecutar:

```bash
docker compose up -d --build
```

Este comando construye la imagen de Airflow e inicia los servicios definidos en Docker Compose. En el primer arranque, Apache Airflow puede tardar entre 30 y 60 segundos en inicializar su base de datos y levantar la interfaz web.

> Si se modifica `POSTGRES_PASSWORD` en `.env` después de haber creado el volumen de PostgreSQL por primera vez, recrear los contenedores y el volumen con `docker compose down -v` antes de volver a ejecutar `docker compose up -d --build`.

Comprobar el estado de los contenedores:

```bash
docker compose ps
```

Los servicios utilizados son:

- PostgreSQL: puerto `5432`.
- Apache Airflow: puerto `8080`.

La interfaz web de Airflow se encuentra disponible en:

```text
http://localhost:8080
```

Al ejecutarse en modo `standalone`, Airflow crea automáticamente el usuario `admin` con una contraseña generada en el primer inicio. Para consultarla, revisar los logs del contenedor:

```powershell
docker compose logs airflow | findstr -i password
```

(En Linux/macOS: `docker compose logs airflow | grep -i password`).

### 8.4. Ejecución manual del pipeline

Con PostgreSQL iniciado y el entorno virtual de Python activado, los scripts pueden ejecutarse manualmente en el siguiente orden:

**1. Extracción:**

```bash
python src/extract.py
```

Consulta los indicadores en la API del BCRP y genera los archivos correspondientes a RAW y BRONZE.

**2. Transformación:**

```bash
python src/transform.py
```

Normaliza los registros, realiza las validaciones y genera los archivos de SILVER y el reporte de calidad.

**3. Construcción de GOLD:**

```bash
python src/build_gold.py
```

Consolida los indicadores en un único conjunto de datos mensual.

**4. Carga a PostgreSQL:**

```bash
python src/load.py
```

Crea o verifica los esquemas y tablas, y carga la información de las cuatro capas en PostgreSQL.

**5. Pruebas de calidad:**

```bash
python -m unittest discover -s tests -v
```

Ejecuta las pruebas automatizadas para comprobar la consistencia de los archivos generados (capas BRONZE, SILVER y GOLD) y los registros almacenados en PostgreSQL. Requiere haber ejecutado previamente los pasos 1 a 4 (de forma manual o mediante el DAG en Airflow) y tener el contenedor de PostgreSQL activo.

### 8.5. Ejecución automatizada con Apache Airflow

El proyecto incorpora un DAG denominado:

`bcrp_indicadores_pipeline`

Este DAG organiza la ejecución mediante cinco tareas dependientes entre sí:

1. `extraccion_bcrp`
2. `transformacion_silver`
3. `construccion_gold`
4. `carga_postgresql`
5. `pruebas_calidad`

Las tareas se ejecutan secuencialmente, de modo que cada etapa comienza después de que finaliza correctamente la anterior.

La configuración del DAG establece dos reintentos por tarea y un intervalo de dos minutos entre reintentos.

La programación configurada es `0 8 5 * *`, correspondiente al día 5 de cada mes a las 08:00 UTC. Para ejecutarlo manualmente desde la interfaz web (`http://localhost:8080`), iniciar sesión con el usuario `admin`, activar el interruptor del DAG `bcrp_indicadores_pipeline` y presionar **Trigger DAG**.

## 9. Almacenamiento en PostgreSQL

La información se organiza en cuatro esquemas:

| Esquema | Tabla | Contenido |
|---|---|---|
| raw | respuestas_api | Respuestas originales de la API. |
| bronze | indicadores | Registros extraídos de los indicadores. |
| silver | indicadores_mensuales | Datos normalizados y validados. |
| gold | mart_indicadores_macro | Datos consolidados por mes. |

La carga utiliza operaciones de inserción y actualización para evitar acumular registros duplicados cuando se vuelve a ejecutar el proceso.

Los resultados de la carga verificada fueron:

- RAW: 3 archivos JSON cargados.
- BRONZE: 834 registros cargados.
- SILVER: 834 registros cargados.
- GOLD: 278 registros cargados.

## 10. Pruebas y calidad de datos

Se implementó un conjunto de pruebas automatizadas mediante el módulo `unittest` de Python.

Las validaciones comprueban aspectos como:

- Cantidad de registros esperada.
- Presencia de los tres indicadores.
- Ausencia de valores nulos.
- Ausencia de registros duplicados.
- Validez de fechas y valores numéricos.
- Continuidad mensual de la información consolidada.
- Correspondencia entre fechas, años y meses.
- Integridad de los registros almacenados en PostgreSQL.

El proyecto cuenta con 14 pruebas automatizadas, cuya ejecución finalizó satisfactoriamente.

## 11. Dashboard en Power BI

Para el análisis y presentación de resultados se desarrolló un dashboard interactivo en Power BI Desktop.

El dashboard utiliza como fuente principal el archivo generado en la capa GOLD:

`data/gold/mart_indicadores_macro.csv`

La visualización incluye:

- Tarjeta con el valor más reciente de la inflación.
- Tarjeta con el valor más reciente del tipo de cambio.
- Tarjeta con el valor más reciente de la tasa de referencia.
- Gráfico de evolución mensual de la inflación.
- Gráfico de evolución mensual del tipo de cambio.
- Gráfico de evolución mensual de la tasa de referencia.
- Segmentador para filtrar los resultados por año.

Los gráficos permiten observar el comportamiento histórico de cada indicador, mientras que el filtro facilita la consulta de periodos específicos.

El archivo del dashboard se encuentra en:

`Dashboard_Indicadores_BCRP.pbix`

El archivo conserva los datos importados en su modelo interno, por lo que puede abrirse y explorarse directamente en Power BI Desktop desde cualquier equipo. En caso de requerir actualizar los datos desde cero (`Actualizar`) en otro equipo, verificar en **Transformar datos → Configuración de origen de datos** que la ruta apunte a la ubicación local de `data/gold/mart_indicadores_macro.csv`.

## 12. Resultados finales

El desarrollo permitió implementar un pipeline funcional que integra extracción, transformación, almacenamiento, validación, orquestación y visualización de información macroeconómica.

Entre los principales resultados se encuentran:

- Obtención de tres indicadores macroeconómicos desde la API del BCRP.
- Procesamiento de 834 registros en la capa SILVER.
- Consolidación de 278 registros mensuales en la capa GOLD.
- Implementación de cuatro esquemas de almacenamiento en PostgreSQL.
- Automatización de cinco tareas mediante Apache Airflow.
- Ejecución satisfactoria de 14 pruebas automatizadas.
- Desarrollo de un dashboard interactivo en Power BI.

## 13. Consideraciones de seguridad

Las credenciales y configuraciones locales deben mantenerse protegidas.

El archivo `.env` no debe publicarse en Git. Para compartir el proyecto se debe utilizar `.env.example` como referencia, evitando incluir contraseñas reales.

También se debe comprobar que los archivos de configuración locales y respaldos de bases de datos no se incluyan accidentalmente en el repositorio.

---

**Fuente de información:** Banco Central de Reserva del Perú (BCRP), plataforma estadística BCRPData.