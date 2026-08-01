# Pre-Especificacion: Price Tracker Personal — MVP

## 1. Resumen de la Idea

El proyecto consiste en un sistema personal de seguimiento de precios, similar a Keepa, pero de uso privado y sin alta colectiva de artículos. El sistema consulta periódicamente **una lista manual fija de categorías por plataforma** configurada por el usuario, obtiene hasta los primeros 100 artículos de cada categoría, **guarda un snapshot de precio para cada artículo visto en cada ejecución** con el fin de construir un historial completo, y detecta ofertas que superan un umbral de descuento configurable. Para calcular el porcentaje de descuento, se usa como precio de referencia el campo oficial de la plataforma (`list_price`, `original_price`, `price_before_discount`) cuando existe; **si no existe, se usa el precio máximo histórico registrado por el sistema**. La comparación de productos entre plataformas se resuelve mediante **vinculación automática por coincidencia de nombre con confirmación manual** desde el dashboard.

El sistema persiste snapshots de precios en una base de datos local SQLite y presenta un dashboard web en `localhost` para visualizar ofertas, historial y equivalencias entre productos. Resuelve para un usuario individual la necesidad de detectar ofertas relevantes, ver evolución de precios y comparar productos entre plataformas, sin depender de un servicio público.

## 2. Ambiguedades Detectadas

1. **"Categorías más relevantes"**:  
   - Interpretaciones: (a) categorías top-level elegidas manualmente por el usuario; (b) categorías descubiertas automáticamente vía API; (c) subcategorías con mayor volumen de ventas calculado por el propio sistema.  
   - Impacto: cambia drásticamente el número de llamadas a API, el volumen de datos y el tiempo de ejecución. Si no se define, el MVP puede intentar rastrear cientos de categorías o ninguna.  
   - **Decision tomada: Opción A.** El usuario configura manualmente una lista fija de categorías por plataforma. Se almacena el ID externo de cada categoría y se marca como activa.

2. **"Primeros 100 artículos"**:  
   - Interpretaciones: (a) primeros 100 del ranking de best-sellers en el momento de la consulta; (b) primeros 100 resultados de búsqueda por relevancia; (c) primeros 100 de una lista estable definida por la plataforma.  
   - Impacto: si el ranking rota frecuentemente, un producto puede desaparecer del rastreo y su histórico se corta. Eso invalida la utilidad de la curva histórica.  
   - **Decisión tomada: Opción A.** Los primeros 100 artículos corresponden al orden de ranking/best-sellers que la plataforma reporta como relevante en el momento de la consulta. El historial de un producto se conserva aunque deje de aparecer en el top 100.

3. **"Precio original / precio de referencia"**:  
   - Interpretaciones: (a) usar el campo oficial de la plataforma (`list_price`, `original_price`, etc.); (b) usar el máximo histórico registrado por el sistema; (c) usar el precio de la primera vez que se vio el artículo; (d) no calcular descuento si no existe precio de referencia.  
   - Impacto: los porcentajes de descuento pueden ser inconsistentes o inventados, destruyendo la confianza en las alertas y umbrales.  
   - **Decision tomada: Opción B.** Se usa primero el campo oficial de la plataforma. Si no existe, se usa el precio máximo histórico registrado por el sistema como precio original.

4. **"Overrides por artículo específico"**:  
   - Interpretaciones: (a) por identificador de la plataforma (ASIN, SKU, item ID); (b) por identificador normalizado interno; (c) por URL exacta.  
   - Impacto: si no se define un identificador canónico, los overrides pueden dejar de funcionar cuando cambia la URL o cuando el mismo producto tiene variantes.  
   - **Decisión tomada: Opción B.** Se usa el identificador interno normalizado como clave canónica; el modelo de datos en 8.5 UmbralConfig ya refleja esta decisión mediante producto_id (FK interno).

