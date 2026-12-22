import { useEffect, useState } from "react";
import { baseName, DishArt } from "./DishArt";

let manifest: Record<string, string> | null = null;
let loading: Promise<Record<string, string>> | null = null;

function loadManifest() {
  loading ??= fetch("/food/manifest.json")
    .then((r) => (r.ok ? r.json() : {}))
    .catch(() => ({}))
    .then((m) => (manifest = m));
  return loading;
}

/** A dish photo if one is configured in public/food/manifest.json, otherwise its illustration. */
export function FoodImage({ name, seed, className }: { name: string; seed?: string; className?: string }) {
  const [map, setMap] = useState(manifest);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (!map) loadManifest().then(setMap);
  }, [map]);
  const file = map?.[baseName(name)];
  if (file && !failed) {
    return <img className={className} src={`/food/${file}`} alt={baseName(name)} loading="lazy" onError={() => setFailed(true)} />;
  }
  return <DishArt name={name} seed={seed} className={className} />;
}
