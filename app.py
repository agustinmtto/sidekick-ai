"""Local Gradio entry point."""
import logging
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


async def process_message(sidekick, message, criteria, history, allow_push=False):
    if not message or not message.strip():
        raise gr.Error("Enter a task first.")
    if sidekick is None:
        sidekick = await setup()
    try:
        return await sidekick.run_superstep(message.strip(), criteria, history, allow_push), sidekick, False
    except Exception:
        # Abandon a possibly inconsistent execution thread, without exposing API error details.
        await sidekick.cleanup()
        raise gr.Error("The task failed. Reset the session and check the local configuration.")


async def reset(sidekick):
    if sidekick:
        await sidekick.cleanup()
    return "", "", [], None, False


def free_resources(sidekick):
    if sidekick:
        sidekick.free_resources()


def build_ui():
    with gr.Blocks(title="Sidekick AI", analytics_enabled=False, theme=gr.themes.Default(primary_hue="emerald", font=["Arial", "sans-serif"], font_mono=["Consolas", "monospace"])) as ui:
        gr.Markdown("## Sidekick AI\nLocal task assistant with Worker–Evaluator orchestration.")
        sidekick = gr.State(value=None, delete_callback=free_resources)
        chatbot = gr.Chatbot(label="Conversation", height=420, type="messages")
        message = gr.Textbox(label="Task", placeholder="What would you like to accomplish?")
        criteria = gr.Textbox(label="Success criteria (optional)", placeholder="How should success be measured?")
        with gr.Row():
            reset_button = gr.Button("Reset", variant="secondary")
            go = gr.Button("Run", variant="primary")
        allow_push = gr.Checkbox(label="Authorize one push notification for this task", visible=enabled("ENABLE_PUSHOVER"))
        inputs = [sidekick, message, criteria, chatbot, allow_push]
        message.submit(process_message, inputs, [chatbot, sidekick, allow_push])
        go.click(process_message, inputs, [chatbot, sidekick, allow_push])
        reset_button.click(reset, [sidekick], [message, criteria, chatbot, sidekick, allow_push])
    return ui


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    logging.getLogger("sidekick").setLevel(logging.INFO)
    build_ui().queue(default_concurrency_limit=1).launch(
        server_name="127.0.0.1", share=False, inbrowser=True
    )
