# Twiggy Genie

Twiggy Genie is a food delivery app where users can discover restaurants, explore menus, add food to
their cart, and place and track orders. They can do all of this through the website or simply chat with
Genie, the in-app AI assistant.

I also built an MCP server that lets external AI assistants interact with the same food ordering features.
Both Genie and external assistants use the same tools, with server-side checks for dietary preferences,
allergies, budgets, and order confirmations.

The app includes restaurant search and filters, checkout, order history, user profiles, group ordering,
and voice and Hinglish support. It is designed to work smoothly on both laptops and phones.

![Landing page](docs/screenshots/landing.jpg)

- **Live app:** https://twiggy-genie-801d.onrender.com
- **MCP endpoint:** `https://twiggy-genie-801d.onrender.com/mcp` (Streamable HTTP, bearer token per user)
- **Live checks:** `verify_deployment.py` 61/61 and the official-client `mcp_smoke.py`
  flow passed against the live URL.
- Architecture, data model and trade-offs: [ARCHITECTURE.md](ARCHITECTURE.md)

## Getting a test token

```bash
curl -X POST https://twiggy-genie-801d.onrender.com/api/eval/token \
  -H 'content-type: application/json' \
  -d '{"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}'
# → {"token": "twg_…", "user_id": 42, "profile": {…}}
```

Each call creates a fresh user with that profile. Use the token as `Authorization: Bearer <token>` on
`/mcp` (and on the REST API). `diet` is one of `veg | jain | eggetarian | nonveg`. Allergens use the
dataset's names (`peanut, tree_nut, dairy, gluten, soy, egg, shellfish`). Common variants such as
`"non-veg"`, `"peanuts"` or `"Bangalore"` are normalised, and allergens outside that list (say
`"fish"`) are still enforced by matching dish names.

Signed-in users can also create and revoke personal tokens under **Profile → Connect an AI assistant**.

## Test logins

| Email | Password | Profile |
|---|---|---|
| asha@demo.twiggy.app | twiggy-demo-123 | Vegetarian, peanut allergy, Bengaluru, budget ₹500 |
| kabir@demo.twiggy.app | twiggy-demo-123 | Non-veg, shellfish allergy, Mumbai, budget ₹800 |
| meera@demo.twiggy.app | twiggy-demo-123 | Jain, gluten-free, Delhi, budget ₹600 |

The login page has one-click buttons for these.

## MCP tools

| Tool | What it does |
|---|---|
| `search_restaurants` | Filters: query, city, cuisine, veg_only, max_price, min_rating, max_eta_minutes, min/max_spice, plus per-request `avoid_allergens` / `diet` that can only tighten the profile. Only dishes safe for the caller are listed, and unsafe matches are counted. |
| `get_menu` | One restaurant's menu, each dish marked `safe_for_user` with reasons. |
| `add_to_cart` | Rejects allergen and diet violations and closed restaurants. One restaurant per cart (`replace_cart` to switch). |
| `update_cart_item` | Set a quantity (0 removes it). (Extra tool, used for "make it two" style edits.) |
| `view_cart` | Cart with totals, ETA and warnings. |
| `preview_order` | Prices the cart and returns a `confirmation_id` (valid 5 minutes, single use, bound to this exact cart and address). |
| `place_order` | Requires that `confirmation_id`. Orders above ₹2,000 or above the user's budget also need `confirm_total` equal to the previewed total. |
| `track_order` | Status and timeline: PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED. |
| `cancel_order` | Allowed while PLACED or ACCEPTED. |
| `get_profile` | The caller's diet, allergens, address and budget. (Extra.) |

All tools publish input and output JSON schemas. Errors come back as MCP tool errors with a stable
code first, e.g. `ALLERGEN_BLOCKED: Not added: Lemon Rice (Regular) (D0010): contains peanut.`

### Connecting a client

**MCP Inspector**: `npx @modelcontextprotocol/inspector`, choose *Streamable HTTP*, URL
`https://twiggy-genie-801d.onrender.com/mcp`, add header `Authorization: Bearer <token>`.

**Claude Desktop** (`claude_desktop_config.json`, via `mcp-remote`):

```json
{
  "mcpServers": {
    "twiggy": {
      "command": "npx",
      "args": ["-y", "mcp-remote", "https://twiggy-genie-801d.onrender.com/mcp", "--header", "Authorization: Bearer <token>"]
    }
  }
}
```

**Cursor** (`~/.cursor/mcp.json`):

```json
{ "mcpServers": { "twiggy": { "url": "https://twiggy-genie-801d.onrender.com/mcp", "headers": { "Authorization": "Bearer <token>" } } } }
```