5. **"Notificación al usuario"**:  
   - Interpretaciones: (a) correo electrónico; (b) resumen visible al abrir el dashboard; (c) notificación del sistema operativo; (d) mensaje por Telegram/WhatsApp.  
   - Impacto: define infraestructura adicional (SMTP, webhook, push), estados de "leído/no leído" y la frecuencia con la que el usuario se entera de ofertas.  
   - **Decisión tomada.** El MVP incluye un resumen visible al abrir el dashboard. Correo electrónico queda como opción explícitamente fuera del alcance crítico del MVP.

6. **"Frecuencia configurable"**:  
   - Interpretaciones: (a) cada X horas fijas; (b) una vez al día; (c) intervalo dinámico según los rate limits de cada plataforma.  
   - Impacto: afecta el costo de llamadas a API, el riesgo de bloqueo y la frescura de las ofertas. No es lo mismo rastrear cada hora que cada 24 horas.  
   - **Decisión tomada.** Frecuencia predeterminada: una vez al día, a una hora configurable por el usuario, disparada mediante Windows Task Scheduler + WSL2. El usuario puede cambiar la frecuencia desde la configuración.

## 3. Contradicciones Logicas

No se detectaron contradicciones lógicas evidentes en la idea base. Las decisiones tomadas generan las siguientes tensiones de diseño, que se resuelven sin invalidar requisitos:

- **Precio de referencia mixto (decisión B)**: usar el máximo histórico como precio original cuando falta `list_price` puede producir un descuento calculado que no coincide con el descuento publicitado por la plataforma. Esto es una restricción de diseño asumida, no una contradicción. Se documentará en el dashboard como "descuento respecto al máximo histórico" cuando aplique.
- **"Guardar histórico" vs. "detectar ofertas"**: el histórico debe registrar más datos que solo las ofertas que superan el umbral (decisión A). Eso amplía el modelo de datos pero no contradice la lógica; las ofertas son una vista filtrada.
- **"Preferir APIs oficiales" vs. "obtener histórico similar a Keepa"**: las APIs no siempre entregan precios históricos, pero el sistema construye su propio histórico con snapshots locales.
- **"Sistema personal y privado" vs. "dashboard web"**: se resuelve sirviendo el dashboard únicamente en `localhost`, sin autenticación multiusuario.
- **Matching automático con confirmación manual**: no contradice el alcance, ya que el MVP excluye solo el matching difuso sin confirmación humana.

## 4. Piezas Faltantes del Alcance

- **Autenticación y autorización**:  
  - El dashboard se sirve solo en `localhost` y no requiere autenticación para el MVP. Si el usuario quiere exponerlo en red local, se necesitará autenticación básica o token. **Pendiente de decisión.**

- **Persistencia y modelo de datos**:  
  - La decisión de guardar snapshots de **todos** los artículos en cada ejecución incrementa el volumen esperado. Se requieren índices en `producto_id`, `plataforma_id`, `snapshot_fecha` y `porcentaje_descuento`, además de un índice compuesto para consultas frecuentes por `(plataforma_id, categoria_id, snapshot_fecha)`.  
  - La decisión de usar **precio máximo histórico** como referencia implica que el sistema debe actualizar ese valor en cada snapshot (por producto) y persistirlo, o calcularlo mediante una consulta agregada. Para evitar consultas costosas, se recomienda mantener el campo `precio_maximo_historico` en la tabla `producto`.

- **Integraciones externas**:  
  - Amazon PA-API requiere credenciales de afiliado (`Access Key`, `Secret Key`, `Associate Tag`) y tiene cuotas de uso. La lista fija de categorías configuradas manualmente reduce el número de llamadas.  
  - Mercado Libre requiere OAuth para token de acceso. Falta definir almacenamiento seguro de credenciales, renovación de tokens, paginación y límites de llamadas por plataforma.  
  - Con la decisión A (categorías fijas), se debe validar al momento de configurar que el ID de categoría exista en la plataforma.

