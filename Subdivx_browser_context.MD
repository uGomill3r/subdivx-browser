# SubDivX Browser — Contexto del proyecto

## Descripción
App Django 5.2 para buscar y descargar subtítulos desde SubDivX (vía SubX API) en una Raspberry Pi. Acceso desde red local via navegador web con diseño responsivo.

Dos secciones independientes (no se mezclan, se navega a una u otra desde el topbar):
- **Películas** (app `browser`): flujo original, carpetas `Título (año)`, búsqueda automática con cascada de filtros (usuario/tipo/resolución), un video ↔ un subtítulo `.es.srt`.
- **Series** (app `series`): agregada para reemplazar a la app externa **media-renamer** (ahora descontinuada). Explorador de árbol de carpetas libre (sin asumir estructura de nombre), renombrado de videos/subtítulos por posición con drag&drop, y búsqueda/descarga de subtítulos vía la API de SubDivX adaptada a packs de temporada completos.

---

## Stack técnico
- **Django 5.2** — framework principal
- **Gunicorn** — servidor WSGI (gthread, 1 worker, 4 threads)
- **nginx** — proxy reverso + sirve archivos estáticos
- **HTMX** — interactividad sin JS pesado
- **Bootstrap 5** — UI responsiva
- **Sin base de datos** — solo filesystem y API calls
- **Cookie firmada** — la biblioteca activa se guarda por navegador en una cookie firmada con `SECRET_KEY` (no se usan sesiones de Django)
- **SubX API** — `https://subx-api.duckdns.org/api` — API no oficial de SubDivX
- **subx-bridge** — proveedor alternativo autohospedado (opcional)
- **rarfile** — soporte para descomprimir RAR (requiere `unrar` en el sistema)

---

## Infraestructura en Raspberry Pi
- **OS**: Raspberry Pi OS
- **Usuario**: `pi`
- **Proyecto**: `/home/pi/subdivx-browser`
- **Venv**: `/home/pi/subdivx-browser/venv`
- **Media**: `/mnt/HDD/Descargas/` y `/mnt/HDD/Library/Movies/` (HDD externo USB)
- **Puertos**:
  - nginx: `8002` (público, acceso desde red local)
  - Gunicorn: `8001` (interno)
- **Acceso**: `https://pibox.lan:8002`
- **Hostname**: `pibox`
- **Dominio local**: `pibox.lan` → `192.168.11.120` (configurado en Pi-hole)
- **HTTPS**: certificado mkcert para `pibox.lan`, CA instalada en iOS y macOS

### Permisos importantes
- `/home/pi` debe tener `o+x` para que nginx pueda servir estáticos:
  ```bash
  chmod o+x /home/pi
  ```

### Servicios systemd
```bash
sudo systemctl status subdivx-browser   # Gunicorn
sudo systemctl status nginx
sudo journalctl -u subdivx-browser -f   # logs app
sudo journalctl -u nginx -f             # logs nginx
```

### Actualizar en Raspberry
```bash
cd ~/subdivx-browser
git pull
pip install -r requirements.txt --index-url https://pypi.org/simple/
python manage.py collectstatic --noinput
sudo systemctl restart subdivx-browser
```

---

## Estructura del proyecto
```
subdivx_browser/
├── .env                          ← variables de entorno (no en repo)
├── .env.sample                   ← plantilla
├── config.json                   ← config runtime (no en repo, ver .sample)
├── config.json.sample            ← plantilla de config runtime
├── manage.py
├── start.sh                      ← arranque Gunicorn
├── requirements.txt
├── README.md
├── subdivx_browser_context.md    ← este archivo
├── config/
│   ├── settings.py
│   ├── urls.py                   ← include("browser.urls", namespace="browser")
│   └── wsgi.py
└── browser/
    ├── views.py
    ├── urls.py
    ├── middleware.py             ← MediaRootOverrideMiddleware + cookie firmada
    ├── services/
    │   ├── config.py             ← lectura/escritura config.json, fallback a .env
    │   ├── filesystem.py         ← parseo carpetas/videos, extracción ZIP/RAR
    │   ├── subx.py               ← cliente SubX API, lógica de filtros y búsqueda
    │   ├── subx_bridge.py        ← cliente del proveedor alternativo
    │   ├── subtitle_types.py     ← dataclass SubtitleResult + mapeo
    │   └── cf_cookie_capture.py  ← captura interactiva de cookie de Cloudflare
    ├── static/
    │   └── browser/
    │       └── apple-touch-icon.png  ← ícono 180x180 para iOS/iPadOS
    ├── templatetags/
    │   └── browser_extras.py     ← filtro get_item para dicts en templates
    └── templates/browser/
        ├── base.html             ← layout, fuentes Inter+DM Mono, topbar con selector Películas/Series
        ├── index.html            ← carga lazy via HTMX + switch de biblioteca
        ├── folder.html           ← pestañas por video, búsqueda automática, spinner
        ├── settings.html         ← configuración: ruta, usuario, palabras, tipos, resoluciones
        ├── error.html
        ├── logs.html             ← visor de logs con filtro por nivel
        └── partials/
            ├── folder_list.html  ← lista con pestañas sin/con subtítulo, contadores
            ├── folder_card.html  ← tarjeta de carpeta, botón "mover a biblioteca"
            ├── results.html      ← resultados, modal descripción, Ver todos, badge sin año
            ├── success.html      ← confirmación descarga, vuelve al inicio
            ├── select_srt.html   ← modal selección .srt en archivo comprimido
            ├── keyword_form.html ← búsqueda por keyword (AND multi-palabra)
            ├── free_search_form.html ← búsqueda libre (término directo a la API)
            └── api_test_result.html  ← resultado del test de conexión a la API

series/                            ← sección Series (independiente de browser/, no comparte carpetas)
├── views.py                       ← index (shell) + endpoints JSON
├── urls.py                        ← namespace "series"
├── services/
│   ├── renamer.py                 ← list_subfolders, list_files_in_path, rename_files,
│   │                                 resolve_safe_path (valida contra SERIES_ROOT)
│   └── subtitles.py                ← búsqueda/descarga de subtítulos (API directa de SubDivX,
│                                      nunca subx-bridge) + extract_all_subtitles (packs ZIP/RAR)
├── static/series/
│   └── main.js                    ← árbol de carpetas, drag&drop (SortableJS CDN), fetch a la API
└── templates/series/
    └── index.html                 ← extends "browser/base.html" — árbol + tabs Videos/Subtítulos
```

