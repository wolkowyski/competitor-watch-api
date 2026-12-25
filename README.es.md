<p align="center"><img src="docs/img/logo.svg" width="88" alt="Logo de CompetitorWatch: una línea de precio que baja en escalones"></p>

<h1 align="center">CompetitorWatch API</h1>

<p align="center">Una API REST que lee el catálogo de un competidor y guarda el historial de cada cambio de precio y de stock.</p>

<p align="center">
  <a href="https://github.com/wolkowyski/competitor-watch-api/actions/workflows/tests.yml"><img src="https://github.com/wolkowyski/competitor-watch-api/actions/workflows/tests.yml/badge.svg" alt="Pruebas"></a>
  <a href="https://github.com/wolkowyski/competitor-watch-api/releases/latest"><img src="https://img.shields.io/github/v/release/wolkowyski/competitor-watch-api?color=49cc90" alt="Última versión"></a>
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white" alt="Python 3.11 o posterior">
  <img src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white" alt="FastAPI">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="Licencia MIT"></a>
</p>

<p align="center"><a href="README.md">English</a> · <b>Español</b></p>

![Swagger UI: una sincronización encuentra dos precios cambiados y /catalog/changes muestra el precio anterior y el nuevo de cada uno](docs/img/demo.webp)

<p align="center"><sub>Grabado sobre la API real. Lee una copia local de la tienda de prueba con dos precios editados, porque la pública nunca los cambia.</sub></p>

## Para qué sirve

Controlar a mano los precios de un competidor es abrir cada producto y copiar números en una planilla, y los de la semana pasada se pierden si nadie los guardó. Esta API lee el catálogo en una sola llamada, lo guarda en SQLite y registra lo que se movió: "¿qué cambió desde el lunes?" pasa a ser una consulta.

