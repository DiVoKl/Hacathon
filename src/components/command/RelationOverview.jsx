import { Link } from "@tanstack/react-router";
import { Network, ArrowRight } from "lucide-react";
import Panel from "@/components/command/Panel";
import { useOps } from "@/lib/OpsContext";
import { useI18n } from "@/lib/i18n";
import { effectiveScore } from "@/lib/risk";
import { SEV_COLOR } from "@/components/command/SeverityBadge";

export default function RelationOverview() {
  const { incidents, relationships } = useOps();
  const { t } = useI18n();

  const nodes = incidents
    .filter((i) => i.status !== "resolved")
    .sort((a, b) => effectiveScore(b).score - effectiveScore(a).score)
    .slice(0, 7);

  const ids = new Set(nodes.map((n) => n.incident_code));
  const edges = relationships.filter(
    (r) => ids.has(r.source_incident_id) && ids.has(r.target_incident_id) && r.verification !== "rejected"
  );

  const pos = (idx) => {
    const angle = (2 * Math.PI * idx) / nodes.length - Math.PI / 2;
    return { x: 50 + 36 * Math.cos(angle), y: 50 + 36 * Math.sin(angle) };
  };
  const positionOf = (code) => {
    const idx = nodes.findIndex((n) => n.incident_code === code);
    return idx < 0 ? null : pos(idx);
  };

  return (
    <Panel
      title={t("dash.relations")}
      icon={Network}
      subtitle={`${edges.length}`}
      action={
        <Link to="/correlation" className="flex items-center gap-1 text-[10px] font-medium text-primary hover:underline">
          {t("common.view_all")} <ArrowRight className="h-3 w-3 rtl:rotate-180" />
        </Link>
      }
      bodyClassName="p-0"
    >
      <div className="h-[190px] w-full">
        <svg viewBox="0 0 100 100" preserveAspectRatio="xMidYMid meet" className="h-full w-full">
          {edges.map((e, idx) => {
            const a = positionOf(e.source_incident_id);
            const b = positionOf(e.target_incident_id);
            if (!a || !b) return null;
            return (
              <line
                key={idx}
                x1={a.x}
                y1={a.y}
                x2={b.x}
                y2={b.y}
                stroke={e.verification === "confirmed" ? "hsl(var(--primary))" : "hsl(var(--muted-foreground))"}
                strokeOpacity={e.verification === "confirmed" ? 0.65 : 0.3}
                strokeWidth={e.verification === "confirmed" ? 0.5 : 0.35}
                strokeDasharray={e.verification === "confirmed" ? "0" : "1.5 1.5"}
              />
            );
          })}
          {nodes.map((n, idx) => {
            const p = pos(idx);
            return (
              <g key={n.incident_code}>
                <circle cx={p.x} cy={p.y} r="3.2" fill={SEV_COLOR[n.severity] || SEV_COLOR.info} opacity="0.9" />
                <text x={p.x} y={p.y + 7.4} textAnchor="middle" className="fill-current text-[2.6px] text-muted-foreground">
                  {n.incident_code?.slice(-4)}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
    </Panel>
  );
}