---

## Variables de entorno (.env)
```
SECRET_KEY=cadena-larga-y-random
DEBUG=False
SUBX_API_KEY=tu_api_key
SUBDIVX_PREFERRED_USER=TaMaBin
MEDIA_ROOT=/mnt/HDD/Descargas
MEDIA_EXCLUDED_FOLDERS=ZenZone
SUBX_BRIDGE_URL=https://subxbridge.lan:8443
SUBX_BRIDGE_API_KEY=una-clave-secreta
SUBX_BRIDGE_DIR=/home/pi/subx-bridge
SUBDIVX_USER_AGENT=Mozilla/5.0 ...
MOVE_SOURCE_PATH=/mnt/HDD/Descargas
MOVE_DEST_PATH=/mnt/HDD/Library/Movies
REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt
SERIES_ROOT=/mnt/HDD/Library/Series
```

---

## config.json (no en repo, plantilla en config.json.sample)
```json
{
  "media_root": "/mnt/HDD/Descargas",
  "preferred_user": "TaMaBin",
  "preferred_words": ["LATINO"],
  "media_root_options": [
    "/mnt/HDD/Descargas",
    "/mnt/HDD/Library/Movies/"
  ],
  "release_types": [
    {"name": "BluRay",  "keywords": ["bluray", "blu-ray", "bdrip", "brip"]},
    {"name": "WEBRip",  "keywords": ["webrip", "web-rip"]},
    {"name": "WEB-DL",  "keywords": ["webdl", "web-dl", "web dl"]},
    {"name": "HDTV",    "keywords": ["hdtv"]}
  ],
  "resolutions": [
    {"name": "720p",  "keywords": ["720p", "720"]},
    {"name": "1080p", "keywords": ["1080p", "1080", "fhd"]},
    {"name": "2160p", "keywords": ["2160p", "2160", "4k", "uhd"]}
  ],
  "api_provider": "subx",
  "subx_bridge_url": ""
}
```

- `media_root_options`: lista de rutas para el select en settings y para el switch del index. Se edita manualmente. Si está vacío o ausente, se muestra input libre en settings y no aparece el switch.
- `preferred_words`: chips editables desde la UI. Se aplican como filtro AND sobre usuario + tipo + resolución.
- `release_types`: lista de objetos `{name, keywords}`. Editables desde la UI — chips con modal de keywords por tipo.
- `resolutions`: igual que release_types. Editables desde la UI.
- `api_provider`: `"subx"` o `"subx_bridge"`.
- Tiene prioridad sobre `.env`. Si no existe, usa valores del `.env` y defaults de `config.py`.

---

## Tipografía
- **Inter** (wght 400/600/700/800) — títulos, botones, headers, brand
- **DM Mono** (wght 300/400/500) — body, inputs, tabs, código
- Cargadas desde Google Fonts con `rel="preload"` no bloqueante

---

## Favicon e ícono
- **Favicon**: SVG inline en `<link rel="icon">` — letras Sx sobre fondo oscuro + `favicon.ico` en `/` via nginx
- **Apple touch icon**: PNG 180×180 en `browser/static/browser/apple-touch-icon.png`, servido también desde `/apple-touch-icon.png` y `/apple-touch-icon-precomposed.png` via nginx

## PWA / Íconos
- **apple-touch-icon.png**: PNG 180×180 en `browser/static/browser/`, servido también desde `/apple-touch-icon.png` y `/apple-touch-icon-precomposed.png` via nginx
- **favicon.ico**: en `browser/static/browser/`, servido desde `/favicon.ico` via nginx
- Con HTTPS + dominio `pibox.lan` Safari iOS muestra el ícono correctamente en favoritos — no se necesita manifest ni Service Worker
- `.local` no funciona para íconos en favoritos de Safari iOS aunque HTTPS esté configurado; `.lan` vía Pi-hole sí funciona

