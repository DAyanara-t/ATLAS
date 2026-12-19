# ATLAS | Data Quality Agent

**Agente de calidad de datos para validar, normalizar y controlar la publicación de ventas empresariales.**

Proyecto de portafolio · Ingeniería de Ciencia de Datos con Inteligencia Artificial · Andes Retail (empresa ficticia).

Proyecto de portafolio para Andes Retail, empresa ficticia con sucursales en Lima, Cusco y Arequipa. Recibe ventas en CSV, conserva el original, perfila, planifica correcciones, ejecuta herramientas, valida y deja una revisión antes de publicar. Interfaz HTML/CSS/JavaScript incluida.

## Demostración visual

El panel permite cargar lotes CSV, revisar registros, comprobar los cambios propuestos y aprobar únicamente las filas válidas. Las siguientes capturas de la ejecución del sistema corresponden al modo demo (reglas deterministas, sin llamadas a Gemini).

### 1. Corrección de registros

![ATLAS: 30 registros corregibles, 30 válidos después del análisis](docs/capturas/01-errores-corregibles.webp)

El lote de prueba presenta 30 registros y ninguno inicialmente válido. Después del análisis, los 30 quedan preparados para revisión y publicación.

### 2. Detección de errores y cuarentena

![ATLAS: 20 registros, 4 válidos y 16 en cuarentena](docs/capturas/02-cuarentena.webp)

El agente conserva las cuatro filas válidas y aísla 16 filas con problemas, como identificadores duplicados, fechas inválidas, códigos desconocidos y cantidades o importes incorrectos.

### 3. Lote mixto de 180 registros

![ATLAS: 180 registros, 160 válidos y 20 en cuarentena](docs/capturas/03-lote-mixto.webp)

| Métrica | Antes | Después |
| --- | ---: | ---: |
| Registros válidos | 125 (69.4 %) | 160 (88.9 %) |
| Registros no válidos | 55 | 20 |

En esta ejecución se recuperaron 35 registros válidos y quedaron 20 en cuarentena. La publicación permanecía pendiente de aprobación humana.

> Los resultados anteriores son evidencia de las pruebas mostradas en las capturas, no una métrica general de precisión de IA. Los tres CSV de dichas capturas no venían en el ZIP recibido; para reproducir el caso básico utiliza `data/ventas_demo.csv`, incluido en el repositorio.

## Tecnologías

| Área | Tecnologías |
|---|---|
| Backend | Python, FastAPI, SQLAlchemy |
| Agente y herramientas | LangGraph, LangChain Core, Gemini (opcional) |
| Persistencia y procesamiento | PostgreSQL, worker asíncrono respecto a la API |
| Interfaz | HTML, CSS, JavaScript |
| Infraestructura | Docker, Docker Compose |
| Pruebas | pytest, SQLite temporal, evaluación de fixtures |

## Qué incluye realmente

- FastAPI con panel, OpenAPI, carga CSV, historial, exportación y consulta de ventas.
- LangGraph: planificador → herramientas → validador; hasta tres ciclos según acciones pendientes.
- LangChain Core: herramientas `@tool` y su invocación; integración `langchain-google-genai` para salida estructurada Pydantic.
- Modo `demo`: decisiones mediante reglas; no llama al LLM ni requiere API key. No representa autonomía de un LLM.
- Modo `gemini`: LLM selecciona transformaciones permitidas según perfil agregado. No recibe valores originales; no escribe SQL ni decide la validez final. El grafo y las reglas limitan su autonomía.
- PostgreSQL en Docker: lotes, ventas tipadas, auditoría, constraints, índices, transacciones, cola con `FOR UPDATE SKIP LOCKED` y exclusión de publicación mediante advisory lock.
- Worker separado: persiste el resultado completo por lote. Si el proceso muere antes del commit, el lote sigue en cola y se vuelve a analizar desde el comienzo. No hay checkpoints LangGraph por nodo en esta versión.
- Ocho pruebas y una evaluación pequeña con respuestas esperadas. No es un benchmark general.

Es un agente planificador con herramientas dentro de un workflow controlado. No es un equipo multiagente, ni un agente que inventa reglas o correcciones libremente. Aprobar es una acción humana explícita. No incorpora RAG porque este caso no lo necesita.

## Estructura

