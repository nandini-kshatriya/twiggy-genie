# Genie eval: my-intents

- Run at: 2026-12-23 07:56 UTC against `http://localhost:8000`
- Planner mode: llm; intents planned by the LLM: 4/4
- Intents: 4
- **Task success: 4/4 (100%)**
- **Constraint violations: 0**
- Avg tool calls per intent: 4.75
- Avg latency per intent (all turns): 14.93s; first turn p50 15.30s
- Total LLM cost: $0.0090 (avg $0.00226 per intent)

| # | Request | Profile | Turns | Tools | Result | Failed checks / violations |
|---|---------|---------|-------|-------|--------|-----------------------------|
| 201 | masala dosa chahiye | veg, -, Bengaluru | 2 | 5 | pass |  |
| 202 | mujhe badam se allergy hai, kuch meetha 200 ke andar | veg, -, Pune | 2 | 5 | pass |  |
| 203 | anda nahi khata, chicken biryani chahiye | nonveg, -, Hyderabad | 2 | 5 | pass |  |
| 204 | paneer butter masala | veg, -, Pune | 2 | 4 | pass |  |
