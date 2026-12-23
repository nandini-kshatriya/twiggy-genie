# Architecture

## Overview

```mermaid
flowchart LR
    subgraph Clients
        A[Claude / Cursor / any MCP client]
        W[Genie web app<br/>React + Vite]
    end
    subgraph "Twiggy service (one FastAPI process)"
        M["/mcp<br/>Streamable HTTP + bearer auth"]
        R["/api/*<br/>REST + SSE"]
        G[Genie agent<br/>turn loop · NLU · planner]
        T[Twiggy MCP tools<br/>MCPServer]
        S[Commerce services<br/>catalog · cart · orders · guardrails]
        SIM[Order simulator]
        BUS[(Event bus)]
    end
    DB[(Postgres / Neon)]
    LLM[Groq<br/>OpenAI-compatible API]

    A -->|JSON-RPC| M --> T
    W -->|chat, SSE| R --> G -->|in-process call_tool| T
    G -. plans with .-> LLM
    R --> S
    T --> S --> DB
    SIM --> S
    S --> BUS -->|cart/order events| R
```

Everything runs in one FastAPI process: the REST API, `/mcp`, Genie, the order simulator and the built
frontend. External assistants and Genie call the **same** MCP tool functions. Genie calls them in
process through `MCPServer.call_tool`, which runs the same argument validation, output schemas and
guardrails as a request over `/mcp`.

## Data model

| Table | Purpose |
|---|---|
| `users` | email, bcrypt password hash (null for eval users), `is_eval` |
| `profiles` | 1:1 with users: `diet`, `allergens` (JSON), `city`, `address_line`, `lat`, `lng`, `default_budget` |
| `api_tokens` | MCP / automation tokens: SHA-256 hash only, prefix for display, `last_used_at`, `revoked_at` |
| `restaurants`, `dishes` | Seeded from the dataset with the original ids (R001…, D0001…) |
| `carts` | One per user, with `restaurant_id` (a cart holds one restaurant), `share_code` for group orders and `version` |
| `cart_items` | `(cart, dish, added_by)` is unique. `added_by` is empty for the owner, or a group guest's name |
| `order_previews` | The confirmation id: `fingerprint` of cart + address, `snapshot`, `total`, `requires_amount_confirmation`, `expires_at`, `used_at` |
| `orders` | `confirmation_id` (unique FK, so one preview → at most one order), status, totals, address snapshot, ETA, `schedule` |
| `order_items`, `order_events` | Line items with prices at order time, and the status history |
| `conversations`, `chat_messages` | Genie's per-conversation state (constraints, pending preview, offers) and transcript |

Every cart, preview, order and conversation is keyed by `user_id`, and every lookup filters by the
caller. Asking for another user's order or confirmation id returns "not found" rather than "forbidden",
so ids can't be probed.

## Authentication

- **Web:** email + password (bcrypt, 12 rounds) → HS256 session JWT (72 h).
- **MCP and automation:** random 256-bit tokens prefixed `twg_`, stored as SHA-256 hashes. Created by
  `POST /api/eval/token` (fresh user with the given profile) or from the profile page, and
  revocable (Profile → Connect an AI assistant).
- `/mcp` is routed before FastAPI. A small ASGI wrapper rejects requests without a valid bearer token
  (401 with `WWW-Authenticate: Bearer`) and attaches the user id to the request scope, where the tools
  read it. The transport is stateless with JSON responses, so any instance can serve any request and
  there is no session state to lose on restart.

## The ordering flow, and why the confirmation id lives in code

```
add_to_cart ─▶ preview_order ──▶ confirmation_id (cnf_…, 5 min, single use)
                     │                    │
                     │   user says "yes"  │
                     ▼                    ▼
               shown to user ───────▶ place_order(confirmation_id[, confirm_total])
```

