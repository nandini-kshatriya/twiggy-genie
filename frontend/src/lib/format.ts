export const rupees = (n: number) => `₹${Math.round(n).toLocaleString("en-IN")}`;

export const DIET_LABEL: Record<string, string> = {
  veg: "Vegetarian",
  jain: "Jain",
  eggetarian: "Eggetarian",
  nonveg: "Non-veg",
};

export const allergenLabel = (a: string) => a.replace(/_/g, " ");

export function timeOf(iso: string | null | undefined) {
  if (!iso) return "";
  return new Date(iso).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" });
}

export function dateOf(iso: string) {
  return new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
}

export const STATUS_LABEL: Record<string, string> = {
  PLACED: "Order placed",
  ACCEPTED: "Restaurant accepted",
  PREPARING: "Preparing your food",
  OUT_FOR_DELIVERY: "Out for delivery",
  DELIVERED: "Delivered",
  CANCELLED: "Cancelled",
};

export const CUISINES: { name: string; dish: string }[] = [
  { name: "Biryani", dish: "Hyderabadi Chicken Biryani" },
  { name: "South Indian", dish: "Masala Dosa" },
  { name: "North Indian", dish: "Butter Chicken" },
  { name: "Chinese", dish: "Veg Hakka Noodles" },
  { name: "Street Food", dish: "Pani Puri" },
  { name: "Healthy", dish: "Quinoa Salad" },
  { name: "Seafood", dish: "Fish Fry" },
  { name: "Desserts", dish: "Gulab Jamun" },
];
