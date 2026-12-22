// Illustrated, top-down dish artwork drawn as SVG. Every dish type in the catalogue maps to one of the
// templates below; colours and garnish placement vary per dish id so cards don't look identical.
import { useId, type ReactNode } from "react";

export const baseName = (name: string) => name.replace(/\s*\((Regular|Large|Combo|Special)\)\s*$/i, "").trim();

function rng(seedText: string) {
  let h = 2166136261;
  for (let i = 0; i < seedText.length; i++) h = Math.imul(h ^ seedText.charCodeAt(i), 16777619);
  return () => {
    h ^= h << 13;
    h ^= h >>> 17;
    h ^= h << 5;
    return ((h >>> 0) % 10000) / 10000;
  };
}

type Kind =
  | "curry" | "biryani" | "rice" | "dosa" | "idli" | "vada" | "paratha" | "bhature" | "pavbhaji" | "bun"
  | "noodles" | "balls" | "cubes" | "salad" | "puri" | "bhel" | "jamun" | "rasmalai" | "brownie" | "custard"
  | "chikki" | "fish" | "roll" | "thali";

interface Spec {
  kind: Kind;
  base?: string; // main colour (gravy, rice, batter…)
  piece?: string; // chunk colour
  bowl?: string;
  tile: string; // background tile
}

const SPECS: Record<string, Spec> = {
  "Butter Chicken": { kind: "curry", base: "#E2702F", piece: "#C4642F", tile: "#FDEBD9" },
  "Paneer Butter Masala": { kind: "curry", base: "#E9803A", piece: "#FBF1DA", tile: "#FDEEDC" },
  "Kadai Paneer": { kind: "curry", base: "#C0501F", piece: "#FBF1DA", bowl: "#8C4A22", tile: "#FBE5D6" },
  "Dal Makhani": { kind: "curry", base: "#6E3A1E", piece: "", tile: "#F4E6DA" },
  "Rogan Josh": { kind: "curry", base: "#9A2414", piece: "#6B2412", tile: "#FBE2DD" },
  "Chettinad Chicken": { kind: "curry", base: "#7E3815", piece: "#A0522D", tile: "#F7E4D6" },
  "Prawn Curry": { kind: "curry", base: "#E58A2E", piece: "prawn", tile: "#FDEBD3" },
  "Crab Masala": { kind: "curry", base: "#B8431D", piece: "crab", tile: "#FBE3D8" },
  "Hyderabadi Chicken Biryani": { kind: "biryani", piece: "#B5602C", tile: "#FCEFD5" },
  "Mutton Biryani": { kind: "biryani", piece: "#6E3420", tile: "#F7E8D6" },
  "Paneer Biryani": { kind: "biryani", piece: "#FBF1DA", tile: "#FDF1DC" },
  "Veg Dum Biryani": { kind: "biryani", piece: "veg", tile: "#EFF4DE" },
  "Egg Biryani": { kind: "biryani", piece: "egg", tile: "#FFF3D6" },
  "Jeera Rice": { kind: "rice", base: "#FBF6EA", piece: "#5B4632", tile: "#F3EEE2" },
  "Lemon Rice": { kind: "rice", base: "#F6D65A", piece: "#3E7B33", tile: "#FFF6D6" },
  "Egg Fried Rice": { kind: "rice", base: "#F2E2B8", piece: "egg", tile: "#F7EEDC" },
  "Schezwan Fried Rice": { kind: "rice", base: "#E0703A", piece: "veg", tile: "#FDE7DA" },
  "Millet Khichdi": { kind: "rice", base: "#E7C55B", piece: "veg", tile: "#F6F0D8" },
  "Rava Upma": { kind: "rice", base: "#F1E1A8", piece: "veg", tile: "#FAF3DE" },
  "Masala Dosa": { kind: "dosa", base: "#E1A54B", tile: "#E6F1DE" },
  "Mysore Masala Dosa": { kind: "dosa", base: "#D9873A", tile: "#E3F0DA" },
  "Idli Sambar": { kind: "idli", tile: "#E8F1E3" },
  "Medu Vada": { kind: "vada", tile: "#F6ECD9" },
  "Aloo Paratha": { kind: "paratha", tile: "#F8ECD8" },
  "Chole Bhature": { kind: "bhature", tile: "#FBEBD8" },
  "Pav Bhaji": { kind: "pavbhaji", tile: "#FDE6D8" },
  "Vada Pav": { kind: "bun", base: "#D49A3A", tile: "#FCEDD7" },
  Dabeli: { kind: "bun", base: "#B5462A", tile: "#FBE4DA" },
  "Veg Hakka Noodles": { kind: "noodles", base: "#E4B865", tile: "#FFF1D9" },
  "Veg Manchurian": { kind: "balls", base: "#5A2A16", piece: "#8B4A26", tile: "#F3E3D8" },
  "Chilli Paneer": { kind: "cubes", base: "#8A2E17", piece: "#FBF1DA", tile: "#F9E1D8" },
  "Kung Pao Chicken": { kind: "cubes", base: "#7A2C14", piece: "#B8642E", tile: "#F7E2D6" },
  "Quinoa Salad": { kind: "salad", base: "#F1E5C2", piece: "#E2483A", tile: "#EAF3E2" },
  "Paneer Tikka Salad": { kind: "salad", base: "#7FB24A", piece: "#E38A3C", tile: "#EDF4E2" },
  "Sprouts Chaat": { kind: "salad", base: "#9CC655", piece: "#E2483A", tile: "#EEF5E2" },
  "Grilled Chicken Bowl": { kind: "salad", base: "#6FAF46", piece: "#B8743A", tile: "#E8F2E0" },
  "Pani Puri": { kind: "puri", tile: "#FCEFD9" },
  "Bhel Puri": { kind: "bhel", tile: "#FFF2D6" },
  "Gulab Jamun": { kind: "jamun", tile: "#FBE9DC" },
  Rasmalai: { kind: "rasmalai", tile: "#FFF6E6" },
  "Chocolate Brownie": { kind: "brownie", tile: "#F2E5DD" },
  "Fruit Custard": { kind: "custard", tile: "#FFF4D9" },
  "Peanut Chikki": { kind: "chikki", tile: "#FBEFD8" },
  "Fish Fry": { kind: "fish", tile: "#E5F1F3" },
  "Chicken Kathi Roll": { kind: "roll", tile: "#FCEBD8" },
  "Veg Thali": { kind: "thali", tile: "#EEF3E6" },
};

