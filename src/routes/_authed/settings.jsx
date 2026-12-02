import { useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { useServerFn } from "@tanstack/react-start";
import { User, Languages, Palette, Database, ShieldCheck, Check } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useOps } from "@/lib/OpsContext";
import { useI18n } from "@/lib/i18n";
import { useTheme } from "@/lib/theme";
import { useAuth } from "@/lib/AuthContext";
import { OPS_ROLES, ROLE_PERMISSIONS } from "@/lib/nav";
import { seedDemoData } from "@/lib/server-fns";
import { base44 } from "@/api/base44Client";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/_authed/settings")({
  head: () => ({ meta: [{ title: "Settings — NEXUS" }] }),
  component: SettingsPage,
});

function SettingsPage() {
  const { opsRole, user, refresh, usingDemo } = useOps();
  const { t, lang, setLang } = useI18n();
  const { theme, setTheme } = useTheme();
  const auth = useAuth();
  const seed = useServerFn(seedDemoData);
  const [busy, setBusy] = useState(false);
  const [role, setRole] = useState(opsRole);

  const saveRole = async (value) => {
    setRole(value);
    await base44.auth.updateMe({ ops_role: value });
    await auth.refresh();
    await refresh();
    toast.success(t("common.saved"));
  };

  const runSeed = async () => {
    setBusy(true);
    try {
      const res = await seed();
      if (res?.seeded) toast.success(t("set.seeded"));
      else toast.info(`${t("common.total")}: ${res?.incidents || 0}`);
      await refresh({ force: true });
    } catch {
      toast.error(t("common.error"));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-2.5">
      <div>
        <h1 className="font-heading text-lg font-bold leading-tight">{t("set.title")}</h1>
        <p className="text-[11px] text-muted-foreground">{t("set.subtitle")}</p>
      </div>

      <div className="grid gap-2.5 lg:grid-cols-2">
        <section className="rounded-lg border border-border bg-card/70 p-3">
          <h2 className="mb-2 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
            <User className="h-3.5 w-3.5 text-primary" /> {t("set.profile")}
          </h2>
          <div className="space-y-2 text-[12px]">
            <div className="flex justify-between border-b border-border/50 pb-1.5">
              <span className="text-muted-foreground">{t("common.name")}</span>
              <span className="font-medium">{user?.full_name || "—"}</span>
            </div>
            <div className="flex justify-between border-b border-border/50 pb-1.5">
              <span className="text-muted-foreground">Email</span>
              <span className="font-medium">{user?.email}</span>
            </div>
            <div className="flex items-center justify-between gap-2">
              <span className="text-muted-foreground">{t("set.ops_role")}</span>
              <Select value={role} onValueChange={saveRole}>
                <SelectTrigger className="h-8 w-[220px] text-[11.5px]"><SelectValue /></SelectTrigger>
                <SelectContent>
                  {OPS_ROLES.map((r) => <SelectItem key={r} value={r}>{t(`role.${r}`)}</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
          </div>
          <div className="mt-2 rounded border border-border/60 bg-background/40 p-2">
            <table className="w-full text-[10.5px]">
              <thead>
                <tr className="text-muted-foreground">
                  <th className="text-start font-medium">{t("set.ops_role")}</th>
                  <th className="font-medium">{t("common.approve")}</th>
                  <th className="font-medium">{t("common.edit")}</th>
                  <th className="font-medium">{t("common.create")}</th>
                  <th className="font-medium">{t("common.assign")}</th>
                </tr>
              </thead>
              <tbody>
                {OPS_ROLES.map((r) => (
                  <tr key={r} className={cn(r === role && "text-primary")}>
                    <td className="py-0.5 text-start">{t(`role.${r}`)}</td>
                    {["approve", "edit", "create", "assign"].map((p) => (
                      <td key={p} className="text-center">
                        {ROLE_PERMISSIONS[r][p] ? <Check className="mx-auto h-3 w-3 text-sev-ok" /> : <span className="text-muted-foreground/40">—</span>}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <div className="space-y-2.5">
          <section className="rounded-lg border border-border bg-card/70 p-3">
            <h2 className="mb-2 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
              <Languages className="h-3.5 w-3.5 text-primary" /> {t("set.language")}
            </h2>
            <div className="flex gap-1.5">
              {[
                { key: "en", label: "English" },
                { key: "he", label: "עברית" },
              ].map((l) => (
                <button
                  key={l.key}
                  onClick={() => setLang(l.key)}
                  className={cn(
                    "flex-1 rounded border px-3 py-2 text-[12px] transition-colors",
                    lang === l.key ? "border-primary/50 bg-primary/15 font-semibold text-primary" : "border-border text-muted-foreground hover:bg-accent"
                  )}
                >
                  {l.label}
                </button>
              ))}
            </div>
          </section>

          <section className="rounded-lg border border-border bg-card/70 p-3">
            <h2 className="mb-2 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
              <Palette className="h-3.5 w-3.5 text-primary" /> {t("set.appearance")}
            </h2>
            <div className="flex gap-1.5">
              {["dark", "light"].map((th) => (
                <button
                  key={th}
                  onClick={() => setTheme(th)}
                  className={cn(
                    "flex-1 rounded border px-3 py-2 text-[12px] capitalize transition-colors",
                    theme === th ? "border-primary/50 bg-primary/15 font-semibold text-primary" : "border-border text-muted-foreground hover:bg-accent"
                  )}
                >
                  {th}
                </button>
              ))}
            </div>
          </section>

          <section className="rounded-lg border border-border bg-card/70 p-3">
            <h2 className="mb-2 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
              <Database className="h-3.5 w-3.5 text-primary" /> {t("set.data")}
            </h2>
            <p className="text-[11px] text-muted-foreground">{t("set.seed_desc")}</p>
            <div className="mt-2 flex items-center gap-2">
              <Button size="sm" onClick={runSeed} disabled={busy}>{busy ? "…" : t("set.seed")}</Button>
              <span className="text-[10px] uppercase tracking-[0.1em] text-muted-foreground">
                {usingDemo ? t("app.demo_data") : t("app.live_data")}
              </span>
            </div>
          </section>

          <section className="rounded-lg border border-border bg-card/70 p-3">
            <h2 className="mb-1 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
              <ShieldCheck className="h-3.5 w-3.5 text-sev-ok" /> {t("set.audit")}
            </h2>
            <p className="text-[10.5px] leading-snug text-muted-foreground">
              {t("tl.subtitle")} — {t("tl.immutable")}.
            </p>
          </section>
        </div>
      </div>
    </div>
  );
}