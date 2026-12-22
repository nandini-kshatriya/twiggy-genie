import { useState } from "react";
import type { ToolCallEvent } from "../lib/types";

function argsText(args: Record<string, unknown>) {
  const entries = Object.entries(args);
  if (!entries.length) return "";
  return entries.map(([k, v]) => `${k}=${typeof v === "string" ? v : JSON.stringify(v)}`).join(", ");
}

export default function ToolTrace({ calls }: { calls: ToolCallEvent[] }) {
  const [open, setOpen] = useState(false);
  const failed = calls.filter((c) => !c.ok).length;
  return (
    <div className={`trace ${open ? "open" : ""}`}>
      <button className="trace-toggle" onClick={() => setOpen(!open)} aria-expanded={open}>
        <span className="dot" />
        {calls.length} tool call{calls.length === 1 ? "" : "s"}
        {failed > 0 && <span className="trace-fail"> · {failed} rejected</span>}
        <span className="chev">{open ? "▾" : "▸"}</span>
      </button>
      {open && (
        <ol>
          {calls.map((c, i) => (
            <li key={i} className={c.ok ? "" : "fail"}>
              <code>
                {c.name}({argsText(c.args)})
              </code>
              <span className="trace-sum">
                {c.ok ? "→ " : "✕ "}
                {c.summary}
              </span>
              <span className="trace-ms">{c.ms} ms</span>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
