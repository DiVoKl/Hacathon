import { useState } from "react";
import { SEV_COLOR } from "@/components/command/SeverityBadge";
import { effectiveScore } from "@/lib/risk";
import { cn } from "@/lib/utils";

export default function CorrelationGraph({ incidents, relationships, onSelectNode, className }) {
  const [active, setActive] = useState(null);
  const nodes = incidents.filter((i) => i.status !== "resolved").slice(0, 10);
  const ids = new Set(nodes.map((n) => n.incident_code));
  const edges = relationships.filter((r) => ids.has(r.source_incident_id) && ids.has(r.target_incident_id) && r.verification !== "rejected");

  const pos = (idx) => {
    const angle = (2 * Math.PI * idx) / Math.max(nodes.length, 1) - Math.PI / 2;
    const radius = nodes.length > 6 ? 36 : 30;
    return { x: 50 + radius * Math.cos(angle), y: 50 + radius * Math.sin(angle) };
  };
  const posOf = (code) => {
    const idx = nodes.findIndex((n) => n.incident_code === code);
    return idx < 0 ? null : pos(idx);
  };

  return (
    <div className={cn("relative h-full w-full overflow-hidden rounded-lg border border-border bg-background grid-bg", className)}>
      <svg viewBox="0 0 100 100" preserveAspectRatio="xMidYMid meet" className="h-full w-full">
        {edges.map((e, idx) => {
          const a = posOf(e.source_incident_id);
          const b = posOf(e.target_incident_id);
          if (!a || !b) return null;
          const dim = active && active !== e.source_incident_id && active !== e.target_incident_id;
          return (
            <g key={idx}>
              <line
                x1={a.x}
                y1={a.y}
                x2={b.x}
                y2={b.y}
                stroke={e.verification === "confirmed" ? "hsl(var(--primary))" : "hsl(var(--sev-medium))"}
                strokeOpacity={dim ? 0.12 : e.verification === "confirmed" ? 0.8 : 0.45}
                strokeWidth={e.verification === "confirmed" ? 0.55 : 0.35}
                strokeDasharray={e.verification === "confirmed" ? "0" : "1.6 1.4"}
              />
              <text
                x={(a.x + b.x) / 2}
                y={(a.y + b.y) / 2 - 0.8}
                textAnchor="middle"
                className="fill-current text-[2.4px]"
                style={{ opacity: dim ? 0.15 : 0.75 }}
              >
                {e.confidence}%
              </text>
            </g>
          );
        })}
        {nodes.map((n, idx) => {
          const p = pos(idx);
          const dim = active && active !== n.incident_code;
          return (
            <g
              key={n.incident_code}
              className="cursor-pointer"
              onClick={() => { setActive(n.incident_code); onSelectNode?.(n); }}
              style={{ opacity: dim ? 0.45 : 1 }}
            >
              <circle cx={p.x} cy={p.y} r={4.6} fill="hsl(var(--card))" stroke={SEV_COLOR[n.severity] || SEV_COLOR.info} strokeWidth="0.7" />
              <text x={p.x} y={p.y + 1} textAnchor="middle" className="fill-current text-[2.6px] font-semibold">
                {effectiveScore(n).score}
              </text>
              <text x={p.x} y={p.y + 7.4} textAnchor="middle" className="fill-current text-[2.3px]" style={{ opacity: 0.7 }}>
                {n.incident_code}
              </text>
            </g>
          );
        })}
      </svg>
      <div className="pointer-events-none absolute bottom-2 start-2 flex flex-col gap-0.5 rounded border border-border/70 bg-background/85 px-2 py-1 text-[9px] text-muted-foreground">
        <span className="flex items-center gap-1"><span className="h-px w-4 bg-primary" /> confirmed</span>
        <span className="flex items-center gap-1"><span className="h-px w-4 border-t border-dashed border-sev-medium" /> suggested</span>
      </div>
    </div>
  );
}