```text
ATLAS/
  app/
    __init__.py
    main.py                 # API, carga, revisión, publicación y exportación
    db.py                   # Modelo SQLAlchemy, conexión e inicialización
    quality.py              # Perfil, reglas y herramientas de transformación
    agent.py                # Estado y grafo LangGraph; planificador demo/Gemini
    worker.py               # Consumo de la cola persistida en PostgreSQL
    static/index.html       # Interfaz del operador
  data/
    ventas_demo.csv         # 12 registros con errores conocidos
    ventas_limpias.csv      # 2 registros válidos
    expected.json           # Resultados esperados
  scripts/
    create_folders.ps1      # Comandos para crear carpetas y archivos vacíos
    evaluate.py             # Evaluación reproducible del ejemplo
  tests/
    conftest.py
    test_quality.py
    test_api.py
  .env.example
  .gitignore
  .dockerignore
  Dockerfile
  compose.yaml
  requirements.txt          # Versiones directas utilizadas durante la prueba
  README.md
```

Este repositorio incluye el código completo listo para descargar. No requiere ejecutar un generador de archivos.

## 1. Inicio recomendado en Windows: todo con Docker

Necesitas Docker Desktop iniciado y VS Code. No necesitas instalar PostgreSQL ni Python en Windows para esta ruta. Abre en VS Code la carpeta ATLAS que contiene `compose.yaml`. Abre una terminal PowerShell y ejecuta:

```powershell
Copy-Item .env.example .env
docker compose up --build -d
docker compose ps
```

Si ya creaste `.env`, conserva tu archivo y omite `Copy-Item`. La primera construcción descarga las imágenes y dependencias; espera hasta que db esté healthy y api/worker estén Up.

Abre:

- Panel: http://localhost:8000
- Documentación de API: http://localhost:8000/docs

Carga `data/ventas_demo.csv` desde el panel. El worker recoge el lote y la página consulta el estado cada cuatro segundos. La actividad se muestra al terminar, no en streaming por nodo. En modo demo deberías ver:

| Resultado | Esperado |
|---|---:|
| Registros cargados | 12 |
| Válidos después del análisis | 6 |
| Cuarentena | 6 |
| Filas con cambios | 2 |
| Filas originalmente limpias alteradas | 0 |

Revisa cambios y auditoría. Pulsa **Aprobar publicación de filas válidas**. Se publican seis registros. Las seis excepciones siguen en cuarentena. Publicar otra vez devuelve el mismo resultado. Si cargas el mismo CSV en otro lote, las ventas existentes quedan marcadas `already_published` y no se duplican.

Los identificadores de venta deben ser únicos globalmente. Si tu negocio reinicia la numeración por sucursal, cambia esa clave antes de usar sus datos.

## 2. Descargar el proyecto desde GitHub

Utiliza **Code → Download ZIP**, descomprime el archivo y abre la carpeta del proyecto en VS Code. Si tienes Git instalado, también puedes clonarlo.

Si solo quieres practicar cómo crear carpetas y archivos vacíos, consulta `scripts/create_folders.ps1`. Ese script no agrega el código del sistema.

## 3. Ruta alternativa: Python local y PostgreSQL en Docker

Usa esta ruta en vez de levantar api y worker en Docker. Ejecuta desde ATLAS:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
docker compose up -d db
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Deja esa terminal abierta. Abre una segunda terminal en ATLAS:

```powershell
.\.venv\Scripts\python.exe -m app.worker
```

No es necesario activar el entorno virtual. Esta ruta utiliza la URL de `.env` con host localhost y puerto 5433. Docker Compose cambia internamente el host a db y el puerto a 5432 para sus contenedores.

Si antes habías levantado todo con Compose, detén api y worker antes de usar esta ruta:

```powershell
docker compose stop api worker
```

## 4. Activar Gemini cuando el modo demo funcione

Edita `.env` en VS Code:

```dotenv
AGENT_MODE=gemini
GOOGLE_API_KEY=tu_clave_real
GEMINI_MODEL=identificador_del_modelo_disponible_en_tu_cuenta
```

`GEMINI_MODEL` se deja vacío a propósito: introduce un identificador que tu cuenta pueda utilizar; no inventamos uno ni asumimos disponibilidad. La integración usa `ChatGoogleGenerativeAI.with_structured_output(Plan)`. Verifica disponibilidad y facturación en tu proveedor.

Si ejecutas con Docker:

```powershell
docker compose up -d --force-recreate api worker
```

Si usas Python local, reinicia ambos procesos. El modo aparece en el informe de cada lote. Los lotes ya analizados conservan su resultado; carga uno nuevo. Si falla la API del modelo, verás estado failed; corrige `.env`, reinicia y pulsa Reintentar análisis. No hay cambio silencioso a reglas demo.