---

## Diseño visual
- Tema oscuro con variables CSS en `:root`
- `--accent: #e8c840` (dorado), `--text: #f2f3fa`, `--text-muted: #e7e9f5`
- `.section-header`: color `var(--accent)`, border-bottom `var(--accent-dim)`
- `.criteria-badge`: píldora con borde `accent-dim`, texto `accent`
- `.criteria-badge-warn`: píldora ámbar (`#d9a441`) para el aviso de "sin filtro de año"

---

## Búsqueda de subtítulos (rediseño 2026-12-26) — reemplaza a las cascadas anteriores
- Sin filtros ocultos: se muestran todos los resultados, ordenados por afinidad (`browser/services/ranking.py`).
  Usuario preferido, formato, resolución y palabras preferidas son etiquetas y filtros opcionales (chips).
- Película: campos editables de título y año. Series: un solo campo de título. Ya no hay keyword, búsqueda libre ni «Ver todos».
- Si no hay resultados se reintenta sin año, incluso si va dentro del título.
- `browser/services/naming.py`: título y año desde nombres con puntos o espacios. Las carpetas con marca de temporada
  no salen en Películas. La limpieza al descargar solo actúa en carpetas `Título (año)`.
- Parcial compartido `browser/partials/result_list.html` y `browser/static/browser/results.js`.

---

## Formato de carpetas de media
Solo se requiere `Título (año)` — resolución y tipo se leen del archivo de video.

```
Título (año) [resolución opcional] [tipo opcional] ...
```

- **Resolución** extraída del nombre del archivo de video (720p / 1080p / 2160p)
- **Tipo** extraído del nombre del archivo (BluRay / WEBRip / WEB-DL / HDTV)
- Default resolución: `1080p` / Default tipo: `BluRay`
- Extensiones soportadas: `.mp4`, `.mkv`

---

## Switch de biblioteca

El index permite alternar la biblioteca activa sin pasar por Configuración, cuando `media_root_options` tiene 2+ rutas.

### Flujo
1. `index` pasa `media_root_options` y `current_media_root` al template.
2. El template renderiza:
   - **2 opciones** → segmented control con dos botones, la activa resaltada.
   - **3+ opciones** → botones `◀ ▶` con la ruta activa en el medio (rotación circular).
3. Click → `POST /switch-media-root/` con el path elegido.
4. `switch_media_root_view` valida que el path esté en `media_root_options` (rechaza con 400 si no), setea la cookie firmada `sdx_media_root` y responde JSON.
5. El frontend actualiza el estado visual y dispara `htmx.ajax` a `folder_list` para recargar el listado.

### Persistencia: cookie firmada
- Nombre: `sdx_media_root`. Firma con `SECRET_KEY` + salt `browser.media_root`. Duración 1 año. `HttpOnly`, `SameSite=Lax`.
- **No se usan sesiones de Django**: el proyecto no tiene base de datos, y configurar `SESSION_ENGINE` con `signed_cookies` seguía dando 500 al guardar. La cookie firmada evita todo el framework de sesiones.
- El valor de la cookie **no es manipulable** por el cliente (cualquier modificación invalida la firma y `get_signed_cookie` devuelve `default=None`).

### Middleware
`browser/middleware.py`:
- `MediaRootOverrideMiddleware` lee la cookie y la expone via `thread_local` (`get_current_media_root_override()`).
- `set_media_root_cookie(response, path)` adjunta la cookie firmada a una respuesta.
- `config.get_media_root()` consulta el thread-local primero; solo acepta el override si el path está en `media_root_options` (defensa adicional).

### Prioridad de `get_media_root()`
1. Override de cookie (si el path está en `media_root_options`)
2. `config.json` → `media_root`
3. `settings.MEDIA_ROOT_PATH` (env)

---

## Sección Series

Reemplaza a la app externa **media-renamer** (descontinuada), absorbida como la app Django `series`. No comparte código de parseo de carpetas con Películas — la estructura de carpetas de series es libre (`Serie/Temporada N/...`), no `Título (año)`.

### Explorador y renombrado (`series/services/renamer.py`)
- `resolve_safe_path(path)`: resuelve a ruta absoluta y valida que quede dentro de `SERIES_ROOT` (rechaza path traversal). La usan todas las demás funciones del módulo y también `subtitle_download_view`.
- `list_subfolders(path)` / `list_files_in_path(path)`: alimentan el árbol y las listas de video/subtítulo del explorador (endpoints `api/folders/` y `api/files/`).
- `rename_files(action, path, video_files, sub_files)`: renombra por posición.
  - `rename_subtitles`: cada subtítulo → `{nombre_del_video}.es{ext_original_del_sub}`.
  - `rename_videos`: cada video → `{nombre_del_subtítulo}{ext_original_del_video}`.
  - Falla (sin tocar disco) si las cantidades no coinciden o si la lista está vacía.