const FALLBACK: Spec = { kind: "curry", base: "#D9803A", piece: "#F5E6C8", tile: "#FBEBDD" };

export function dishSpec(name: string): Spec {
  return SPECS[baseName(name)] ?? FALLBACK;
}

const C = 120; // plate centre x
const M = 92; // plate centre y

function Leaves({ r, n = 6, spread = 44, cx = C, cy = M }: { r: () => number; n?: number; spread?: number; cx?: number; cy?: number }) {
  return (
    <g>
      {Array.from({ length: n }, (_, i) => {
        const a = r() * Math.PI * 2;
        const d = r() * spread;
        return (
          <ellipse key={i} cx={cx + Math.cos(a) * d} cy={cy + Math.sin(a) * d} rx={3.6} ry={2} fill={i % 2 ? "#3F8A3A" : "#5BA84A"}
            transform={`rotate(${r() * 180} ${cx + Math.cos(a) * d} ${cy + Math.sin(a) * d})`} />
        );
      })}
    </g>
  );
}

function Plate({ fill = "#FFFFFF", rim = "#EDE7DC", r = 74, cx = C, cy = M }: { fill?: string; rim?: string; r?: number; cx?: number; cy?: number }) {
  return (
    <g>
      <ellipse cx={cx + 4} cy={cy + 8} rx={r} ry={r * 0.96} fill="rgba(60,35,15,0.16)" />
      <circle cx={cx} cy={cy} r={r} fill={fill} />
      <circle cx={cx} cy={cy} r={r * 0.8} fill="none" stroke={rim} strokeWidth={2} />
    </g>
  );
}