No subas `.env` a GitHub. Las credenciales del ejemplo son marcadores públicos para la base local de demostración; cámbialas en cualquier otro entorno. El modo `demo` está configurado de forma predeterminada. No utilices esta versión como un servicio público: no tiene login, roles por usuario, protección multiempresa ni límites por cliente.

## 5. Contrato del CSV

Formato UTF-8, separador coma, exactamente estas columnas y en este orden:

```csv
sale_id,branch,date,sku,quantity,unit_price,total
V001,LIMA,2026-10-01,P001,2,20.00,40.00
```

- `sale_id`: letras, números, guion y guion bajo; 1–80 caracteres, sensible a mayúsculas.
- `branch`: LIMA, CUSCO o AREQUIPA.
- `date`: YYYY-MM-DD o DD/MM/YYYY. El formato de entrada con barras se interpreta como día/mes/año; nunca mes/día/año. El validador exige fecha real en ISO después de corregir.
- `sku`: P001, P002 o P003, catálogo ficticio en `app/quality.py`.
- `quantity`: entero positivo, máximo 9 dígitos.
- `unit_price` y `total`: soles; sin símbolos de moneda ni separadores de miles, hasta 10 dígitos enteros y 2 decimales. Los decimales con coma deben ir entre comillas en CSV.
- Límite: 1 MB, 5000 filas, 120 caracteres por celda.

Al guardar desde Excel verifica el separador coma; un CSV con punto y coma se rechazará con un error de cabeceras. El precio no se contrasta contra un tarifario; el catálogo solo valida existencia del SKU. El sistema no demuestra que una venta ocurrió, que su fecha sea correcta en el negocio ni que una sucursal desconocida deba corregirse a otra.

### Correcciones permitidas

| Herramienta | Acción |
|---|---|
| trim_text | Quitar espacios alrededor de campos |
| normalize_codes | Convertir sucursal y SKU a mayúsculas |
| normalize_date | Convertir DD/MM/YYYY válido a ISO |
| normalize_decimal | Cambiar coma decimal simple por punto |
| fill_missing_total | Completar total vacío con cantidad × precio |

No se rellenan SKU, sucursal, precio ni fechas faltantes. Un total existente contradictorio queda en cuarentena; no se sustituye. Ambas filas de un identificador repetido se aíslan; no se elige una automáticamente. Las correcciones se guardan en la copia de trabajo con antes/después y el original permanece disponible.

## 6. Arquitectura y módulos

```mermaid
flowchart TD
  U[Operador] --> API[FastAPI y panel]
  API --> DB[(PostgreSQL)]
  DB --> W[Worker de lotes]
  W --> P[Planificador]
  P --> T[Herramientas LangChain]
  T --> V[Validador determinista]
  V -->|Acciones pendientes y menos de tres ciclos| P
  V -->|Resultado| DB
  DB --> R[Revisión humana]
  R -->|Aprobar filas válidas| S[Ventas publicadas]
```

1. **Ingesta**: valida forma del CSV y guarda todas las filas originales.
2. **Perfilado**: obtiene cantidades de anomalías y acciones disponibles.
3. **Planificación**: reglas demo o LLM eligen herramientas de un catálogo cerrado. El LLM no genera SQL.
4. **Transformación**: herramientas operan en una copia y registran cambios de celdas.
5. **Validación**: reglas deterministas revisan de nuevo fechas, claves, catálogos e importes.
6. **Revisión**: muestra filas válidas, excepciones, cambios y actividad resumida.
7. **Publicación**: transacción con nueva validación y protección de identificadores repetidos entre lotes.
8. **Auditoría**: registra carga, análisis, fallos, reintentos y publicación. No es un registro inmutable ante un administrador de base de datos.

### Tablas

| Tabla | Contenido |
|---|---|
| batches | ID, nombre, estado, fecha, original JSON, resultado JSON, error |
| sales | Venta única, sucursal, fecha ISO, SKU, cantidad, precio, total, lote y detalle |
| audit | Eventos por lote y fecha |

El worker bloquea un lote mientras lo analiza; otros workers PostgreSQL lo omiten. No realiza cambios externos en esa transacción. La publicación usa un bloqueo transaccional global sencillo para esta demo y la PK de ventas como última defensa. Una caída del worker antes del commit provoca repetición del análisis, que puede repetir una llamada facturable al LLM. El estado persistido es a nivel de lote, no un checkpoint por nodo.

La base persiste en un volumen Docker. No se incorporan aún migraciones Alembic: `create_all` crea tablas para una instalación nueva, no transforma esquemas existentes.

## 7. Pruebas y evaluación

Con Docker:

```powershell
docker compose exec api python -m pytest -q
docker compose exec api python -m scripts.evaluate
```

Con Python local:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.evaluate
```

Las pruebas usan una base SQLite temporal, reemplazan DATABASE_URL y fuerzan modo demo. No borran tu PostgreSQL. La evaluación usa el modo configurado; si elegiste Gemini puede consumir API.

Resultado registrado en la documentación original del proyecto: 8 pruebas aprobadas, ejemplo 12 filas → 6 válidas / 6 en cuarentena, dos filas corregidas, cero cambios en las cuatro filas inicialmente correctas. Se probó el flujo carga → worker → revisión → publicación, publicación repetida, duplicados entre lotes, CSV inválido, límites, errores del proveedor y reintento.

No se volvieron a ejecutar estas pruebas durante la preparación de la versión pública. Limitaciones de la validación original: no se ejecutaron Docker, PostgreSQL real ni una API real de Gemini en el entorno de preparación. Los bloqueos de PostgreSQL, su concurrencia y la conexión real al proveedor deben comprobarse en tu entorno. Las ocho pruebas no acreditan precisión general ni resultados de producción. No hay métricas de tokens/costo ni pruebas visuales automatizadas del panel en esta versión.

### Comprobación manual con PostgreSQL

1. Levanta todo con Compose y carga el ejemplo.
2. Revisa las seis filas válidas y publica.
3. Carga el mismo archivo en un segundo lote; al publicar debe dar 0 publicadas y 12 en cuarentena.
4. Consulta la base con los comandos de abajo.
5. En modo demo puedes levantar dos workers con `docker compose up -d --scale worker=2`; carga dos lotes y revisa que cada uno tenga un solo evento analyzed. Es una prueba manual, no validada aquí.

## 8. Consultar PostgreSQL para practicar SQL

Con las credenciales de ejemplo:

```powershell
docker compose exec db psql -U atlas -d atlas
```

Dentro de psql:

```sql
SELECT id, filename, status, created_at FROM batches ORDER BY created_at DESC;
SELECT sale_id, branch, sku, quantity, unit_price, total FROM sales;
SELECT branch, COUNT(*) AS ventas, SUM(total) AS importe_soles
FROM sales GROUP BY branch ORDER BY importe_soles DESC;
SELECT event, COUNT(*) AS cantidad FROM audit GROUP BY event;
SELECT id, result->'after' AS resumen FROM batches;
```

Escribe `\q` para salir. Si cambiaste usuario/base en `.env`, usa esos valores en psql.

## 9. Operación y problemas frecuentes

```powershell
docker compose logs --tail=80 api worker
docker compose restart worker
docker compose down
```

`down` conserva el volumen y tus datos. No uses `down -v` salvo que quieras borrar la base.

- **No conecta Docker**: abre Docker Desktop y espera a que el motor esté listo.
- **Puerto 8000 ocupado**: cambia solo el lado izquierdo a `127.0.0.1:8001:8000` en compose.yaml; abre localhost:8001.
- **Puerto 5433 ocupado**: cambia el puerto externo de db. Ajusta DATABASE_URL de `.env` únicamente si ejecutas Python local.
- **Sigue queued**: revisa `docker compose ps` y los logs del worker. La API y el worker son procesos distintos.
- **Estado failed al activar Gemini**: verifica clave, identificador de modelo, disponibilidad y permisos; reinicia para cargar `.env`.
- **Cambiar contraseña de Postgres después de la primera ejecución**: modificar `.env` no cambia la contraseña almacenada en el volumen. Mantén las credenciales o actualiza el rol en PostgreSQL; no borres el volumen si quieres conservar datos.
- **Cambios de código**: `docker compose up --build -d` reconstruye las imágenes.
- **Solo ves reglas en la actividad**: verifica `AGENT_MODE=gemini`, reinicia api/worker y analiza un lote nuevo.

## 10. Próximas fases

Migraciones Alembic; gestión de catálogo en tablas; login/roles; corrección humana por fila y nueva versión sin alterar originales; checkpoints LangGraph; telemetría real; pruebas con PostgreSQL y concurrencia en CI; dataset de evaluación más amplio. Esta base está pensada para empezar, entender cada módulo y extenderlo sin afirmar que esas fases ya están hechas.

## Fuentes técnicas consultadas

- StateGraph: https://reference.langchain.com/python/langgraph/graph/state/StateGraph
- Salidas estructuradas Gemini/LangChain: https://reference.langchain.com/python/langchain-google-genai/chat_models/ChatGoogleGenerativeAI/with_structured_output