### Búsqueda y descarga de subtítulos (`series/services/subtitles.py`)
- **Siempre usa la API directa de SubDivX** (`SUBX_BASE_URL`, importado de `browser.services.subx`) — a propósito **no** respeta `get_api_provider()`/subx-bridge, aunque ese sea el proveedor activo configurado para Películas. Reusa de `browser.services.subx` solo lo genérico: `SUBX_BASE_URL` y `filter_by_keyword`; de `browser.services.subtitle_types` reusa `SubtitleResult`/`to_subtitle_results`.
- `build_search_title(path)`: arma un título sugerido detectando la temporada en el nombre de la carpeta seleccionada (patrones `season/temporada/temp N` o `S0N`) y usando el nombre de la carpeta **padre** como nombre de serie → ej. `.../Breaking Bad/Season 01` → `"Breaking Bad S01"`. Si no detecta temporada, devuelve el nombre de carpeta limpiado (puntos/guiones bajos → espacios). Si la carpeta de temporada está directamente bajo `SERIES_ROOT` (sin carpeta dedicada a la serie), evita el título genérico que resultaría de usar la raíz como "nombre de serie" y usa el propio nombre de carpeta sin la parte de temporada. Es solo un punto de partida — pensado para mostrarse editable en la UI antes de buscar.
- `search(title, keyword="", free_query="")`: sin la cascada de Películas (no hay tipo/resolución para packs de temporada).
  - `free_query` → búsqueda nueva e independiente, ignora `title`.
  - `keyword` (con `title`) → filtra resultados de `title`; si el filtro no deja nada, devuelve todos los de `title` sin filtrar.
  - Solo `title` → resultados de la API tal cual.
- `extract_all_subtitles(content, dest_folder)`: a diferencia de Películas (que extrae **un** `.srt` elegido por el usuario), acá se asume que el archivo descargado es el **pack completo de la temporada** y se extraen **todos** los archivos con extensión en `SERIES_SUBTITLE_EXTENSIONS` (no solo `.srt`), aplanando cualquier subcarpeta interna del ZIP/RAR directo en `dest_folder`. Antes de escribir a disco, agrupa los nombres por episodio (misma base sin la etiqueta de variante de idioma al final del nombre, tolerando paréntesis anidados) y, si un episodio trae tanto versión España como Latinoamérica, descarta la de España (ver `_select_names_to_keep`/`_detect_language_variant`). Si el contenido descargado no es un comprimido reconocido, se guarda tal cual como un único archivo (`subtitulo_descargado.srt`). Sobrescribe por nombre si ya existe, logueando WARNING — no hay merge ni backup automático. Después de extraer, el usuario ordena/renombra con el explorador existente (drag&drop + rename_files) — no hay matching automático video↔subtítulo para series.

### Endpoints (`series/urls.py`, namespace `series`)
| Método | Ruta | Vista | Uso |
|---|---|---|---|
| GET | `/series/` | `index` | Shell HTML del explorador |
| GET | `/series/api/folders/?path=` | `list_folders_view` | Subcarpetas de `path` |
| GET | `/series/api/files/?path=` | `list_files_view` | Videos/subtítulos de `path` |
| POST | `/series/api/rename/` | `rename_files_view` | Body JSON `{action, path, video_files, sub_files}` |
| GET | `/series/api/suggest-title/?path=` | `suggest_title_view` | Título sugerido para la búsqueda |
| GET | `/series/api/subtitle-search/?title=&keyword=&free_query=` | `subtitle_search_view` | Busca en la API de SubDivX |
| POST | `/series/api/subtitle-download/` | `subtitle_download_view` | Body JSON `{subtitle_id, path}` — descarga y extrae en `path` |