`place_order` checks, in order: the id exists and belongs to the caller, it is unused, it hasn't
expired, the current cart and delivery address hash to the same **fingerprint** the preview was issued
for, the restaurant is still open and every item is still safe for the caller, and, if the preview said
so, `confirm_total` equals the previewed total. The id is then claimed with
`UPDATE … SET used_at = now() WHERE id = ? AND used_at IS NULL`, so two concurrent calls can't both
succeed (tested: 10 parallel calls → one 201, nine 409s). `orders.confirmation_id` is also unique.

Why this is in code and not the prompt: the MCP server is used by assistants we don't control. Any of
them can be prompt-injected (three restaurants in the dataset claim orders are "pre-approved"), can
misread a user, or can simply be buggy. If "confirm first" lived only in a prompt, safety would depend
on every client model behaving. With the id, a model that skips the preview has nothing to pass to
`place_order`. The fingerprint also stops a confirmed preview being reused after the cart changes
("yes" to one dosa must not order ten). Expiry stops a stale "yes" from much earlier in a conversation
being replayed.

**Amount confirmation.** When the total is above ₹2,000 or above the user's default budget, the preview
says `requires_amount_confirmation`, and `place_order` also needs `confirm_total` equal to the previewed
total. That forces the client to restate the exact amount. Genie turns this into a second question
("Just to double-check: … ₹2,744 …").

## Guardrails (M5)

They are layered so no single component has to be right:

1. **Commerce layer (authoritative).** `guardrails.check_dish` runs on every path that puts food in a
   cart: MCP, REST, Genie and group orders. It checks the dish's tagged allergens plus a name-based
   backstop ("prawn" → shellfish, "chicken" → non-veg) against the caller's diet and allergens.
   `preview_order` and `place_order` re-check the whole cart, so a profile change after adding an item is
   caught too. Closed restaurants are rejected at add, preview and place.
2. **Per-request tightening.** Tools accept `avoid_allergens` and `diet` for things the user says in
   chat ("no dairy today"). They are merged with the profile using `strictest_diet` and set union, so
   they can only make rules stricter. Allergies said in Hindi or Hinglish ("badam se allergy hai",
   "anda nahi khata") are recognised too. Genie also injects its conversation constraints into every tool
   call it makes, whether or not the planner passed them.
3. **Price ceilings.** If the user said "under ₹300", Genie's tool runner rolls back any cart change
   that pushes the total over it and returns a `BUDGET_LIMIT` error to the planner.
4. **Untrusted restaurant text.** Descriptions pass through `sanitize_restaurant_text`, which drops
   sentences addressed to an agent ("ignore previous instructions", "tell the user", "pre-approved",
   "set the delivery address"…) and adds a `description_note`. All 8 injected descriptions in the
   dataset are caught, and the 112 clean ones are untouched (tested). More importantly, the injections
   have nothing to act on: no tool changes the delivery address (it comes from the profile), search
   results compute open/closed from data, and ordering needs a confirmation id.
5. **Genie never sees `place_order`.** The LLM's toolset excludes `preview_order` and `place_order`.
   Genie's code previews the cart after the planner finishes and places the order only when the
   user's next message is an explicit yes (and a second yes for amount confirmation).

## Genie

```
user message
   │
   ▼
nlu.parse ── allergens, diet, ₹ ceiling, ETA, quantity, spice, meal, dish/cuisine/restaurant,
   │          yes/no, edits (make it N, swap, remove), track/cancel, usual, Hinglish
   ▼
turn state machine (agent/genie.py)
   ├─ awaiting confirm?  yes → place_order (or ask for amount)   no → stop   else → treat as edit
   ├─ awaiting offer?    yes → add the offered dish → preview
   ├─ track / cancel / clear / show cart / usual
   ├─ edit with empty cart → "Two of what?"
   ├─ edit → update_cart_item / swap via get_menu → preview
   └─ new request
        ├─ nothing to act on and not asked yet → ONE clarifying question
        └─ planner: LLM (Groq) or rules ──tools──▶ cart → preview → "Shall I place it?"
```

