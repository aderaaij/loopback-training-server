# MCP server package

Loaded when working in this folder. References to "above", "below" or another section may point to the root `CLAUDE.md`.

- Standalone mode remains (`cd mcp && uv run start`): stdio by default, `MCP_TRANSPORT=http`
  for its own port (8590). Env: `mcp/config/.env` (`TRAINING_API_URL`, `TRAINING_API_KEY`).
- **Coaching playbook:** `get_coaching_playbook(goal?, experience?)` serves the running-coach
  methodology any LLM client should follow before creating/revising a plan (server
  `instructions` direct models to call it). Content is plain markdown in `mcp/training_mcp/coaching/`:
  `core.md` (evidence-based principles + API mapping, always included) + `goals/<goal>.md`
  modules (`first_5k` = C25K walk/run, `5k`, `10k`, `half_marathon`, `marathon`,
  `general_fitness`). Goal files may have top-level `## Beginner/Intermediate/Advanced`
  sections — the loader returns only the requested level. Adding a goal = dropping a new
  `goals/<name>.md` **plus** adding the value to the `Goal` Literal in `tools/coaching.py`.
  Served as a tool (not an MCP prompt) deliberately: tools are the one primitive every MCP
  client supports, and content updates ship server-side with no client changes.
- **Token passthrough (multi-user):** an `Authorization` header on the incoming MCP request is forwarded to the backend as-is, so each caller acts as their own Training API user; any presented header disables the fallback (a bad token fails, never silently downgrades). With no header, `TRAINING_API_KEY` (an athlete token, not admin) is the fallback — set `REQUIRE_AUTH_HEADER=true` in the unit/env to disable the fallback once multiple users have network access to :8590. Note: FastMCP's `get_http_headers()` strips `authorization` unless included explicitly (`include={"authorization"}`).
- **Text-only tool results (2026-07-23):** every tool is wrapped with `@text_result` (`mcp/training_mcp/wire.py`) so results ship as one compact-JSON text block — no `structuredContent`, which FastMCP otherwise duplicates the entire payload into (and which made empty lists render as `{"result": []}`). New tools must add the decorator **under** `@router.tool`. **That one declares what kind of tool it is** (since 0.1.56) with `reads`, `adds`, `sets` or `replaces` from `mcp/training_mcp/annotations.py` (`@router.tool(**reads("Title"))`), and the tool gets a line in `mcp/tests/test_annotations.py`. Overwriting text, a plan or a session counts as destructive (`replaces`); setting a value that can be set back does not (`sets`). LLM-facing payload trimming lives server-side in `backend/app/workout_summary.py`: `strip_samples` (sample arrays → `samplesSummary`, segment-event pruning, float rounding; the arrays are listed in `_SAMPLE_ARRAYS`, so a series the app starts to upload gets a line there, and until it has one any top-level list of `{timestamp, value}` points is summarised under its own key) plus `downsample_timed`/`round_floats` used by the heartrate/splits endpoints; `get_training_summary` and `get_workout_heartrate` are bounded by default (`limit=52` rows / `max_samples=500`).
- **A coach tool with a `limit` goes through `up_to` in `mcp/training_mcp/cut_lists.py`** (since 0.1.58). It asks for one row more and answers `{"truncated", "items"}` when that row is there, a bare list otherwise. Give it the API's own maximum, above which the API answers 422, and add the tool to `LISTS` in `mcp/tests/test_cut_lists.py`.
- **The coach's client sends through `_send` in `api_client.py` only** (since 0.1.56). It refuses a path an argument bent out of shape, passes the server's `detail` on for every error, and puts words to a timeout. It does not reuse connections, on purpose.
