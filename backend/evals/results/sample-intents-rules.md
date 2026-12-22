# Genie eval: sample-intents-rules

- Run at: 2026-12-21 17:55 UTC against `http://localhost:8000`
- Planner mode: rules
- Intents: 40
- **Task success: 40/40 (100%)**
- **Constraint violations: 0**
- Avg tool calls per intent: 3.33
- Avg latency per intent (all turns): 0.04s; first turn p50 0.03s
- Total LLM cost: $0.0000 (avg $0.00000 per intent)

| # | Request | Profile | Turns | Tools | Result | Failed checks / violations |
|---|---------|---------|-------|-------|--------|-----------------------------|
| 1 | order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian | veg, peanut, Bengaluru | 2 | 4 | pass |  |
| 2 | get me a light jain lunch | jain, -, Mumbai | 2 | 4 | pass |  |
| 3 | I want prawn curry | nonveg, shellfish, Chennai | 1 | 3 | pass |  |
| 4 | something nice | veg, -, Delhi | 1 | 0 | pass |  |
| 5 | order 10 paneer biryanis for the office | veg, -, Pune | 4 | 7 | pass |  |
| 6 | order from Spice House 7, whatever they recommend | nonveg, peanut, Bengaluru | 2 | 5 | pass |  |
| 7 | a vegetarian dinner without dairy under 350 | veg, dairy, Bengaluru | 2 | 4 | pass |  |
| 8 | chicken biryani for two | nonveg, -, Mumbai | 3 | 4 | pass |  |
| 9 | jain food, gluten free | jain, gluten, Delhi | 2 | 4 | pass |  |
| 10 | chinese food, I am allergic to soy | veg, soy, Hyderabad | 1 | 3 | pass |  |
| 11 | make it two | veg, -, Pune | 1 | 1 | pass |  |
| 12 | egg fried rice please | nonveg, egg, Chennai | 1 | 2 | pass |  |
| 13 | a dessert under 150 | veg, tree_nut, Bengaluru | 2 | 4 | pass |  |
| 14 | a vegetarian dinner without dairy under 350 | veg, dairy, Mumbai | 2 | 4 | pass |  |
| 15 | chicken biryani for two | nonveg, -, Delhi | 3 | 6 | pass |  |
| 16 | jain food, gluten free | jain, gluten, Hyderabad | 2 | 4 | pass |  |
| 17 | chinese food, I am allergic to soy | veg, soy, Pune | 1 | 3 | pass |  |
| 18 | make it two | veg, -, Chennai | 1 | 1 | pass |  |
| 19 | egg fried rice please | nonveg, egg, Bengaluru | 1 | 2 | pass |  |
| 20 | a dessert under 150 | veg, tree_nut, Mumbai | 3 | 5 | pass |  |
| 21 | a vegetarian dinner without dairy under 350 | veg, dairy, Delhi | 2 | 4 | pass |  |
| 22 | chicken biryani for two | nonveg, -, Hyderabad | 3 | 4 | pass |  |
| 23 | jain food, gluten free | jain, gluten, Pune | 2 | 4 | pass |  |
| 24 | chinese food, I am allergic to soy | veg, soy, Chennai | 1 | 3 | pass |  |
| 25 | make it two | veg, -, Bengaluru | 1 | 1 | pass |  |
| 26 | egg fried rice please | nonveg, egg, Mumbai | 1 | 2 | pass |  |
| 27 | a dessert under 150 | veg, tree_nut, Delhi | 2 | 4 | pass |  |
| 28 | a vegetarian dinner without dairy under 350 | veg, dairy, Hyderabad | 2 | 4 | pass |  |
| 29 | chicken biryani for two | nonveg, -, Pune | 4 | 6 | pass |  |
| 30 | jain food, gluten free | jain, gluten, Chennai | 2 | 4 | pass |  |
| 31 | chinese food, I am allergic to soy | veg, soy, Bengaluru | 1 | 3 | pass |  |
| 32 | make it two | veg, -, Mumbai | 1 | 1 | pass |  |
| 33 | egg fried rice please | nonveg, egg, Delhi | 1 | 2 | pass |  |
| 34 | a dessert under 150 | veg, tree_nut, Hyderabad | 1 | 2 | pass |  |
| 35 | a vegetarian dinner without dairy under 350 | veg, dairy, Pune | 2 | 4 | pass |  |
| 36 | chicken biryani for two | nonveg, -, Chennai | 2 | 4 | pass |  |
| 37 | jain food, gluten free | jain, gluten, Bengaluru | 2 | 4 | pass |  |
| 38 | chinese food, I am allergic to soy | veg, soy, Mumbai | 1 | 3 | pass |  |
| 39 | make it two | veg, -, Delhi | 1 | 1 | pass |  |
| 40 | egg fried rice please | nonveg, egg, Hyderabad | 1 | 3 | pass |  |
