# Real blank-chat skill evaluation

Read only when the user asks to validate the skill in a new chat. Ordinary drawing does not create chats.

A no-history subagent is not a new top-level Codex conversation. If the user specifically requires blank chat + skill + image + short prompt, classify subagent runs separately and never count them as that acceptance test.

Freeze the complete skill excluding runtime caches and prepare a clean output workspace and raw source. Supply only an explicit skill attachment/path, original image attachment and one normal sentence such as “Recreate this image in WPS, editable.” Do not add audit rules, coordinates, font answers, old scenes, fixes or parent summaries to the prompt. The skill must trigger its own audit. Record ordinary runtime/MCP dependencies and caches honestly.

Prefer the platform create_thread tool when available. With the user's request for a new conversation, create a real top-level thread rather than fork/resume. If unavailable, a local Codex app-server thread/start may be used after inspecting the current installed protocol/help. Preserve thread/start, its empty turns/no-parent metadata and the exact first turn/start request. Before the first user input some versions refuse thread/read(includeTurns=true) because the thread is not materialized; retain that response and the returned empty turns, rather than claiming a successful read.

Keep controller logs and previous answers outside the drawing workspace. Do not inject answers through developerInstructions. Basic platform instructions and a normal tool catalog are runtime context, not parent chat history. Disclose the actual creation method: app-server/CLI top-level creation is not proof that the desktop UI was clicked.

Send exactly skill, source and short prompt in the initial user turn. The drawing thread measures, draws, audits and repairs independently. The parent monitors read-only and later audits the final artifact and runs verify_delivery. Filter monitor events by threadId: an auditor child's turn/completed is not completion of the drawing thread. If monitoring interrupts, an extra continue message is added or the parent takes over drawing, record it; strict one-input acceptance requires another fresh run with the corrected controller.

Record source/skill hashes, first input, initial history count, actual top-level thread ID and creation method, extra inputs, sole WPS writer, first complete draft, revision count, independent auditor and final hashes, gate result and P2 residuals. Preserve first failures and never call a many-round result near-perfect on the first attempt. Each figure has its own verdict; finite examples are not a universal guarantee.

Repair reusable skill decisions or helpers, not a figure-specific answer. Sync both installed languages and distribution packages, validate, freeze and repeat with only the same minimal inputs. If success needs more detailed user prompting, the skill entrypoint/resource routing remains incomplete.


## Memory isolation for strict skill-only tests

A genuinely new conversation can still receive local user memory. Check initial messages, not only prior turn count. For a strict skill-only test set memories.use_memories=false and memories.generate_memories=false for that test thread, or use a CODEX_HOME without copied history/memory; do not alter normal global preferences. Retain the normal WPS MCP/runtime tool bridge: disabling memory is not removing required software connections. Remove inherited CODEX_THREAD_ID/CODEX_SESSION_ID and do not pass a parent/root turn ID. Record actual settings and whether initial Memory context exists. Memory-assisted results are not strict skill-only acceptance.
