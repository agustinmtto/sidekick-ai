<div align="center">

# Sidekick AI

**Agente autónomo de investigación con ejecución observable y evaluación de resultados**

Python · LangGraph · LangChain · OpenAI · Serper · Playwright · Gradio

[Demo](#demo-en-acción) · [Decisiones técnicas](#decisiones-técnicas) · [Arquitectura](#arquitectura) · [Validación](#validación)

</div>

Sidekick AI recibe una tarea y criterios de éxito, investiga en la web, navega por páginas reales, genera archivos y revisa sus resultados mediante una arquitectura **Worker–Evaluator**.

El objetivo de este proyecto fue aplicar conceptos de ingeniería de software al desarrollo de agentes de IA: gestionar estado, integrar herramientas, anticipar errores, controlar la ejecución y verificar resultados.

## Demo en acción

![Ejecución real de Sidekick AI con herramientas y evaluación en el panel de actividad](assets/sidekick-live-demo.gif)

En esta ejecución, el agente navegó una página, extrajo su contenido, creó un archivo y verificó su existencia mediante una lectura. El evaluador aprobó el resultado al cabo de **6 llamadas al Worker, 1 evaluación y 15,9 segundos**.

El panel lateral muestra las llamadas a herramientas, sus resultados y las correcciones del evaluador en tiempo real.

## Decisiones técnicas

| Desafío | Solución implementada |
| --- | --- |
| Coordinar un agente con múltiples herramientas | Grafo con estado, rutas condicionales y memoria conversacional en LangGraph |
| Comprobar la ejecución de una tarea | Evaluación estructurada a partir de criterios explícitos y resultados reales de herramientas |
| Controlar bucles y consumo de recursos | Límites configurables de llamadas y evaluaciones |
| Recuperarse de fallos | Manejo de errores, correcciones del evaluador y reinicio de checkpoints interrumpidos |
| Restringir operaciones sobre archivos | Directorios por sesión, comprobación de rutas y rechazo de escrituras fuera del directorio permitido |
| Entender el comportamiento del agente | Actividad en vivo con Gradio y métricas de ejecución |

## Arquitectura

```mermaid
flowchart LR
    U[Tarea + criterios] --> W[Worker]
    W -->|Llamada| T[Serper / navegador / archivos]
    T -->|Evidencia| W
    W -->|Respuesta| E[Evaluator]
    E -->|Corrección| W
    E -->|Aprobado / requiere datos / límite| F([Resultado])
    T -->|Acceso denegado| F
    W -->|Límite de ejecución| F
    W -.- M[(MemorySaver)]
    E -.- M
```

El **Worker** utiliza herramientas para resolver la tarea. El **Evaluator** revisa la respuesta contra los criterios de éxito y la evidencia disponible, y solicita correcciones cuando corresponde. LangGraph coordina el flujo y conserva el estado entre pasos.

## Validación

- **18 pruebas automatizadas aprobadas**; una omitida por los permisos de symlinks de Windows.
- Una investigación real completó búsqueda, navegación, creación, listado y lectura de archivos con 14 llamadas al Worker y 3 evaluaciones.
- Durante las pruebas encontré casos en los que el modelo aprobaba criterios incorrectos o agotaba sus llamadas antes de verificar un archivo. A partir de eso reforcé el control de errores, los límites de ejecución y las instrucciones de revisión.

El alcance es un prototipo local para experimentar con agentes verificables. La evaluación sigue siendo probabilística y la memoria se mantiene en el proceso.

[Ver resultados de pruebas](TEST_RESULTS.md) · [Ejecutar localmente](SETUP.md)

## Créditos

Desarrollado por **Agustín Maretto** como proyecto personal de portafolio, a partir del ejemplo original de Sidekick de **Ed Donner**.
