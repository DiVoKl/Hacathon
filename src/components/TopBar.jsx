import { useEffect, useState } from "react";
import { Link, useRouterState } from "@tanstack/react-router";
import {
  Bell,
  Menu,
  Moon,
  Sun,
  ShieldAlert,
  LogOut,
  Languages,
  Siren,
  Radio,
  User as UserIcon,
} from "lucide-react";
import { Sheet, SheetContent, SheetTrigger } from "@/components/ui/sheet";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Button } from "@/components/ui/button";
import SidebarNav from "@/components/SidebarNav";
import { useI18n } from "@/lib/i18n";
import { useTheme } from "@/lib/theme";
import { useOps } from "@/lib/OpsContext";
import { useAuth } from "@/lib/AuthContext";
import { cn } from "@/lib/utils";
import { DOT } from "@/components/command/SeverityBadge";

export default function TopBar() {
  const { t, lang, toggleLang, locale } = useI18n();
  const { theme, toggle } = useTheme();
  const { user, logout } = useAuth();
  const { incidents, notifications, opsRole } = useOps();
  const path = useRouterState({ select: (s) => s.location.pathname });
  const [now, setNow] = useState(null);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    setNow(new Date());
    const id = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(id);
  }, []);

  const active = incidents.filter((i) => i.status !== "resolved");
  const critical = active.filter((i) => i.severity === "critical");
  const unread = notifications.filter((n) => !n.read);

  const crisis = critical.length > 0 ? "critical" : active.length > 0 ? "elevated" : "normal";
  const alertLevel = critical.length > 2 ? "level1" : critical.length > 0 ? "level2" : active.length > 0 ? "level3" : "level4";
  const crisisTone = crisis === "critical" ? "sev-critical" : crisis === "elevated" ? "sev-medium" : "sev-ok";

  const time = now
    ? now.toLocaleTimeString(locale, { timeZone: "Asia/Jerusalem", hour12: false })
    : "--:--:--";
  const date = now
    ? now.toLocaleDateString(locale, { timeZone: "Asia/Jerusalem", day: "2-digit", month: "short", year: "numeric" })
    : "";

  return (
    <header className="sticky top-0 z-30 flex h-[60px] shrink-0 items-center gap-2 border-b border-border bg-background/90 px-2.5 backdrop-blur-md sm:px-4">
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetTrigger asChild>
          <Button variant="ghost" size="icon" className="lg:hidden" aria-label={t("top.menu")}>
            <Menu className="h-5 w-5" />
          </Button>
        </SheetTrigger>
        <SheetContent side="left" className="w-[260px] p-0">
          <div className="flex h-[60px] items-center gap-2.5 border-b border-border px-3.5">
            <ShieldAlert className="h-5 w-5 text-primary" />
            <div className="font-heading text-[15px] font-extrabold tracking-[0.06em]">NEXUS</div>
          </div>
          <SidebarNav path={path} onNavigate={() => setOpen(false)} />
        </SheetContent>
      </Sheet>

      <div
        className={cn(
          "hidden items-center gap-1.5 rounded border px-2 py-1 text-[10px] font-semibold uppercase tracking-[0.1em] sm:flex",
          crisis === "critical"
            ? "border-sev-critical/45 bg-sev-critical/12 text-sev-critical"
            : crisis === "elevated"
            ? "border-sev-medium/45 bg-sev-medium/12 text-sev-medium"
            : "border-sev-ok/45 bg-sev-ok/12 text-sev-ok"
        )}
      >
        <span className={cn("h-1.5 w-1.5 rounded-full", DOT[crisisTone.split("-")[1]])} />
        {t(`crisis.${crisis}`)}
      </div>

      <div className="hidden items-center gap-1.5 rounded border border-border bg-card/60 px-2 py-1 text-[10px] font-medium text-muted-foreground md:flex">
        <Radio className="h-3 w-3 text-primary" />
        {t(`alert.${alertLevel}`)}
      </div>

      <div className="ms-auto flex items-center gap-1.5">
        <div className="hidden flex-col items-end leading-tight md:flex">
          <span className="tnum font-mono text-[13px] font-medium">{time}</span>
          <span className="text-[9.5px] uppercase tracking-[0.1em] text-muted-foreground">{date}</span>
        </div>

        <div className="hidden items-center gap-1 sm:flex">
          <div className="flex items-center gap-1 rounded border border-border bg-card/60 px-1.5 py-1">
            <Siren className="h-3 w-3 text-sev-info" />
            <span className="tnum text-[11px] font-semibold">{active.length}</span>
            <span className="text-[9px] uppercase tracking-[0.1em] text-muted-foreground">{t("top.active")}</span>
          </div>
          <div className="flex items-center gap-1 rounded border border-sev-critical/35 bg-sev-critical/10 px-1.5 py-1">
            <span className="tnum text-[11px] font-semibold text-sev-critical">{critical.length}</span>
            <span className="text-[9px] uppercase tracking-[0.1em] text-sev-critical/80">{t("top.critical")}</span>
          </div>
        </div>

        <Popover>
          <PopoverTrigger asChild>
            <Button variant="ghost" size="icon" className="relative" aria-label={t("top.notifications")}>
              <Bell className="h-4 w-4" />
              {unread.length ? (
                <span className="absolute end-1.5 top-1.5 h-1.5 w-1.5 rounded-full bg-sev-critical" />
              ) : null}
            </Button>
          </PopoverTrigger>
          <PopoverContent align="end" className="w-80 p-0">
            <div className="border-b border-border px-3 py-2 text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
              {t("top.notifications")}
            </div>
            <div className="max-h-72 overflow-y-auto scroll-thin">
              {notifications.length === 0 ? (
                <p className="p-4 text-center text-xs text-muted-foreground">{t("top.no_notifications")}</p>
              ) : (
                notifications.slice(0, 8).map((n, idx) => (
                  <div key={n.id || idx} className="flex gap-2 border-b border-border/60 px-3 py-2 last:border-0">
                    <span className={cn("mt-1 h-1.5 w-1.5 shrink-0 rounded-full", DOT[n.severity] || DOT.info)} />
                    <div className="min-w-0">
                      <div className="truncate text-[12px] font-medium">{n.title}</div>
                      <div className="text-[11px] leading-snug text-muted-foreground">{n.message}</div>
                    </div>
                  </div>
                ))
              )}
            </div>
          </PopoverContent>
        </Popover>

        <Button variant="ghost" size="sm" className="gap-1 px-2 text-[11px] font-semibold" onClick={toggleLang}>
          <Languages className="h-4 w-4" />
          {lang === "en" ? "עב" : "EN"}
        </Button>

        <Button variant="ghost" size="icon" onClick={toggle} aria-label={t("top.theme")}>
          {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
        </Button>

        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" size="icon" className="rounded-full bg-muted" aria-label="account">
              <UserIcon className="h-4 w-4" />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-56">
            <DropdownMenuLabel className="font-normal">
              <div className="truncate text-sm font-medium">{user?.full_name || user?.email}</div>
              <div className="text-[11px] text-muted-foreground">{t(`role.${opsRole}`)}</div>
            </DropdownMenuLabel>
            <DropdownMenuSeparator />
            <DropdownMenuItem asChild>
              <Link to="/settings">{t("nav.settings")}</Link>
            </DropdownMenuItem>
            <DropdownMenuItem onClick={() => logout()}>
              <LogOut className="me-2 h-3.5 w-3.5" />
              {t("top.sign_out")}
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </header>
  );
}