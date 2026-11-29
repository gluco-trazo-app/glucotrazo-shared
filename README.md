# glucotrazo-shared

Librería instalable con el **contrato común** de GlucoTrazo. No es un servicio: la
instalan los agentes LangGraph, la API, el analista y la predicción para hablar el
mismo idioma.

Incluye:

- modelos Pydantic del dominio (`glucotrazo_shared.contracts.modelos`);
- sobre A2A (`SolicitudA2A` / `RespuestaA2A`) y catálogo de skills;
- servidor A2A con Agent Card, `/health`, Bearer obligatorio y validación de
  entrada/salida;
- cliente A2A con caché de Agent Card, reintento acotado y errores tipados;
- seguridad Bearer en tiempo constante, logs JSON sin datos personales, fechas de
  Santiago y guardrails (límites, inyección, consejo médico, cifras);
- servidores A2A falsos para desarrollar sin depender de los servicios reales.

> **GlucoTrazo no entrega consejo médico.** Ante dudas o valores fuera de lo
> habitual, consulten a su equipo de salud.

## Instalación

Desde el tag publicado:

```bash
pip install "glucotrazo-shared @ git+https://github.com/gluco-trazo-app/glucotrazo-shared.git@v0.1.0"
```

En desarrollo (incluye `uvicorn` para los agentes falsos):

```bash
pip install "glucotrazo-shared[testing] @ git+https://github.com/gluco-trazo-app/glucotrazo-shared.git@v0.1.0"
```

Para trabajar en esta librería:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,testing]"
pytest
ruff check .
```

Comprobación rápida de que el contrato está instalado:

```bash
python -c "from glucotrazo_shared.contracts.skills import SKILLS; print(list(SKILLS))"
# ['orquestador', 'comidas', 'glucosa', 'analista']
```

## Contrato

Todos los modelos heredan de `ModeloBase` con
`ConfigDict(extra="forbid", str_strip_whitespace=True)`. Las fechas de calendario
son `date`, los instantes son `datetime` **con zona horaria**, las horas son
`str` con patrón `^([01]\d|2[0-3]):[0-5]\d$` y los ids son `str` (UUID en texto,
sin validación de formato para no romper datos existentes).

| Modelo | Uso | Campos clave |
| --- | --- | --- |
| `EntradaMensaje` | Mensaje de Telegram | `trace_id`, `usuario_id`, `texto` 1..1000, `origen`, `fecha_hora` aware |
| `Alimento` | Alimento de una comida | `nombre`, `porcion`, `carbohidratos_g` 0..500, `confianza` |
| `RegistroComida` | Comida interpretada | `momento`, `hora`, `alimentos` (≥1), total con tolerancia 0.5 |
| `MedicionGlucosa` | Glucosa nocturna | `valor_mg_dl`, `hora`, `momento`, `valido`, `motivo_rechazo`, `alerta` |
| `ResumenDia` | Resumen del analista | `fecha`, `valor_mg_dl`, `meta_mg_dl`, `diferencia`, listas, aviso |
| `PreguntaFaltante` | Falta un dato | `pregunta`, `dato_faltante` |
| `Indicadores` | Agregados del período | promedios, `pct_bajo_meta`, constancia, carbohidratos por momento |
| `ErrorInfo` | Error de contrato | `codigo`, `mensaje` |
| `RespuestaUsuario` | Texto final a Telegram | `texto`, `tipo`, `registro_id` |
| `SolicitudResumen` | Entrada del analista | `usuario_id`, `fecha` |
| `GuardarComida` | Escritura en la API | `usuario_id`, `trace_id`, `fecha`, `origen`, `registro` |
| `GuardarMedicion` | Escritura en la API | `usuario_id`, `trace_id`, `fecha`, `origen`, `medicion` |
| `GuardarResumen` | Escritura en la API | `usuario_id`, `trace_id`, `resumen` |
| `RegistroGuardado` | Respuesta de la API | `id` |
| `ComidaGuardada` | Historial | `RegistroComida` + `id`, `fecha` |
| `MedicionGuardada` | Historial | `MedicionGlucosa` + `id`, `fecha` |
| `DiaDetalle` | Día del historial | `fecha`, `comidas`, `mediciones`, `resumen` |
| `Historial` | Datos para analista/predicción | `usuario_id`, `meta_mg_dl`, rango y `dias` |
| `SolicitudPrediccion` | Entrada de predicción | `historial`, `fecha_objetivo` |
| `Prediccion` | Salida experimental | rangos, probabilidad, MAE y aviso |
| `SolicitudA2A` | DataPart de entrada | `skill`, `usuario_id`, `trace_id`, `input` |
| `RespuestaA2A` | DataPart de salida | `ok`, `data`, `error` (coherentes) |

`CodigoError` es un `Literal` con:
`NO_AUTORIZADO`, `PROHIBIDO`, `ENTRADA_INVALIDA`, `INYECCION_DETECTADA`,
`SKILL_DESCONOCIDA`, `SALIDA_INVALIDA`, `DEPENDENCIA_CAIDA`, `TIMEOUT`,
`NO_VINCULADO`, `LIMITE_EXCEDIDO`, `INTERNO`.

### Catálogo de skills

| Servicio | Skill | Entrada | Salida |
| --- | --- | --- | --- |
| `orquestador` | `orquestador.procesar_mensaje` | `EntradaMensaje` | `RespuestaUsuario` |
| `comidas` | `comidas.interpretar_comida` | `EntradaMensaje` | `RegistroComida \| PreguntaFaltante` |
| `glucosa` | `glucosa.interpretar_medicion` | `EntradaMensaje` | `MedicionGlucosa` |
| `analista` | `analista.resumen_dia` | `SolicitudResumen` | `ResumenDia \| PreguntaFaltante` |
| `analista` | `analista.responder_pregunta` | `EntradaMensaje` | `RespuestaUsuario` |

`validar_entrada(skill, data)` y `validar_salida(skill, data)` validan contra el
catálogo y lanzan `ValueError` si la skill no existe. Los ejemplos válidos de
todos los modelos y de cada skill están en
[`docs/contratos.md`](docs/contratos.md), verificado por tests.

### Regla de "la glucosa del día"

La usan la API y el analista, y debe implementarse igual en ambos:

1. Es la **última medición válida con momento `antes_de_dormir`** de esa fecha de
   registro.
2. Si no hay, es la **última medición válida del día**.
3. Si no hay ninguna medición válida, **no hay valor**.

La fecha de registro parte el día a las **04:00** locales: una medición a las
00:30 cuenta como la del día anterior (`fechas.fecha_de_registro`).

## Crear un agente en 15 líneas

```python
from typing import TypedDict