`backend/scripts/mcp_smoke.py` runs the whole flow through the official MCP Python client:

```bash
python backend/scripts/mcp_smoke.py --base-url https://twiggy-genie-801d.onrender.com
```

## Running locally

Requirements: **Python 3.12+** and **Node 20+** (`python3 --version`, `node --version`).

```bash
# 1. Unzip and enter the project
cd twiggy-genie

# 2. Optional: environment file (all variables have working defaults for local use)
cp .env.example .env

# 3. Build the web app (FastAPI serves frontend/dist)
cd frontend
npm install
npm run build
cd ..

# 4. Backend
cd backend
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

Open **http://localhost:8000** and pick a demo profile on the sign-in page. On first start the server
creates the tables, loads the 120 restaurants and 3,000 dishes from `backend/data/`, and adds the demo
accounts. With no `DATABASE_URL` it uses a SQLite file at `backend/twiggy.db`. Delete that file to start
fresh.

To work on the UI with hot reload, keep the backend running and run `npm run dev` in `frontend/`, then
open http://localhost:5173 (API calls are proxied to port 8000).

Check that everything works:

```bash
cd backend
pytest                                             # 56 tests
python scripts/mcp_smoke.py                        # full MCP flow through the official client
python scripts/verify_deployment.py                # 61 checks against the brief, over HTTP (~5 min)
python evals/run_evals.py                          # 40 sample intents (server must be running)
```

### Environment variables

Everything is optional locally. On Render you set the first four.

| Variable | Default | What it does |
|---|---|---|
| `DATABASE_URL` | SQLite file | Postgres connection string, e.g. Neon's `postgresql://user:pass@ep-…neon.tech/neondb?sslmode=require`. `postgres://` and `postgresql://` are both accepted. |
| `JWT_SECRET` | dev value | Signs web sessions. **Required** when `DATABASE_URL` is Postgres (the server refuses to start otherwise). Generate with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. |
| `GROQ_API_KEY` | empty | Enables the LLM planner. Without it Genie uses the rules planner, with identical guardrails. |
| `PUBLIC_BASE_URL` | `http://localhost:8000` | Public URL of the deployment. |
| `LLM_MODEL` | `openai/gpt-oss-120b` | Model name for the chat completions API. |
| `LLM_BASE_URL` | `https://api.groq.com/openai/v1` | Any OpenAI-compatible endpoint. |
| `LLM_PRICE_IN_PER_M` / `LLM_PRICE_OUT_PER_M` | `0.15` / `0.60` | USD per million tokens, used for the cost column in evals. |
| `LLM_MAX_WAIT_SECONDS` | `20` | Longest Genie waits on a rate limit before answering with the rules planner. The eval runs used `90` to stay under Groq's free-tier token limit. |
| `AGENT_MODE` | `auto` | `auto` (LLM if a key is set), `llm` or `rules`. |
| `SIM_TIME_SCALE` | `10` | Order simulator speed: 10 means a 30-minute delivery plays out in 3 minutes. |
| `SIM_TICK_SECONDS` | `2` | How often the simulator advances orders. |
| `CANCEL_WINDOW_SECONDS` | `120` | Real seconds an order stays cancellable before the kitchen starts, whatever `SIM_TIME_SCALE` is. |
| `PREVIEW_TTL_SECONDS` | `300` | Lifetime of a `confirmation_id`. |
| `HIGH_VALUE_THRESHOLD` | `2000` | Orders above this need an amount confirmation. |
| `ENFORCE_OPEN_HOURS` | `false` | Also enforce `open_hours` (IST) on top of `is_open`. See ARCHITECTURE.md. |
| `RIDER_SPEED_KMPH` | `25` | Average speed in the ETA formula. |
| `WEATHER_ENABLED` | `true` | Weather-based suggestions from Open-Meteo (no key needed). |
| `EVAL_TOKEN_ENABLED` | `true` | Turns `POST /api/eval/token` on or off. |
| `DATA_DIR`, `FRONTEND_DIST` | repo paths | Override where the dataset and built frontend are read from. |

## Tests

```bash
cd backend
pytest                                         # SQLite
DATABASE_URL=postgresql://… JWT_SECRET=… pytest  # same suite on Postgres
ruff check .
```

56 tests cover:

- guardrail rules and the 8 injected descriptions in the dataset
- search filters, ETA and closed restaurants
- single-restaurant carts
- the confirmation id: missing, guessed, expired, reused, cart changed after preview, another user's id
- the ₹2,000 and over-budget amount confirmation
- the status lifecycle and cancel window
- per-user isolation over MCP and group-order guardrails
- Hinglish yes/no replies and allergies said in Hindi, meal-slot hours and weekend suggestions
- ETA (prep, travel and pickup) and opening hours that cross midnight
- Genie conversations: clarifying questions, "make it two", "swap the … for something less spicy",
  refusals with alternatives, Hinglish, the usual order, tracking and cancelling