### Frontend (`series/templates/series/index.html` + `series/static/series/main.js`)
- **No usa HTMX** (a diferencia de Películas) — vanilla JS + fetch contra los endpoints JSON de arriba, siguiendo el patrón del media-renamer original.
- Config pasada del template al JS vía atributos `data-*` en `#series-app` (no `json_script`): `data-api-folders`, `data-api-files`, `data-api-rename`, `data-initial-path`.
- CSRF: token en un `{% csrf_token %}` dentro de `#series-app`, leído en JS y enviado como header `X-CSRFToken` en los POST — mismo patrón que usa `browser/templates/browser/index.html`.
- Árbol de carpetas expandible (no drill-down de una sola carpeta) — cada nodo carga sus hijos on-demand al expandir.
- Reorder de videos/subtítulos con **SortableJS** (CDN, pineado en `1.15.2`, `cdnjs.cloudflare.com`) — no se agregó como dependencia global del proyecto, solo se carga en `series/templates/series/index.html`.
- Tabs Videos/Subtítulos: toggle manual en JS (el proyecto no carga el bundle JS de Bootstrap, solo su CSS).
- **Panel de búsqueda/descarga de subtítulos** (`series-subtitles-panel` en `index.html`, debajo del explorador): al seleccionar una carpeta se pide `api/suggest-title/` y se precarga en un input editable. Botón "Buscar" dispara `api/subtitle-search/` (título + keyword/free_query opcionales) y renderiza cada resultado (título, uploader, cantidad de descargas, descripción) con un botón "Descargar". Al descargar, llama a `api/subtitle-download/` con `{subtitle_id, path}` y, si sale bien, refresca el listado de archivos (`fetchAndDisplayFiles`) para reordenar/renombrar con lo ya existente.
- **Selección de carpeta en el árbol**: se trackea con una variable `selectedFolderRow` en `main.js` (no `querySelectorAll(".selected")`) para evitar que queden marcadas más de una fila a la vez.
- **Filtro Español España vs Español Latinoamérica**: `series/services/subtitles.py` detecta, en el nombre de cada archivo de subtítulo dentro del ZIP/RAR, una etiqueta de variante al final (con o sin tildes, entre paréntesis —incluso anidados, ej. `"(Español (España))"`— o separada por guiones: "Latinoamérica"/"Latino" vs "España"/"Castellano"). Si un mismo episodio trae ambas variantes, se descarta la de España y se extrae solo la de Latinoamérica. Si no hay etiqueta o no hay alternativa Latinoamérica, se conserva el archivo tal cual. Verificado contra nombres reales (`Cape.Fear.S01E0N.Título (Español (España/Latinoamérica)).srt`).
- **Nota de implementación**: el JS toma el identificador de cada resultado como `item.id` (con fallback a `item.subtitle_id`) y las URLs de los tres endpoints se leen de `data-api-suggest-title`, `data-api-subtitle-search`, `data-api-subtitle-download` en `#series-app` (mismo patrón que los atributos ya existentes).

### Selector de sección en el topbar (`browser/templates/browser/base.html`)
- Dos links `.topbar-section-link` ("Películas" / "Series") junto al brand, resaltando el activo vía `request.resolver_match.namespace` (requiere el context processor `django.template.context_processors.request`, ya configurado).
- Películas queda sin cambios funcionales — solo se le agregó el selector visual.

---



La búsqueda envía `title` **y** `year` como parámetros separados a la API SubX.

### Reintento sin año
Si la búsqueda con `(title, year)` no devuelve resultados y la carpeta tiene año, se reintenta automáticamente con `(title, "")`. Cubre casos donde el año del archivo no coincide con el año del subtítulo publicado (ej: `McLaren (2016)` en la carpeta vs. `McLaren (2017)` en Subdivx). Cuando se descarta el año, se setea `year_filter_dropped = True` y se muestra un badge ámbar al lado del criterio en `results.html`.

Se aplica en **dos lugares** de `search_subtitles_view`:
- Búsqueda automática inicial (rama `else`)
- Ver todos (`show_all=1`)

No se aplica en la rama `keyword` (`search_with_fallback` sigue pasando `year` a la API).

### Búsqueda inicial automática (sin keyword):
1. `search_subtitles(title, year)` → si vacío y hay año, `search_subtitles(title, "")` (marca `year_filter_dropped`)
2. Usuario preferido + tipo + resolución + preferred_words (AND, todas las condiciones)
3. Si no hay resultados → tipo + resolución sin usuario (automático, muestra aviso en UI con criterio `no_user+type+res`)
4. Si tampoco hay resultados → muestra formulario keyword + "Ver todos" + "+ Búsqueda libre"

### Con keyword manual:
- Busca en todos los resultados de la API (AND entre palabras)
- Si no hay resultados con keyword → tipo + resolución → todos los disponibles

### Ver todos:
- Disponible siempre, salta toda la cascada, muestra los 20 resultados de la API
- Aplica el mismo reintento sin año que la búsqueda automática

### Búsqueda libre:
- Disponible en el pie de resultados como "+ Búsqueda libre"
- **También se muestra directamente cuando `criteria == "none"`** (la API no devolvió nada ni siquiera sin año) — antes solo se mostraba en `free_none`
- Es nueva e independiente: las palabras ingresadas van directo a la API como término de búsqueda, sin usar título/año/tipo/resolución/usuario del video

### Criterios reportados en UI (`criteria`):
| Valor | Descripción |
|-------|-------------|
| `user+type+res+words` | usuario + tipo + resolución + palabras preferidas |
| `user+type+res` | usuario + tipo + resolución |
| `no_user+type+res` | sin usuario preferido — tipo + resolución |
| `type+res` | tipo + resolución (sin usuario configurado) |
| `keyword` | búsqueda por keyword manual |
| `all` | todos los disponibles |
| `none` | sin resultados en la API (ni siquiera sin año) |
| `needs_keyword` | sin resultados del usuario preferido — pide keyword |
| `free` | búsqueda libre con resultados |
| `free_none` | búsqueda libre sin resultados |

Además, `year_filter_dropped` es una bandera independiente del criterio: indica que el año se descartó para obtener resultados.

---