function Bowl({ cx, cy, r, fill, rim = "#FFFFFF", id, children }: { cx: number; cy: number; r: number; fill: string; rim?: string; id: string; children?: ReactNode }) {
  return (
    <g>
      <ellipse cx={cx + 3} cy={cy + 6} rx={r + 4} ry={r + 3} fill="rgba(60,35,15,0.18)" />
      <circle cx={cx} cy={cy} r={r + 5} fill={rim} />
      <circle cx={cx} cy={cy} r={r + 5} fill="none" stroke="rgba(0,0,0,0.06)" strokeWidth={1.5} />
      <circle cx={cx} cy={cy} r={r} fill={`url(#${id})`} />
      <radialGradient id={id} cx="40%" cy="35%" r="75%">
        <stop offset="0%" stopColor={fill} stopOpacity={0.75} />
        <stop offset="55%" stopColor={fill} />
        <stop offset="100%" stopColor={fill} stopOpacity={1} />
      </radialGradient>
      <circle cx={cx - r * 0.35} cy={cy - r * 0.4} r={r * 0.28} fill="#fff" opacity={0.12} />
      {children}
    </g>
  );
}

function Grains({ r, cx, cy, radius, colors, n = 90 }: { r: () => number; cx: number; cy: number; radius: number; colors: string[]; n?: number }) {
  return (
    <g>
      {Array.from({ length: n }, (_, i) => {
        const a = r() * Math.PI * 2;
        const d = Math.sqrt(r()) * radius;
        const x = cx + Math.cos(a) * d;
        const y = cy + Math.sin(a) * d;
        return <ellipse key={i} cx={x} cy={y} rx={3.2} ry={1.3} fill={colors[i % colors.length]} transform={`rotate(${r() * 180} ${x} ${y})`} />;
      })}
    </g>
  );
}

function scatter(r: () => number, n: number, cx: number, cy: number, radius: number) {
  return Array.from({ length: n }, () => {
    const a = r() * Math.PI * 2;
    const d = (0.25 + 0.75 * Math.sqrt(r())) * radius;
    return [cx + Math.cos(a) * d, cy + Math.sin(a) * d, r()] as const;
  });
}

function Pieces({ r, kind, color, cx, cy, radius, n = 7 }: { r: () => number; kind: string; color: string; cx: number; cy: number; radius: number; n?: number }) {
  return (
    <g>
      {scatter(r, n, cx, cy, radius).map(([x, y, t], i) => {
        if (kind === "egg")
          return (
            <g key={i}>
              <ellipse cx={x} cy={y} rx={8} ry={6.5} fill="#FFFDF5" stroke="#EADFC6" />
              <circle cx={x} cy={y} r={3.6} fill="#F4B526" />
            </g>
          );
        if (kind === "veg")
          return <rect key={i} x={x - 3} y={y - 3} width={6} height={6} rx={1.5} fill={["#E2483A", "#4E9A3A", "#F2A52B", "#F7F1E1"][i % 4]} transform={`rotate(${t * 90} ${x} ${y})`} />;
        if (kind === "prawn")
          return <path key={i} d={`M${x - 7} ${y} a7 7 0 1 1 7 7`} stroke="#F08A4B" strokeWidth={5} fill="none" strokeLinecap="round" transform={`rotate(${t * 360} ${x} ${y})`} />;
        if (kind === "crab")
          return (
            <g key={i} transform={`rotate(${t * 360} ${x} ${y})`}>
              <ellipse cx={x} cy={y} rx={8} ry={5} fill="#D9452A" />
              <circle cx={x + 7} cy={y - 4} r={3} fill="#E35D3A" />
            </g>
          );
        return <rect key={i} x={x - 6} y={y - 5} width={12} height={10} rx={3} fill={color} stroke="rgba(0,0,0,0.08)" transform={`rotate(${t * 90} ${x} ${y})`} />;
      })}
    </g>
  );
}

