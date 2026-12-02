import { cn } from "@/lib/utils";

export default function Panel({ title, subtitle, icon: Icon, action, className, bodyClassName, children }) {
  return (
    <section className={cn("flex min-h-0 flex-col rounded-lg border border-border bg-card/70", className)}>
      <header className="flex shrink-0 items-center gap-2 border-b border-border/70 px-3 py-2">
        {Icon ? <Icon className="h-3.5 w-3.5 shrink-0 text-primary" /> : null}
        <h2 className="truncate text-[10.5px] font-semibold uppercase tracking-[0.16em] text-muted-foreground">{title}</h2>
        {subtitle ? <span className="truncate text-[10px] text-muted-foreground/60">{subtitle}</span> : null}
        {action ? <div className="ms-auto flex shrink-0 items-center gap-1">{action}</div> : null}
      </header>
      <div className={cn("min-h-0 flex-1", bodyClassName || "p-3")}>{children}</div>
    </section>
  );
}