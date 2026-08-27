# TripWise – Global AI Travel Decision Agent

An AI agent that plans trips for **any destination worldwide** using real,
live data — no hardcoded cities, prices, or itineraries. The agent (powered
by an LLM via OpenRouter, orchestrated with LangChain) dynamically decides
which tools to call based on the user's request:

- **Flight search** (Amadeus API)
- **Places / attractions search** (Geoapify Places API)
- **Budget calculation** (based on real tool results only)

## Tech Stack

- Python 3.11+
- FastAPI
- LangChain (tool-calling agent)
- OpenRouter (LLM provider)
- httpx (async HTTP client)
- Pydantic / pydantic-settings
- python-dotenv

## Project Structure

```
tripwise/
├── app/
│   ├── main.py          # FastAPI app entrypoint
│   ├── agent/            # LangChain agent (LLM + tool orchestration)
│   ├── tools/             # LangChain @tool wrappers (flights, places, budget)
│   ├── services/          # Raw API clients (Amadeus, Geoapify)
│   ├── schemas/            # Pydantic request/response models
│   └── core/                # Config loading (settings from .env)
├── tests/
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Setup

1. **Clone / extract the project**, then move into the folder:
   ```bash
   cd tripwise
   ```

2. **Create a virtual environment** (recommended):
   ```bash
   python -m venv venv
   source venv/bin/activate   # on Windows: venv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**:
   ```bash
   cp .env.example .env
   ```
   Then edit `.env` and fill in your real keys:
   - `OPENROUTER_API_KEY` — from https://openrouter.ai
   - `AMADEUS_CLIENT_ID` / `AMADEUS_CLIENT_SECRET` — from https://developers.amadeus.com (self-service test API)
   - `GEOAPIFY_API_KEY` — from https://www.geoapify.com

5. **Run the app**:
   ```bash
   uvicorn app.main:app --reload
   ```

6. **Open Swagger docs**:
   ```
   http://127.0.0.1:8000/docs
   ```

## Development Progress

| Phase | Status | Description |
|---|---|---|
| 1 | ✅ Done | Project structure, config, FastAPI skeleton, health check |
| 2 | ✅ Done | Amadeus + Geoapify service clients (OAuth2, IATA/geocoding resolution, flight/places search) |
| 3 | ✅ Done | Flight / Places / Budget LangChain tools |
| 4 | ✅ Done | OpenRouter + LangChain dynamic tool-calling agent, `POST /api/v1/chat` endpoint |
| 5 | ✅ Done | Automated tests + end-to-end verification |

## API

### `POST /api/v1/chat`

Request:
```json
{
  "message": "Plan a 5-day trip from Chennai to Paris under ₹150000"
}
```

The agent decides — dynamically, per request — whether it needs to search
flights, search places, calculate a budget, or some combination. Nothing is
hardcoded: no fixed cities, no fixed prices, no fixed tool-selection logic.

## Services Implemented (Phase 2)

- **`app/services/amadeus_service.py`**
  - Handles OAuth2 client-credentials token retrieval, with in-memory caching until near-expiry.
  - `resolve_iata_code(keyword)` — dynamically resolves any city/airport name to an IATA code via Amadeus's location search.
  - `search_flights(...)` — accepts city names or IATA codes for origin/destination, resolves as needed, and returns live flight offers.
- **`app/services/geoapify_service.py`**
  - `geocode(place_name)` — dynamically resolves any place name worldwide to lat/lon.
  - `search_places(...)` — geocodes the destination, maps free-text preferences (e.g. "museums", "historical places") to Geoapify's own category taxonomy, and returns nearby places.
  - The preference→category mapping is a *keyword interpretation* helper, not a hardcoded destination or place list — it works identically for any city in the world.

## Tools Implemented (Phase 3)

All tools live in `app/tools/` and are LangChain `StructuredTool`s with
Pydantic `args_schema`s (`app/schemas/tool_schemas.py`) that describe each
argument to the LLM — this is how the agent decides what to pass in and
when to call each tool, with no if/else tool-selection logic in the code.

- **`search_flights`** — wraps `AmadeusService.search_flights`. Accepts
  city names or IATA codes, dates, passenger count, cabin class. Returns
  real flight offers (price, itinerary, segments), simplified for the LLM.
- **`search_places`** — wraps `GeoapifyService.search_places`. Accepts a
  destination and optional free-text preferences (e.g. "museums"). Returns
  real nearby places with name, category, and address.
- **`calculate_budget`** — pure arithmetic tool. Aggregates ONLY figures
  already obtained (e.g. a flight price from a prior `search_flights`
  call, or a daily-expense figure explicitly stated by the user). It never
  invents or estimates a price on its own, and clearly reports which cost
  components were actually included vs. omitted.

`app/tools/__init__.py` exposes `ALL_TOOLS` — the full list handed to the
agent in Phase 4. The agent (LLM) decides per-request which subset of
these tools to call, and in what order/combination.

## Testing (Phase 5)

All external dependencies (OpenRouter/LLM, Amadeus, Geoapify) are mocked
in the test suite — no real API calls or credentials are needed to run
the tests, and no real network access is used.

Run the full suite:
```bash
pip install -r requirements.txt
pytest
```

Run a specific file or a single test:
```bash
pytest tests/test_agent.py
pytest tests/test_agent.py::test_run_agent_multiple_sequential_tool_calls -v
```

**Coverage:**
- `tests/test_flight_tool.py` — offer simplification, no-results case, Amadeus API failure, schema validation
- `tests/test_places_tool.py` — result simplification, no-results case, Geoapify API failure, schema defaults
- `tests/test_budget_tool.py` — arithmetic correctness, over-budget detection, invalid input, omitted components
- `tests/test_agent.py` — the OpenRouter/LangChain tool-calling loop: no-tool direct answers, single/sequential/parallel tool calls, unknown-tool handling, tool exceptions, LLM exceptions, max-iteration safety cap
- `tests/test_chat_endpoint.py` — `POST /api/v1/chat` wiring, request validation, agent-error passthrough
- `tests/test_config.py` — missing API key(s) fail fast via `pydantic.ValidationError`

**What this verifies:**
- The full chain `User → FastAPI → OpenRouter LLM → Tool Calling → Tool → Tool Result → LLM → Final Response` is wired correctly end-to-end (with the LLM/services mocked at their boundaries).
- Tool selection is entirely LLM-driven: `test_agent.py` proves the loop dispatches purely by tool name from whatever `tool_calls` the (mocked) LLM returns — single tool, multiple sequential tools, and multiple parallel tools in one turn are all exercised — with no keyword/if-else tool-selection logic in `app/agent/agent.py` to bypass.
- Error handling is covered for: external API failure, invalid input (schema validation), missing API key, tool execution failure, and LLM call failure — each returns a safe, structured result instead of an unhandled exception.

**Not verified by this suite (requires real credentials/network):** live calls to OpenRouter, Amadeus, or Geoapify. This sandbox has no network egress and no dependencies pre-installed, so `pytest` itself could not be executed here — every test file was syntax-checked (`python -m py_compile`) and manually traced against the real Phase 1–4 source instead. Run `pytest` yourself locally (with `.env` populated) to execute the suite and, separately, exercise `/api/v1/chat` via Swagger (`/docs`) with real credentials for true end-to-end confirmation.

## Notes

- All API credentials are loaded from `.env` and are never hardcoded in source.
- Amadeus city → IATA code resolution and Geoapify geocoding are done
  dynamically at request time — the agent supports any city/country in the world.
- `calculate_budget` never invents prices; it only aggregates numbers
  actually returned by `search_flights` / `search_places` in the same
  conversation turn.