La hice como proyecto final del track Backend AI Engineering de FlyRank ([v1.0.0](https://github.com/wolkowyski/competitor-watch-api/releases/tag/v1.0.0) es la versión que entregué) y la seguí mejorando. El sitio de prueba es [books.toscrape.com](https://books.toscrape.com), un sandbox público pensado para practicar scraping.

- **Historial de precio y stock.** Una sincronización agrega una fila al historial solo cuando algo cambió.
- **Un crawler respetuoso.** Sigue la paginación, espera 500 ms entre pedidos, se identifica, guarda las páginas en disco y nunca hace dos recorridos a la vez.
- **Sin datos inventados.** Un producto cuyo precio no se puede leer se saltea y se cuenta, y un puntaje que falta queda en `null`. Si se pierde una página, la sincronización dice `partial`; si no se leyó ninguna, responde `502`.
- **Tokens firmados.** Las rutas que escriben piden un JWT (HS256) con vencimiento.

## Arquitectura

```mermaid
flowchart LR
    client([Cliente])
    subgraph app
        main["main.py<br/>rutas y validación"]
        auth["auth.py<br/>JWT"]
        scraper["scraper.py<br/>recorrido y parseo"]
        catalog["catalog.py<br/>consultas"]
        database["database.py<br/>conexión y esquema"]
    end
    site[["books.toscrape.com"]]
    cache[("Caché de páginas<br/>en disco")]
    db[("SQLite")]

    client -->|HTTP| main
    main -->|rutas que escriben| auth
    main -->|sincronizar| scraper
    main -->|leer, borrar| catalog
    scraper -->|cada 500 ms| site
    scraper <--> cache
    scraper -->|guardar| catalog
    main & scraper -.->|abren una conexión| database
    catalog & database --> db
```

| Módulo | Responsabilidad |
|---|---|
| [`app/main.py`](app/main.py) | Rutas, validación de parámetros y códigos de estado |
| [`app/auth.py`](app/auth.py) | Emite y verifica los tokens |
| [`app/scraper.py`](app/scraper.py) | Baja las páginas, aplica la caché, extrae los productos y ejecuta la sincronización |
| [`app/catalog.py`](app/catalog.py) | Todas las consultas sobre productos, historial y sincronizaciones |
| [`app/database.py`](app/database.py) | Conexión, esquema y actualización desde la v1.0 |
| [`app/models.py`](app/models.py) | Modelos de entrada y de salida |
| [`app/config.py`](app/config.py) | Configuración desde el entorno |
| [`app/seed.py`](app/seed.py) | Cinco productos de ejemplo, sin usar la red |

Hay una sola fuente y una sola base, así que los módulos son funciones simples que se llaman entre sí. Una interfaz para poder cambiar cualquiera de las dos tendría hoy una única implementación.

### Qué hace una sincronización

```mermaid
flowchart TD
    A["POST /catalog/sync"] --> B{"¿Página en caché<br/>y vigente?"}
    B -- sí --> D["Extraer los productos"]
    B -- no --> C["Bajar la página"]
    C -- falla --> E{"¿Se leyó alguna<br/>página antes?"}
    E -- no --> X["502, queda como FAILED"]
    E -- sí --> P["Conserva lo leído,<br/>queda como PARTIAL"]
    C -- ok --> D
    D -- "página siguiente, hasta 3" --> B
    D -- "última página" --> F{"Cada producto:<br/>¿ya existía?"}
    P --> F
    F -- no --> G["Insertarlo con su<br/>primera fila de historial"]
    F -- sí --> H{"¿Cambió el precio<br/>o el stock?"}
    H -- sí --> I["Actualizarlo y sumar<br/>una fila al historial"]
    H -- no --> J["Actualizar fetched_at"]
```

Los productos, el historial y el registro de la sincronización se guardan en una sola transacción. Los productos se identifican por su URL, así que el id se mantiene entre sincronizaciones.

### Modelo de datos

```mermaid
erDiagram
    products ||--o{ price_history : "tiene"
    products {
        integer id PK
        text title
        text product_url UK
        text price_text "como se publicó"
        real price_gbp "convertido"
        text availability_text
        text rating_text "puede ser null"
        text source_page
        text fetched_at
    }
    price_history {
        integer id PK
        integer product_id FK "se borra con el producto"
        real price_gbp
        text availability_text
        text observed_at
    }
    sync_logs {
        integer id PK
        text timestamp
        text status "COMPLETED, PARTIAL o FAILED"
        integer pages_read
        integer items_ingested
        integer new_products
        integer changed_products
        integer duration_ms
        text error "puede ser null"
    }
```

`GET /catalog/changes` compara cada fila del historial con la anterior del mismo producto usando la función de ventana `LAG`, así que ninguna columna tiene que guardar el precio viejo.

## Cómo levantarla

Con Docker:

```bash
git clone https://github.com/wolkowyski/competitor-watch-api.git
cd competitor-watch-api
docker compose up --build -d
```

Con Python 3.11 o posterior:

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

La documentación interactiva queda en [localhost:8000/docs](http://localhost:8000/docs). Para probar las consultas sin usar la red, cargá cinco productos de ejemplo con `python -m app.seed`.

También hay una imagen publicada:

```bash
docker run -p 8000:8000 -e API_PASSWORD=elegi-una -v competitorwatch:/data \
  ghcr.io/wolkowyski/competitor-watch-api:latest
```

## Recorrido

```bash
# 1. Pedir un token (estas son las credenciales de prueba)
TOKEN=$(curl -s -X POST localhost:8000/auth/token -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "change-me"}' | python -c "import sys, json; print(json.load(sys.stdin)['access_token'])")

# 2. Leer el catálogo: 3 páginas, 60 productos
curl -s -X POST localhost:8000/catalog/sync -H "Authorization: Bearer $TOKEN"
# {"status":"success","items_ingested":60,"items_skipped":0,"new_products":60,"changed_products":0,"source_pages":3,"duration_ms":4284}

# 3. Filtrar y paginar (el total viene en el encabezado X-Total-Count)
curl -i "localhost:8000/catalog/products?min_price=20&max_price=30&limit=5"
curl -s "localhost:8000/catalog/products?search=attic"

# 4. Historial de un producto y todos los cambios desde una fecha
curl -s localhost:8000/catalog/products/1/history
curl -s "localhost:8000/catalog/changes?since=2026-12-01T00:00:00Z"

# 5. Sincronizar de nuevo: las páginas salen de la caché durante una hora, salvo que pidas refrescarlas
curl -s -X POST "localhost:8000/catalog/sync?refresh=true" -H "Authorization: Bearer $TOKEN"
curl -s localhost:8000/catalog/syncs
```

En mi computadora la primera sincronización tarda algo más de 4 segundos, de los que 1,5 son la espera entre pedidos. Con las páginas en caché tarda unos 50 ms.

## Endpoints

| Método | Ruta | Token | Descripción |
|---|---|---|---|
| `GET` | `/health` | | Lee la base; `503` si no puede |
| `POST` | `/auth/token` | | Cambia las credenciales por un token |
| `POST` | `/catalog/sync` | sí | Lee el catálogo. `?refresh=true` ignora la caché |
| `GET` | `/catalog/syncs` | | Últimas sincronizaciones, incluidas las parciales y las fallidas |
| `GET` | `/catalog/products` | | Filtros: `min_price`, `max_price`, `search`, `limit`, `offset` |
| `GET` | `/catalog/products/{id}` | | Un producto |
| `DELETE` | `/catalog/products/{id}` | sí | Borra un producto y su historial |
| `GET` | `/catalog/products/{id}/history` | | Cada estado de precio y stock, del más viejo al más nuevo |
| `GET` | `/catalog/changes` | | Cambios de precio y stock, del más nuevo al más viejo. Filtros: `since` (ISO 8601), `limit` |

## Configuración

Se define en `.env` (partí de [`.env.example`](.env.example)) o como variables de entorno.

| Variable | Valor por defecto | Para qué |
|---|---|---|
| `JWT_SECRET` | aleatorio | Clave de firma. Si la dejás vacía, los tokens dejan de servir al reiniciar la API |
| `JWT_EXPIRE_MINUTES` | `30` | Duración del token |
| `API_USERNAME` / `API_PASSWORD` | `admin` / `change-me` | Credenciales de `/auth/token`. La API avisa en el log mientras la contraseña sea la de fábrica |
| `DATABASE_FILE` | `competitor_data.db` | Archivo de SQLite |
| `CACHE_DIR` | `cache` | Páginas guardadas |
| `CACHE_TTL_SECONDS` | `3600` | Cuánto tiempo se reutiliza una página guardada |

## Pruebas

```bash
pip install -r requirements-dev.txt
python -m pytest
ruff check . && ruff format --check .
```

Las 38 pruebas corren sin red: el crawler lee páginas armadas en memoria. Cubren los tokens (ausente, mal formado, vencido, firmado con otra clave), la sincronización con sus fallas y los pedidos simultáneos, el historial y los cambios, la caché, la codificación de las páginas, los filtros y la paginación, y la actualización de una base de la v1.0.

En cada pull request, la CI las corre con Python 3.11 y 3.14, construye la imagen de Docker y comprueba que responda. Las etiquetas de versión publican la imagen en GitHub Container Registry.

## Límites

- El parser lee el HTML de books.toscrape.com. Otra tienda necesita sus propios selectores.
- La sincronización corre dentro del pedido. Para programarla, llamá a `POST /catalog/sync` desde cron o desde un job de CI.
- Hay un solo usuario, definido en el entorno, y no se limitan los intentos de login. Antes de exponerla, poné adelante un proxy inverso con límite de pedidos.
- SQLite y el bloqueo de una sincronización por vez suponen un solo proceso. Varias réplicas necesitarían PostgreSQL y un bloqueo compartido.

## Licencia

[MIT](LICENSE) © 2026 Braian Leonel Wolkowyski. Más proyectos en [mi perfil](https://github.com/wolkowyski).
