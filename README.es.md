<div align="center">

<img src="docs/img/logo.svg" alt="CompetitorWatch" width="110">

# CompetitorWatch API

**Lee el catálogo de un competidor y recuerda cada cambio de precio y de stock.**

Una API REST hecha con FastAPI y SQLite. Una llamada lee la tienda, y otra responde<br>qué cambió desde el lunes, con el precio de antes y el de ahora.

<a href="#en-windows"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/es/download-windows-dark.svg"><img src="docs/img/es/download-windows-light.svg" alt="Instalar en Windows" height="46"></picture></a>
<a href="#en-linux-y-macos"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/es/download-linux-dark.svg"><img src="docs/img/es/download-linux-light.svg" alt="Instalar en Linux" height="46"></picture></a>

<a href="https://github.com/wolkowyski/competitor-watch-api/releases/latest"><img src="https://img.shields.io/github/v/release/wolkowyski/competitor-watch-api?style=flat-square&color=2f81f7&label=versi%C3%B3n" alt="versión"></a>
<a href="https://github.com/wolkowyski/competitor-watch-api/actions/workflows/tests.yml"><img src="https://img.shields.io/github/actions/workflow/status/wolkowyski/competitor-watch-api/tests.yml?branch=main&style=flat-square&label=tests" alt="tests"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/licencia-MIT-6e7681?style=flat-square" alt="licencia: MIT"></a>

<img src="https://img.shields.io/badge/Python%203.11%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+">
<img src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI">
<img src="https://img.shields.io/badge/Pydantic-E92063?style=flat-square&logo=pydantic&logoColor=white" alt="Pydantic">
<img src="https://img.shields.io/badge/SQLite-0F80CC?style=flat-square&logo=sqlite&logoColor=white" alt="SQLite">
<img src="https://img.shields.io/badge/Beautiful%20Soup-5A6B73?style=flat-square" alt="Beautiful Soup">
<img src="https://img.shields.io/badge/JWT-444444?style=flat-square&logo=jsonwebtokens&logoColor=white" alt="JWT">
<img src="https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white" alt="Docker">
<img src="https://img.shields.io/badge/pytest-0A9EDC?style=flat-square&logo=pytest&logoColor=white" alt="pytest">
<img src="https://img.shields.io/badge/GitHub%20Actions-2088FF?style=flat-square&logo=githubactions&logoColor=white" alt="GitHub Actions">

[English](README.md) · **Español**