- **Manejo de errores y casos borde**:  
  - Para la decisión B (precio máximo histórico), hay que definir el comportamiento en el **primer snapshot** de un producto: si no existe precio de referencia oficial ni histórico, no se puede calcular descuento. Se recomienda registrar el snapshot y marcarlo como `sin_descuento` u `omitido` para el cálculo, y recién desde el segundo snapshot podría existir un máximo histórico.
  - También definir si el máximo histórico se calcula desde el inicio de los tiempos o dentro de una ventana móvil (ej. últimos 90 días). La decisión B no especifica ventana; se recomienda usar todo el histórico disponible para simplificar.
  - Otros casos: fallos de red, rate limits, respuestas inválidas, productos sin precio, productos agotados, categorías eliminadas, cambios de estructura de API, reintentos, timeouts, ejecuciones solapadas, productos que dejan de estar en el top 100.

- **Infraestructura y despliegue**:  
   - No se define cómo se ejecuta el scheduler en la máquina local: ¿cron del sistema, APScheduler dentro del proceso, o servicio aislado? Tampoco el empaquetado (requisitos, Dockerfile, venv), ni cómo se inician backend y dashboard, ni cómo hacer backup de SQLite.
   - **Mecanismo de ejecuciones solapadas**: el scheduler usa la tabla `ejecucion` para prevenir concurrencia. Al iniciar una ejecución, se inserta un registro con estado `en_progreso`. Si al dispararse una nueva ejecución (programada o manual) existe un registro `en_progreso` activo, la nueva solicitud se registra con estado `en_cola` y el sistema espera a que termine la activa. Esto evita escritura concurrente sobre SQLite y duplicados de snapshots.

- **Seguridad**:  
  - Proteger credenciales de API (variables de entorno o archivo local con permisos restringidos), evitar exponer el dashboard fuera de localhost, impedir inyección SQL en filtros, y evitar que los logs contengan tokens o URLs firmadas.

- **Rendimiento y escalabilidad**:  
  - Con la decisión A de snapshots completos, 20 categorías × 100 artículos = 2,000 productos por ciclo. SQLite aguanta bien con índices adecuados. Evitar que el dashboard bloquee la base de datos mientras el scheduler escribe (usar WAL, conexiones separadas o un pool pequeño).

- **UX y flujos de usuario**:  
  - Definir el flujo de primera configuración: agregar credenciales, alta de categorías fijas por plataforma, umbrales.  
  - Definir cómo se fuerza una ejecución manual, cómo se ve un estado vacío y cómo se marcan notificaciones como leídas si se implementan.  
  - Para la decisión B de vinculación: definir el flujo de **sugerencias de matching automático** — el sistema propone pares de productos por coincidencia de nombre, y el usuario confirma o rechaza desde el dashboard. También debe haber vinculación manual pura como alternativa.

## 5. Preguntas Hiper-Criticas para el MVP

**1. ¿Qué categorías se rastrean en el MVP?**  
- Opción A: El usuario configura manualmente una lista fija de categorías por plataforma.  
- Opción B: El sistema descubre automáticamente todas las categorías principales y las rastrea todas.  
- Opción C: No se rastrean categorías; el usuario agrega manualmente una lista de búsquedas o keywords.  
**Decision tomada: Opción A.**

**2. ¿Se guarda snapshot de todos los artículos vistos, o solo de los que superan el umbral de oferta?**  
- Opción A: Guardar snapshot de precio de cada artículo visto en cada ejecución, sin importar si supera el umbral.  
- Opción B: Guardar solo los artículos que superan el umbral en esa ejecución.  
- Opción C: Guardar solo ofertas, pero agregar un snapshot inicial de todos los artículos la primera vez.  
**Decision tomada: Opción A.**

