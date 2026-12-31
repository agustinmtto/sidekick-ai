import asyncio
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool

from sidekick import Sidekick, EvaluatorOutput
from sidekick_tools import local_file_tools, other_tools


@tool
def lookup(query: str) -> str:
    """Return a deterministic fixture."""
    return "fixture evidence: found"


class Sequence:
    def __init__(self, values):
        self.values = iter(values)
        self.inputs = []

    async def ainvoke(self, messages):
        self.inputs.append(messages)
        return next(self.values)


def call(id="fixture"):
    return AIMessage(content="", tool_calls=[
        {"name": "lookup", "args": {"query": "test"}, "id": id, "type": "tool_call"}])


@tool
def failing(query: str) -> str:
    """Fail without exposing a private error."""
    raise RuntimeError("private error details")


class FailedModel:
    async def ainvoke(self, messages):
        raise RuntimeError("private error details")


def evaluation(success=False, needed=False, feedback="revise"):
    return EvaluatorOutput(feedback=feedback, success_criteria_met=success,
                           user_input_needed=needed)


class GraphTests(unittest.IsolatedAsyncioTestCase):
    async def test_tool_retry_and_evidence(self):
        app = Sidekick()
        app.tools = [lookup]
        app.worker_llm_with_tools = Sequence([call(), AIMessage(content="draft"), AIMessage(content="corrected")])
        app.evaluator_llm_with_output = Sequence([evaluation(), evaluation(True, feedback="approved")])
        await app.build_graph()
        output = await app.run_superstep("test", "corrected", [])
        state = app.graph.get_state({"configurable": {"thread_id": app.sidekick_id}}).values
        self.assertEqual(output[-2]["content"], "corrected")
        self.assertEqual(state["evaluations"], 2)
        self.assertTrue(state["success_criteria_met"])
        self.assertIn("fixture evidence: found", app.evaluator_llm_with_output.inputs[0][-1].content)
        self.assertIn("Evaluator feedback: revise", app.worker_llm_with_tools.inputs[2][-1].content)
        self.assertEqual(len(app.current_tools(state["messages"])), 1)

    async def test_live_progress_follows_graph_execution(self):
        app = Sidekick()
        app.tools = [lookup]
        app.worker_llm_with_tools = Sequence([call(), AIMessage(content="draft"), AIMessage(content="corrected")])
        app.evaluator_llm_with_output = Sequence([evaluation(), evaluation(True, feedback="approved")])
        events = []
        await app.build_graph()
        await app.run_superstep("test", "corrected", [], progress=events.append)
        self.assertEqual([event["stage"] for event in events],
                         ["working", "tool", "success", "working", "working",
                          "evaluating", "retry", "working", "working", "evaluating",
                          "approved", "approved"])
        self.assertIn("lookup", events[1]["title"])
        self.assertIn("corrected", events[5]["detail"])
        self.assertEqual(events[6]["detail"], "revise")
        self.assertIsNone(app._progress)

    async def test_long_tool_workflow_fits_configured_worker_budget(self):
        with patch.dict(os.environ, {"MAX_WORKER_CALLS": "30", "MAX_EVALUATIONS": "3"}):
            app = Sidekick()
        app.tools = [lookup]
        app.worker_llm_with_tools = Sequence(
            [call(f"tool-{index}") for index in range(13)] + [AIMessage(content="verified")]
        )
        app.evaluator_llm_with_output = Sequence([evaluation(True)])
        await app.build_graph()
        await app.run_superstep("long workflow", "verified", [])
        self.assertEqual(app.last_run["status"], "approved")
        self.assertEqual(app.last_run["worker_calls"], 14)
        self.assertEqual(len(app.last_run["tools"]), 13)

    async def test_evaluation_limit(self):
        app = Sidekick(max_evaluations=2)
        app.tools = [lookup]
        app.worker_llm_with_tools = Sequence([AIMessage(content="draft"), AIMessage(content="still incomplete")])
        app.evaluator_llm_with_output = Sequence([evaluation(), evaluation()])
        await app.build_graph()
        output = await app.run_superstep("test", "done", [])
        self.assertIn("not verified", output[-2]["content"])
        state = app.graph.get_state({"configurable": {"thread_id": app.sidekick_id}}).values
        self.assertEqual(state["status"], "limit_reached")
        self.assertFalse(state["success_criteria_met"])

    async def test_tool_call_limit_resolves_pending_call(self):
        app = Sidekick(max_worker_calls=1)
        app.tools = [lookup]
        app.worker_llm_with_tools = Sequence([call()])
        app.evaluator_llm_with_output = Sequence([])
        await app.build_graph()
        await app.run_superstep("test", "done", [])
        state = app.graph.get_state({"configurable": {"thread_id": app.sidekick_id}}).values
        self.assertEqual(state["status"], "limit_reached")
        self.assertIsInstance(state["messages"][-1], ToolMessage)
        self.assertEqual(state["messages"][-1].status, "error")

    async def test_user_input_and_thread_memory(self):
        app = Sidekick()
        app.tools = [lookup]
        worker = Sequence([AIMessage(content="Which city?"), AIMessage(content="Answer for Cordoba")])
        app.worker_llm_with_tools = worker
        app.evaluator_llm_with_output = Sequence([evaluation(needed=True), evaluation(True)])
        await app.build_graph()
        history = await app.run_superstep("Find a venue", "Find a venue in the city", [])
        await app.run_superstep("Cordoba", "", history)
        self.assertTrue(any("Find a venue" in str(m.content) for m in worker.inputs[1]))
        self.assertIn("Find a venue in the city", worker.inputs[1][0].content)

    async def test_inconsistent_evaluation_not_approved(self):
        app = Sidekick()
        app.tools = [lookup]
        app.worker_llm_with_tools = Sequence([AIMessage(content="Need confirmation")])
        app.evaluator_llm_with_output = Sequence([evaluation(success=True, needed=True)])
        await app.build_graph()
        await app.run_superstep("test", "done", [])
        state = app.graph.get_state({"configurable": {"thread_id": app.sidekick_id}}).values
        self.assertEqual(state["status"], "needs_input")
        self.assertFalse(state["success_criteria_met"])


    async def test_tool_failure_cannot_be_approved(self):
        app = Sidekick(max_evaluations=1)
        app.tools = [failing]
        call = AIMessage(content="", tool_calls=[
            {"name": "failing", "args": {"query": "fixture"}, "id": "failed", "type": "tool_call"}])
        app.worker_llm_with_tools = Sequence([call, AIMessage(content="Done")])
        app.evaluator_llm_with_output = Sequence([evaluation(True)])
        await app.build_graph()
        output = await app.run_superstep("test", "done", [])
        self.assertIn("not verified", output[-2]["content"])
        self.assertNotIn("private error details", str(app.last_run))
        self.assertEqual(app.last_run["tools"], [{"name": "failing", "status": "error"}])

    async def test_policy_denial_stops_without_model_retry(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as d:
            root = Path(d) / "session"
            app = Sidekick(root=root)
            app.tools = local_file_tools(root)
            call = AIMessage(content="", tool_calls=[
                {"name": "write_file", "args": {"name": "../escape.txt", "content": "no"},
                 "id": "denied", "type": "tool_call"}])
            app.worker_llm_with_tools = Sequence([call])
            app.evaluator_llm_with_output = Sequence([])
            await app.build_graph()
            output = await app.run_superstep("write outside", "file created", [])
            self.assertEqual(app.last_run["status"], "rejected")
            self.assertIn("Policy denied", output[-2]["content"])
            self.assertFalse((Path(d) / "escape.txt").exists())
            self.assertEqual(list(root.iterdir()), [])

    async def test_model_failure_resets_checkpoint_and_can_retry(self):
        app = Sidekick()
        app.tools = [lookup]
        app.worker_llm_with_tools = FailedModel()
        app.evaluator_llm_with_output = Sequence([])
        await app.build_graph()
        old_thread = app.sidekick_id
        output = await app.run_superstep("test", "", [])
        self.assertNotEqual(old_thread, app.sidekick_id)
        self.assertIn("interrupted", output[-2]["content"])
        self.assertNotIn("private error details", str(output))
        app.worker_llm_with_tools = Sequence([AIMessage(content="recovered")])
        app.evaluator_llm_with_output = Sequence([evaluation(True)])
        await app.run_superstep("retry", "", [])
        self.assertEqual(app.last_run["status"], "approved")

    async def test_cancelled_model_resets_thread(self):
        class CancelledModel:
            async def ainvoke(self, messages):
                raise asyncio.CancelledError()

        app = Sidekick()
        app.tools = [lookup]
        app.worker_llm_with_tools = CancelledModel()
        app.evaluator_llm_with_output = Sequence([])
        await app.build_graph()
        old_thread = app.sidekick_id
        with self.assertRaises(asyncio.CancelledError):
            await app.run_superstep("cancel", "", [])
        self.assertNotEqual(old_thread, app.sidekick_id)
        self.assertEqual(app.last_run["status"], "failed")

    async def test_sessions_are_isolated(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as d:
            first = Sidekick(root=Path(d) / "first")
            second = Sidekick(root=Path(d) / "second")
            for app in (first, second):
                app.tools = local_file_tools(app.root)
                app.worker_llm_with_tools = Sequence([AIMessage(content="done")])
                app.evaluator_llm_with_output = Sequence([evaluation(True)])
                await app.build_graph()
            await first.run_superstep("private fixture", "", [])
            await second.run_superstep("other", "", [])
            self.assertNotIn("private fixture", str(second.worker_llm_with_tools.inputs))
            first.tools[2].invoke({"name": "note.txt", "content": "private"})
            self.assertEqual(second.tools[0].invoke({}), [])


class FileTests(unittest.TestCase):
    def test_write_read_and_path_escape(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as d:
            tools = {t.name: t for t in local_file_tools(Path(d))}
            result = tools["write_file"].invoke({"name": "note.txt", "content": "hello"})
            self.assertTrue(result["success"])
            self.assertEqual(tools["read_file"].invoke({"name": "note.txt"}), "hello")
            with self.assertRaises(ValueError):
                tools["write_file"].invoke({"name": "../escape.txt", "content": "no"})
            with self.assertRaises(FileExistsError):
                tools["write_file"].invoke({"name": "note.txt", "content": "no"})

    def test_file_limits_and_absolute_paths(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as d:
            root = Path(d) / "session"
            tools = {t.name: t for t in local_file_tools(root)}
            with self.assertRaises(ValueError):
                tools["write_file"].invoke({"name": str(root / "absolute.txt"), "content": "x"})
            with self.assertRaises(ValueError):
                tools["write_file"].invoke({"name": "large.txt", "content": "x" * 65537})
            tools["write_file"].invoke({"name": "limit.txt", "content": "x" * 65536})
            self.assertEqual(len(tools["read_file"].invoke({"name": "limit.txt"})), 65536)

    def test_symlink_escape(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as d:
            root = Path(d) / "session"
            outside = Path(d) / "outside"
            outside.mkdir()
            tools = {t.name: t for t in local_file_tools(root)}
            try:
                (root / "link").symlink_to(outside, target_is_directory=True)
            except OSError:
                self.skipTest("Symlink creation unavailable on this host")
            with self.assertRaises(ValueError):
                tools["write_file"].invoke({"name": "link/escape.txt", "content": "no"})
            self.assertFalse((outside / "escape.txt").exists())

    @unittest.skipUnless(os.name == "nt", "Windows junction test")
    def test_junction_escape(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as d:
            root = Path(d) / "session"
            outside = Path(d) / "outside"
            outside.mkdir()
            tools = {t.name: t for t in local_file_tools(root)}
            link = root / "link"
            subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(outside)],
                           check=True, capture_output=True)
            try:
                with self.assertRaises(ValueError):
                    tools["write_file"].invoke({"name": "link/escape.txt", "content": "no"})
                self.assertFalse((outside / "escape.txt").exists())
            finally:
                link.rmdir()

    def test_push_requires_explicit_permission(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as d:
            with patch.dict(os.environ, {"SERPER_API_KEY": "", "ENABLE_WIKIPEDIA": "false",
                "ENABLE_PUSHOVER": "true", "PUSHOVER_TOKEN": "fixture", "PUSHOVER_USER": "fixture"}):
                with patch("sidekick_tools.requests.post") as post:
                    tools = {t.name: t for t in other_tools(Path(d))}
                    with self.assertRaises(ValueError):
                        tools["send_push_notification"].invoke({"text": "fixture"})
                    post.assert_not_called()

    def test_optional_tools_disabled_without_keys(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as d:
            with patch.dict(os.environ, {"SERPER_API_KEY": "", "ENABLE_WIKIPEDIA": "false",
                                         "ENABLE_PUSHOVER": "false"}):
                self.assertEqual({t.name for t in other_tools(Path(d))},
                                 {"list_files", "read_file", "write_file"})


class UITests(unittest.TestCase):
    def test_build_ui(self):
        with patch.dict(os.environ, {"GRADIO_ANALYTICS_ENABLED": "False"}):
            from app import build_ui
            ui = build_ui()
            self.assertEqual(ui.title, "Sidekick AI")


if __name__ == "__main__":
    unittest.main()
