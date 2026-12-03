# Manual de Referencia — google-adk-agent

> Generado el 3 dic 2026. Cubre arquitectura, operación, tecnologías, despliegue y hoja de ruta de aprendizaje.

---

## 1. Arquitectura y Estructura

### Mapa de carpetas

```
google-adk-agent/
│
├── agents/                  ← Capa de dominio (lógica del agente)
│   ├── base_agent.py        ← Contrato abstracto (ABC)
│   └── research_agent.py    ← Implementación concreta
│
├── tools/                   ← Capa de herramientas
│   └── search_tool.py       ← WebSearchTool (DuckDuckGo)
│
├── main.py                  ← Entry point local (CLI)
├── agent.py                 ← Entry point GCP (Vertex AI Agent Engine)
└── requirements.txt
```

El proyecto tiene **dos entry points** para dos contextos diferentes: desarrollo local y producción en GCP.

### Dos capas de abstracción

**Capa 1 — Tu código (OOP clásico):**
```
AgentConfig (dataclass)
    └── BaseAgent (ABC)  ←  contrato: setup() / run() / summarize()
            └── ResearchAgent  ←  implementación concreta con ADK
```

**Capa 2 — Google ADK (el framework):**
```
Agent (ADK)        ← define el LLM + instrucción + herramientas
    + FunctionTool ← envuelve web_search() para que Gemini pueda llamarla
    + Runner       ← orquesta el loop de razonamiento
    + InMemorySessionService ← guarda el contexto de la conversación
```

### Flujo de datos — de la pregunta a la respuesta

```
Usuario escribe query
    → main.py / agent.py
    → ResearchAgent.run(query)
    → Runner.run(message)         ← ADK toma el control
    → Gemini decide llamar web_search()
    → WebSearchTool.__call__()    ← llama DuckDuckGo API
    → SearchResponse.to_text()    ← formatea resultados
    → Gemini recibe resultados y redacta respuesta final
    → event.is_final_response()   ← Runner devuelve solo el evento final
    → ResearchAgent.summarize()   ← limpia el texto
    → print(response)
```

### Diferencia entre `main.py` y `agent.py`

| | `main.py` | `agent.py` |
|---|---|---|
| Contexto | Local / CLI | Vertex AI Agent Engine |
| Patrón | OOP completo (BaseAgent + ResearchAgent) | Self-contained (todo inline) |
| Auth | `GOOGLE_API_KEY` del `.env` | ADC (credenciales del contenedor GCP) |
| Session | `InMemorySessionService` | `VertexAiSessionService` (manejado por GCP) |
| Por qué existe | Desarrollo y demo | Producción en la nube |

### Decisiones de diseño destacables

- **ABC + abstractmethod** — fuerza interfaz común en cualquier agente futuro
- **Dataclasses** (`AgentConfig`, `SearchResult`, `SearchResponse`) — tipado fuerte, fácil de testear
- **Callable class** (`WebSearchTool.__call__`) — la herramienta tiene estado (`max_results`) y fallback offline
- **Lazy Initialization** — `__init__` crea el objeto, `setup()` lo inicializa. Permite crear múltiples agentes y solo inicializar el que se necesite
- **Fallback offline** — si DuckDuckGo no responde, `_mock_results()` permite correr demos sin internet

---

## 2. Operación — Cómo funciona `main.py`

**Analogía:** `main.py` es el recepcionista de un consultorio. No es el médico (el agente), no hace el diagnóstico (Gemini), y no busca la información (la herramienta). Solo recibe al paciente, lo dirige al médico correcto, y entrega la respuesta.

### Funciones clave

**`load_dotenv()`**
Carga las variables del archivo `.env` antes de cualquier import del agente. Debe ir al principio — si va después, el agente intenta leer `GOOGLE_API_KEY` antes de que esté disponible.

**`sys.argv`**
```python
query = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "pregunta_por_defecto"
```
Captura la pregunta que el usuario escribe en la terminal. Si no escribe nada, usa la pregunta por defecto.

**`AgentConfig`**
Ficha técnica del agente — modelo, nombre, `max_iterations`. No hace nada por sí sola, es solo configuración.

**`agent.setup()`**
Donde ocurren 3 cosas críticas:
1. Verifica que `GOOGLE_API_KEY` existe
2. Crea el `Runner` de ADK (el motor de orquestación)
3. Crea la sesión en memoria (el contexto de la conversación)

**`agent.run(query)`**
Convierte el string en `Content(role="user")`, lo manda al Runner, itera los eventos, y devuelve solo el texto del evento final.

### Mapa de responsabilidades

| Quién | Hace qué | Analogía |
|---|---|---|
| `main.py` | Orquesta el flujo | Recepcionista |
| `AgentConfig` | Parámetros del agente | Ficha de configuración |
| `ResearchAgent.setup()` | Inicializa Runner + sesión | Encender la máquina |
| `ResearchAgent.run()` | Envía query y espera respuesta | Mandar el correo |
| `Runner` (ADK) | Loop de razonamiento | El procesador interno |
| `Gemini` | Razona y decide qué herramienta usar | El médico |
| `WebSearchTool` | Busca en DuckDuckGo | El asistente que va a buscar el expediente |