function Draw({ spec, r, id }: { spec: Spec; r: () => number; id: string }) {
  switch (spec.kind) {
    case "curry": {
      const copper = spec.bowl;
      return (
        <g>
          <Bowl cx={C} cy={M} r={56} fill={spec.base!} rim={copper ?? "#FFFFFF"} id={id}>
            {spec.piece && <Pieces r={r} kind={spec.piece} color={spec.piece} cx={C} cy={M} radius={38} n={spec.piece.startsWith("#") ? 7 : 6} />}
            <path d={`M${C - 28} ${M + 6} q14 -16 28 0 t28 0`} stroke="#FFF7EC" strokeWidth={4} fill="none" opacity={0.75} strokeLinecap="round" />
            <Leaves r={r} n={7} spread={36} />
          </Bowl>
        </g>
      );
    }
    case "biryani":
      return (
        <g>
          <Bowl cx={C} cy={M} r={58} fill="#F3DFA8" rim="#A9672E" id={id}>
            <Grains r={r} cx={C} cy={M} radius={52} colors={["#FFFBEF", "#F7E3A4", "#F0A935", "#FFFFFF", "#F6CF6A"]} n={150} />
            {spec.piece === "egg" || spec.piece === "veg" ? (
              <Pieces r={r} kind={spec.piece} color="" cx={C} cy={M} radius={34} n={spec.piece === "egg" ? 3 : 10} />
            ) : (
              <Pieces r={r} kind="chunk" color={spec.piece!} cx={C} cy={M} radius={32} n={5} />
            )}
            {scatter(r, 10, C, M, 44).map(([x, y, t], i) => (
              <path key={i} d={`M${x} ${y} q4 -4 8 0`} stroke="#8A4A1C" strokeWidth={2} fill="none" transform={`rotate(${t * 360} ${x} ${y})`} />
            ))}
            <Leaves r={r} n={6} spread={40} />
          </Bowl>
        </g>
      );
    case "rice":
      return (
        <g>
          <Plate />
          <circle cx={C} cy={M} r={50} fill={spec.base} />
          <Grains r={r} cx={C} cy={M} radius={48} colors={["#FFFFFF", spec.base!, "#F8F1DE"]} n={120} />
          {spec.piece === "egg" || spec.piece === "veg" ? (
            <Pieces r={r} kind={spec.piece === "egg" ? "veg" : "veg"} color="" cx={C} cy={M} radius={40} n={12} />
          ) : (
            scatter(r, 24, C, M, 44).map(([x, y], i) => <circle key={i} cx={x} cy={y} r={1.4} fill={spec.piece} />)
          )}
          {spec.piece === "egg" && scatter(r, 8, C, M, 40).map(([x, y], i) => <ellipse key={`e${i}`} cx={x} cy={y} rx={4} ry={3} fill="#F7D35B" />)}
          <Leaves r={r} n={5} spread={38} />
        </g>
      );
    case "dosa":
      return (
        <g>
          <Plate fill="#FAFAF7" />
          <path d="M52 92 C 70 40, 170 40, 190 92 C 170 140, 70 140, 52 92 Z" fill="#4E9A3A" opacity={0.9} />
          <path d="M60 92 L 186 92" stroke="#3B7D2C" strokeWidth={2} />
          <g transform={`rotate(-18 ${C} ${M})`}>
            <rect x={44} y={74} width={150} height={34} rx={17} fill={spec.base} />
            <rect x={44} y={74} width={150} height={12} rx={6} fill="#F2C878" opacity={0.6} />
            {scatter(r, 18, C, M + 2, 60).map(([x, y], i) => (
              <circle key={i} cx={x} cy={Math.min(Math.max(y, 80), 104)} r={1.6 + r() * 1.5} fill="#A9632A" opacity={0.6} />
            ))}
          </g>
          <circle cx={78} cy={138} r={13} fill="#FFFFFF" stroke="#E3DED2" />
          <circle cx={78} cy={138} r={10} fill="#F4F1E6" />
          <circle cx={108} cy={146} r={13} fill="#FFFFFF" stroke="#E3DED2" />
          <circle cx={108} cy={146} r={10} fill="#D8492F" />
          <circle cx={168} cy={136} r={15} fill="#FFFFFF" stroke="#E3DED2" />
          <circle cx={168} cy={136} r={12} fill="#D9772B" />
        </g>
      );
    case "idli":
      return (
        <g>
          <Plate fill="#FFFFFF" />
          {[
            [96, 76],
            [138, 74],
            [116, 108],
          ].map(([x, y], i) => (
            <g key={i}>
              <circle cx={x + 2} cy={y + 3} r={21} fill="rgba(0,0,0,0.08)" />
              <circle cx={x} cy={y} r={21} fill="#FBFAF4" stroke="#ECE6D6" />
              <circle cx={x - 5} cy={y - 6} r={8} fill="#FFFFFF" />
            </g>
          ))}
          <circle cx={172} cy={128} r={18} fill="#FFFFFF" stroke="#E3DED2" />
          <circle cx={172} cy={128} r={14} fill="#D9772B" />
          <circle cx={70} cy={130} r={13} fill="#FFFFFF" stroke="#E3DED2" />
          <circle cx={70} cy={130} r={10} fill="#F2EEDF" />
          <Leaves r={r} n={3} spread={6} cx={172} cy={128} />
        </g>
      );
    case "vada":
      return (
        <g>
          <Plate />
          {[
            [94, 80],
            [146, 82],
            [120, 116],
          ].map(([x, y], i) => (
            <g key={i}>
              <circle cx={x + 2} cy={y + 3} r={22} fill="rgba(0,0,0,0.1)" />
              <circle cx={x} cy={y} r={22} fill="#C88331" />
              <circle cx={x - 4} cy={y - 5} r={14} fill="#DDA14B" opacity={0.6} />
              <circle cx={x} cy={y} r={6} fill="#FFFFFF" />
            </g>
          ))}
          <circle cx={176} cy={132} r={13} fill="#FFFFFF" stroke="#E3DED2" />
          <circle cx={176} cy={132} r={10} fill="#F4F1E6" />
        </g>
      );
    case "paratha":
      return (
        <g>
          <Plate />
          {[0, 1, 2].map((i) => (
            <circle key={i} cx={C - 8 + i * 6} cy={M + 4 - i * 4} r={48} fill={["#D59A47", "#DDA552", "#E5B25F"][i]} stroke="#B97A33" strokeWidth={1} />
          ))}
          {scatter(r, 22, C + 4, M - 4, 40).map(([x, y], i) => (
            <circle key={i} cx={x} cy={y} r={2 + r() * 2.5} fill="#9C5E22" opacity={0.55} />
          ))}
          <rect x={C + 2} y={M - 14} width={18} height={14} rx={3} fill="#FFF2B8" />
          <circle cx={178} cy={138} r={13} fill="#FFFFFF" stroke="#E3DED2" />
          <circle cx={178} cy={138} r={10} fill="#B8401F" />
        </g>
      );
    case "bhature":
      return (
        <g>
          <Plate />
          <ellipse cx={96} cy={84} rx={46} ry={40} fill="#E9BC6A" />
          <ellipse cx={90} cy={76} rx={30} ry={24} fill="#F3D08C" />
          <ellipse cx={104} cy={94} rx={28} ry={18} fill="#D9A04E" opacity={0.5} />
          <Bowl cx={156} cy={116} r={28} fill="#8A4B1D" id={id}>
            {scatter(r, 14, 156, 116, 22).map(([x, y], i) => (
              <circle key={i} cx={x} cy={y} r={3.5} fill="#C9894A" />
            ))}
            <Leaves r={r} n={4} spread={16} cx={156} cy={116} />
          </Bowl>
        </g>
      );
    case "pavbhaji":
      return (
        <g>
          <Plate />
          <Bowl cx={98} cy={96} r={40} fill="#C8452A" id={id}>
            <rect x={88} y={84} width={16} height={10} rx={2} fill="#FFF2B8" />
            <Leaves r={r} n={6} spread={26} cx={98} cy={96} />
          </Bowl>
          {[
            [160, 70],
            [168, 112],
          ].map(([x, y], i) => (
            <g key={i}>
              <rect x={x - 20} y={y - 18} width={40} height={36} rx={14} fill="#E0A24C" />
              <rect x={x - 16} y={y - 14} width={32} height={14} rx={7} fill="#F2C676" opacity={0.8} />
            </g>
          ))}
        </g>
      );
    case "bun":
      return (
        <g>
          <Plate />
          {[
            [92, 86],
            [150, 98],
          ].map(([x, y], i) => (
            <g key={i}>
              <ellipse cx={x + 3} cy={y + 5} rx={34} ry={30} fill="rgba(0,0,0,0.1)" />
              <ellipse cx={x} cy={y} rx={34} ry={30} fill="#E7B062" />
              <ellipse cx={x} cy={y + 2} rx={28} ry={8} fill={spec.base} />
              <ellipse cx={x - 6} cy={y - 10} rx={18} ry={9} fill="#F2CB84" opacity={0.8} />
              {spec.kind === "bun" && spec.base === "#B5462A" && [0, 1, 2, 3].map((k) => <circle key={k} cx={x - 12 + k * 8} cy={y + 2} r={2.2} fill="#E8304A" />)}
            </g>
          ))}
          <path d="M70 140 l12 -18" stroke="#4E9A3A" strokeWidth={5} strokeLinecap="round" />
        </g>
      );
    case "noodles":
      return (
        <g>
          <Bowl cx={C} cy={M} r={58} fill="#F7E3B0" id={id}>
            {Array.from({ length: 14 }, (_, i) => (
              <path key={i} d={`M${C - 48 + r() * 10} ${M - 40 + i * 6} q 16 ${-10 + r() * 20} 32 0 t 32 0 t 30 0`} stroke={i % 3 ? spec.base : "#C98E3A"} strokeWidth={3.2} fill="none" strokeLinecap="round" />
            ))}
            <Pieces r={r} kind="veg" color="" cx={C} cy={M} radius={40} n={12} />
          </Bowl>
          <line x1={150} y1={30} x2={200} y2={150} stroke="#2E2A26" strokeWidth={4} strokeLinecap="round" />
          <line x1={160} y1={26} x2={206} y2={146} stroke="#2E2A26" strokeWidth={4} strokeLinecap="round" />
        </g>
      );
    case "balls":
      return (
        <Bowl cx={C} cy={M} r={56} fill={spec.base!} id={id}>
          {scatter(r, 7, C, M, 32).map(([x, y], i) => (
            <g key={i}>
              <circle cx={x} cy={y} r={11} fill={spec.piece} />
              <circle cx={x - 3} cy={y - 4} r={4} fill="#fff" opacity={0.25} />
            </g>
          ))}
          {scatter(r, 12, C, M, 46).map(([x, y], i) => (
            <circle key={`s${i}`} cx={x} cy={y} r={2.4} fill="#6BB24A" />
          ))}
        </Bowl>
      );
    case "cubes":
      return (
        <Bowl cx={C} cy={M} r={56} fill={spec.base!} id={id}>
          <Pieces r={r} kind="chunk" color={spec.piece!} cx={C} cy={M} radius={36} n={8} />
          {scatter(r, 8, C, M, 42).map(([x, y, t], i) => (
            <rect key={i} x={x - 6} y={y - 4} width={12} height={8} rx={2} fill={i % 2 ? "#3F9A3A" : "#E2483A"} transform={`rotate(${t * 90} ${x} ${y})`} />
          ))}
          {spec.piece === "#B8642E" && scatter(r, 9, C, M, 40).map(([x, y], i) => <ellipse key={`p${i}`} cx={x} cy={y} rx={3.5} ry={2.4} fill="#E3B979" />)}
        </Bowl>
      );
    case "salad":
      return (
        <Bowl cx={C} cy={M} r={58} fill={spec.base!} id={id}>
          {scatter(r, 16, C, M, 46).map(([x, y, t], i) => (
            <path key={i} d={`M${x} ${y} q 8 -12 16 0 q -8 12 -16 0`} fill={i % 3 ? "#5DA843" : "#82C25A"} transform={`rotate(${t * 360} ${x} ${y})`} />
          ))}
          <Pieces r={r} kind="chunk" color={spec.piece!} cx={C} cy={M} radius={36} n={5} />
          {scatter(r, 20, C, M, 46).map(([x, y], i) => (
            <circle key={`d${i}`} cx={x} cy={y} r={2} fill={i % 2 ? "#F4E3B5" : "#E2483A"} />
          ))}
        </Bowl>
      );
    case "puri":
      return (
        <g>
          <Plate />
          {scatter(r, 6, C - 10, M, 36).map(([x, y], i) => (
            <g key={i}>
              <circle cx={x + 2} cy={y + 3} r={15} fill="rgba(0,0,0,0.1)" />
              <circle cx={x} cy={y} r={15} fill="#E2AF5A" />
              <circle cx={x - 4} cy={y - 5} r={6} fill="#F4D28F" />
              <circle cx={x + 3} cy={y + 2} r={4} fill="#8A5A24" opacity={0.5} />
            </g>
          ))}
          <circle cx={178} cy={128} r={18} fill="#FFFFFF" stroke="#E3DED2" />
          <circle cx={178} cy={128} r={14} fill="#6DAE45" />
        </g>
      );
    case "bhel":
      return (
        <Bowl cx={C} cy={M} r={58} fill="#F2D9A0" id={id}>
          {scatter(r, 70, C, M, 50).map(([x, y], i) => (
            <circle key={i} cx={x} cy={y} r={3} fill={i % 4 ? "#F6E7C0" : "#E8C784"} />
          ))}
          {scatter(r, 20, C, M, 44).map(([x, y, t], i) => (
            <rect key={`s${i}`} x={x} y={y} width={12} height={2} fill="#F2B526" transform={`rotate(${t * 180} ${x} ${y})`} />
          ))}
          <Pieces r={r} kind="veg" color="" cx={C} cy={M} radius={40} n={10} />
          <Leaves r={r} n={6} spread={40} />
        </Bowl>
      );
    case "jamun":
      return (
        <Bowl cx={C} cy={M} r={56} fill="#D9902E" id={id}>
          {[
            [100, 80],
            [140, 82],
            [120, 114],
          ].map(([x, y], i) => (
            <g key={i}>
              <circle cx={x} cy={y} r={20} fill="#5B2212" />
              <circle cx={x - 6} cy={y - 7} r={6} fill="#fff" opacity={0.28} />
            </g>
          ))}
        </Bowl>
      );
    case "rasmalai":
      return (
        <Bowl cx={C} cy={M} r={56} fill="#F7E7B5" id={id}>
          {[
            [100, 82],
            [142, 84],
            [120, 114],
          ].map(([x, y], i) => (
            <g key={i}>
              <ellipse cx={x} cy={y} rx={20} ry={16} fill="#FFFBF0" stroke="#EADDB8" />
            </g>
          ))}
          {scatter(r, 16, C, M, 44).map(([x, y], i) => (
            <rect key={i} x={x} y={y} width={4} height={2} fill={i % 3 ? "#7DB54A" : "#E9A63A"} />
          ))}
        </Bowl>
      );
    case "brownie":
      return (
        <g>
          <Plate />
          {[
            [86, 70],
            [126, 92],
          ].map(([x, y], i) => (
            <g key={i}>
              <rect x={x + 3} y={y + 4} width={44} height={40} rx={5} fill="rgba(0,0,0,0.12)" />
              <rect x={x} y={y} width={44} height={40} rx={5} fill="#4A2617" />
              <rect x={x + 4} y={y + 4} width={36} height={12} rx={4} fill="#6B3A22" />
            </g>
          ))}
          <path d="M80 140 q20 -14 40 0" stroke="#4A2617" strokeWidth={4} fill="none" strokeLinecap="round" />
          <circle cx={174} cy={70} r={8} fill="#C8263A" />
          <path d="M174 62 q4 -8 10 -8" stroke="#3F8A3A" strokeWidth={2} fill="none" />
        </g>
      );
    case "custard":
      return (
        <Bowl cx={C} cy={M} r={56} fill="#F6D15C" id={id}>
          {scatter(r, 16, C, M, 42).map(([x, y, t], i) => (
            <rect key={i} x={x - 5} y={y - 5} width={10} height={10} rx={2} fill={["#E2483A", "#7BBE48", "#F59E2B", "#8F4AB5"][i % 4]} transform={`rotate(${t * 90} ${x} ${y})`} />
          ))}
        </Bowl>
      );
    case "chikki":
      return (
        <g>
          <Plate />
          {[0, 1, 2].map((i) => (
            <g key={i} transform={`rotate(${-12 + i * 10} ${C} ${M})`}>
              <rect x={C - 46} y={M - 40 + i * 26} width={92} height={22} rx={4} fill="#B87428" />
              {Array.from({ length: 9 }, (_, k) => (
                <ellipse key={k} cx={C - 38 + k * 9.5} cy={M - 29 + i * 26 + (k % 2 ? 3 : -3)} rx={3.5} ry={2.5} fill="#E8C27C" />
              ))}
            </g>
          ))}
        </g>
      );
    case "fish":
      return (
        <g>
          <Plate />
          {[
            [100, 80, -20],
            [140, 108, 15],
          ].map(([x, y, rot], i) => (
            <g key={i} transform={`rotate(${rot} ${x} ${y})`}>
              <ellipse cx={x} cy={y} rx={42} ry={18} fill="#C9531F" />
              <ellipse cx={x - 4} cy={y - 4} rx={30} ry={8} fill="#E07A35" opacity={0.7} />
              {Array.from({ length: 6 }, (_, k) => (
                <circle key={k} cx={x - 26 + k * 10} cy={y + (k % 2 ? 4 : -2)} r={1.8} fill="#8A2E12" />
              ))}
            </g>
          ))}
          <path d="M170 56 a16 16 0 0 1 0 32 z" fill="#F4E04A" stroke="#D9C230" />
          <Leaves r={r} n={5} spread={20} cx={70} cy={130} />
        </g>
      );
    case "roll":
      return (
        <g>
          <Plate />
          {[
            [100, 84],
            [142, 104],
          ].map(([x, y], i) => (
            <g key={i} transform={`rotate(-28 ${x} ${y})`}>
              <rect x={x - 46} y={y - 15} width={92} height={30} rx={15} fill="#EBC27C" />
              <rect x={x - 46} y={y - 15} width={30} height={30} rx={8} fill="#F7F0E0" />
              <circle cx={x + 40} cy={y} r={13} fill="#B5602C" />
              <circle cx={x + 42} cy={y - 4} r={4} fill="#4E9A3A" />
              <circle cx={x + 38} cy={y + 5} r={3} fill="#E2483A" />
            </g>
          ))}
        </g>
      );
    case "thali":
    default:
      return (
        <g>
          <Plate fill="#D9DDE0" rim="#C2C8CC" r={78} />
          <circle cx={C} cy={M} r={66} fill="#E7EAEC" />
          {[
            ["#E8A23A", 84, 62],
            ["#6E3A1E", 120, 52],
            ["#F7F3E6", 156, 62],
            ["#4E9A3A", 164, 100],
          ].map(([color, x, y], i) => (
            <g key={i}>
              <circle cx={Number(x)} cy={Number(y)} r={17} fill="#C7CDD1" />
              <circle cx={Number(x)} cy={Number(y)} r={14} fill={String(color)} />
            </g>
          ))}
          <ellipse cx={104} cy={112} rx={30} ry={20} fill="#FFFDF5" />
          <Grains r={r} cx={104} cy={112} radius={22} colors={["#FFFFFF", "#F2ECD9"]} n={40} />
          <circle cx={150} cy={132} r={18} fill="#DDB06A" />
          <circle cx={145} cy={127} r={6} fill="#EFCB8A" />
        </g>
      );
  }
}

export function DishArt({
  name,
  seed,
  className,
  rounded = 14,
  bare = false,
}: {
  name: string;
  seed?: string;
  className?: string;
  rounded?: number;
  bare?: boolean;
}) {
  const spec = dishSpec(name);
  const uid = useId().replace(/:/g, "");
  const r = rng(seed ?? name);
  if (bare) return <Draw spec={spec} r={r} id={`g${uid}`} />;
  return (
    <svg className={className} viewBox="0 0 240 184" preserveAspectRatio="xMidYMid slice" role="img" aria-label={baseName(name)}>
      <defs>
        <pattern id={`dots${uid}`} width="14" height="14" patternUnits="userSpaceOnUse">
          <circle cx="2" cy="2" r="1.2" fill="rgba(0,0,0,0.05)" />
        </pattern>
      </defs>
      <rect width="240" height="184" rx={rounded} fill={spec.tile} />
      <rect width="240" height="184" rx={rounded} fill={`url(#dots${uid})`} />
      <Draw spec={spec} r={r} id={`g${uid}`} />
    </svg>
  );
}