**3. ¿Qué se considera "precio original" para calcular el porcentaje de descuento?**  
- Opción A: Usar exclusivamente el campo oficial de la plataforma (`list_price`, `original_price`, `price_before_discount`). Si no existe, el artículo se omite del cálculo de descuento.  
- Opción B: Si no hay precio de referencia, usar el precio máximo histórico registrado por el sistema como precio original.  
- Opción C: Si no hay precio de referencia, usar el precio de la primera vez que se vio el artículo.  
**Decision tomada: Opción B.**

**4. ¿Cómo se resuelve la comparación de productos entre plataformas en el MVP?**  
- Opción A: Solo vinculación manual desde el dashboard.  
- Opción B: Vinculación automática por coincidencia exacta o casi exacta de nombre, con confirmación manual.  
- Opción C: Vinculación automática por matching difuso (fuzzy matching) sin confirmación.  
**Decision tomada: Opción B.**

## 6. Pre-Especificacion Base del MVP

- **Objetivo principal**: Permitir que un usuario individual detecte automáticamente ofertas relevantes en Amazon y Mercado Libre, visualice su histórico de precios y compare productos equivalentes entre plataformas, todo desde un dashboard local.

- **Usuarios objetivo**: Un usuario técnico o semitécnico que quiere control personal de ofertas y precios, está dispuesto a configurar categorías y umbrales, y no necesita un producto social o colaborativo.

- **Funcionalidades nucleo del MVP** (máximo 5):
  1. **Conectores modulares** para Amazon (PA-API) y Mercado Libre (API pública) que obtienen los primeros 100 artículos de las categorías configuradas manualmente por el usuario por plataforma.
  2. **Motor de detección de ofertas** con umbral jerárquico global → plataforma → categoría → artículo. Calcula el porcentaje de descuento usando el precio de referencia oficial (`list_price`, `original_price`, `price_before_discount`) si existe; si no, usa el precio máximo histórico del producto.
  3. **Persistencia en SQLite** de productos, plataformas, categorías, snapshots de precio, configuración de umbrales y equivalencias entre productos. Guarda snapshots de **todos** los artículos vistos en cada ejecución.
  4. **Scheduler local** con ejecución periódica configurable, reintentos, logging y respeto de rate limits.
  5. **Dashboard web local** con listado de ofertas, filtros por fecha/categoría/plataforma, detalle con gráfico de histórico, y vinculación entre plataformas con **sugerencias automáticas por coincidencia de nombre + confirmación manual**, además de vinculación manual directa.

- **Explicitamente FUERA del MVP**:
   - Amazon: requiere una cuenta de Asociados (PA-API) aprobada que no está disponible; queda fuera del MVP y se pospone.
   - Soporte para Liverpool, Adidas, Nike, Vans, Timberland y Sam's Club.
   - Acceso multiusuario y autenticación avanzada.
   - Compra automática o checkout.
   - Scraping HTML directo como mecanismo principal si no hay API disponible.
   - Matching automático difuso sin confirmación humana.
   - Notificaciones push, Telegram, WhatsApp o cualquier canal más complejo que un resumen en dashboard y correo electrónico opcional.
   - Aplicación móvil nativa.
   - Reglas complejas de retención de datos más allá de la poda automática a 12 meses (ej. retención variable por categoría o producto).

- **Stack tecnico asumido**:
   - Python 3.11+.
   - FastAPI + Uvicorn para backend y dashboard web.
   - Pydantic para validación de datos y tipado estricto en las fronteras del sistema (normalización de datos crudos de cada plataforma).
   - SQLite con SQLAlchemy y Alembic para esquema y migraciones.
   - APScheduler para la ejecución periódica.
   - HTTPX o Requests para clientes de API.
   - Librerías oficiales o wrapper para Amazon PA-API y Mercado Libre API.
   - Jinja2 + Chart.js (o similar) para las vistas y gráficos de histórico.
   - Almacenamiento seguro de credenciales: Windows Credential Manager (desde WSL2) o archivo .env con permisos restringidos fuera del repositorio.

