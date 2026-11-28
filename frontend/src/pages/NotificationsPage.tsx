import { Link } from "react-router-dom";
import { Bell, CheckCheck, Inbox } from "lucide-react";
import { useApi } from "../hooks/useApi";
import { errorMessage, get, post } from "../lib/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { cn, relativeTime } from "../lib/format";
import { Button, Card, EmptyState, ErrorState, PageHeader, Skeleton } from "../components/ui";

const TYPE_TONE: Record<string, string> = {
  high_match: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
  new_job: "border-brand-500/30 bg-brand-500/10 text-brand-300",
  email_ready: "border-amber-500/30 bg-amber-500/10 text-amber-300",
  reply: "border-violet-500/30 bg-violet-500/10 text-violet-300",
};

export default function NotificationsPage() {
  const toast = useToast();
  const { setUnread } = useAuth();
  const { data, loading, error, reload } = useApi<any>(() => get("/notifications", { limit: 100 }), []);

  const markAll = async () => {
    try {
      await post("/notifications/read-all");
      setUnread(0);
      toast.success("All notifications marked read");
      await reload();
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  const markOne = async (id: string) => {
    try {
      await post(`/notifications/${id}/read`);
      await reload();
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Notifications"
        description="Strong matches, new openings, drafts ready for approval and replies."
        actions={
          <Button variant="secondary" icon={CheckCheck} onClick={markAll} disabled={!data?.unread}>
            Mark all read
          </Button>
        }
      />

      {loading && !data ? (
        <div className="space-y-2">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-16 w-full" />
          ))}
        </div>
      ) : error && !data ? (
        <ErrorState message={error} onRetry={reload} />
      ) : !data?.items?.length ? (
        <EmptyState
          icon={Inbox}
          title="No notifications yet"
          description="Run discovery and recalculate matches. High-fit companies and ready drafts will appear here."
        />
      ) : (
        <div className="space-y-2">
          {data.items.map((n: any) => (
            <Card key={n.id} className={cn("flex items-start gap-3 p-4", !n.is_read && "border-brand-500/30")}>
              <div className={cn("rounded-xl border p-2", TYPE_TONE[n.type] || "border-slate-500/30 bg-slate-500/10 text-slate-300")}>
                <Bell className="h-4 w-4" />
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  <p className={cn("text-sm", n.is_read ? "text-slate-300" : "font-semibold text-slate-100")}>{n.title}</p>
                  {!n.is_read && <span className="h-1.5 w-1.5 rounded-full bg-brand-400" />}
                </div>
                <p className="mt-0.5 whitespace-pre-line text-xs text-slate-400">{n.body}</p>
                <p className="mt-1 text-[10px] text-slate-600">{relativeTime(n.created_at)}</p>
              </div>
              <div className="flex shrink-0 flex-col items-end gap-1">
                {n.link && (
                  <Link to={n.link} onClick={() => !n.is_read && markOne(n.id)}>
                    <Button size="sm" variant="outline">
                      Open
                    </Button>
                  </Link>
                )}
                {!n.is_read && (
                  <button onClick={() => markOne(n.id)} className="text-[11px] text-slate-500 hover:text-slate-200">
                    Mark read
                  </button>
                )}
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