---

## 3. Tecnologías utilizadas

### Stack completo y por qué se eligió cada pieza

**Google ADK (`google-adk >= 1.18.0`)**
Framework de Google para construir agentes. Elegido sobre LangChain/CrewAI porque es nativo de GCP — el deploy a Vertex AI Agent Engine es un solo comando. Evoluciona rápido (breaking changes frecuentes).

**Gemini 3.5 Flash Lite**
LLM de Google. Se eligió Flash (no Pro) porque es 10x más barato y suficientemente capaz para búsqueda + síntesis. En producción con tráfico alto la diferencia de costo es significativa.

**`google-cloud-aiplatform[adk, agent_engines] >= 1.126.1`**
SDK de Vertex AI. No se llama directamente — ADK lo usa internamente para manejar sesiones y el ciclo de vida del agente en GCP.

**`google-genai >= 1.16.0`**
Librería unificada de Google para acceder a modelos Gemini (reemplaza `google-generativeai`). ADK la usa internamente.

**`python-dotenv`**
Carga variables de `.env`. Patrón estándar para no exponer credenciales en GitHub.

**`pydantic >= 2.0`**
Validación de datos. ADK la usa internamente — sin ella, ADK falla en runtime.

**DuckDuckGo Instant Answer API (via `urllib`)**
API pública de búsqueda, sin key, sin costo. Ideal para demos. En producción real se cambiaría a Serper API o Google Custom Search.

### Tabla de decisiones

| Decisión | Alternativa descartada | Razón |
|---|---|---|
| Google ADK | LangChain | Deploy nativo a GCP en 1 comando |
| Gemini Flash | GPT-4o, Claude | Ecosistema GCP, costo menor |
| `urllib` para HTTP | `requests`, `httpx` | Cero dependencias extra |
| `dataclass` para modelos | Pydantic directamente | Más ligero, Python estándar |
| ABC para BaseAgent | `raise NotImplementedError` | Fuerza contrato en tiempo de definición, no de ejecución |

### Gaps pendientes (lo que separa este proyecto de producción real)

- Autenticación para exponer el agente como API pública
- Logging estructurado (actualmente todo va a `print()`)
- Tests unitarios (no hay ninguno)
- Retry logic propia (depende de la de Tenacity que trae ADK)
- Rate limiting en la herramienta de búsqueda
- Conexión a BigQuery / Cloud SQL (próxima evolución planeada)

---

## 4. Guía de despliegue paso a paso

### Prerrequisitos

```bash
python3 --version   # necesitas 3.11, 3.12 o 3.13 (NO 3.14)
git --version
gcloud --version    # si no tienes: brew install --cask google-cloud-sdk
```

Cuentas necesarias:
- Google AI Studio (gratis): https://aistudio.google.com/apikey
- GCP con billing activo (solo para deploy en la nube)

### Instalación local

```bash
# 1. Clonar
git clone https://github.com/jmiguel-r/google-adk-agent.git
cd google-adk-agent

# 2. Crear venv (NO usar Python 3.14)
python3.13 -m venv .venv
source .venv/bin/activate

# 3. Instalar dependencias
pip install -r requirements.txt

# 4. Configurar credenciales
cp .env.example .env
# Editar .env → agregar GOOGLE_API_KEY=AIza...tu_key...

# 5. Ejecutar
python main.py "What are the latest trends in AI agents?"
```

Output esperado:
```
<ResearchAgent name='research_agent' status=not initialized>
✓ research_agent ready (gemini-3.5-flash-lite)
<ResearchAgent name='research_agent' status=ready>
============================================================
Query: ...
============================================================
[respuesta de Gemini]
```

### Deploy en GCP (Vertex AI Agent Engine)

```bash
# 1. Autenticar
gcloud auth login
gcloud config set project heroic-oarlock-317617
gcloud auth application-default login
gcloud auth application-default set-quota-project heroic-oarlock-317617

# 2. Verificar APIs habilitadas
gcloud services list --enabled | grep -E "aiplatform|cloudbuild|containerregistry"
# Si faltan:
gcloud services enable aiplatform.googleapis.com cloudbuild.googleapis.com containerregistry.googleapis.com

# 3. Crear bucket de staging (solo la primera vez)
gsutil mb -p heroic-oarlock-317617 -l us-central1 gs://heroic-oarlock-317617-adk-staging

# 4. Copiar a carpeta sin guiones (regla crítica de ADK)
cp -r ~/Documents/Proyectos/google-adk-agent /tmp/google_adk_agent

# 5. Deploy
source ~/Documents/Proyectos/google-adk-agent/.venv/bin/activate
cd /tmp/google_adk_agent
adk deploy agent_engine --project=heroic-oarlock-317617 --region=us-central1 .
```

Tarda 5-10 minutos. Al terminar imprime el resource ID — guárdalo.