- **Top 3 riesgos**:
  1. **Rate limits y bloqueos por parte de Amazon o Mercado Libre** — impacto alto. Mitigación: usar APIs oficiales, respetar cuotas, espaciar ejecuciones y configurar reintentos con backoff. La lista fija de categorías ayuda a limitar llamadas.
  2. **Cálculo de descuento poco fiable por mezcla de referencias oficiales e históricas** — impacto alto. Con la decisión B, el máximo histórico puede incluir precios anómalos (picos o errores de carga). Mitigación: documentar en la UI el tipo de referencia usada ("oficial" vs. "máximo histórico"), validar snapshots anómalos y definir si el máximo histórico se calcula sobre todo el histórico o una ventana móvil.
  3. **Pérdida de histórico por cambios en rankings y catálogos** — impacto medio. Mitigación: guardar productos por ID de plataforma aunque dejen de aparecer en el top 100, y no eliminar registros antiguos. La decisión de guardar todos los snapshots refuerza este punto.

  Riesgo adicional a considerar: **sugerencias de matching incorrectas** — impacto medio. Mitigación: las sugerencias automáticas deben listarse con un nivel de confianza o con la opción de ocultar coincidencias débiles; la confirmación manual es obligatoria.

- **Criterios de exito del MVP**:
  - El sistema completa al menos 5 ejecuciones automáticas consecutivas sin fallos críticos ni fugas de credenciales.
  - Se capturan snapshots de al menos 500 productos reales durante una semana, con histórico reconstruible de todos los artículos vistos.
  - El dashboard permite obtener en menos de 5 segundos la lista de ofertas filtradas por categoría, plataforma y rango de fechas.
  - El usuario detecta al menos una oferta real que supere el umbral configurado y puede abrir el link directo al producto.
  - El gráfico de histórico muestra correctamente la evolución de precio de un artículo desde su primera detección, incluyendo artículos sin descuento.
  - La operación de comparación entre plataformas puede completarse mediante vinculación manual o confirmación de una sugerencia automática, sin pasos ambiguos.
  - En los casos donde no existe precio de referencia oficial, el sistema muestra el descuento respecto al máximo histórico y lo identifica claramente en la UI.

## Arquitectura de Referencia

El sistema sigue una arquitectura **hexagonal (puertos y adaptadores)**, alineada con la constitution:

- **Capa de dominio**: Entidades puras (`Producto`, `SnapshotPrecio`, `UmbralConfig`, `Equivalencia`, `Ejecucion`) con reglas de negocio (cálculo de descuento, jerarquía de umbrales, detección de ofertas). Sin conocimiento de HTTP, SQL, HTML ni scraping.
- **Puertos comunes por plataforma**: Cada conector implementa la interfaz `PlatformAdapter` con los métodos `get_categories()`, `get_items(category)`, `normalize_product(raw_data)`. Agregar una tercera plataforma no debe requerir tocar el core.
- **Separación de capas**: Ingesta (conectores), lógica de negocio (motor de descuento), persistencia (SQLite/SQLAlchemy) y presentación (dashboard FastAPI) están desacopladas.
- **SOLID**: Inversión de dependencias (el dominio depende del puerto, no del adaptador concreto); responsabilidad única (el servicio de descuento no persiste, el repositorio no calcula, el dashboard no consulta APIs externas).

### Contrato del Puerto Común (`PlatformAdapter`)

```
get_categories() → List[CategoryInfo]
get_items(category_id) → List[RawProduct]
normalize_product(raw: RawProduct) → NormalizedProduct
```

Cada adaptador transforma los datos crudos de su plataforma a estructuras normalizadas que el dominio consume sin importar el origen.

### Validación en fronteras (Pydantic)

Los datos normalizados por cada conector (`NormalizedProduct`) pasan por validación estricta con Pydantic antes de entrar al dominio. Esto asegura que un cambio en la estructura de la API de una plataforma se detecta en ese adaptador y no corrompe la lógica de negocio ni la base de datos.

