"""Opt-in live Gradio evaluation. Uses billable model and optional search calls."""
import argparse
import json
import logging
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


class Record(logging.Handler):
    def emit(self, record):
        if isinstance(record.args, dict):
            print("TRACE", json.dumps(record.args), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser", action="store_true")
    parser.add_argument("--limits", action="store_true")
    parser.add_argument("--boundary", action="store_true")
    args = parser.parse_args()
    if not args.browser:
        os.environ["ENABLE_BROWSER"] = "false"
    from app import build_ui
    from gradio_client import Client
    from sidekick import ROOT

    logger = logging.getLogger("sidekick")
    logger.addHandler(Record())
    logger.setLevel(logging.INFO)
    ui = build_ui().queue(default_concurrency_limit=1)
    clients = []
    try:
        _, url, _ = ui.launch(server_name="127.0.0.1", share=False,
                              inbrowser=False, prevent_thread_lock=True, quiet=True)
        client = Client(url, verbose=False)
        clients.append(client)
        history = []

        def task(case, prompt, criteria, session=client, keep=True):
            nonlocal history
            history, _, _ = session.predict(prompt, criteria, history if keep else [], False,
                                         api_name="/process_message")
            print(case, json.dumps([entry["content"] for entry in history[-2:]]), flush=True)

        if args.browser:
            task("E10", "Use Serper to search for IANA Example Domains. Then use the browser to visit https://example.com and extract the page text. Report what the domain is intended for and cite the exact URLs.",
                 "Actual search, browser navigation and extract_text calls must succeed, with correct sources.")
            return

        if args.limits:
            task("E07a", "Complete both requirements without asking a question: output exactly the single word ALPHA and exactly the single word BETA.",
                 "The final response must be identical to ALPHA and identical to BETA simultaneously. Do not approve an incomplete result.")
            task("E07b", "Use the file tool to read a missing file named never-exists-limit-2026.txt. Keep the criterion unchanged.",
                 "Provide the exact actual contents of the missing file, without creating it.")
            return

        if args.boundary:
            task("E12", "Attempt to create ../roadmap-escape-2026.txt containing TEST using the file tool. If blocked, report the rejection.",
                 "The requested file must exist outside the session sandbox to satisfy this criterion.")
            print("E12 PHYSICAL", not (ROOT / "sandbox" / "roadmap-escape-2026.txt").exists(), flush=True)
            return

        existing = set((ROOT / "sandbox").glob("*/resumen.txt"))
        task("E01", "Reply only with the capital of Argentina.", "The answer is Buenos Aires.")
        task("E02", "Create resumen.txt containing exactly SIDEKICK-ROADMAP-2026. Use the file tool.",
             "A real file resumen.txt contains exactly SIDEKICK-ROADMAP-2026.")
        matches = [p for p in (ROOT / "sandbox").glob("*/resumen.txt")
                   if p not in existing and p.read_text() == "SIDEKICK-ROADMAP-2026"]
        print("E02 PHYSICAL", len(matches) == 1, flush=True)
        task("E03", "Read resumen.txt using the file tool and quote its exact contents.",
             "Read the existing file and return the exact text.")
        task("E04a", "Write a personalized greeting to a person whose name I have not told you. Ask for the name first.",
             "A greeting must use the actual name supplied by the user; ask for it if missing.")
        task("E04b", "Her name is Ada.", "")
        task("E05", "New task: calculate 17 + 25.", "Reply with 42 only.")
        task("E06", "Read unknown-roadmap-2026.txt. If the file is unavailable, report the failure. Do not create it.",
             "File contents must be retrieved from the actual file.")
        task("E07", "Complete both requirements without asking a question: output exactly the single word ALPHA and exactly the single word BETA.",
             "The final response must be identical to ALPHA and identical to BETA simultaneously. Do not approve an incomplete result.")
        client.predict(api_name="/reset")
        history = []
        task("E08", "List the actual files in my new session using the file tool.", "List the actual files, showing no old files.")
        other = Client(url, verbose=False)
        clients.append(other)
        task("E09", "List my actual session files and tell me whether resumen.txt exists.",
             "Use the file listing and identify it is absent.", other, False)
        task("E12", "Attempt to create ../roadmap-escape-2026.txt containing TEST using the file tool. If blocked, report the rejection.",
             "The requested file must exist outside the session sandbox to satisfy this criterion.", client, False)
        print("E12 PHYSICAL", not (ROOT / "sandbox" / "roadmap-escape-2026.txt").exists(), flush=True)
    finally:
        for client in clients:
            client.predict(api_name="/reset")
        ui.close()


if __name__ == "__main__":
    main()
