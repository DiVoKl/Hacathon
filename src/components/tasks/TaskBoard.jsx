import { DragDropContext, Draggable, Droppable } from "@hello-pangea/dnd";
import { AlertTriangle, Clock } from "lucide-react";
import SeverityBadge from "@/components/command/SeverityBadge";
import { useI18n } from "@/lib/i18n";
import { ACTIVE_TASK_STATUSES, TASK_STATUSES } from "@/lib/tasks";
import { cn } from "@/lib/utils";

export default function TaskBoard({ tasks, onMove, onSelect }) {
  const { t } = useI18n();

  const handleEnd = (result) => {
    if (!result.destination) return;
    const status = result.destination.droppableId;
    const task = tasks.find((x) => (x.id || x.title) === result.draggableId);
    if (task) onMove(task, status);
  };

  return (
    <DragDropContext onDragEnd={handleEnd}>
      <div className="grid gap-2 sm:grid-cols-2 md:grid-cols-3 xl:grid-cols-6">
        {TASK_STATUSES.map((col) => {
          const items = tasks.filter((x) => x.status === col);
          return (
            <Droppable droppableId={col} key={col}>
              {(provided, snapshot) => (
                <div
                  ref={provided.innerRef}
                  {...provided.droppableProps}
                  className={cn(
                    "min-h-[160px] rounded-lg border border-border bg-card/50 p-2 transition-colors",
                    snapshot.isDraggingOver && "border-primary/50 bg-primary/5"
                  )}
                >
                  <div className="mb-1.5 flex items-center justify-between px-0.5">
                    <span className="text-[9.5px] font-semibold uppercase tracking-[0.13em] text-muted-foreground">
                      {t(`taskstat.${col}`)}
                    </span>
                    <span className="tnum rounded bg-muted px-1 text-[9.5px] font-semibold text-muted-foreground">{items.length}</span>
                  </div>
                  <div className="space-y-1.5">
                    {items.map((task, idx) => {
                      const overdue = task.due_at && new Date(task.due_at).getTime() < Date.now() && ACTIVE_TASK_STATUSES.includes(task.status);
                      return (
                        <Draggable draggableId={task.id || task.title} index={idx} key={task.id || task.title}>
                          {(drag) => (
                            <div
                              ref={drag.innerRef}
                              {...drag.draggableProps}
                              {...drag.dragHandleProps}
                              onClick={() => onSelect?.(task)}
                              className="cursor-grab rounded-md border border-border bg-background/80 p-2 shadow-sm transition-colors hover:border-primary/40 active:cursor-grabbing"
                            >
                              <div className="flex items-start gap-1">
                                {overdue ? <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0 text-sev-critical" /> : null}
                                <p className="text-[11.5px] font-medium leading-tight">{task.title}</p>
                              </div>
                              <div className="mt-1.5 flex flex-wrap items-center gap-1">
                                <SeverityBadge level={task.priority} />
                                {task.incident_code ? (
                                  <span className="tnum font-mono text-[9px] text-muted-foreground">{task.incident_code}</span>
                                ) : null}
                              </div>
                              <div className="mt-1 flex items-center gap-1 text-[9.5px] text-muted-foreground">
                                <Clock className="h-2.5 w-2.5" />
                                <span className="truncate">{task.assigned_team || t("common.unassigned")}</span>
                                <span className="tnum ms-auto">{task.completion || 0}%</span>
                              </div>
                              {task.blocker ? (
                                <p className="mt-1 truncate text-[9.5px] text-sev-critical">{task.blocker}</p>
                              ) : null}
                              <div className="mt-1 h-1 overflow-hidden rounded-full bg-muted">
                                <div className="h-full rounded-full bg-primary/70" style={{ width: `${task.completion || 0}%` }} />
                              </div>
                            </div>
                          )}
                        </Draggable>
                      );
                    })}
                    {provided.placeholder}
                  </div>
                </div>
              )}
            </Droppable>
          );
        })}
      </div>
    </DragDropContext>
  );
}