### Testing mínimo por conector (constitution)

Cada adaptador de plataforma debe tener al menos una prueba que valide el parsing y la normalización de un producto a partir de una respuesta real (o fixture representativa) de la API. Esto es obligatorio para el MVP: sin esta prueba, un cambio silencioso en la estructura de Mercado Libre puede romper la detección de ofertas sin ser detectado.

## 7. Flujo de Usuario (Happy Path)

**Rol identificado**: Usuario único (técnico o semitécnico).

### 7.1 Primera configuración
1. El usuario instala el sistema y ejecuta el comando de inicio (ej. `python -m price_tracker`).
2. Se abre por primera vez el dashboard en `http://localhost:8000` y aparece un asistente de configuración inicial (estado vacío).
3. El usuario ingresa las credenciales de la plataforma (Mercado Libre OAuth). Las credenciales se guardan en el almacenamiento seguro del SO (Windows Credential Manager, accedido desde WSL2) o en un archivo .env con permisos restringidos fuera del repositorio.
4. El sistema muestra la lista de categorías disponibles para cada plataforma (traída desde la API). El usuario selecciona una lista fija de categorías (ej. "Electrónicos" y "Deportes" en Amazon; "Tecnología" y "Deportes" en Mercado Libre) y marca cuáles desea rastrear.
5. El usuario define el umbral global de descuento (ej. 20%) y, opcionalmente, umbrales específicos por plataforma o categoría.
6. El usuario guarda la configuración. El sistema crea los registros de plataforma, categoría, umbrales y programa la primera ejecución automática.

### 7.2 Ejecución periódica del rastreador
1. El scheduler inicia una ejecución según la frecuencia configurada (por defecto una vez al día).
2. Para cada plataforma y categoría activa, el conector consulta la API y obtiene hasta los primeros 100 artículos.
3. Para cada artículo, el sistema:
    - Normaliza los datos (nombre, URL, precio actual, precio de referencia oficial si existe).
    - Crea o actualiza el producto en la tabla `producto` (identificado por plataforma + ID externo). La categoría no se guarda en Producto porque un mismo artículo puede verse en varias categorías.
    - Calcula el precio de referencia final: si existe `list_price`/`original_price`, lo usa; si no, usa `precio_maximo_historico` del producto.
    - Calcula el porcentaje de descuento (`(precio_referencia - precio_actual) / precio_referencia * 100`).
    - Inserta un snapshot en `snapshot_precio` con el precio actual, la categoría desde la cual se detectó, la referencia usada y el porcentaje calculado.
    - Actualiza `precio_maximo_historico` del producto si el precio actual es mayor.
4. Si el porcentaje de descuento supera el umbral aplicable, el snapshot se marca como `es_oferta` y aparecerá en el listado de ofertas.
5. La ejecución finaliza registrando `fecha_inicio`, `fecha_fin`, estado y errores en la tabla `ejecucion`.

### 7.3 Revisión de ofertas en el dashboard
1. El usuario abre `http://localhost:8000` y ve la página principal con el listado de ofertas activas (snapshots marcados como oferta).
2. Filtra por plataforma, categoría, rango de fechas y umbral mínimo de descuento.
3. Cada oferta muestra: nombre, plataforma, categoría, precio actual, precio de referencia, porcentaje de descuento, fecha de detección y un enlace directo al producto.
4. El usuario hace clic en un producto y ve el detalle con el gráfico de histórico de precios (Chart.js) usando los snapshots almacenados.
5. Si el descuento se calculó con máximo histórico, el detalle indica "Descuento vs. máximo histórico" para evitar confusión.

