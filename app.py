"""Local Gradio entry point."""
import asyncio
import logging
from contextlib import suppress
from html import escape
import os

os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")

import gradio as gr
from sidekick_tools import enabled
from sidekick import Sidekick


async def setup():
    sidekick = Sidekick()
    try:
        await sidekick.setup()
    except Exception:
        await sidekick.cleanup()
        raise gr.Error("Could not initialize Sidekick. Check .env, API access and optional browser setup.")
    return sidekick


ACTIVITY_CSS = """
.activity-panel {height: 420px; overflow-y: auto; padding: 8px; border: 1px solid var(--border-color-primary); border-radius: 8px;}
.activity-empty {color: var(--body-text-color-subdued); padding: 12px;}
.activity-event {padding: 10px 12px; margin-bottom: 8px; border: 1px solid var(--border-color-primary); border-left: 4px solid #64748b; border-radius: 6px; background: var(--background-fill-secondary);}
.activity-event[data-stage="tool"], .activity-event[data-stage="working"] {border-left-color: #2563eb;}
.activity-event[data-stage="evaluating"] {border-left-color: #8b5cf6;}
.activity-event[data-stage="success"], .activity-event[data-stage="approved"] {border-left-color: #059669;}
.activity-event[data-stage="error"], .activity-event[data-stage="failed"], .activity-event[data-stage="rejected"] {border-left-color: #dc2626;}
.activity-event[data-stage="retry"], .activity-event[data-stage="needs_input"], .activity-event[data-stage="limit_reached"] {border-left-color: #d97706;}
.activity-detail {font-size: 0.86rem; white-space: pre-wrap; overflow-wrap: anywhere; margin-top: 5px;}
.activity-index {font-size: 0.75rem; color: var(--body-text-color-subdued); margin-left: 8px;}
"""


def render_activity(events):
    if not events:
        return '<div class="activity-panel"><div class="activity-empty">Run a task to see live activity.</div></div>'
    cards = []
    for number, event in reversed(list(enumerate(events, 1))):
        cards.append(
            f'<div class="activity-event" data-stage="{escape(event["stage"])}">'
            f'<strong>{escape(event["title"])}</strong><span class="activity-index">#{number}</span>'
            f'<div class="activity-detail">{escape(event["detail"])}</div></div>'
        )
    return '<div class="activity-panel">' + "".join(cards) + '</div>'


async def process_message(sidekick, message, criteria, history, allow_push=False):
    if not message or not message.strip():
        raise gr.Error("Enter a task first.")
    message = message.strip()
    history = history or []
    pending_history = history + [{"role": "user", "content": message}]
    events = [{"stage": "working", "title": "Starting task", "detail": "Preparing the session."}]
    yield pending_history, sidekick, False, render_activity(events)

    if sidekick is None:
        try:
            sidekick = await setup()
        except gr.Error:
            events.append({"stage": "failed", "title": "Session could not start",
                           "detail": "Check .env, model access and browser setup."})
            yield pending_history, None, False, render_activity(events)
            raise
    queue = asyncio.Queue()

    async def execute():
        try:
            return await sidekick.run_superstep(message, criteria, history, allow_push,
                                                progress=queue.put_nowait)
        finally:
            queue.put_nowait(None)

    task = asyncio.create_task(execute())
    try:
        while True:
            event = await queue.get()
            if event is None:
                break
            events.append(event)
            yield pending_history, sidekick, False, render_activity(events)
        yield task.result(), sidekick, False, render_activity(events)
    except Exception:
        await sidekick.cleanup()
        raise gr.Error("The task failed. Reset the session and check the local configuration.")
    finally:
        if not task.done():
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task


async def reset(sidekick):
    if sidekick:
        await sidekick.cleanup()
    return "", "", [], None, False, render_activity([])


def free_resources(sidekick):
    if sidekick:
        sidekick.free_resources()


def build_ui():
    with gr.Blocks(title="Sidekick AI", analytics_enabled=False, css=ACTIVITY_CSS, theme=gr.themes.Default(primary_hue="emerald", font=["Arial", "sans-serif"], font_mono=["Consolas", "monospace"])) as ui:
        gr.Markdown("## Sidekick AI\nLocal task assistant with Worker–Evaluator orchestration.")
        sidekick = gr.State(value=None, delete_callback=free_resources)
        with gr.Row():
            with gr.Column(scale=3):
                chatbot = gr.Chatbot(label="Conversation", height=460, type="messages")
            with gr.Column(scale=2, min_width=300):
                gr.Markdown("### Live activity  -  newest first")
                activity = gr.HTML(render_activity([]))
        message = gr.Textbox(label="Task", placeholder="What would you like to accomplish?")
        criteria = gr.Textbox(label="Success criteria (optional)", placeholder="How should success be measured?")
        with gr.Row():
            reset_button = gr.Button("Reset", variant="secondary")
            go = gr.Button("Run", variant="primary")
        allow_push = gr.Checkbox(label="Authorize one push notification for this task", visible=enabled("ENABLE_PUSHOVER"))
        inputs = [sidekick, message, criteria, chatbot, allow_push]
        message.submit(process_message, inputs, [chatbot, sidekick, allow_push, activity], concurrency_id="sidekick-task")
        go.click(process_message, inputs, [chatbot, sidekick, allow_push, activity], concurrency_id="sidekick-task")
        reset_button.click(reset, [sidekick], [message, criteria, chatbot, sidekick, allow_push, activity], concurrency_id="sidekick-task")
    return ui


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    logging.getLogger("sidekick").setLevel(logging.INFO)
    build_ui().queue(default_concurrency_limit=1).launch(
        server_name="127.0.0.1", share=False, inbrowser=True
    )