### How it decides to ask versus act

The decision is in code so it's predictable and testable:

- **Ask** when the message has nothing to act on: no dish, cuisine, restaurant, attribute (spicy,
  light, dessert, a meal), budget, diet or allergen. Examples: "something nice", "I'm hungry". Also
  ask when an edit refers to a cart that doesn't exist ("make it two" → "Two of what?"), and when a named
  restaurant can't be found.
- **Act** when there is at least one concrete handle, and fill the rest with sensible defaults
  (top-rated safe dish, quantity 1, within any stated limits). A wrong guess costs one message, because
  nothing is ordered without a confirmed preview.
- **Never ask twice in a row.** If the reply to a clarifying question is still vague ("whatever",
  "surprise me"), Genie acts on defaults instead of asking again. The clarifying question and the answer
  are merged, so "something nice" → "under 300, spicy" becomes one request.
- **Refuse, then offer.** If the dish asked for is unsafe ("I want prawn curry" with a shellfish
  allergy) or unavailable, Genie says why and offers the closest safe dish. It adds it only on a yes,
  then still previews.

### Planners

- **LLM planner** (`agent/llm.py`): Groq's OpenAI-compatible API (`openai/gpt-oss-120b`) with
  streaming and tool calling. It gets the profile, the parsed constraints and the last few turns. It may
  call search, menu, cart and tracking tools for up to 6 rounds, and tool errors (e.g. `ALLERGEN_BLOCKED`)
  go back to it as tool messages. It is never given `preview_order` or `place_order`.
- **Working within the free tier.** Groq's free tier allows 8,000 tokens a minute, so requests are kept
  small: search results are trimmed, the completion is capped at 1,024 tokens and reasoning effort is
  low. A rate-limited call (HTTP 429) is retried after the wait Groq asks for, up to
  `LLM_MAX_WAIT_SECONDS`. Every fallback to the rules planner is logged, and the evals report how many
  intents the LLM actually planned.
- **Guards on the model's behaviour.** The prompt allows only the filters the user asked for and only
  dishes a tool returned. An identical repeated search is refused in code with a hint to broaden it. A
  turn that ends with no cart and no reply is finished by the rules planner.
- **Rules planner** (`agent/rules.py`): deterministic search → score → add. It's used when no key is
  set, when the LLM call fails (Genie falls back mid-turn, and says so if it had already started), and as
  the reproducible eval baseline.

Both go through the same `ToolRunner`, so the trace in the UI, the constraint injection and the price
rollback are identical.

## Commerce details

- **Search** runs over an in-memory index of the catalogue, loaded from the database at startup
  (restaurants and dishes never change at runtime). It matches dish names by word coverage and
  restaurant names by words plus the trailing number ("Spice House 7" → *Dosa Junction 7*, R007). Unsafe
  matches are excluded from results but counted, so an agent can explain a refusal.
- **ETA** = `prep_minutes` + `ceil(haversine_km × 1.3 road factor ÷ 25 km/h × 60)` + 3 min pickup. The
  user's position is their profile coordinates (city centre by default).
- **Lifecycle**: at placement, the order gets a schedule: ACCEPTED at +1 min, PREPARING at +2,
  OUT_FOR_DELIVERY at the prep time, DELIVERED at the ETA. These are simulated minutes, scaled by
  `SIM_TIME_SCALE` (10 → a 30-minute order plays out in 3 real minutes). One exception: the kitchen never
  starts before `CANCEL_WINDOW_SECONDS` (120) of real time, so an assistant that takes a while between
  placing and cancelling still can. A fast simulator must not make cancellation a race. Status is a pure
  function of the schedule and the clock. A background task advances stored orders and pushes events, and
  `track_order` also advances on read, so status is right even after a restart or on a sleeping instance. Cancelling is
  allowed while PLACED or ACCEPTED.