### 7.4 Vinculación entre plataformas (matching)
1. En el dashboard, el usuario accede a la sección "Vinculaciones".
2. El sistema consulta los productos de Amazon y Mercado Libre y ejecuta un algoritmo de coincidencia por nombre (normalizado), agrupando pares con similitud alta.
3. Las sugerencias aparecen como "pendientes de confirmación", mostrando los dos productos, sus nombres y plataformas, y un indicador de confianza.
4. El usuario revisa cada sugerencia y puede:
   - **Confirmar** la equivalencia: se crea un registro en `equivalencia` con estado `confirmada`.
   - **Rechazar** la sugerencia: se crea un registro con estado `rechazada` (o se marca como no deseada).
5. Además, el usuario puede buscar manualmente un producto en una plataforma y asociarlo al equivalente en la otra, creando una `equivalencia` con método `manual`.
6. Una vez confirmada una equivalencia, en el detalle del producto se muestra el enlace al producto equivalente en la otra plataforma y una comparación de precios actuales.

### 7.5 Ejecución manual y resolución de problemas
1. Si el usuario quiere forzar una actualización, presiona el botón "Ejecutar ahora" en el dashboard.
2. El sistema lanza un job asíncrono que recorre las categorías configuradas y guarda snapshots.
3. En caso de errores (red, rate limit, credenciales inválidas), el dashboard muestra los logs de la última ejecución y el usuario puede corregir la configuración.

## 8. Modelo de Datos Basico

### 8.1 Plataforma
| Campo | Tipo | Descripción |
|---|---|---|
| `id` | INTEGER (PK) | Identificador único |
| `nombre` | TEXT | `amazon` o `mercadolibre` |
| `activa` | BOOLEAN | Indica si se rastrea |
| `config_json` | TEXT | Configuración específica de la plataforma (ej. sitio, moneda, región). Las credenciales no se guardan aquí; se almacenan en el gestor seguro del SO o en .env. |

### 8.2 Categoria
| Campo | Tipo | Descripción |
|---|---|---|
| `id` | INTEGER (PK) | Identificador único |
| `plataforma_id` | INTEGER (FK → Plataforma.id) | Plataforma a la que pertenece |
| `id_externo` | TEXT | ID de la categoría en la plataforma (ej. `electronics` en Amazon, `MLA1051` en Mercado Libre) |
| `nombre` | TEXT | Nombre legible |
| `activa` | BOOLEAN | Si el usuario la marcó para rastrear |
| `orden` | INTEGER | Orden de procesamiento |

### 8.3 Producto
| Campo | Tipo | Descripción |
|---|---|---|
| `id` | INTEGER (PK) | Identificador interno |
| `plataforma_id` | INTEGER (FK → Plataforma.id) | Plataforma de origen |
| `id_externo` | TEXT | ASIN o `item_id` de Mercado Libre |
| `nombre` | TEXT | Título del producto |
| `url` | TEXT | URL directa al producto |
| `imagen_url` | TEXT | URL de imagen principal |
| `precio_actual` | REAL | Último precio conocido |
| `precio_maximo_historico` | REAL | Máximo precio visto por el sistema (para uso como referencia) |
| `primera_deteccion` | DATETIME | Fecha del primer snapshot |
| `ultima_deteccion` | DATETIME | Fecha del último snapshot |
| `activo` | BOOLEAN | Si sigue apareciendo en los rastreos |
| `metadata_json` | TEXT | Datos extra de la plataforma (ej. disponibilidad, variantes) |

Índices: `(plataforma_id, id_externo)` UNIQUE.

> **Nota:** `categoria_id` no está en Producto porque un mismo artículo puede aparecer en el top 100 de más de una categoría simultáneamente (ej. un tenis en "Deportes" y en "Ofertas del día"). La categoría se registra por snapshot en `SnapshotPrecio.categoria_id`, permitiendo una relación N:M efectiva a través del tiempo.

