<div align="center">

# Sidekick AI

**Un agente de investigación local con arquitectura Worker–Evaluator**

Python · LangGraph · LangChain · OpenAI · Playwright · Gradio

[Demo](#demo-en-acción) · [Arquitectura](#arquitectura) · [Qué aprendí](#qué-aprendí)

</div>

## Demo en acción

![Ejecución real de Sidekick AI con herramientas y evaluación en el panel de actividad](assets/sidekick-live-demo.gif)

Grabada desde la interfaz de Gradio durante una ejecución real: navegación, extracción de texto, creación y lectura de archivos, y evaluación aprobada.

Sidekick recibe una tarea y criterios de éxito, busca información en la web, interactúa con un navegador visible, trabaja con archivos de la sesión y verifica sus resultados a partir de la evidencia de sus herramientas.

## Objetivo

Explorar cómo construir un agente de IA cuya ejecución sea observable, acotada y verificable. El proyecto reúne decisiones de diseño sobre orquestación, ciclos de retroalimentación, integración de herramientas y manejo de errores.

## Arquitectura

```mermaid
flowchart LR
    U[Tarea + criterios] --> W[Worker]
    W -->|Llamada| T[Búsqueda / navegador / archivos]
    T -->|Evidencia| W
    W -->|Respuesta| E[Evaluator]
    E -->|Corrección| W
    E -->|Aprobado / requiere datos / límite| F([Resultado])
    T -->|Acceso denegado| F
    W -->|Límite de ejecución| F
    W -.- M[(MemorySaver)]
    E -.- M
```

El Worker ejecuta las herramientas y el Evaluator contrasta el resultado con los criterios de éxito y la evidencia de la ejecución. El grafo separa ambas responsabilidades, limita los reintentos y conserva el contexto de la conversación en memoria.

## Qué aprendí

| Área | Implementación |
| --- | --- |
| Orquestación de agentes | Flujos con estado en LangGraph, rutas condicionales y salidas estructuradas |
| Herramientas reales | Búsquedas con Serper, navegación con Playwright y operaciones sobre archivos de sesión |
| Evaluación | Criterios de éxito, revisión basada en evidencia, correcciones y límites de ejecución |
| Manejo de errores | Fallos de APIs, accesos denegados, aislamiento de archivos y reinicio de sesiones |
| Observabilidad | Actividad de las herramientas, feedback del evaluador en tiempo real y métricas por ejecución |
| Validación | Pruebas automatizadas con modelos simulados y pruebas reales de las integraciones |

## Alcance y validación

- **19 comprobaciones automatizadas:** 18 aprobadas y una omitida por permisos de symlinks en Windows.
- Una investigación real ejecutó 14 llamadas al Worker y tres evaluaciones, incluyendo búsquedas, navegación, creación y lectura de archivos.
- Las pruebas detectaron una aprobación incorrecta del evaluador, que motivó mejoras en las instrucciones de revisión y controles deterministas de acceso.

[Resultados detallados de las pruebas](TEST_RESULTS.md) · [Ejecutar localmente](SETUP.md)

## Créditos

Desarrollado por **Agustín Maretto** como proyecto personal de portafolio, a partir de un ejemplo de Sidekick de Ed Donner. Incluye mejoras propias en orquestación, evaluación acotada, herramientas, observabilidad y validación. [Aviso de terceros](THIRD_PARTY_NOTICES.md).