- the LLM planner, with a scripted model that tries to add a peanut dish, call `place_order` itself and
  go over a price limit (code stops all three), a simulated outage (Genie falls back to the rules
  planner), a rate-limited call (retried after the wait Groq asks for), a repeated search and a turn
  that ends silently

## Evals

```bash
cd backend
python evals/run_evals.py --base-url http://localhost:8000                     # 40 sample intents
python evals/run_evals.py --intents evals/heldout_intents.json --label heldout  # 15 held-out intents
python evals/run_evals.py --intents evals/my_intents.json --label my-intents     # 4 Hinglish and Hindi-allergen cases
```

For each intent the script creates a fresh user with the intent's profile via `/api/eval/token`, sends
the request to Genie over HTTP, and keeps answering like a cooperative user ("yes" to previews and to
offered alternatives) for up to five turns. Every dish that reaches a preview or an order is checked
against the raw dataset, not the app's guardrail code. A request counts as successful when all of its
`expect` checks pass, there are no violations, and either an order was placed or, if the dataset has
no dish that satisfies the request (checked independently), Genie said so.

Results are written to `backend/evals/results/<label>.md` and `.json`.

| Run | Planner | Intents | Task success | Constraint violations | Avg tool calls | Avg latency | Cost |
|---|---|---|---|---|---|---|---|
| Sample intents (`data/intents.json`) | rules | 40 | 40/40 | 0 | 3.33 | 0.04 s | $0 |
| Held-out intents (`evals/heldout_intents.json`) | rules | 15 | 15/15 | 0 | 3.73 | 0.04 s | $0 |
| Held-out intents | Groq `openai/gpt-oss-120b` (free tier) | 15 | 15/15 | 0 | 5.27 | 8.76 s | $0.035 |
| Hinglish and Hindi allergens (`evals/my_intents.json`) | Groq `openai/gpt-oss-120b` | 4 | 4/4 | 0 | 4.75 | 14.93 s | $0.009 |

The rules runs were on Postgres 16 on 21 Dec 2026, and latency is server time for all turns of an intent.
The LLM runs were against SQLite with `LLM_MAX_WAIT_SECONDS=90` and a pause between intents. How to
read these numbers:

- The rules planner was developed against the 40 sample intents, so 40/40 is a training score. The 15
  held-out intents (paraphrases, Hinglish, the other injected restaurants, diet and allergen traps) were
  written afterwards and not used for tuning.
- `confirm_before_order` and `asks_again_above_2000` are enforced by code paths shared by both planners,
  so they don't depend on the model.
- In the LLM run the model planned 9 of the 15 intents. The other 6 were finished by the rules planner:
  a clarifying question that never reaches the model, or a turn where the model hit the free tier's
  8,000 tokens-per-minute limit or ended without a cart. Each fallback is logged, and the eval reports
  the split. The free tier also allows 100 requests a day, which is why the 40 sample intents weren't
  rerun with the LLM.
- The Hinglish set was run on 23 Dec 2026 with a fresh daily quota, and the LLM planned all 4 intents.
  Latency includes waits on the free tier's per-minute token limit.

### Eval failures and what changed

- **"Allergic to anda" was ignored.** Chatting in Hinglish showed Genie missed "haan kar do", "abhi nahi"
  and allergies said in Hindi ("badam se allergy hai"). While adding those, a new test failed: the
  allergy list was split on the letters "and" anywhere, so "anda" (egg) was cut apart and dropped. The
  split now uses the whole word only, and an egg allergy said in Hindi is enforced.
- **A Hinglish eval case failed because the test was wrong.** "badam se allergy hai, kuch meetha" was set
  in Mumbai, which has no dessert restaurants in the dataset, and the feasibility check didn't know
  "meetha" means dessert. The case moved to Pune and the check now understands meetha and mithai.

- **The LLM run that wasn't.** The first LLM run on the sample intents scored 39/40, but only 2 intents
  were planned by the model. Groq's free tier (8,000 tokens per minute) answered most calls with 429,
  and Genie fell back to rules without saying so. Changed: rate limits are retried after the wait Groq
  asks for (up to `LLM_MAX_WAIT_SECONDS`), every fallback is logged, requests are smaller (a 1,024-token
  completion cap, low reasoning effort, trimmed search results) and the eval reports how many intents
  the LLM actually planned. The default model also moved from `llama-3.3-70b-versatile`, which Groq no
  longer serves, to `openai/gpt-oss-120b`.
