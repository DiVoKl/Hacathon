import { ASSET_CATEGORIES, ASSET_CATEGORY_LABEL } from "@/lib/israelGeo";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

export default function MapFilters({ active, onToggle, onAll, counts = {} }) {
  const { lang, t } = useI18n();
  const all = active.length === ASSET_CATEGORIES.length;

  return (
    <div className="flex flex-wrap items-center gap-1">
      <button
        type="button"
        onClick={onAll}
        className={cn(
          "rounded border px-1.5 py-0.5 text-[10px] transition-colors",
          all ? "border-primary/50 bg-primary/15 text-primary" : "border-border text-muted-foreground hover:bg-accent"
        )}
      >
        {t("map.all_categories")}
      </button>
      {ASSET_CATEGORIES.map((category) => {
        const on = active.includes(category);
        return (
          <button
            key={category}
            type="button"
            onClick={() => onToggle(category)}
            className={cn(
              "rounded border px-1.5 py-0.5 text-[10px] transition-colors",
              on ? "border-primary/50 bg-primary/15 text-primary" : "border-border text-muted-foreground hover:bg-accent"
            )}
          >
            {ASSET_CATEGORY_LABEL[category][lang]}
            {counts[category] ? <span className="tnum ms-1 opacity-60">{counts[category]}</span> : null}
          </button>
        );
      })}
    </div>
  );
}