import uvicorn
from langgraph.graph import END, START, StateGraph

from glucotrazo_shared.a2a import crear_servidor_a2a
from glucotrazo_shared.contracts.modelos import RespuestaUsuario
from glucotrazo_shared.contracts.skills import SKILLS


class Estado(TypedDict, total=False):
    skill: str
    entrada: object
    usuario_id: str
    trace_id: str
    salida: object


def nodo(estado: Estado) -> dict:
    return {"salida": RespuestaUsuario(texto="Mensaje recibido.", tipo="respuesta")}


grafo = StateGraph(Estado)
grafo.add_node("responder", nodo)
grafo.add_edge(START, "responder")
grafo.add_edge("responder", END)
app = crear_servidor_a2a(
    "orquestador", SKILLS["orquestador"], grafo.compile(), ["token-dev"],
    url_publica="http://localhost:8001",
)
uvicorn.run(app, host="0.0.0.0", port=8001)
```

`crear_servidor_a2a` publica la Agent Card en `/.well-known/agent-card.json` y
`GET /health`, ambos sin token. Todo lo demás exige
`Authorization: Bearer <token>` válido; sin token o con token ajeno responde
`401` **antes** de ejecutar el grafo.

### Contrato del grafo LangGraph

El servidor llama:

```python
await grafo.ainvoke({
    "skill": "<id de skill>",
    "entrada": <ModeloIn ya validado>,
    "usuario_id": "<usuario>",
    "trace_id": "<trace>",
})
```

El grafo debe devolver un diccionario con **una** de estas formas:

```python
{"salida": <ModeloOut o dict>}          # el servidor valida y envuelve en RespuestaA2A
{"error": ErrorInfo(...)}               # o un dict con {"codigo", "mensaje"}
```

Si el grafo lanza una excepción, el cliente recibe `INTERNO` sin stacktrace; el
stacktrace queda en el log JSON del servicio.

### Cliente A2A

```python
from glucotrazo_shared.a2a import ClienteA2A
from glucotrazo_shared.contracts.a2a import SolicitudA2A

async with ClienteA2A("http://localhost:8002", "token-dev") as cliente:
    respuesta = await cliente.llamar(
        "comidas.interpretar_comida",
        SolicitudA2A(
            skill="comidas.interpretar_comida",
            usuario_id="usr_001",
            trace_id="trace-123",
            input=entrada.model_dump(mode="json"),
        ),
    )