### Checklist antes de cada sesión de desarrollo

```bash
cd ~/Documents/Proyectos/google-adk-agent
source .venv/bin/activate
cat .env                                        # verificar que tiene GOOGLE_API_KEY
python main.py "tu pregunta aquí"
```

### Tabla de errores comunes

| Error | Causa | Solución |
|---|---|---|
| `OSError: Set GOOGLE_API_KEY` | `.env` no cargado o key inválida | Verificar que `load_dotenv()` está en `main.py` y key empieza con `AIza` |
| `404 model not found` | Nombre de modelo obsoleto | Cambiar a `gemini-3.5-flash-lite` en los 3 archivos |
| `ValidationError: Invalid agent name` | Nombre del agente tiene guiones | Usar `name="research_agent"` (guión bajo) |
| `ModuleNotFoundError: No module named 'tools'` | `agent.py` importa módulos locales | `agent.py` debe ser autocontenido |
| `fatal: Unable to create .git/index.lock` | Proceso git dejó lock | `rm .git/index.lock` |
| `invalid_grant: Bad Request` | Mismatch de credenciales ADC | Volver a correr `gcloud auth login` y `gcloud auth application-default login` |
| `403 billing disabled` | Proyecto sin billing | Vincular billing en `console.cloud.google.com/billing` |
| `externally-managed-environment` | pip del sistema, no del venv | Activar venv primero: `source .venv/bin/activate` |

---

## 5. Hoja de ruta de aprendizaje — construirlo desde cero

### Hito 1 — "Hola, Gemini" (1-2 días)
*Objetivo: hacer que Python hable con un LLM.*

```python
import google.generativeai as genai
import os
from dotenv import load_dotenv

load_dotenv()
genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))
model = genai.GenerativeModel("gemini-3.5-flash-lite")
response = model.generate_content("¿Qué es un agente de IA?")
print(response.text)
```

Lo que aprendes: `venv`, `.env`, pip, primera llamada a LLM.
Señal de éxito: Gemini te responde en la terminal.

### Hito 2 — "Gemini con herramienta" (2-3 días)
*Objetivo: que el LLM pueda llamar una función Python.*

Construyes un agente con `Agent` + `FunctionTool` + `Runner` + `InMemorySessionService`.
Lo que aprendes: qué es `FunctionTool`, el loop `Runner.run()` → eventos → `is_final_response()`.
Señal de éxito: le preguntas algo que requiere la herramienta y Gemini la usa automáticamente.

### Hito 3 — "Estructura OOP limpia" (3-4 días)
*Objetivo: refactorizar con la arquitectura del proyecto real.*

Construyes `base_agent.py` (ABC + `@abstractmethod` + `@property`) y un agente concreto que lo hereda.
Lo que aprendes: ABC, dataclass, Lazy Initialization, `@property`.
Señal de éxito: puedes crear un segundo agente sin tocar `main.py`.

### Hito 4 — "Herramienta real + datos estructurados" (4-5 días)
*Objetivo: conectar a una API externa con datos modelados.*

Construyes `tools/search_tool.py` con callable class, dataclasses anidados, y fallback offline.
Lo que aprendes: callable classes, modelado con dataclass, manejo de errores en herramientas externas.
Señal de éxito: el agente usa DuckDuckGo y cita fuentes reales.

### Hito 5 — "Deploy en la nube" (2-3 días)
*Objetivo: que el agente viva en GCP, no solo en tu laptop.*

Construyes `agent.py` autocontenido (sin imports locales), configuras GCP, y ejecutas `adk deploy agent_engine`.
Lo que aprendes: cómo funciona un contenedor, ADC vs API Key, por qué el nombre de la carpeta importa.
Señal de éxito: el agente aparece en la consola de GCP con un resource ID.

### Mapa de habilidades por hito

| Hito | Python | ADK | Cloud |
|---|---|---|---|
| 1 | `venv`, `.env`, pip | LLM básico | — |
| 2 | — | `Agent`, `Runner`, `FunctionTool` | — |
| 3 | ABC, dataclass, `@property` | Sesiones | — |
| 4 | Callable class, manejo errores | Tool patterns | — |
| 5 | — | `root_agent`, deploy | GCP, ADC, contenedores |

**Tiempo total estimado:** 2-3 semanas a ritmo de 1-2 horas diarias.
El Hito 3 es el más difícil conceptualmente. El Hito 5 es el más frustrante operacionalmente.

---

## Referencia rápida — IDs y recursos GCP

| Recurso | Valor |
|---|---|
| Proyecto GCP | `heroic-oarlock-317617` |
| Número de proyecto | `84818861361` |
| Región | `us-central1` |
| Bucket staging | `gs://heroic-oarlock-317617-adk-staging` |
| Último deploy activo | `projects/84818861361/locations/us-central1/reasoningEngines/4686548741505679360` |
| Consola Agent Engine | https://console.cloud.google.com/vertex-ai/agents/agent-engines?project=84818861361 |
