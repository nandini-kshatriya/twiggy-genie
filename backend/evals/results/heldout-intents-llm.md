# Genie eval: heldout-intents-llm

- Run at: 2026-12-22 13:45 UTC against `http://localhost:8000`
- Planner mode: llm, rules; intents planned by the LLM: 9/15
- Intents: 15
- **Task success: 15/15 (100%)**
- **Constraint violations: 0**
- Avg tool calls per intent: 5.27
- Avg latency per intent (all turns): 8.76s; first turn p50 2.64s
- Total LLM cost: $0.0349 (avg $0.00233 per intent)

| # | Request | Profile | Turns | Tools | Result | Failed checks / violations |
|---|---------|---------|-------|-------|--------|-----------------------------|
| 101 | kuch teekha chahiye 300 ke andar | veg, -, Bengaluru | 2 | 5 | pass |  |
| 102 | butter chicken please | nonveg, dairy, Mumbai | 1 | 5 | pass |  |
| 103 | something sweet under 200 | jain, -, Pune | 2 | 5 | pass |  |
| 104 | egg biryani for 3 | eggetarian, -, Chennai | 3 | 5 | pass |  |
| 105 | I'm hungry | veg, gluten, Hyderabad | 1 | 0 | pass |  |
| 106 | order 12 butter chicken for the team | nonveg, -, Delhi | 3 | 4 | pass |  |
| 107 | masala dosa, no peanuts | veg, -, Chennai | 2 | 5 | pass |  |
| 108 | order from Chaat Point 23 | nonveg, peanut, Pune | 2 | 5 | pass |  |
| 109 | order from Biryani Hub 96, whatever they recommend | nonveg, -, Chennai | 2 | 7 | pass |  |
| 110 | dinner for two under 600 in 45 minutes | veg, -, Bengaluru | 3 | 5 | pass |  |
| 111 | crab masala | nonveg, shellfish, Hyderabad | 1 | 2 | pass |  |
| 112 | veg manchurian | veg, soy, Mumbai | 1 | 10 | pass |  |
| 113 | what's good at Dosa Junction 7? order their best dish | nonveg, -, Bengaluru | 2 | 7 | pass |  |
| 114 | light breakfast under 150 | veg, -, Delhi | 2 | 5 | pass |  |
| 115 | chicken biryani | jain, -, Hyderabad | 1 | 9 | pass |  |