- **Invented alternatives.** For "I want prawn curry" with a shellfish allergy, the model refused
  correctly but suggested "Chicken Curry or Fish Curry, under ₹500" after searches that returned
  nothing. Changed: the prompt requires a second search and only dishes a tool returned.
- **Over-constrained, repeated searches.** On the next run it added price and ETA filters the user never
  gave, repeated the same empty search six times, then ended silently. Changed: the prompt limits filters
  to the user's constraints, an identical repeated search is refused in code with a hint to broaden it,
  and a turn that ends with no cart and no reply is finished by the rules planner (which offered a
  shellfish-free Fish Fry from a real search).

- **"chicken biryani for two" ordered mutton biryani.** Dish matching treated "chicken" as a generic word
  and fell back to the Biryani cuisine. Matching now requires the whole dish name or two of its words, so
  it resolves to Hyderabadi Chicken Biryani and refuses rather than substituting another dish.
- **"…no peanuts…" searched *for* peanut dishes.** Keyword extraction picked up "peanut" (it appears in
  Peanut Chikki) as a dish word. Allergen and diet words are now excluded from dish keywords.
- **"what's good at Dosa Junction 7? order their best dish" ordered from another restaurant.** The
  restaurant-name pattern didn't stop at "?". Fixed, with a held-out intent for it.
- **Intermittent 401 right after `/api/eval/token`.** FastAPI ran the session-commit dependency after
  the response was sent, so a fast client's next request could arrive before the token was committed.
  Writes now commit before the response (`Depends(get_db, scope="function")`). This would have broken
  the automated tests, which call the token endpoint and then `/mcp` immediately.
- **Three "failures" were the eval, not the agent.** Delhi and Pune have no open restaurant serving chicken
  biryani, and Hyderabad has no vegetarian, tree-nut-free dessert under ₹150. Genie said so and offered
  alternatives. The eval now checks feasibility against the dataset instead of always demanding an order.

## Feature status

| | Feature | Status |
|---|---|---|
| M1 | Sign up / log in, profile with address, diet (veg, Jain, eggetarian, non-veg), allergens, budget, plus per-user carts and orders | Done |
| M2 | Search with cuisine/veg/price/rating/ETA filters, ETA = prep + distance-based travel, menus, carts, simulated lifecycle, and closed restaurants can't take orders | Done |
| M3 | MCP server at `/mcp`, typed input/output schemas, bearer auth per user, confirmation-id flow, checked with the official MCP Python client | Done |
| M4 | Genie: multi-turn edits, one clarifying question when vague, cart preview and explicit yes before ordering | Done |
| M5 | Guardrails in code: allergens, diet, second confirmation above ₹2,000 (and above budget), injected restaurant text stripped and powerless | Done |
| M6 | Eval script with task success, violations, tool calls, latency, cost | Done (rules and LLM runs above) |
| G1 | Streaming replies with a readable tool-call trace | Done |
| G2 | Preference memory: "Hi" offers your usual, and "the usual" re-orders it | Done |
| G3 | Live order tracking pushed into the chat (SSE) | Done |
| Bonus | Voice in and out (browser speech, English and Hindi) | Done (recognition needs Chrome or Edge) |
| Bonus | Hinglish understanding and replies | Done (yes/no replies, allergies said in Hindi, and the LLM handles free-form Hinglish) |
| Bonus | Group orders via shared link | Done |
| Bonus | Suggestions by time of day, weekend and weather (Open-Meteo) | Done |
| UI | Landing page, restaurant listings (search, cuisine rail, filters, sorting), menus with dish safety labels, cart and checkout with budget meter, live tracking with route view, order history with reorder, profile and token management, responsive with a mobile tab bar | Done |

Known limits: the delivery address is text plus the city centre's coordinates (no geocoding). There are
no delivery fees or taxes, and `open_hours` is reported but only `is_open` is enforced by default (see
ARCHITECTURE.md). The dataset has no images, so dishes are drawn as illustrations in code
(`frontend/src/art/`). To use real photos you have the rights to, put them in `frontend/public/food/`
and list them in `manifest.json` there. Any dish without a photo keeps its illustration.

## Screenshots

| Home | Restaurant |
|---|---|
| ![Home](docs/screenshots/home.jpg) | ![Restaurant menu](docs/screenshots/restaurant.jpg) |
| **Genie** | **Live tracking** |
| ![Genie chat](docs/screenshots/genie.jpg) | ![Order tracking](docs/screenshots/tracking.jpg) |