### 8.4 SnapshotPrecio
| Campo | Tipo | Descripción |
|---|---|---|
| `id` | INTEGER (PK) | Identificador único |
| `producto_id` | INTEGER (FK → Producto.id) | Producto del snapshot |
| `categoria_id` | INTEGER (FK → Categoria.id) | Categoría desde la cual se detectó el producto en esta ejecución |
| `fecha` | DATETIME | Momento de la captura |
| `precio` | REAL | Precio actual del producto en esa ejecución |
| `precio_referencia_oficial` | REAL | `list_price`/`original_price` si la API lo entregó |
| `tipo_referencia_usada` | TEXT | `oficial` o `maximo_historico` |
| `precio_referencia_final` | REAL | Precio usado para el cálculo de descuento |
| `porcentaje_descuento` | REAL | `(precio_referencia_final - precio) / precio_referencia_final * 100`; NULL si no se pudo calcular |
| `es_oferta` | BOOLEAN | TRUE si `porcentaje_descuento` supera el umbral aplicable |
| `raw_json` | TEXT | Respuesta cruda de la API para auditoría |

Índices: `(producto_id, fecha)`, `(categoria_id, fecha)`, `(fecha)`, `(es_oferta)`, `(porcentaje_descuento)`.

### 8.5 UmbralConfig
| Campo | Tipo | Descripción |
|---|---|---|
| `id` | INTEGER (PK) | Identificador único |
| `alcance` | TEXT | `global`, `plataforma`, `categoria`, `producto` |
| `plataforma_id` | INTEGER (FK → Plataforma.id) | Aplica si alcance = `plataforma` |
| `categoria_id` | INTEGER (FK → Categoria.id) | Aplica si alcance = `categoria` |
| `producto_id` | INTEGER (FK → Producto.id) | Aplica si alcance = `producto` |
| `porcentaje_descuento` | REAL | Umbral mínimo de descuento |
| `activo` | BOOLEAN | Si el umbral está vigente |

### 8.6 Equivalencia
| Campo | Tipo | Descripción |
|---|---|---|
| `id` | INTEGER (PK) | Identificador único |
| `producto_a_id` | INTEGER (FK → Producto.id) | Producto en una plataforma |
| `producto_b_id` | INTEGER (FK → Producto.id) | Producto equivalente en la otra plataforma |
| `estado` | TEXT | `sugerida`, `confirmada`, `rechazada` |
| `metodo` | TEXT | `automatica` o `manual` |
| `confianza` | REAL | Nivel de confianza del matching automático (0–1), NULL si manual |
| `fecha_creacion` | DATETIME | Cuándo se generó la sugerencia |
| `fecha_resolucion` | DATETIME | Cuándo el usuario la confirmó o rechazó |

Índices: `(estado)`, `(producto_a_id)`, `(producto_b_id)`, `(producto_a_id, producto_b_id)` UNIQUE.

> **Nota sobre escalabilidad:** el modelo actual de pares (`producto_a`, `producto_b`) funciona para el MVP con 2 plataformas (Amazon y Mercado Libre). Si en el futuro se agrega una tercera plataforma, este modelo requeriría N pares por grupo de productos equivalentes y no escala limpiamente sin un rediseño hacia un modelo de grupos (ej. `GrupoEquivalencia` con una tabla intermedia de miembros). Esto no es bloqueante para el MVP.

### 8.7 Ejecucion
| Campo | Tipo | Descripción |
|---|---|---|
| `id` | INTEGER (PK) | Identificador único |
| `fecha_inicio` | DATETIME | Inicio del ciclo |
| `fecha_fin` | DATETIME | Fin del ciclo |
| `estado` | TEXT | `en_progreso`, `en_cola`, `completado`, `parcial`, `fallido` |
| `errores_json` | TEXT | Lista de errores por plataforma/categoría |
| `trigger` | TEXT | `schedule` o `manual` |

### 8.8 ConfiguracionUsuario
| Campo | Tipo | Descripción |
|---|---|---|
| `clave` | TEXT (PK) | Nombre de la configuración (ej. `frecuencia_seg`, `correo_notificaciones`) |
| `valor` | TEXT | Valor correspondiente |