### Carpetas raíz de Series
- Selector en el panel de carpetas: `SERIES_ROOT` y la de descargas (`MOVE_SOURCE_PATH`). Se recuerda en `localStorage`.
- `renamer.series_roots()` define las raíces permitidas; `MEDIA_EXCLUDED_FOLDERS` se oculta del árbol.

### Subtítulos embebidos (`series/services/embedded.py`)
- Pestaña «Embebidos», junto a «Buscar subtítulos», en Series. Todo a demanda: «Analizar carpeta» corre `ffprobe` solo en el primer video.
- «Extraer en toda la carpeta» genera `.es.srt` (o `.en.srt`, etc.) en un hilo, de a un archivo, con `nice -n 19`.
- La pista equivalente en cada episodio se busca por idioma, forzada y título; el índice solo desempata.
- No sobrescribe; quita etiquetas de fuente/color. Las pistas de imagen (PGS, VobSub) no se extraen.
- Requiere `ffmpeg`/`ffprobe` y un solo proceso de Gunicorn (el estado vive en memoria; un reinicio corta el trabajo).
- Frontend: `series/static/series/embedded.js`. Endpoints: `series/api/embedded-{tracks,extract,status}/`.

---

## Lógica de filtros en subx.py

### `search_by_preferred_user`
Estricto: aplica usuario + tipo + resolución + palabras en una sola pasada. Retorna `None` si alguna condición falla — sin cascada interna.

### `search_with_fallback`
Solo para búsquedas con keyword manual:
1. keyword en todos los resultados
2. tipo + resolución (si keyword no da resultados)
3. todos los resultados

### `filter_by_quality` / `filter_by_resolution`
Leen las keywords desde `config.json` via `get_release_types()` / `get_resolutions()`. Los dicts `QUALITY_KEYWORDS` y `RESOLUTION_KEYWORDS` en el módulo son solo fallback/referencia.

### `_keywords_for(name, config_list, fallback)`
Helper que busca las keywords configuradas para un nombre dado. Si no está en config, usa el dict de fallback.

---

## Descarga de subtítulos
Los archivos descargados son ZIP o RAR (raramente .srt directo).

Detección por magic bytes:
- ZIP: `PK` (0x50 0x4B)
- RAR: `Rar!` (0x52 0x61 0x72 0x21)

Flujo:
1. Descarga → detecta formato
2. Si comprimido con **1 srt** → extrae y guarda directo
3. Si comprimido con **múltiples srt** → modal de selección (`select_srt.html`)
4. Si selección: extrae el elegido
5. Renombrar `video.srt` → `video.en.srt` si existe
6. Limpiar carpeta (conserva `.mp4`/`.mkv`, `.srt`, carpetas `subtitle/subtitles`)
7. Guardar como `video.es.srt`

---

## Mover a biblioteca

`move_folder_view` (POST) mueve la carpeta entera desde `MOVE_SOURCE_PATH` hacia `MOVE_DEST_PATH`.

- **Guard**: solo permite la operación si `get_media_root()` normalizado == `MOVE_SOURCE_PATH` normalizado.
- **Botón**: `folder_card.html` lo muestra solo si `can_move` es `True`. Apunta a `#folder-list-container` con `hx-target` + `hx-swap="innerHTML"`.
- **Éxito con carpetas restantes**: se renderiza `folder_list.html` completo con la lista actualizada. Los contadores de las pestañas "Sin subtítulo"/"Con subtítulo" los calcula el servidor (`_folder_list_context` → `pending_count`/`done_count`) y se renderizan en el parcial.
- **Éxito sin carpetas restantes**: respuesta `204` con header `HX-Redirect: /` → el navegador redirige al inicio (evita quedar en una vista vacía).
- **Error**: se renderiza `folder_list.html` con `move_error` seteado, que muestra un banner rojo arriba de las pestañas.

---

## settings_view — patrón PRG
Usa Post/Redirect/Get: tras guardar exitosamente redirige a `?saved=1`. El GET lee ese parámetro y activa el banner de éxito. Evita reenvío del formulario al refrescar.

## settings.html — chips con keywords
- `preferred_words`: chips simples separados por coma en campo hidden
- `release_types` y `resolutions`: chips con contador de keywords. Click abre modal con sub-chips de keywords editables. Se serializa como JSON en el campo hidden. El POST lo deserializa con `json.loads`.

---

## nginx
```nginx
server {
    listen 8002 ssl;
    server_name pibox.lan;

    ssl_certificate     /etc/nginx/certs/pibox.lan.pem;
    ssl_certificate_key /etc/nginx/certs/pibox.lan-key.pem;

    # Íconos servidos desde la raíz (requerido por Safari iOS)
    location = /apple-touch-icon.png {
        alias /home/pi/subdivx-browser/staticfiles/browser/apple-touch-icon.png;
    }

    location = /apple-touch-icon-precomposed.png {
        alias /home/pi/subdivx-browser/staticfiles/browser/apple-touch-icon.png;
    }

    location = /favicon.ico {
        alias /home/pi/subdivx-browser/staticfiles/browser/favicon.ico;
    }

    # Archivos estáticos
    location /static/ {
        alias /home/pi/subdivx-browser/staticfiles/;
        types {
            application/manifest+json  webmanifest;
        }
    }

    # App Django via Gunicorn
    location / {
        proxy_pass http://127.0.0.1:8001;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
```

