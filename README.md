# Sidekick AI

A local research and productivity assistant demonstrating a bounded **Worker–Evaluator** architecture using LangGraph, LangChain and Gradio.

## Capabilities

- Local text file creation, reading and listing in a per-session sandbox.
- Optional web search (Serper), Wikipedia and browser navigation (Playwright).
- Optional Pushover notifications with provider-response validation.
- Conversation checkpoints in memory, structured evaluation, feedback, and bounded retries.
- Local-only Gradio interface.

## Architecture

```mermaid
flowchart TD
    S([START]) --> W[Worker]
    W -->|Tool call| T[Tool executor]
    T -->|Result| W
    T -->|Access denied| F
    W -->|Response| E[Evaluator]
    E -->|Needs correction| W
    E -->|Approved / Needs input / Limit| F([END])
    W -->|Execution limit| F
    W -. checkpoint .-> M[(MemorySaver)]
    E -. checkpoint .-> M
```

The evaluator receives actual tool messages as evidence. Unresolved tool errors cannot yield an approved run, and access-policy rejections stop execution immediately. It remains a probabilistic check; provider acceptance and evaluation do not guarantee real-world delivery or correctness.

## Setup (Python 3.12)

Install [uv](https://docs.astral.sh/uv/) if needed, then:

```powershell
uv sync --locked --python 3.12
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Set your own `OPENAI_API_KEY` in the local `.env` file. The default worker and evaluator model is `gpt-4o-mini`. Both integrations use the same key. The model names and other integrations are configurable. Credentials are not included in this repository.

Optional features:

- Search: set SERPER_API_KEY.
- Browser: run the following and set ENABLE_BROWSER=true.

```powershell
uv run playwright install chromium
```

- Wikipedia: set ENABLE_WIKIPEDIA=true.
- Push notifications: set ENABLE_PUSHOVER=true and configure PUSHOVER_TOKEN and PUSHOVER_USER.

```powershell
uv run python app.py
```

The app binds only to 127.0.0.1. Use the task field and optional success criteria. Reset starts a new in-memory conversation and a fresh file directory when the next task runs. If an evaluation requests clarification, leaving the success criteria blank preserves the previous criteria. Otherwise the next turn uses its own criteria or the default; conversation history remains available until reset. Model errors discard the interrupted checkpoint to avoid pending tool calls. Existing files remain in the session.

## Demo

![Initial local interface](assets/sidekick-initial.png)

![Approved file creation from a live Gradio run](assets/sidekick-file-task.png)

## Tests

```powershell
uv run --locked python -m unittest discover -s tests -v
```

Tests use mock LLMs and local fixtures, with no billable model calls or live tool integrations. See [TEST_RESULTS.md](TEST_RESULTS.md) for the observed local checks and the live evaluation matrix.

The terminal reports per-run identifiers, status, elapsed seconds, completed worker/evaluator counts and tool names/status. Prompts, tool arguments, response contents and credentials are excluded from this application trace. The evaluator status is visible in the chat. Default execution limits are 12 worker calls and three evaluations per user turn.

## Limitations and safety

This is a portfolio/learning prototype, not a production multi-tenant service. Do not expose it publicly. Browser content and tool outputs can contain prompt injection; instructions are not a security boundary. Browser access is optional. Set `BROWSER_VISIBLE=true` to watch agent navigation. The browser rejects direct private-network destinations and restricts routed requests to public HTTP(S) GET/HEAD, with downloads, service workers and WebSockets disabled. This is a best-effort network guard; DNS rebinding and redirects remain limitations. Use only public authorized websites. Search, browsing and text extraction were validated in live Gradio runs; Wikipedia remains untested. File operations are constrained to a session directory; this is not an OS-level sandbox. Arbitrary Python execution is intentionally not enabled. Pushover is opt-in and requires the user to check a per-task permission box; one notification attempt is authorized per task. The box clears after the task finishes; the provider accepting a message does not prove delivery. Calendar integration is not included. Checkpoints are in-memory and reset on process exit. Files remain in the local sandbox until manually removed.

## Attribution

Adapted from the LangGraph Sidekick course example by Ed Donner (2025), MIT License, as distributed in [joanby/agents](https://github.com/joanby/agents). Original copyright and license retained. This standalone adaptation adds optional integrations, scoped file tools, bounded execution, explicit final response fields, evidence-aware evaluation and automated tests.
