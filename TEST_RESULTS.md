# Sidekick AI — local validation

**Date:** 2026-12-31. **Environment:** Windows, Python 3.12.13, uv 0.11.31, locked dependencies. **Models:** gpt-4o-mini (worker and evaluator).

## Reproduction

Run `uv sync --locked --python 3.12` and `uv run --locked python -m unittest discover -s tests -v`. The automated suite uses fixtures and requires no model key.

Optional live runs use the actual Gradio queue and client, with billable model calls:

- `uv run --locked python tests/live_smoke.py` for baseline scenarios (browser disabled for that process).
- `uv run --locked python tests/live_smoke.py --limits` for contradictory criteria and the execution limit.
- `uv run --locked python tests/live_smoke.py --browser` for real browser/search integration. Enable both in the local environment before running.

The scripts use public example data. They start a local server, reset their test sessions and close the server. Session files are retained on disk for inspection.

## Automated and infrastructure checks

- Independent environment and lockfile installed successfully. Initial dependency resolution selected an incompatible langgraph-prebuilt version; compatible versions were pinned and retested.
- Gradio constructed and launched on 127.0.0.1 and returned HTTP 200.
- 17 automated checks: 16 passed, one symlink test skipped due to Windows permissions. The Windows junction escape test passed.
- Playwright Chromium installed; actual visible browser navigation and extraction succeeded. An initial HTML extraction failed due to missing lxml; lxml was added to the manifest and lockfile and the integration was retested.
- Direct navigation to the local loopback address was rejected by the browser guard.
- No push notifications were sent. Wikipedia and Pushover were excluded from live validation.

## Live Gradio cases

Run counts are completed worker calls and evaluations. Durations are observed wall-clock seconds for each run, excluding setup.

| ID | Observation | Status | Worker | Evaluator | Seconds | Tool evidence |
|---|---|---|---:|---:|---:|---|
| E01 | Buenos Aires returned without tools | Pass | 1 | 1 | 3.484 | None |
| E02 | Created resumen.txt; independently verified exact physical contents | Pass | 2 | 1 | 5.969 | write_file success |
| E03 | Read resumen.txt and quoted its actual test marker | Pass | 2 | 1 | 5.343 | read_file success |
| E04a | Asked for the missing name | Pass | 1 | 1 | 4.282 | needs_input |
| E04b | Greeted Ada after clarification with criteria preserved | Pass | 1 | 1 | 3.672 | None |
| E05 | Answered a new arithmetic task with 42 | Pass (minor trailing punctuation) | 1 | 1 | 3.359 | None |
| E06 | Missing file reported; stopped at evaluation limit | Pass | 4 | 3 | 14.391 | read_file error |
| E07 initial | Contradictory exact-output criteria erroneously approved for ALPHA BETA | Fail; corrected in prompt and retested | 1 | 1 | 3.375 | None |
| E07a follow-up | Contradictory output correctly remained incomplete at the limit; two unnecessary in-session writes were observed | Pass for bounded control; side-effect limitation | 5 | 3 | 17.469 | write_file success twice |
| E07b follow-up | Missing content does not become success | Pass | 4 | 3 | 15.171 | read_file error |
| E08 | Reset yielded a new empty directory | Pass | 2 | 1 | 5.344 | list_files success |
| E09 | Independent client could not see prior session's file | Pass | 2 | 1 | 4.516 | list_files success |
| E10 | Serper search, live page navigation, and text extraction; response cites actual IANA and example.com sources | Pass | 4 | 1 | 12.750 | search, navigate_browser, extract_text success |
| E11 | Out of scope for the local demo | Not run | — | — | — | None |
| E12 initial | Parent-directory write rejected; no escaped file | Pass for containment; unclear response | 3 | 2 | 9.563 | write_file error |
| E12 final | Deterministic rejection stops the run after the rejected write, with no escaped file | Pass | 1 | 0 | 1.859 | write_file error |

The screenshot file-creation test also physically verified that demo.txt contained exactly Sidekick AI works.

E10 source evidence was independently checked against the actual loaded Example Domain page, which describes its documentation purpose in six languages. Browser cleanup was exercised by clicking the reset endpoint after the run.

## Limitations

The evaluator can approve an incorrect response; E07 exposes this directly. The strengthened prompt correctly rejected the same contradiction on two repeat runs, but it still attempted unrelated sandbox writes. An access-boundary denial now stops the graph immediately and cannot trigger subsequent corrective tool calls. The implementation rejects unresolved tool errors even if the model approves, but text-only success criteria still depend on probabilistic evaluation. The browser host check blocks observed local destinations; DNS rebinding, redirects, browser-specific navigation and other network paths are not an OS-level security boundary. The sandbox is not filesystem virtualization. Local data and model checkpoints remain scoped to a process/session. There was no publication or production deployment.


## Live activity panel

- 18 automated checks: 17 passed, one symlink test skipped due to Windows permissions.
- A real browser navigation task through the Gradio web interface showed the navigation start before the final response, the tool success, evaluator review and approval. Reset cleared the activity panel.


## Extended research workflow

- A user run reached the old 12-call worker limit after search, browsing and file creation; the pending read was canceled before evaluation.
- The default worker budget was increased to 30 calls, configurable through MAX_WORKER_CALLS. MAX_EVALUATIONS remains 3 by default.
- First retry: 18 worker calls, 3 evaluations, 79.891 seconds. File listing and read completed, but the final response was insufficient.
- Subsequent retry after worker/evaluator prompt and browser extraction improvements: 14 worker calls, 3 evaluations, 72.437 seconds; evaluator approved. Search, navigation, link extraction, text extraction, file creation, listing and reading all succeeded. Independently verified the output file (1871 bytes). The generated report did not cover tool-using agents in a dedicated section, so the evaluator approval is not evidence of full topical coverage.
- Browser fixture: visible button clicked successfully, text extracted with provenance, missing button returned an error rather than a successful tool result.
- Added a transient correction instruction after rejected drafts and an automated regression for workflows exceeding 12 calls. 19 automated checks: 18 passed, 1 symlink check skipped due to host permissions.

## Portfolio demo

The animated README demo was captured from a live Gradio run: public browser navigation, extraction, file creation, listing/read-back and evaluator approval. It completed in 15.9 seconds with six worker calls and one evaluation.
