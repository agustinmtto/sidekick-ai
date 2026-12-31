<div align="center">

# Sidekick AI

**A local research agent with a Worker-Evaluator architecture**

Python · LangGraph · LangChain · OpenAI · Playwright · Gradio

[Demo](#live-demo) · [Architecture](#architecture) · [What I learned](#what-i-learned)

</div>

## Live demo

![A real Sidekick AI run showing tools and evaluation in the live activity panel](assets/sidekick-live-demo.gif)

Recorded from the real Gradio interface: browser navigation, text extraction, file creation, read-back and an approved evaluation.

Sidekick takes a task and explicit success criteria, searches the web, interacts with a visible browser, manages scoped files, and evaluates its own work using tool evidence.

## Objective

Explore how to build an agent whose execution is observable, bounded and verifiable. This personal portfolio project focuses on the design decisions behind agent orchestration, feedback loops, practical tool integrations and failure handling.

## Architecture

```mermaid
flowchart LR
    U[Task + criteria] --> W[Worker]
    W -->|Tool call| T[Search / browser / files]
    T -->|Evidence| W
    W -->|Draft| E[Evaluator]
    E -->|Revise| W
    E -->|Approved / needs input / limit| F([Result])
    T -->|Access denied| F
    W -->|Execution limit| F
    W -.- M[(MemorySaver)]
    E -.- M
```

The Worker executes tools; the Evaluator checks the proposed result against the user's criteria and actual tool messages. The graph separates execution, evaluation and termination, with bounded retries and in-memory conversational checkpoints.

## What I learned

| Area | Implementation |
| --- | --- |
| Agent orchestration | Stateful LangGraph workflow, conditional routing and structured model output |
| Real tool integrations | Serper search, Playwright navigation and scoped file operations |
| Evaluation | Evidence-aware review, explicit success criteria, feedback-driven revision and termination budgets |
| Reliability | API failures, denied actions, session reset, tool errors and isolated file directories |
| Observability | Live tool events and evaluator feedback in Gradio, plus per-run execution metrics |
| Validation | Mock-model regression tests and real browser/search/file workflows with independently inspected outputs |

## Scope and validation

- **19 automated checks:** 18 passed; one Windows symlink check skipped due to host permissions.
- A live research workflow completed 14 worker calls and three evaluations, including search, navigation, file creation and read-back.
- The evaluator can make mistakes. Tests exposed an incorrect approval, which motivated stronger feedback instructions and deterministic access controls.

[Detailed test results](TEST_RESULTS.md) · [Run locally](SETUP.md)

## Credits

Built by **Agustín Maretto** as a standalone portfolio project. Adapted from Ed Donner's LangGraph Sidekick course example, with independent work on orchestration, bounded evaluation, tool integration, live observability and validation. [Third-party notice](THIRD_PARTY_NOTICES.md).