---

## HTTPS en red local

### Stack
- **mkcert** — genera certificados firmados por una CA local
- **Pi-hole** — DNS local para resolver `pibox.lan` → `192.168.11.120`
- **nginx** — sirve HTTPS en puerto 8002 con el certificado mkcert

### Certificados
- `/etc/nginx/certs/pibox.lan.pem` — certificado
- `/etc/nginx/certs/pibox.lan-key.pem` — clave privada
- CA root en `$(mkcert -CAROOT)/rootCA.pem`
- Expiran: junio 2028

### Renovar certificado
```bash
mkcert pibox.lan
sudo cp ~/pibox.lan.pem /etc/nginx/certs/
sudo cp ~/pibox.lan-key.pem /etc/nginx/certs/
sudo chmod 600 /etc/nginx/certs/pibox.lan*
sudo systemctl reload nginx
```

### Instalar CA en nuevo dispositivo iOS
```bash
cp $(mkcert -CAROOT)/rootCA.pem ~/subdivx-browser/staticfiles/rootCA.pem
```
Safari iOS → `http://192.168.11.120:8002/static/rootCA.pem` → instalar perfil → Ajustes → General → Información → Configuración de confianza de certificados → activar.

### Por qué pibox.lan y no pibox.local
Safari iOS trata `.local` diferente a otros dominios locales y no muestra íconos en favoritos aunque HTTPS esté configurado. Con `.lan` vía Pi-hole Safari iOS muestra el ícono correctamente en favoritos sin necesidad de manifest ni Service Worker.

### Lo que NO es necesario para el ícono en favoritos
Después de pruebas exhaustivas se confirmó que con HTTPS + `pibox.lan` el ícono funciona solo con `apple-touch-icon.png`. Los siguientes archivos fueron probados y descartados como innecesarios:
- `manifest.webmanifest`
- `sw.js` / `registerSW.js`
- `icon-192.png` / `icon-512.png`

---

## settings.py — configuración relevante
```python
INSTALLED_APPS = ["django.contrib.staticfiles", "browser", "series"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "browser.middleware.MediaRootOverrideMiddleware",
]
DATABASES = {}   # sin base de datos
STATICFILES_DIRS = [BASE_DIR / "browser" / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STATIC_URL = "/static/"
VIDEO_EXTENSIONS = [".mp4", ".mkv"]
SERIES_ROOT = os.getenv("SERIES_ROOT", "/media/series")
SERIES_SUBTITLE_EXTENSIONS = [".srt", ".ass", ".vtt", ".sub"]
```

Notas:
- No se incluye `django.contrib.sessions` ni `SessionMiddleware` — la biblioteca activa va por cookie firmada, no por sesiones. Tampoco hay `CsrfViewMiddleware` en la lista, pero el proyecto igual usa `{% csrf_token %}` + header `X-CSRFToken` por convención (ver `series/static/series/main.js`).
- `MediaRootOverrideMiddleware` va **después** de `SessionMiddleware` si algún día se agrega (hoy no aplica).
- `STATICFILES_DIRS` solo apunta a `browser/static` — los estáticos de `series/static/series/` los encuentra el `AppDirectoriesFinder` por defecto de Django (no hace falta agregar `series` a `STATICFILES_DIRS`), pero sí hace falta correr `collectstatic` de nuevo después de agregar la app (ver "Bugs corregidos").

---

## Archivos estáticos PWA (opcionales, no requeridos para ícono)
Los siguientes archivos existen en `browser/static/browser/` pero no se referencian desde el código — pueden eliminarse sin impacto:
- `sw.js`, `registerSW.js`, `manifest.webmanifest`, `icon-192.png`, `icon-512.png`

---

## Cambios recientes

### Reintento sin año en búsqueda de subtítulos
- `views.py`: si `search_subtitles(title, year)` devuelve vacío y la carpeta tiene año, reintenta con `year=""`. Aplica en búsqueda automática y en "Ver todos". Bandera `year_filter_dropped` en contexto.
- `results.html`: badge ámbar `.criteria-badge-warn` al lado del criterio cuando `year_filter_dropped`. La búsqueda libre se muestra también en `criteria == "none"`.

### Refresco de lista al mover carpeta
- `move_folder_view`: en éxito devuelve el parcial completo `folder_list.html` (o `HX-Redirect: /` si no quedan carpetas). En error, el parcial con `move_error`.
- `folder_card.html`: el botón "mover" apunta a `#folder-list-container` con `hx-swap="innerHTML"`.
- `folder_list.html`: los contadores se renderizan desde `pending_count`/`done_count` del contexto (ya no se cuentan con JS; ver "Bugs corregidos"). La pestaña activa se conserva tras mover: el botón envía `tab` (`pending`/`done`) vía `hx-vals` y la vista la devuelve como `active_tab`.

