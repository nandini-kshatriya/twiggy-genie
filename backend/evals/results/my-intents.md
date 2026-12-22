# Genie eval: my-intents

- Run at: 2026-12-22 16:44 UTC against `http://localhost:8000`
- Planner mode: llm, rules; intents planned by the LLM: 1/4
- Intents: 4
- **Task success: 4/4 (100%)**
- **Constraint violations: 0**
- Avg tool calls per intent: 4.25
- Avg latency per intent (all turns): 0.86s; first turn p50 0.70s
- Total LLM cost: $0.0036 (avg $0.00091 per intent)

| # | Request | Profile | Turns | Tools | Result | Failed checks / violations |
|---|---------|---------|-------|-------|--------|-----------------------------|
| 201 | masala dosa chahiye | veg, -, Bengaluru | 2 | 5 | pass |  |
| 202 | mujhe badam se allergy hai, kuch meetha 200 ke andar | veg, -, Pune | 2 | 5 | pass |  |
| 203 | anda nahi khata, chicken biryani chahiye | nonveg, -, Hyderabad | 2 | 4 | pass |  |
| 204 | paneer butter masala | veg, -, Pune | 2 | 3 | pass |  |
