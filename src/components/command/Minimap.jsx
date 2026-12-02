import { ISRAEL_PATH, projectPoint } from "@/lib/geo";
import { SEV_COLOR } from "@/components/command/SeverityBadge";
import { cn } from "@/lib/utils";

export default function MiniMap({ incidents = [], assets = [], className, onSelect }) {
  const active = incidents.filter((i) => i.status !== "resolved" && i.lat != null);
  return (
    <div className={cn("relative h-full w-full overflow-hidden rounded-md bg-background/60 grid-bg", className)}>
      <svg viewBox="0 0 100 100" preserveAspectRatio="xMidYMid meet" className="absolute inset-0 h-full w-full">
        <path d={ISRAEL_PATH} fill="hsl(var(--primary) / 0.08)" stroke="hsl(var(--primary) / 0.45)" strokeWidth="0.5" />
        {assets.slice(0, 10).map((a) =>
          a.lat != null ? (
            <rect
              key={a.id || a.name}
              x={projectPoint(a.lat, a.lng).x - 0.9}
              y={projectPoint(a.lat, a.lng).y - 0.9}
              width="1.8"
              height="1.8"
              fill="hsl(var(--sev-info) / 0.55)"
            />
          ) : null
        )}
        {active.map((i) => {
          const { x, y } = projectPoint(i.lat, i.lng);
          const color = SEV_COLOR[i.severity] || SEV_COLOR.info;
          return (
            <g key={i.id || i.incident_code} className={onSelect ? "cursor-pointer" : ""} onClick={() => onSelect?.(i)}>
              {i.severity === "critical" && (
                <circle cx={x} cy={y} r="2.6" fill={color} opacity="0.35" className="pulse-ring" style={{ transformOrigin: `${x}px ${y}px` }} />
              )}
              <circle cx={x} cy={y} r="1.6" fill={color} stroke="hsl(var(--background))" strokeWidth="0.4" />
            </g>
          );
        })}
      </svg>
      <div className="pointer-events-none absolute bottom-2 start-2 rounded border border-border/70 bg-background/80 px-1.5 py-0.5 text-[9px] uppercase tracking-[0.14em] text-muted-foreground">
        {active.length} active
      </div>
    </div>
  );
}