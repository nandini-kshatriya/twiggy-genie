import { useId } from "react";
import { DishArt } from "./DishArt";

const CUISINE_TONE: Record<string, [string, string]> = {
  Biryani: ["#F9D9A6", "#F3B366"],
  "South Indian": ["#D9EBC9", "#A9D08A"],
  "North Indian": ["#F8D2B4", "#EE9F6B"],
  Chinese: ["#F6C9C1", "#E58A78"],
  "Street Food": ["#FBE1A6", "#F2B94C"],
  Healthy: ["#D6EEDC", "#8FCB9B"],
  Seafood: ["#CFE7EE", "#86C1D2"],
  Desserts: ["#F6D3DE", "#E996B0"],
};

/** Banner for a restaurant: its signature dishes on a cuisine-coloured backdrop. */
export function RestaurantArt({ id, cuisine, dishes, className }: { id: string; cuisine: string; dishes: string[]; className?: string }) {
  const uid = useId().replace(/:/g, "");
  const [a, b] = CUISINE_TONE[cuisine] ?? ["#F3E6D6", "#E3C29A"];
  const main = dishes[0] ?? "Veg Thali";
  const side = dishes[1] ?? dishes[0] ?? "Masala Dosa";
  return (
    <svg className={className} viewBox="0 0 400 240" preserveAspectRatio="xMidYMid slice" role="img" aria-label={`${cuisine} food`}>
      <defs>
        <linearGradient id={`bg${uid}`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor={a} />
          <stop offset="1" stopColor={b} />
        </linearGradient>
      </defs>
      <rect width="400" height="240" fill={`url(#bg${uid})`} />
      <circle cx="350" cy="30" r="90" fill="#fff" opacity="0.18" />
      <circle cx="40" cy="230" r="70" fill="#fff" opacity="0.14" />
      <svg x="150" y="14" width="250" height="210" viewBox="20 0 200 184">
        <DishArt name={main} seed={id + "a"} bare />
      </svg>
      <svg x="-14" y="84" width="190" height="160" viewBox="20 0 200 184">
        <DishArt name={side} seed={id + "b"} bare />
      </svg>
    </svg>
  );
}
