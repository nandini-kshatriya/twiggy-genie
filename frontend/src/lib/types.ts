export type Diet = "veg" | "jain" | "eggetarian" | "nonveg";

export interface Profile {
  user_id: number;
  email: string;
  name: string;
  diet: Diet;
  allergens: string[];
  city: string;
  address_line: string;
  lat: number;
  lng: number;
  budget: number;
}

export interface CartLine {
  dish_id: string;
  name: string;
  unit_price: number;
  quantity: number;
  line_total: number;
  veg_type: string;
  spice_level: number;
  allergens: string[];
  added_by: string;
}

export interface Cart {
  restaurant_id: string | null;
  restaurant: { restaurant_id: string; name: string; cuisine: string; is_open: boolean } | null;
  items: CartLine[];
  item_count: number;
  subtotal: number;
  delivery_fee: number;
  total: number;
  eta_minutes: number | null;
  budget: number;
  share_code?: string | null;
  warnings: string[];
}

export interface Preview {
  confirmation_id: string;
  expires_at: string;
  restaurant: { restaurant_id: string; name: string };
  items: CartLine[];
  total: number;
  eta_minutes: number;
  delivery_address: { line: string; city: string };
  requires_amount_confirmation: boolean;
  amount_confirmation_reasons: string[];
}

export interface TimelineStep {
  status: string;
  reached: boolean;
  at: string | null;
  expected_at: string | null;
}

export interface Order {
  order_id: string;
  status: string;
  restaurant: { restaurant_id: string; name: string };
  items: { dish_id: string; name: string; unit_price: number; quantity: number; added_by: string }[];
  total: number;
  eta_minutes: number;
  placed_at: string;
  expected_delivery_at: string;
  seconds_to_delivery: number;
  can_cancel: boolean;
  timeline: TimelineStep[];
  delivery_address: { line: string };
}

export interface ToolCallEvent {
  type: "tool_call";
  name: string;
  args: Record<string, unknown>;
  ok: boolean;
  summary: string;
  ms: number;
}

export type ChatEvent =
  | { type: "conversation"; conversation_id: string }
  | { type: "text"; delta: string }
  | ToolCallEvent
  | { type: "preview"; preview: Preview }
  | { type: "order"; order: Order }
  | { type: "clarify" }
  | { type: "error"; message: string }
  | {
      type: "done";
      awaiting: string | null;
      metrics: { mode: string; tool_calls: number; latency_ms: number; cost_usd: number };
    };

export interface Dish {
  dish_id: string;
  restaurant_id: string;
  name: string;
  veg_type: string;
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  price: number;
  prep_minutes: number;
  eta_minutes: number;
  rating: number;
  safe_for_user: boolean;
  unsafe_reasons: string[];
}

export interface RestaurantInfo {
  restaurant_id: string;
  name: string;
  city: string;
  cuisine: string;
  rating: number;
  price_band: number;
  open_hours: string;
  is_open: boolean;
  closed_reason: string | null;
  open_by_hours_now: boolean;
  distance_km: number;
  travel_minutes: number;
  description: string;
  description_note?: string;
}

export interface RestaurantHit extends RestaurantInfo {
  relevance: number;
  matching_dishes: Dish[];
  matching_dish_count: number;
  min_eta_minutes?: number;
  cost_for_one?: number;
  signature_dishes?: string[];
  excluded_for_user?: { count: number; examples: { dish_id: string; name: string; reasons: string[] }[] };
}

export interface SearchResult {
  city: string;
  results: RestaurantHit[];
  total_matches: number;
  excluded_unsafe_dishes: number;
  closed_restaurants_hidden: number;
}

export interface Menu {
  restaurant: RestaurantInfo;
  dishes: Dish[];
  safe_dish_count: number;
  diet: Diet;
  avoid_allergens: string[];
}
