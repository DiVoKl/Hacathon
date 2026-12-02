import { useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { useServerFn } from "@tanstack/react-start";
import { Sparkles, Send, ShieldCheck } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import RecommendationCard from "@/components/assistant/RecommendationCard";
import DecisionCompare from "@/components/assistant/DecisionCompare";
import { useOps } from "@/lib/OpsContext";
import { useI18n } from "@/lib/i18n";
import { askCrisisAssistant } from "@/lib/server-fns";
import { ruleBasedAnswer } from "@/lib/ruleEngine";
import { createTasksFromRecommendation, logEvent } from "@/lib/incidentOps";
import { base44 } from "@/api/base44Client";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/_authed/assistant")({
  head: () => ({ meta: [{ title: "AI Crisis Assistant — NEXUS" }] }),
  component: AssistantPage,
});

const QUESTIONS = ["ai.q1", "ai.q2", "ai.q3", "ai.q4", "ai.q5", "ai.q6", "ai.q7", "ai.q8"];

function AssistantPage() {
  const ops = useOps();
  const { t, lang } = useI18n();
  const ask = useServerFn(askCrisisAssistant);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [compareRec, setCompareRec] = useState(null);

  const fastest = Math.min(
    ...ops.resources.filter((r) => r.status === "available").map((r) => r.deployment_minutes || 30),
    60
  );

  const run = async (q) => {
    const text = (q || question).trim();
    if (!text) return;
    setQuestion(text);
    setLoading(true);
    try {
      const res = await ask({ data: { question: text, lang } });
      setResult({ ...res, question: text });
      if (res.recommendations?.length) {
        await base44.entities.Recommendation.bulkCreate(
          res.recommendations.map((r) => ({
            title: r.title,
            action: r.action,
            reasoning: r.reasoning,
            incident_codes: r.incident_codes || [],
            expected_benefit: r.expected_benefit || "",
            required_resources: r.required_resources || "",
            risks: r.risks || "",
            confidence: Number(r.confidence) || 60,
            alternative: r.alternative || "",
            status: "pending",
            source: "ai",
            question: text,
            is_simulated: false,
          }))
        );
        await ops.refresh();
      }
    } catch {
      const fallback = ruleBasedAnswer(ops, text, lang);
      setResult(fallback);
      toast.info(t("ai.rule_based"));
    } finally {
      setLoading(false);
    }
  };

  const decide = async (rec, decision, rationale, modifiedAction) => {
    if (!ops.permissions.approve) {
      toast.error(t("role.observer"));
      return;
    }
    const status = decision === "inaction" ? "rejected" : decision;
    if (rec.id) {
      await base44.entities.Recommendation.update(rec.id, {
        status: status === "modified" ? "modified" : status,
        ...(modifiedAction ? { action: modifiedAction } : {}),
      });
    }
    await base44.entities.CommanderDecision.create({
      recommendation_id: rec.id || "",
      recommendation_title: rec.title,
      decision: status,
      rationale: rationale || "",
      modified_action: modifiedAction || "",
      decided_by: ops.user?.full_name || ops.user?.email || "Commander",
      decided_at: new Date().toISOString(),
      is_simulated: rec.is_simulated || false,
    });
    if (status === "approved" || status === "converted") {
      await createTasksFromRecommendation({ ...rec, action: modifiedAction || rec.action }, ops.user);
    }
    await logEvent({
      event_type: "decision",
      title: `Decision ${status}: ${rec.title}`,
      description: rationale || "",
      severity: "medium",
      actor: ops.user?.full_name || ops.user?.email || "Commander",
      is_simulated: rec.is_simulated || false,
    });
    await ops.refresh();
    toast.success(t("ai.decided"));
  };

  const pending = ops.recommendations.filter((r) => r.status === "pending");
  const decided = ops.recommendations.filter((r) => r.status !== "pending").slice(0, 6);

  return (
    <div className="space-y-2.5">
      <div>
        <h1 className="font-heading text-lg font-bold leading-tight">{t("ai.title")}</h1>
        <p className="text-[11px] text-muted-foreground">{t("ai.subtitle")}</p>
      </div>

      <div className="grid gap-2.5 xl:grid-cols-[1fr_420px]">
        <div className="space-y-2.5">
          <div className="rounded-lg border border-primary/25 bg-gradient-to-b from-primary/[0.06] to-transparent p-3">
            <div className="flex items-end gap-2">
              <Textarea
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder={t("ai.placeholder")}
                rows={2}
                className="min-h-[56px] resize-none text-[12.5px]"
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    run();
                  }
                }}
              />
              <Button onClick={() => run()} disabled={loading} className="h-[56px] gap-1 px-3">
                <Send className="h-4 w-4" /> {t("ai.send")}
              </Button>
            </div>
            <div className="mt-2 flex flex-wrap gap-1">
              {QUESTIONS.map((k) => (
                <button
                  key={k}
                  onClick={() => run(t(k))}
                  className="rounded-full border border-border bg-background/60 px-2 py-0.5 text-[10px] text-muted-foreground transition-colors hover:border-primary/40 hover:text-primary"
                >
                  {t(k)}
                </button>
              ))}
            </div>
          </div>

          {loading ? (
            <div className="flex items-center gap-2 rounded-lg border border-border bg-card/60 p-4 text-[12px] text-muted-foreground">
              <Sparkles className="h-4 w-4 animate-pulse text-primary" /> {t("ai.thinking")}
            </div>
          ) : null}

          {result ? (
            <section className="rounded-lg border border-border bg-card/70 p-3">
              <div className="mb-1.5 flex items-center gap-1.5">
                <span
                  className={cn(
                    "rounded border px-1.5 py-px text-[9px] font-semibold uppercase tracking-[0.1em]",
                    result.source === "ai"
                      ? "border-primary/45 bg-primary/10 text-primary"
                      : "border-sev-medium/45 bg-sev-medium/10 text-sev-medium"
                  )}
                >
                  {result.source === "ai" ? t("ai.live") : t("ai.rule_based")}
                </span>
                <span className="truncate text-[10px] text-muted-foreground">{result.question}</span>
              </div>
              <p className="text-[12.5px] leading-relaxed text-foreground/90">{result.assessment}</p>
              {result.priorities?.length ? (
                <div className="mt-2">
                  <h4 className="text-[9.5px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">{t("dash.kpi_risk")}</h4>
                  <ul className="mt-1 space-y-0.5">
                    {result.priorities.map((p, i) => (
                      <li key={i} className="flex gap-1.5 text-[11.5px]">
                        <span className="tnum text-muted-foreground">{i + 1}.</span>
                        <span>{p}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}
              {result.missing_information?.length ? (
                <div className="mt-2 rounded border border-sev-medium/35 bg-sev-medium/5 p-2">
                  <h4 className="text-[9.5px] font-semibold uppercase tracking-[0.12em] text-sev-medium">{t("sit.missing")}</h4>
                  <ul className="mt-0.5 space-y-0.5 text-[11px] text-foreground/85">
                    {result.missing_information.map((m, i) => <li key={i}>· {m}</li>)}
                  </ul>
                </div>
              ) : null}
            </section>
          ) : null}

          <div className="space-y-2">
            <h2 className="text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
              {t("ai.recommendation")} · {pending.length}
            </h2>
            {pending.length === 0 ? (
              <p className="rounded-lg border border-dashed border-border p-4 text-center text-[11.5px] text-muted-foreground">
                {t("ai.no_recommendations")} — {t("ai.empty")}
              </p>
            ) : (
              pending.map((rec) => (
                <RecommendationCard
                  key={rec.id || rec.title}
                  rec={rec}
                  onDecide={decide}
                  canDecide={ops.permissions.approve}
                  onCompare={setCompareRec}
                />
              ))
            )}
          </div>
        </div>

        <div className="space-y-2.5">
          <section className="rounded-lg border border-border bg-card/60 p-2.5">
            <h2 className="mb-1.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">{t("dec.compare")}</h2>
            <DecisionCompare rec={compareRec || pending[0]} fastest={fastest} onSelect={(key, option) => decide(compareRec || pending[0], key, `${t("dec.option")} ${option.label}: ${option.title}`)} />
          </section>

          <section className="rounded-lg border border-border bg-card/60 p-2.5">
            <h2 className="mb-1.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">{t("dec.title")}</h2>
            {decided.length === 0 ? (
              <p className="text-[11px] text-muted-foreground">{t("common.no_data")}</p>
            ) : (
              <ul className="space-y-1.5">
                {decided.map((d) => (
                  <li key={d.id || d.title} className="border-b border-border/50 pb-1.5 last:border-0 last:pb-0">
                    <div className="flex items-center gap-1.5">
                      <span className="rounded bg-muted px-1 py-px text-[9px] font-semibold uppercase text-muted-foreground">{d.status}</span>
                      <span className="truncate text-[11px] font-medium">{d.title}</span>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <div className="flex items-start gap-1.5 rounded-lg border border-border bg-card/40 p-2.5 text-[10.5px] leading-snug text-muted-foreground">
            <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-sev-ok" />
            {t("ai.human_control")}
          </div>
        </div>
      </div>
    </div>
  );
}