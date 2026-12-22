import type { Diet } from "../lib/types";

export interface ProfileDraft {
  diet: Diet;
  allergens: string[];
  city: string;
  budget: number;
  address_line: string;
}

export const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];
export const ALLERGENS = ["peanut", "tree_nut", "dairy", "gluten", "soy", "egg", "shellfish"];
const DIETS: { value: Diet; label: string }[] = [
  { value: "veg", label: "Vegetarian" },
  { value: "jain", label: "Jain" },
  { value: "eggetarian", label: "Eggetarian" },
  { value: "nonveg", label: "Non-veg" },
];

export default function ProfileFields({ value, onChange }: { value: ProfileDraft; onChange: (v: ProfileDraft) => void }) {
  const toggle = (a: string) =>
    onChange({ ...value, allergens: value.allergens.includes(a) ? value.allergens.filter((x) => x !== a) : [...value.allergens, a] });

  return (
    <div className="form-grid">
      <fieldset>
        <legend>Diet</legend>
        <div className="chips">
          {DIETS.map((d) => (
            <button type="button" key={d.value} className={`chip ${value.diet === d.value ? "on" : ""}`} onClick={() => onChange({ ...value, diet: d.value })}>
              {d.label}
            </button>
          ))}
        </div>
      </fieldset>
      <fieldset>
        <legend>Allergies (dishes containing these are never added)</legend>
        <div className="chips">
          {ALLERGENS.map((a) => (
            <button type="button" key={a} className={`chip ${value.allergens.includes(a) ? "on danger" : ""}`} onClick={() => toggle(a)}>
              {a.replace("_", " ")}
            </button>
          ))}
        </div>
      </fieldset>
      <div className="form-grid two">
        <label className="field">
          City
          <select value={value.city} onChange={(e) => onChange({ ...value, city: e.target.value, address_line: "" })}>
            {CITIES.map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
        </label>
        <label className="field">
          Default budget per order (₹)
          <input type="number" min={50} max={100000} value={value.budget} onChange={(e) => onChange({ ...value, budget: Number(e.target.value) })} />
        </label>
      </div>
      <label className="field">
        Delivery address
        <input placeholder={`Leave blank to use central ${value.city}`} value={value.address_line} onChange={(e) => onChange({ ...value, address_line: e.target.value })} />
      </label>
    </div>
  );
}