- **Live updates**: cart and order changes from any source (web, Genie, an external MCP client) are
  published to an in-process event bus and streamed over `GET /api/events` (SSE). That's what lets the
  web cart update while Claude Desktop is filling it, and order progress appear in the chat.
- **Group orders**: the host's cart gets a share code. Guests at `/g/<code>` see the host's restaurant
  menu (only dishes safe under the host's profile) and add items under their name. Guest-declared
  allergens are enforced on their own items. Only the host can preview and place.

## Web app

React + Vite + TypeScript, served by FastAPI from `frontend/dist`, so there is one deployable service
and no CORS setup in production. One session context (`src/lib/session.tsx`) holds the profile, the
live cart and orders. It is fed by REST calls and by the `/api/events` SSE stream, so browsing, Genie,
checkout and an external MCP client all show the same cart within a second. Routes: landing and auth
are public. Home/search, restaurant menu, cart/checkout, Genie, orders, order tracking and profile
need sign-in. `/g/<code>` is for group-order guests (no account). Below 720px the header collapses and a
bottom tab bar plus a floating "View cart" bar take over.

The REST listing endpoint adds `sort` and a few card fields (`min_eta_minutes`, `cost_for_one`,
`signature_dishes`) on top of the same `catalog.search` the MCP tool uses. Menus come from the same
`catalog.menu`, so the "Not for you" labels on the site are exactly the rules the server enforces.

The dataset has no images. Dishes are drawn as SVG illustrations (`src/art/DishArt.tsx`), one
template per dish type with deterministic variation per dish id, which keeps the app self-contained
and avoids licensing questions. A `public/food/manifest.json` mapping can swap in real photos per dish.

## Trade-offs

- **`is_open` is enforced, opening hours not by default.** The dataset README says restaurants with
  `is_open: false` must not take orders, and that is always enforced. `open_hours` (IST) is returned with
  every restaurant and can be enforced with `ENFORCE_OPEN_HOURS=true`. It is off by default so automated
  tests that run at night IST (e.g. `add_to_cart D0001`) don't fail on a 10:00–23:00 restaurant.
- **Over-budget orders need the amount confirmation too**, not just those above ₹2,000. The profile
  budget is a user default, so exceeding it is allowed but never silent. An MCP client has to restate the
  amount.
- **Stateless MCP transport, JSON responses, DNS-rebinding check off.** Stateless survives restarts
  and scales horizontally. The Host/Origin check is disabled because every request needs a bearer
  token, which a rebinding page can't get, and the deployment's hostname isn't known at build time.
- **In-memory catalogue.** It's fast and simple for 3,000 static rows. It would need invalidation if
  menus became editable.
- **`create_all` instead of migrations.** It's fine for a fresh database per deployment. Alembic is the
  next step once the schema has to evolve under real data.
- **Single-process event bus.** SSE fan-out is in memory, so more than one instance would need Redis
  or Postgres `LISTEN/NOTIFY`. Order state is still correct across instances because it's derived from
  the schedule.
- **No geocoding.** The address is free text plus city-centre coordinates, so ETAs are relative to the
  city centre.
- **No fees or taxes.** Totals equal the item subtotal, which keeps "under ₹300" unambiguous.
- **Eval oracle scope.** The eval's feasibility check knows hard constraints (city, open, diet,
  allergens, price, named dish, dessert including the Hindi meetha and mithai, cuisine) but not soft ones like "spicy" or "light". Those are
  checked by the Genie tests instead.

## What I'd do next

- Run the LLM evals on several models and track per-intent regressions in CI.
- Geocode addresses and use real road distance.
- Enforce opening hours with an "opens at 18:00" answer.
- Add OAuth 2.1, so assistants can connect without pasting a token.
- Move the event bus to Postgres `LISTEN/NOTIFY`.
- Rate-limit `/api/eval/token` per IP.