### Switch de biblioteca
- `browser/middleware.py` (nuevo): `MediaRootOverrideMiddleware` + `set_media_root_cookie` + `get_current_media_root_override`.
- `config.get_media_root()`: prioridad cookie > config.json > settings.
- `switch_media_root_view` (nuevo POST): valida contra `media_root_options` y setea cookie firmada.
- `index.html`: segmented control (2 opciones) o flechas prev/next (3+), con nombre corto del path.

### config.json fuera del repo
- `.gitignore`: `config.json` ignorado.
- `config.json.sample`: plantilla nueva.
- `.env.sample`: plantilla nueva con todas las variables.

---

## Bugs corregidos en sesiones anteriores
- `filesystem.py`: `_RESOLUTION_PATTERN` y `_TYPE_PATTERN` usaban comillas simples en raw strings haciendo que `\b` se interpretara como backspace (`\x08`). Los patrones nunca matcheaban — resolución y tipo siempre caían al default.
- `views.py` (`download_and_save`): `rename_plain_srt_to_english` y `clean_folder` se llamaban dos veces consecutivas.
- `settings.html`: `onclick="addWord()"` → `addChip('word')` tras unificar el script JS.
- `settings.html`: comillas en `onclick="removeChip()"` mal escapadas generaban `removeChip(,0)`.
- `settings.html`: separador `\n` en atributos `value=""` normalizado a espacio por el browser (HTML5). Cambiado a coma para `preferred_words`; JSON para `release_types` y `resolutions`.
- **Sección Series stuck en "Cargando…" tras el deploy inicial**: la página renderizaba (`views — Acceso a sección Series` en el log) pero nunca se veía ninguna llamada a `list_folders_view` — `main.js` nunca se ejecutó porque `staticfiles/series/main.js` no existía todavía en `STATIC_ROOT` (nginx sirve `/static/` directo desde ahí en producción, no dinámicamente). Fix: correr `python manage.py collectstatic --noinput` de nuevo después de agregar la app `series` — no requiere reiniciar el servicio, solo Ctrl+Shift+R en el navegador si quedó cacheado el 404.

---

- **Contador "Con subtítulo" incoherente al mover a biblioteca**: el contador se recalculaba con JS inline (`querySelectorAll` + `getElementById`) durante el swap de HTMX, cuando el DOM viejo y el nuevo pueden coexistir (IDs duplicados `count-pending`/`count-done`, tarjetas contadas dos veces). Fix: los contadores se calculan en el servidor (`_folder_list_context` en `views.py`) y se renderizan directo en `folder_list.html`; se eliminó `sdxUpdateFolderCounts()`.
- **Al mover desde "Con subtítulo" la lista quedaba oculta**: el parcial siempre se re-renderizaba con "Sin subtítulo" activa. Fix: `move_folder_view` recibe `tab` y `folder_list.html` renderiza la pestaña activa (`active_tab`); si "Con subtítulo" queda vacía, vuelve a "Sin subtítulo".

---

## Pendientes / mejoras posibles
- Caché de resultados SubX API por título+año (evitar ~2s en cada entrada a carpeta)
- Botón "Actualizar biblioteca" para invalidar caché manualmente
- Indicador visual de subtítulo `.en.srt` en la lista de carpetas
- Aplicar el reintento sin año también en `search_with_fallback` (rama keyword)
- Extender la captura manual de cookie de Cloudflare a otros proveedores (hoy solo subx-bridge)
- Series — revisar si `build_search_title()` necesita más patrones de temporada según las convenciones reales de nombres de carpeta que se usen (hoy: `season/temporada/temp N` y `SN`).

### Completados
- ~~Soporte para más extensiones de video (.mkv, .avi)~~ → `.mkv` soportado; `.avi` no
- ~~Refresco de contadores al mover carpeta~~ → resuelto con re-render del parcial
- ~~Integrar media-renamer como sección Series~~ → app `series` con explorador, drag&drop, rename por posición y panel de búsqueda/descarga de subtítulos, todo conectado a la UI
- ~~Switch de biblioteca desde el index~~ → resuelto con cookie firmada
- ~~Series — conectar el panel de búsqueda/descarga de subtítulos a la UI~~ → agregado en `index.html`/`main.js` (ver sección "Sección Series" arriba)
- ~~Series — `renamer.resolve_safe_path` inexistente (estaba como `_resolve_safe_path`)~~ → causaba 500 al descargar subtítulos; renombrada a pública
- ~~Series — título sugerido genérico ("Series S0N") cuando la temporada está directo en SERIES_ROOT~~ → `build_search_title()` usa el propio nombre de carpeta en ese caso
- ~~Series — selección múltiple de carpetas en el árbol~~ → `main.js` trackea la fila seleccionada con una variable en vez de `querySelectorAll`
- ~~Series — filtro Español España vs Español Latinoamérica en packs de temporada~~ → `extract_all_subtitles()` descarta la variante España cuando hay alternativa Latinoamérica para el mismo episodio; regex ajustada para tolerar paréntesis anidados (`"(Español (España))"`), verificado contra nombres reales