[El problema](#-el-problema) &nbsp;·&nbsp;
[Qué hace](#-qué-hace) &nbsp;·&nbsp;
[Instalación](#-instalación) &nbsp;·&nbsp;
[Funciones](#-funciones) &nbsp;·&nbsp;
[Recorrido](#-recorrido) &nbsp;·&nbsp;
[Endpoints](#-endpoints) &nbsp;·&nbsp;
[Cómo funciona](#-cómo-funciona) &nbsp;·&nbsp;
[Límites](#-límites)

<picture>
  <source media="(max-width: 600px)" srcset="docs/img/demo-phone.webp">
  <img src="docs/img/demo.webp" alt="Swagger UI: una lectura encuentra dos precios cambiados, y /catalog/changes muestra el precio de antes y el de ahora de cada uno" width="100%">
</picture>

<sub>Una lectura encuentra dos precios cambiados, y la API dice cuáles.</sub>

</div>

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/problem-dark.svg"><img src="docs/img/icons/problem-light.svg" alt="" width="26" align="absmiddle"></picture> El problema

| <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/window-dark.svg"><img src="docs/img/icons/window-light.svg" alt="" width="36" align="absmiddle"></picture><br>Mirar a mano lleva demasiado | <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/activity-dark.svg"><img src="docs/img/icons/activity-light.svg" alt="" width="36" align="absmiddle"></picture><br>El precio de ayer se perdió | <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/limits-dark.svg"><img src="docs/img/icons/limits-light.svg" alt="" width="36" align="absmiddle"></picture><br>Un número errado es peor que ninguno |
|:---:|:---:|:---:|
| Para saber los precios de un competidor hay que abrir cada producto y copiar números en una planilla. | La tienda solo muestra el de hoy. Si nadie lo anotó, no se sabe si subió o bajó. | Una página que no carga puede parecer un precio de 0, o un producto que ya no está. |

La hice como proyecto final del curso FlyRank Backend AI Engineering ([v1.0.0](https://github.com/wolkowyski/competitor-watch-api/releases/tag/v1.0.0) es la versión que entregué) y la seguí mejorando. Lee [books.toscrape.com](https://books.toscrape.com), una tienda pública hecha para practicar esto.

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/what-dark.svg"><img src="docs/img/icons/what-light.svg" alt="" width="26" align="absmiddle"></picture> Qué hace

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/img/es/history-phone-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/img/es/history-phone-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/es/history-dark.svg">
  <img src="docs/img/es/history-light.svg" alt="El precio de un libro en ocho lecturas diarias. Cambia dos veces, y se guardan solo tres filas" width="100%">
</picture>

Cada **lectura** (`sync`) recorre las páginas de la tienda y compara cada producto con lo último que sabía. Guarda una fila solo cuando el precio o el stock es distinto, así que leer la tienda todos los días no llena la base con el mismo número. Con esas filas, la API responde cómo llegó un producto a su precio y qué se movió en todo el catálogo desde una fecha.

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/install-dark.svg"><img src="docs/img/icons/install-light.svg" alt="" width="26" align="absmiddle"></picture> Instalación

Con Docker es igual en todos los sistemas. La imagen se publica con cada versión:

```bash
docker run -p 8000:8000 -e API_PASSWORD=pick-one -v competitorwatch:/data ghcr.io/wolkowyski/competitor-watch-api:latest
```

Después abrí [localhost:8000/docs](http://localhost:8000/docs), donde cada ruta se puede probar desde el navegador. Sin Docker, hace falta Python 3.11 o más nuevo:

### En Windows

```powershell
git clone https://github.com/wolkowyski/competitor-watch-api.git
cd competitor-watch-api
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
.venv\Scripts\python -m uvicorn app.main:app --reload
```

### En Linux y macOS

```bash
git clone https://github.com/wolkowyski/competitor-watch-api.git
cd competitor-watch-api
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
.venv/bin/python -m uvicorn app.main:app --reload
```

> [!TIP]
> Para probar las consultas sin usar la red, `python -m app.seed` carga cinco productos de ejemplo.
>
> Si otro programa usa el puerto 8000, agregá `--port 8010` al último comando.

<details>
<summary><b>Configuración</b></summary>

Van en `.env` o como variables de entorno. [`.env.example`](.env.example) las tiene todas.

| Variable | Por defecto | Para qué |
|---|---|---|
| `JWT_SECRET` | al azar | Firma los tokens. Vacía, dejan de servir cuando la API se reinicia |
| `JWT_EXPIRE_MINUTES` | `30` | Cuánto dura un token |
| `API_USERNAME` y `API_PASSWORD` | `admin` y `change-me` | Lo que acepta `/auth/token`. La API avisa mientras la contraseña sea la de fábrica |
| `DATABASE_FILE` | `competitor_data.db` | El archivo de SQLite |
| `CACHE_DIR` | `cache` | Dónde se guardan las páginas |
| `CACHE_TTL_SECONDS` | `3600` | Cuánto se usa una página antes de volver a pedirla |

</details>

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/features-dark.svg"><img src="docs/img/icons/features-light.svg" alt="" width="26" align="absmiddle"></picture> Funciones

### ¿Qué cambió desde el lunes?

```bash
curl "localhost:8000/catalog/changes?since=2026-12-21"
```

```json
[
  {
    "product_id": 4,
    "title": "Sharp Objects",
    "previous_price_gbp": 47.82,
    "price_gbp": 52.1,
    "previous_availability_text": "In stock",
    "availability_text": "In stock",
    "observed_at": "2026-12-26T01:21:46+00:00"
  }
]
```

Cada cambio viene con lo que decía antes, y el más nuevo va primero. Incluye el precio y el stock, así que también dice cuándo algo se agotó o volvió. `/catalog/products/{id}/history` da la historia entera de un solo producto.

### ¿Y si una página no carga?

```json
{ "id": 3, "status": "PARTIAL", "pages_read": 1, "items_ingested": 20, "error": "Page 2 could not be fetched" }
{ "id": 4, "status": "FAILED",  "pages_read": 0, "items_ingested": 0,  "error": "Page 1 could not be fetched" }
```

Guarda lo que leyó y lo dice. Una lectura que perdió una página es `partial`, una que no leyó nada responde `502`, y las dos quedan en `/catalog/syncs`. Un producto cuyo precio no se puede leer se saltea y se cuenta, nunca se guarda como 0, y una calificación que falta es `null`.

### Y además

<table><tr><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/speed-dark.svg"><img src="docs/img/icons/speed-light.svg" alt="" width="22" align="absmiddle"></picture> &nbsp;<b>Sin&nbsp;apuro</b></td><td>Medio segundo entre pedidos, una lectura a la vez, un nombre propio y las páginas guardadas por una hora.</td></tr><tr><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/lock-dark.svg"><img src="docs/img/icons/lock-light.svg" alt="" width="22" align="absmiddle"></picture> &nbsp;<b>Tokens</b></td><td>Leer es libre. Leer la tienda y borrar piden un token firmado que vence.</td></tr><tr><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/features-dark.svg"><img src="docs/img/icons/features-light.svg" alt="" width="22" align="absmiddle"></picture> &nbsp;<b>Filtros</b></td><td>Por precio y por palabras del título, en páginas, con el total en una cabecera.</td></tr><tr><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/folder-dark.svg"><img src="docs/img/icons/folder-light.svg" alt="" width="22" align="absmiddle"></picture> &nbsp;<b>Bases&nbsp;viejas</b></td><td>Una de la versión 1.0 se actualiza cuando arranca la API, sin perder sus productos.</td></tr></table>

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/terminal-dark.svg"><img src="docs/img/icons/terminal-light.svg" alt="" width="26" align="absmiddle"></picture> Recorrido

<details open>
<summary><b>Linux, macOS, Git Bash</b></summary>

```bash
# 1. Un token, con las credenciales del ejemplo
TOKEN=$(curl -s -X POST localhost:8000/auth/token -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "change-me"}' | python3 -c "import sys, json; print(json.load(sys.stdin)['access_token'])")

# 2. Leer la tienda: 3 páginas, 60 productos
curl -s -X POST localhost:8000/catalog/sync -H "Authorization: Bearer $TOKEN"

# 3. Filtrar. El total viene en la cabecera X-Total-Count
curl -i "localhost:8000/catalog/products?min_price=20&max_price=30&limit=5"

# 4. La historia de uno, y todos los cambios
curl -s localhost:8000/catalog/products/1/history
curl -s localhost:8000/catalog/changes

# 5. Leerla de nuevo ahora, sin esperar la hora de la caché
curl -s -X POST "localhost:8000/catalog/sync?refresh=true" -H "Authorization: Bearer $TOKEN"
```

</details>

<details>
<summary><b>PowerShell</b></summary>

```powershell
$api = "http://localhost:8000"
$login = @{ username = "admin"; password = "change-me" } | ConvertTo-Json
$token = (Invoke-RestMethod "$api/auth/token" -Method Post -ContentType application/json -Body $login).access_token
$auth = @{ Authorization = "Bearer $token" }

Invoke-RestMethod "$api/catalog/sync" -Method Post -Headers $auth
Invoke-RestMethod "$api/catalog/products?min_price=20&max_price=30&limit=5"
Invoke-RestMethod "$api/catalog/products/1/history"
Invoke-RestMethod "$api/catalog/changes"
Invoke-RestMethod "$api/catalog/sync?refresh=true" -Method Post -Headers $auth
```

</details>

La primera lectura tarda unos cuatro segundos, uno y medio de espera a propósito entre páginas. Con las páginas ya guardadas, 50 ms.

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/report-dark.svg"><img src="docs/img/icons/report-light.svg" alt="" width="26" align="absmiddle"></picture> Endpoints

| Ruta | Qué hace |
|---|---|
| **Token** | Cambia el usuario y la contraseña por un token<br>`POST /auth/token` |
| **Lectura** | Lee la tienda. `refresh=true` saltea la caché<br>`POST /catalog/sync` |
| **Lecturas** | Las últimas, con las parciales y las fallidas<br>`GET /catalog/syncs` |
| **Productos** | Con `min_price`, `max_price`, `search`, `limit` y `offset`<br>`GET /catalog/products` |
| **Producto** | Uno de ellos<br>`GET /catalog/products/{id}` |
| **Borrar** | Borra un producto y su historial<br>`DELETE /catalog/products/{id}` |
| **Historial** | Cada precio y stock que tuvo, del más viejo al más nuevo<br>`GET /catalog/products/{id}/history` |
| **Cambios** | Qué cambió, lo más nuevo primero. Con `since` y `limit`<br>`GET /catalog/changes` |
| **Salud** | Lee la base. `503` si no puede<br>`GET /health` |

`POST /catalog/sync` y `DELETE` piden el token.

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/how-dark.svg"><img src="docs/img/icons/how-light.svg" alt="" width="26" align="absmiddle"></picture> Cómo funciona

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/img/es/flow-phone-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/img/es/flow-phone-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/es/flow-dark.svg">
  <img src="docs/img/es/flow-light.svg" alt="Las rutas llaman al scraper, que lee la tienda y le pasa los productos al catálogo, el único que habla con SQLite" width="100%">
</picture>

Hay una sola tienda y una sola base, así que los módulos son funciones simples que se llaman entre sí. Los productos se reconocen por su dirección: un id es el mismo entre lecturas. Todo lo que hace una lectura se guarda en una sola transacción, así que un corte en el medio deja el catálogo anterior.

`/catalog/changes` compara cada fila del historial con la anterior, con la función de ventana `LAG` de SQL. Por eso ninguna columna tiene que repetir el precio viejo.

<details>
<summary><b>Las tablas</b></summary>

```mermaid
erDiagram
    products ||--o{ price_history : "has"
    products {
        integer id PK
        text title
        text product_url UK
        text price_text "as published"
        real price_gbp "parsed"
        text availability_text
        text rating_text "nullable"
        text source_page
        text fetched_at
    }
    price_history {
        integer id PK
        integer product_id FK "deleted with the product"
        real price_gbp
        text availability_text
        text observed_at
    }
    sync_logs {
        integer id PK
        text timestamp
        text status "COMPLETED, PARTIAL or FAILED"
        integer pages_read
        integer items_ingested
        integer new_products
        integer changed_products
        integer duration_ms
        text error "nullable"
    }
```

</details>

<details>
<summary><b>Qué hace una lectura, paso a paso</b></summary>

```mermaid
flowchart TD
    A["POST /catalog/sync"] --> B["Traer la página: de la caché<br/>si es reciente, o del sitio"]
    B -- ok --> C["Interpretar los productos"]
    C -- "página siguiente, hasta 3" --> B
    B -- "falla en la página 1" --> X["502, anotada como FAILED"]
    B -- "falla después" --> P["Guardar lo leído,<br/>anotada como PARTIAL"]
    C -- "última página" --> F{"¿Producto<br/>conocido?"}
    P --> F
    F -- no --> G["Agregarlo con su primera<br/>fila de historial"]
    F -- sí --> H{"¿Cambió el precio<br/>o el stock?"}
    H -- sí --> I["Actualizarlo y sumar<br/>una fila de historial"]
    H -- no --> J["Actualizar fetched_at"]
```

</details>

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/limits-dark.svg"><img src="docs/img/icons/limits-light.svg" alt="" width="26" align="absmiddle"></picture> Límites

- Lee las páginas de books.toscrape.com. Otra tienda necesita sus propios selectores en `scraper.py`.
- La lectura corre dentro del pedido. Para repetirla todos los días, llamá a `POST /catalog/sync` desde cron o el Programador de tareas.
- Hay un solo usuario, y no hay límite de intentos para entrar. Antes de abrirla a internet, poné un proxy con límite adelante.
- SQLite y el candado de una lectura a la vez son para un solo proceso. Varias copias necesitarían PostgreSQL.
- La tienda nunca cambia sus precios. Para la grabación de arriba se usó una copia local con dos precios editados.

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/dev-dark.svg"><img src="docs/img/icons/dev-light.svg" alt="" width="26" align="absmiddle"></picture> Contribuir

```bash
python -m pip install -r requirements-dev.txt
python -m pytest
ruff check . && ruff format --check .
```

Los tests no usan la red: el scraper lee páginas armadas en memoria. Cubren los tokens, las lecturas con sus fallas, dos lecturas a la vez, el historial, la caché, los filtros y la actualización de una base vieja. Corren en Windows y en Linux con cada cambio, y la imagen de Docker se arma y se le pregunta si está sana.

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/license-dark.svg"><img src="docs/img/icons/license-light.svg" alt="" width="26" align="absmiddle"></picture> Licencia

[MIT](LICENSE) © Braian Leonel Wolkowyski