```

El cliente nunca propaga excepciones de red: devuelve
`RespuestaA2A.fallo("TIMEOUT" | "DEPENDENCIA_CAIDA" | "NO_AUTORIZADO", "<servicio>: <motivo>")`.
Reintenta solo ante red o 5xx; nunca ante 401/403/422. Propaga `X-Trace-Id` a
cada llamada. El valor por defecto de `timeout_s` se toma de `A2A_TIMEOUT_S` al
importar el módulo (30 s si no está definido).

## Variables de entorno

| Variable | Por defecto | Uso |
| --- | --- | --- |
| `LOG_LEVEL` | `INFO` | Nivel de los logs JSON |
| `AGENT_URL` | — | URL pública de la Agent Card si no se pasa `url_publica` |
| `A2A_TIMEOUT_S` | `30` | Timeout por defecto del cliente |

Ver `.env.example`. La librería no lee secretos: los tokens se inyectan desde
cada servicio.

## Logs

Usa siempre `glucotrazo_shared.logs.log`. Cada evento es **una línea JSON**:

```json
{"timestamp":"2026-11-28T21:30:00.123Z","servicio":"comidas","trace_id":"t-1","evento":"a2a_respondido","duracion_ms":12.4,"nivel":"INFO","ok":true}
```

`configurar_logs(servicio, nivel)` fija el servicio/nivel y `medir(evento,
trace_id)` mide un bloque. Las claves `texto`, `email`, `nombre`, `token`,
`authorization`, `password` y `valor_mg_dl` se descartan de `extra`: nunca se
registra texto de usuario ni datos clínicos asociados a una persona.

## Fechas

`glucotrazo_shared.fechas` trabaja en `America/Santiago`:

- comida: desayuno 05:00–10:59, almuerzo 11:00–15:59, once 16:00–19:59, cena
  20:00–23:59, otro 00:00–04:59;
- glucosa: ayunas 05:00–10:59, antes de dormir 20:00–03:59, otro;
- `fecha_de_registro`: antes de las 04:00 cuenta como el día anterior.

## Guardrails

- `limites_entrada` valida 1000 caracteres y 60 s de audio;
- `detectar_inyeccion` cubre español e inglés y bloques que imitan roles;
- `bloquear_consejo_medico` reemplaza dosis/tratamiento por
  `TEXTO_SEGURO_MEDICO`;
- `verificar_cifras` ignora horas y fechas y exige tolerancia 0.5 contra los
  números permitidos.

## Servidores falsos para desarrollo

```bash
python -m glucotrazo_shared.testing.falsos --servicio comidas --puerto 8002
# token por defecto: token-dev
```

O desde código:

```python
from glucotrazo_shared.testing.falsos import crear_agente_falso

app = crear_agente_falso("comidas", respuestas=None, token="token-dev")
```

El paquete `glucotrazo_shared.testing` nunca se importa desde código de
producción.

## Publicar un tag nuevo

A partir de `v0.1.0` **solo se permiten cambios aditivos** (campos opcionales y
modelos nuevos). Renombrar o quitar campos está prohibido.

```bash
# 1. subir la versión en pyproject.toml y glucotrazo_shared/__init__.py
# 2. ejecutar pytest y ruff check
git tag -a v0.1.1 -m "glucotrazo-shared v0.1.1"
git push origin main --tags
```

Los demás repos deben actualizar el tag que instalan de forma explícita.

## Versiones probadas

Instaladas y verificadas con Python **3.12.13**:

| Paquete | Versión |
| --- | --- |
| `a2a-sdk[http-server]` | **0.3.26** |
| `langgraph` | **1.2.24** |
| `pydantic` | **2.14.4** |
| `starlette` | **1.10.0** |
| `fastapi` | **0.165.0** |
| `httpx` | **0.29.0** |
| `tzdata` | **2026.6** |
| `pytest` / `pytest-asyncio` | 9.2.0 / 1.5.0 |
| `ruff` | 0.17.6 |
| `uvicorn` | 0.55.0 |

`pyproject.toml` fija esas versiones exactas para builds reproducibles.

## Supuestos por verificar

- Se fijó **a2a-sdk 0.3.26** (línea 0.3, tipos Pydantic y Agent Card en
  `/.well-known/agent-card.json`). La línea 1.x del SDK usa protobuf y otra
  estructura de rutas; migrar solo dentro de `glucotrazo_shared/a2a/`.
- El contrato del grafo asume que `CompiledStateGraph.ainvoke` acepta un `dict`
  y devuelve un `dict`, que es la interfaz documentada de LangGraph 1.x.
- `ResumenDia` exige que `diferencia = valor_mg_dl - meta_mg_dl` cuando hay
  valor; si no hay valor, exige `diferencia = None`.
- Los ids son `str` sin validar formato UUID, para no rechazar datos históricos.
- `a_local` interpreta un `datetime` sin zona como hora local de Santiago.
- El middleware Bearer protege todas las rutas salvo `/health` y
  `/.well-known/*`; si un servicio agrega rutas nuevas, quedan protegidas por
  defecto.
- `LOG_LEVEL` se lee al configurar logs; `A2A_TIMEOUT_S` al construir el cliente.
