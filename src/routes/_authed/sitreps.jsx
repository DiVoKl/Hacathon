import { useEffect, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { useServerFn } from "@tanstack/react-start";
import ReactMarkdown from "react-markdown";
import { FileText, Copy, Printer, Download, RefreshCw } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { useOps } from "@/lib/OpsContext";
import { useI18n } from "@/lib/i18n";
import { generateSitrep } from "@/lib/server-fns";
import { buildRuleBasedSitrep } from "@/lib/sitrep";
import { base44 } from "@/api/base44Client";

export const Route = createFileRoute("/_authed/sitreps")({
  head: () => ({ meta: [{ title: "Situation Reports — NEXUS" }] }),
  component: SitrepsPage,
});

function SitrepsPage() {
  const ops = useOps();
  const { t, lang, locale } = useI18n();
  const generate = useServerFn(generateSitrep);
  const [reports, setReports] = useState([]);
  const [current, setCurrent] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = async () => {
    try {
      const res = await base44.entities.SituationReport.list("-generated_at", 20);
      const rows = Array.isArray(res) ? res : res?.items || [];
      setReports(rows);
      if (rows.length && !current) setCurrent(rows[0]);
    } catch {
      setReports([]);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const run = async () => {
    setBusy(true);
    try {
      let content;
      let source = "ai";
      try {
        const res = await generate({ data: { lang } });
        content = res.content;
        if (!content) throw new Error("empty");
      } catch {
        content = buildRuleBasedSitrep(ops, lang);
        source = "rule_based";
      }
      const created = await base44.entities.SituationReport.create({
        title: `${t("sit.title")} — ${new Date().toISOString().slice(0, 16).replace("T", " ")}`,
        content,
        generated_at: new Date().toISOString(),
        generated_by: ops.user?.full_name || ops.user?.email || "NEXUS",
        source,
        incident_count: ops.incidents.filter((i) => i.status !== "resolved").length,
        critical_count: ops.incidents.filter((i) => i.severity === "critical" && i.status !== "resolved").length,
        is_simulated: false,
      });
      setCurrent(created);
      setReports((prev) => [created, ...prev.filter((r) => r.id !== created.id)]);
      toast.success(source === "ai" ? t("ai.live") : t("ai.rule_based"));
    } finally {
      setBusy(false);
    }
  };

  const copy = async () => {
    if (!current) return;
    await navigator.clipboard.writeText(current.content || "");
    toast.success(t("common.copy"));
  };

  const print = () => {
    if (!current) return;
    const w = window.open("", "_blank");
    if (!w) return;
    w.document.write(
      `<html><head><title>${current.title}</title><style>body{font-family:system-ui,sans-serif;padding:36px;max-width:820px;margin:auto;white-space:pre-wrap;line-height:1.55;font-size:13px;color:#111}</style></head><body>${(current.content || "").replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]))}</body></html>`
    );
    w.document.close();
    w.print();
  };

  const download = () => {
    if (!current) return;
    const blob = new Blob([current.content || ""], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${current.title.replace(/[^\w\u0590-\u05FF-]+/g, "_")}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-end gap-2">
        <div>
          <h1 className="font-heading text-lg font-bold leading-tight">{t("sit.title")}</h1>
          <p className="text-[11px] text-muted-foreground">{t("sit.subtitle")}</p>
        </div>
        <Button size="sm" className="ms-auto gap-1" onClick={run} disabled={busy}>
          <RefreshCw className={`h-3.5 w-3.5 ${busy ? "animate-spin" : ""}`} />
          {busy ? t("sit.generating") : t("sit.generate")}
        </Button>
      </div>

      <div className="grid gap-2.5 lg:grid-cols-[1fr_260px]">
        <section className="rounded-lg border border-border bg-card/70">
          <div className="flex flex-wrap items-center gap-1.5 border-b border-border px-3 py-2">
            <FileText className="h-3.5 w-3.5 text-primary" />
            <h2 className="truncate text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
              {current ? current.title : t("sit.latest")}
            </h2>
            {current ? (
              <span
                className={`rounded border px-1.5 py-px text-[9px] font-semibold uppercase ${
                  current.source === "ai" ? "border-primary/45 bg-primary/10 text-primary" : "border-sev-medium/45 bg-sev-medium/10 text-sev-medium"
                }`}
              >
                {current.source === "ai" ? t("ai.live") : t("ai.rule_based")}
              </span>
            ) : null}
            <div className="ms-auto flex gap-1">
              <Button size="sm" variant="ghost" className="h-7 gap-1 px-2 text-[10px]" onClick={copy} disabled={!current}>
                <Copy className="h-3 w-3" /> {t("common.copy")}
              </Button>
              <Button size="sm" variant="ghost" className="h-7 gap-1 px-2 text-[10px]" onClick={print} disabled={!current}>
                <Printer className="h-3 w-3" /> {t("common.print")}
              </Button>
              <Button size="sm" variant="ghost" className="h-7 gap-1 px-2 text-[10px]" onClick={download} disabled={!current}>
                <Download className="h-3 w-3" /> {t("common.export")}
              </Button>
            </div>
          </div>
          <div className="max-h-[calc(100vh-240px)] overflow-y-auto p-4 scroll-thin">
            {current ? (
              <article className="space-y-2 text-[12.5px] leading-relaxed">
                <ReactMarkdown
                  components={{
                    h1: ({ children }) => <h1 className="font-heading text-base font-bold">{children}</h1>,
                    h2: ({ children }) => (
                      <h2 className="mt-3 border-b border-border/60 pb-0.5 text-[11px] font-bold uppercase tracking-[0.12em] text-primary">{children}</h2>
                    ),
                    ul: ({ children }) => <ul className="ms-4 list-disc space-y-0.5">{children}</ul>,
                    li: ({ children }) => <li className="text-[12px] leading-snug">{children}</li>,
                    strong: ({ children }) => <strong className="font-semibold">{children}</strong>,
                    p: ({ children }) => <p className="text-[12.5px] leading-relaxed">{children}</p>,
                  }}
                >
                  {current.content || ""}
                </ReactMarkdown>
              </article>
            ) : (
              <p className="py-10 text-center text-xs text-muted-foreground">{t("sit.generate")}</p>
            )}
          </div>
        </section>

        <section className="rounded-lg border border-border bg-card/60">
          <h2 className="border-b border-border px-3 py-2 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
            {t("sit.history")}
          </h2>
          {reports.length === 0 ? (
            <p className="p-4 text-center text-[11px] text-muted-foreground">{t("common.no_data")}</p>
          ) : (
            <ul>
              {reports.map((r) => (
                <li key={r.id}>
                  <button
                    onClick={() => setCurrent(r)}
                    className={`w-full border-b border-border/50 px-3 py-2 text-start transition-colors last:border-0 hover:bg-accent/60 ${
                      current?.id === r.id ? "bg-primary/10" : ""
                    }`}
                  >
                    <div className="truncate text-[11.5px] font-medium">{r.title}</div>
                    <div className="text-[10px] text-muted-foreground">
                      {new Date(r.generated_at).toLocaleString(locale, { timeZone: "Asia/Jerusalem", day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" })}
                      {r.source === "rule_based" ? ` · ${t("ai.rule_based")}` : ""}
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}