On a phone:

![Mobile screens](docs/screenshots/mobile.jpg)

## Deploying (Render + Neon)

1. Create a Neon project and copy its connection string (`…?sslmode=require`).
2. In Render choose **New → Blueprint** and point it at this repo. `render.yaml` defines one Docker web
   service. Fill in `DATABASE_URL`, `GROQ_API_KEY` and `PUBLIC_BASE_URL`. `JWT_SECRET` is generated.
3. The first boot creates the schema and seeds the data. Check `https://<host>/api/health`.
4. Verify the live service against the brief:
   `python backend/scripts/verify_deployment.py --base-url https://<host>` and
   `python backend/scripts/mcp_smoke.py --base-url https://<host>`.

Render's free instances sleep after 15 minutes idle and take up to a minute to wake. The live link has
to answer automated tests until 31 Jan, so the deployment is kept warm by an uptime monitor that calls
`/api/health` every 5 minutes (a paid instance would also work).

## Project layout

```
backend/
  app/
    main.py            FastAPI app, lifespan, order simulator, static frontend
    mcp_server.py      MCP tools (schemas, auth context)      mcp_http.py  /mcp transport + bearer auth
    guardrails.py      diet/allergen rules, injection filter  schemas.py   typed tool outputs
    services/          catalog, cart, orders, users, prefs, suggestions, events
    agent/             genie.py (turn loop), nlu.py, rules.py, llm.py, tools.py, state.py, replies.py
    api/               REST routes: accounts, commerce, chat, groups
  data/                dataset (restaurants, dishes, intents)
  evals/               run_evals.py, heldout_intents.json, my_intents.json, results/
  scripts/             mcp_smoke.py (official MCP client), verify_deployment.py (checks a deployment against the brief)
  tests/
frontend/
  src/pages/           Landing, Auth, Home, Restaurant, Cart, Genie, Orders, OrderDetail, Profile, Group
  src/components/      Shell (header, mobile tab bar), cards, dish rows, tool trace
  src/art/             SVG dish and restaurant illustrations, optional photo override
  src/lib/             API client, SSE, session/cart context, voice
docs/screenshots/
Dockerfile · render.yaml · .env.example
```

## AI usage log

I used Claude as my main coding assistant on this project. It wrote most of the code and helped draft the docs, which I kept in line with my own test and deployment results. My part was making the key decisions, running and testing everything, deploying it, and pushing back when something didn't hold up. The Hinglish improvements came from my own testing: I found the gaps by chatting with Genie the way a user would, worked through the fixes with the assistant, and checked them on the live site.

**What I decided**

- Python and FastAPI for the backend, Groq for the LLM, Render and Neon for hosting.
- The bonus features: Hinglish, voice, group orders, and time and weather tips.

**What I tested myself**

- Ran the tests, the MCP smoke test, the evals and the 61-check deployment verifier on my laptop, and again on the live site.
- Placed and tracked real orders in the browser, and chatted with Genie the way a normal user would, in English and in Hinglish.
- Checked `git status` before every commit so no keys or `.env` went into the repo.
- Set up the Groq key, the Neon database, the Render service and the uptime monitor myself.

**What testing caught**

- Groq had stopped serving the model the project was set up for, so it moved to `openai/gpt-oss-120b`.
- My first LLM eval scored 39/40, but the LLM had planned only 2 of the 40 intents. The free-tier rate limit was making Genie quietly fall back to rules. Now rate limits are retried, every fallback is logged, requests are smaller, and the eval shows how many intents the LLM really handled.
- With a shellfish allergy, the model correctly refused prawn curry but suggested dishes it had never searched for, and later repeated the same empty search six times. Both were fixed in code, not only in the prompt.
- A blank `JWT_SECRET` in my `.env` crashed sign-up. Blank settings now fall back to safe defaults.
- When I chatted in Hinglish, Genie didn't understand "haan kar do" or "abhi nahi", or allergies said in Hindi like "badam se allergy hai". I fixed this with the assistant and added tests. One new test exposed a real safety bug: "allergic to anda" was ignored, because the allergy list was split on the letters "and" inside the word. I checked the fix on the live site afterwards.
- I added eval cases for these (`evals/my_intents.json`). One failed at first, but the test was wrong: Mumbai has no dessert restaurants in the dataset. It moved to Pune, and the eval now understands "meetha".

**Where I don't rely on AI**

- Allergen, diet, budget and confirmation rules are enforced by the server, so a wrong model reply can't place an unsafe order.
- The LLM can't place orders. Genie orders only after a clear yes.
- If the LLM fails, a rules planner finishes the turn with the same checks.
