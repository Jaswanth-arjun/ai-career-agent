import { useState } from "react";
import { Link } from "react-router-dom";
import { CheckCheck, Inbox, Mail, RefreshCw, Send } from "lucide-react";
import { useApi } from "../hooks/useApi";
import { errorMessage, get, post } from "../lib/api";
import { useToast } from "../context/ToastContext";
import { cn, formatDate, prettyStatus, relativeTime, statusTone } from "../lib/format";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  PageHeader,
  Skeleton,
  Tabs,
} from "../components/ui";

const FILTERS = [
  { key: "all", label: "All" },
  { key: "pending_approval", label: "Awaiting approval" },
  { key: "approved", label: "Approved" },
  { key: "sent", label: "Sent" },
  { key: "rejected", label: "Rejected" },
  { key: "suppressed", label: "Suppressed" },
];

export default function SentEmailsPage() {
  const toast = useToast();
  const [status, setStatus] = useState("all");
  const [selected, setSelected] = useState<string[]>([]);
  const [busy, setBusy] = useState("");

  const { data, loading, error, reload } = useApi<any>(
    () => get("/emails", { status: status === "all" ? undefined : status, page_size: 50 }),
    [status],
  );
  const gmail = useApi<any>(() => get("/gmail/status"), []);

  const counts = data?.counts || {};
  const items = data?.items || [];

  const toggle = (id: string) =>
    setSelected((list) => (list.includes(id) ? list.filter((x) => x !== id) : [...list, id]));

  const batchApprove = async () => {
    if (!selected.length) return;
    setBusy("approve");
    try {
      const res = await post<any>("/emails/batch-approve", { draft_ids: selected });
      toast.success(`${res.approved.length} draft(s) approved${res.skipped.length ? `, ${res.skipped.length} skipped` : ""}`);
      setSelected([]);
      await reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  const checkReplies = async () => {
    setBusy("replies");
    try {
      const res = await post<any>("/gmail/check-replies");
      toast.success(`${res.replies ?? 0} new replies across ${res.checked ?? 0} threads`);
      await reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Sent Emails"
        description="Every outreach with its full audit trail. Simulated local sends are labelled."
        actions={
          <>
            <Button variant="secondary" icon={RefreshCw} onClick={checkReplies} loading={busy === "replies"}>
              Check replies
            </Button>
            <Link to="/email-studio">
              <Button icon={Mail}>New draft</Button>
            </Link>
          </>
        }
      />

      <div className="flex flex-wrap items-center justify-between gap-3">
        <Tabs
          items={FILTERS.map((f) => ({
            ...f,
            count: f.key === "all" ? data?.total : counts[f.key] || 0,
          }))}
          value={status}
          onChange={(v) => {
            setStatus(v);
            setSelected([]);
          }}
        />
        {selected.length > 0 && (
          <Button size="sm" variant="success" icon={CheckCheck} onClick={batchApprove} loading={busy === "approve"}>
            Approve selected ({selected.length})
          </Button>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-3 text-xs text-slate-500">
        <span className="flex items-center gap-1.5">
          <span className={cn("h-1.5 w-1.5 rounded-full", gmail.data?.connected ? "bg-emerald-400" : "bg-amber-400")} />
          Gmail {gmail.data?.connected ? `connected as ${gmail.data.email_address}` : "not connected"}
        </span>
        {gmail.data?.simulation_available && <Badge className="border-amber-500/30 bg-amber-500/10 text-amber-300">simulation available</Badge>}
        <span>Daily limit from settings applies to real sends.</span>
      </div>

      {loading && !data ? (
        <div className="space-y-2">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-16 w-full" />
          ))}
        </div>
      ) : error && !data ? (
        <ErrorState message={error} onRetry={reload} />
      ) : items.length === 0 ? (
        <EmptyState
          icon={Inbox}
          title="No emails in this view"
          description="Generate a draft from a match or a startup detail page."
          action={
            <Link to="/email-studio">
              <Button icon={Mail}>Open Email Studio</Button>
            </Link>
          }
        />
      ) : (
        <div className="space-y-2">
          {items.map((email: any) => {
            const selectable = email.status === "pending_approval";
            return (
              <Card key={email.id} className="flex flex-col gap-2 p-4 sm:flex-row sm:items-center">
                {selectable && (
                  <input
                    type="checkbox"
                    checked={selected.includes(email.id)}
                    onChange={() => toggle(email.id)}
                    className="h-4 w-4 shrink-0 rounded border-ink-600 bg-ink-900"
                  />
                )}
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Link to={`/email-studio/${email.id}`} className="truncate text-sm font-medium text-slate-100 hover:text-brand-300">
                      {email.subject}
                    </Link>
                    <span className={cn("rounded-full border px-2 py-0.5 text-[10px]", statusTone(email.status))}>
                      {prettyStatus(email.status)}
                    </span>
                    {email.is_simulated && (
                      <Badge className="border-amber-500/30 bg-amber-500/10 text-amber-300">simulated</Badge>
                    )}
                    {email.replied_at && (
                      <Badge className="border-emerald-500/30 bg-emerald-500/10 text-emerald-300">replied</Badge>
                    )}
                  </div>
                  <p className="mt-0.5 truncate text-xs text-slate-500">
                    {email.company_name} · {email.recipient_email || "no recipient"} · {prettyStatus(email.mode)}
                  </p>
                </div>
                <div className="flex items-center gap-3 text-[11px] text-slate-500">
                  <span>{email.sent_at ? `sent ${formatDate(email.sent_at, true)}` : relativeTime(email.created_at)}</span>
                  <Link to={`/email-studio/${email.id}`}>
                    <Button size="sm" variant="outline">
                      Open
                    </Button>
                  </Link>
                  {email.status === "approved" && (
                    <Button
                      size="sm"
                      icon={Send}
                      onClick={async () => {
                        if (!window.confirm(`Send to ${email.recipient_email}?`)) return;
                        setBusy(`send-${email.id}`);
                        try {
                          const res = await post<any>(`/emails/${email.id}/send`);
                          toast.success(res.message || "Email sent");
                          await reload();
                        } catch (err) {
                          toast.error(errorMessage(err));
                        } finally {
                          setBusy("");
                        }
                      }}
                      loading={busy === `send-${email.id}`}
                    >
                      Send
                    </Button>
                  )}
                </div>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
