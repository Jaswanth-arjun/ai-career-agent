import { FormEvent, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  FileText,
  Mail,
  RefreshCw,
  Send,
  Sparkles,
  Trash2,
  XCircle,
} from "lucide-react";
import { useApi } from "../hooks/useApi";
import { errorMessage, get, post, put, del } from "../lib/api";
import { useToast } from "../context/ToastContext";
import { cn, formatDate, prettyStatus, statusTone } from "../lib/format";
import type { EmailDraft } from "../lib/types";
import {
  Badge,
  Button,
  Card,
  CardTitle,
  EmptyState,
  ErrorState,
  Field,
  PageHeader,
  Skeleton,
} from "../components/ui";

export default function EmailStudioPage() {
  const { id } = useParams();
  return id ? <DraftView id={id} /> : <GenerateForm />;
}

/* ------------------------------- Generate --------------------------------- */
function GenerateForm() {
  const toast = useToast();
  const navigate = useNavigate();
  const startups = useApi<any>(() => get("/startups", { sort: "name", page_size: 100 }), []);
  const [startupId, setStartupId] = useState("");
  const [founderId, setFounderId] = useState("");
  const [jobId, setJobId] = useState("");
  const [mode, setMode] = useState("auto");
  const [founders, setFounders] = useState<any[]>([]);
  const [jobs, setJobs] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    setFounderId("");
    setJobId("");
    setFounders([]);
    setJobs([]);
    if (!startupId) return;
    get<any>(`/founders`, { startup_id: startupId, page_size: 50 })
      .then((res) => setFounders(res.items || []))
      .catch(() => {});
    get<any>(`/startups/${startupId}/jobs`)
      .then((res) => setJobs(res.items || []))
      .catch(() => {});
  }, [startupId]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!startupId) return;
    setLoading(true);
    try {
      const payload: any = { startup_id: startupId };
      if (founderId) payload.founder_id = founderId;
      if (jobId) payload.job_id = jobId;
      if (mode !== "auto") payload.mode = mode;
      const res = await post<any>("/emails/generate", payload);
      toast.success("Draft generated — nothing is sent until you approve it");
      navigate(`/email-studio/${res.draft.id}`);
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Email Studio"
        description="Grounded, human-sounding drafts. Each one cites the company's product and a real project from your profile."
      />

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardTitle>New draft</CardTitle>
          <form onSubmit={submit} className="space-y-4">
            <Field label="Startup *">
              <select className="input" value={startupId} onChange={(e) => setStartupId(e.target.value)} required>
                <option value="">Select a startup…</option>
                {(startups.data?.items || []).map((s: any) => (
                  <option key={s.id} value={s.id}>
                    {s.name} — {s.industry || "technology"}
                  </option>
                ))}
              </select>
            </Field>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Founder (optional)">
                <select className="input" value={founderId} onChange={(e) => setFounderId(e.target.value)} disabled={!startupId}>
                  <option value="">Best available contact</option>
                  {founders.map((f) => (
                    <option key={f.id} value={f.id}>
                      {f.name} — {f.designation}
                      {f.email_available ? " (verified email)" : " (no email)"}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Verified role (optional)">
                <select className="input" value={jobId} onChange={(e) => setJobId(e.target.value)} disabled={!startupId}>
                  <option value="">No specific role</option>
                  {jobs.map((j) => (
                    <option key={j.id} value={j.id}>
                      {j.job_title} — {j.location || "location unlisted"}
                    </option>
                  ))}
                </select>
              </Field>
            </div>
            <Field label="Mode" hint="Auto uses a verified vacancy when one exists, otherwise speculative founder outreach.">
              <select className="input" value={mode} onChange={(e) => setMode(e.target.value)}>
                <option value="auto">Auto-detect</option>
                <option value="job_opening">Job opening</option>
                <option value="founder_outreach">Founder outreach</option>
              </select>
            </Field>
            <div className="flex justify-end">
              <Button type="submit" icon={Sparkles} loading={loading} disabled={!startupId}>
                Generate draft
              </Button>
            </div>
          </form>
        </Card>

        <Card>
          <CardTitle>How drafts stay honest</CardTitle>
          <ul className="space-y-3 text-sm text-slate-400">
            <li className="flex gap-2">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
              Every draft names the company&apos;s actual product, not a generic opener.
            </li>
            <li className="flex gap-2">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
              Projects are cited only from your connected GitHub evidence.
            </li>
            <li className="flex gap-2">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
              If no vacancy is published, the draft never implies one exists.
            </li>
            <li className="flex gap-2">
              <Mail className="mt-0.5 h-4 w-4 shrink-0 text-brand-300" />
              Nothing sends without explicit approval, and suppression is always checked.
            </li>
          </ul>
        </Card>
      </div>
    </div>
  );
}

/* -------------------------------- Draft ----------------------------------- */
function DraftView({ id }: { id: string }) {
  const toast = useToast();
  const navigate = useNavigate();
  const { data, loading, error, reload } = useApi<any>(() => get(`/emails/${id}`), [id]);
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [busy, setBusy] = useState("");

  useEffect(() => {
    if (data) {
      setSubject(data.subject || "");
      setBody(data.body || "");
    }
  }, [data]);

  const save = async () => {
    setBusy("save");
    try {
      await put(`/emails/${id}`, { subject, body });
      toast.success("Draft saved");
      await reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  const action = async (name: string, fn: () => Promise<any>, success: string) => {
    setBusy(name);
    try {
      const res = await fn();
      toast.success(typeof res?.message === "string" ? res.message : success);
      await reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  const approve = () => action("approve", () => post(`/emails/${id}/approve`), "Draft approved");
  const reject = () => action("reject", () => post(`/emails/${id}/reject`), "Draft rejected");
  const regenerate = () =>
    action(
      "regen",
      () =>
        post(`/emails/generate`, {
          startup_id: data.startup_id,
          founder_id: data.founder_id || undefined,
          job_id: data.job_id || undefined,
          mode: data.mode,
          regenerate: true,
        }),
      "Draft regenerated",
    );

  const send = async () => {
    if (!window.confirm(`Send this email to ${data.recipient_email}? This cannot be undone.`)) return;
    setBusy("send");
    try {
      const res = await post<any>(`/emails/${id}/send`);
      toast.success(res.message || "Email sent");
      await reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  const saveGmailDraft = async () => {
    setBusy("gmail-draft");
    try {
      const res = await post<any>(`/emails/${id}/save-gmail-draft`);
      toast.success(res.message || "Gmail draft saved");
      await reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  const remove = async () => {
    if (!window.confirm("Delete this draft permanently?")) return;
    setBusy("delete");
    try {
      await del(`/emails/${id}`);
      toast.info("Draft deleted");
      navigate("/sent-emails");
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  if (loading && !data) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-40" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }
  if (error && !data) return <ErrorState message={error} onRetry={reload} />;
  if (!data) return null;

  const draft = data as EmailDraft;
  const editable = !["sent", "rejected"].includes(draft.status);
  const canApprove = draft.status === "pending_approval" || (draft.status === "draft" && Boolean(draft.recipient_email));
  const canSend = draft.status === "approved" && Boolean(draft.recipient_email);

  return (
    <div className="space-y-5">
      <Link to="/email-studio" className="inline-flex items-center gap-1.5 text-sm text-slate-400 hover:text-slate-100">
        <ArrowLeft className="h-4 w-4" /> Back to studio
      </Link>

      <PageHeader
        title={draft.company_name || "Draft"}
        description={`${prettyStatus(draft.mode)} · ${draft.ai_mode === "llm" ? "LLM written" : "rules-based"}`}
        actions={
          <span className={cn("rounded-full border px-3 py-1 text-xs font-medium", statusTone(draft.status))}>
            {prettyStatus(draft.status)}
          </span>
        }
      />

      {draft.status === "sent" && (
        <div className="flex items-start gap-3 rounded-2xl border border-emerald-500/30 bg-emerald-500/5 px-4 py-3 text-sm text-emerald-100">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-300" />
          <div>
            Sent {formatDate(draft.sent_at, true)} to {draft.recipient_email}.
            {draft.is_simulated && (
              <span className="ml-1 text-amber-200">
                This was a simulated send — no Gmail account was connected and nothing was delivered.
              </span>
            )}
          </div>
        </div>
      )}

      {draft.status === "suppressed" && (
        <div className="flex items-start gap-3 rounded-2xl border border-rose-500/30 bg-rose-500/5 px-4 py-3 text-sm text-rose-100">
          <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-300" />
          This recipient is on your suppression list. The draft cannot be approved or sent.
        </div>
      )}

      {draft.delivery_channel === "company_email" && draft.recipient_email && draft.status !== "sent" && (
        <div className="flex items-start gap-3 rounded-2xl border border-brand-500/30 bg-brand-500/5 px-4 py-3 text-sm text-brand-100">
          <Mail className="mt-0.5 h-4 w-4 shrink-0 text-brand-300" />
          <div>
            This goes to <strong>{draft.recipient_email}</strong>, the company's published contact address — not a
            named founder's personal email. Review, approve, then send; nothing is delivered before that.
          </div>
        </div>
      )}

      {!draft.recipient_email && draft.status !== "sent" && (
        <div className="flex items-start gap-3 rounded-2xl border border-amber-500/30 bg-amber-500/5 px-4 py-3 text-sm text-amber-100">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-300" />
          <div>
            <p>
              No recipient email yet. Delivery channel: <strong>{draft.delivery_channel}</strong>. Discovery found no
              published founder email or company contact address for this startup. Run research on the company page,
              or add a publicly listed / personally verified founder address on the{" "}
              <Link to="/founders" className="underline">
                Founder Contacts
              </Link>{" "}
              page, then regenerate.
            </p>
            <div className="mt-1 flex flex-wrap gap-3 text-xs">
              {(draft.contact_form_url || draft.contact_page_url) && (
                <a
                  href={draft.contact_form_url || draft.contact_page_url}
                  target="_blank"
                  rel="noreferrer"
                  className="underline"
                >
                  Open the company contact page
                </a>
              )}
              {draft.professional_profile_url && (
                <a href={draft.professional_profile_url} target="_blank" rel="noreferrer" className="underline">
                  Open the professional profile
                </a>
              )}
            </div>
          </div>
        </div>
      )}

      {draft.gmail_draft_id && (
        <div className="flex items-start gap-3 rounded-2xl border border-brand-500/30 bg-brand-500/5 px-4 py-3 text-sm text-brand-100">
          <Mail className="mt-0.5 h-4 w-4 shrink-0 text-brand-300" />
          <div>
            Gmail draft saved: <code className="text-xs">{draft.gmail_draft_id}</code>. Nothing has been sent.
          </div>
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardTitle
            action={
              <span className="text-[11px] text-slate-500">
                To: {draft.recipient_name || "contact"} {draft.recipient_email ? `<${draft.recipient_email}>` : ""}
              </span>
            }
          >
            Message
          </CardTitle>
          <div className="space-y-3">
            <Field label="Subject">
              <input
                className="input"
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                disabled={!editable}
              />
            </Field>
            <Field label="Body" hint={`${body.split(/\s+/).filter(Boolean).length} words`}>
              <textarea
                className="input min-h-[320px] font-mono text-[13px] leading-relaxed"
                value={body}
                onChange={(e) => setBody(e.target.value)}
                disabled={!editable}
              />
            </Field>
          </div>

          <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-ink-700/60 pt-4">
            {editable && (
              <Button variant="secondary" icon={FileText} onClick={save} loading={busy === "save"}>
                Save edits
              </Button>
            )}
            {canApprove && (
              <Button variant="success" icon={CheckCircle2} onClick={approve} loading={busy === "approve"}>
                Approve
              </Button>
            )}
            {draft.recipient_email && draft.status !== "sent" && (
              <Button variant="outline" icon={Mail} onClick={saveGmailDraft} loading={busy === "gmail-draft"}>
                Save as Gmail draft
              </Button>
            )}
            {canSend && (
              <Button icon={Send} onClick={send} loading={busy === "send"}>
                Send via Gmail
              </Button>
            )}
            {editable && (
              <Button variant="outline" icon={RefreshCw} onClick={regenerate} loading={busy === "regen"}>
                Regenerate
              </Button>
            )}
            {draft.status !== "sent" && (
              <Button variant="ghost" icon={XCircle} onClick={reject} loading={busy === "reject"} className="text-slate-400">
                Reject
              </Button>
            )}
            <Button
              variant="ghost"
              icon={Trash2}
              onClick={remove}
              loading={busy === "delete"}
              className="ml-auto text-rose-300 hover:text-rose-200"
            >
              Delete
            </Button>
          </div>
          {draft.send_error && (
            <p className="mt-2 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
              {draft.send_error}
            </p>
          )}
        </Card>

        <div className="space-y-4">
          <Card>
            <CardTitle>Personalisation rationale</CardTitle>
            <p className="text-xs leading-relaxed text-slate-400">
              {draft.personalization_rationale || "No rationale recorded."}
            </p>
          </Card>

          <Card>
            <CardTitle>Evidence used</CardTitle>
            <ul className="space-y-1.5 text-xs text-slate-400">
              {(draft.evidence_used || []).map((e) => (
                <li key={e}>• {e}</li>
              ))}
              {(!draft.evidence_used || draft.evidence_used.length === 0) && <li>No evidence recorded.</li>}
            </ul>
            {draft.repository_links?.length > 0 && (
              <div className="mt-3 border-t border-ink-700/60 pt-3">
                <p className="mb-1 text-[11px] font-semibold uppercase text-slate-500">Projects cited</p>
                {draft.repository_links.map((p: any) => (
                  <a
                    key={p.name}
                    href={p.url}
                    target="_blank"
                    rel="noreferrer"
                    className="block text-xs text-brand-300 hover:text-brand-200"
                  >
                    {p.name}
                  </a>
                ))}
              </div>
            )}
          </Card>

          <Card>
            <CardTitle>Audit log</CardTitle>
            <ol className="space-y-2 text-[11px] text-slate-400">
              {(draft.logs || []).map((log: any, i: number) => (
                <li key={i} className="flex gap-2">
                  <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-brand-400" />
                  <div>
                    <p className="font-medium text-slate-300">{prettyStatus(log.action)}</p>
                    <p>{log.detail}</p>
                    <p className="text-slate-600">{formatDate(log.created_at, true)}</p>
                  </div>
                </li>
              ))}
              {(!draft.logs || draft.logs.length === 0) && <li>No events yet.</li>}
            </ol>
          </Card>

          <Card>
            <CardTitle>Sources</CardTitle>
            <ul className="space-y-1 text-[11px] text-slate-500">
              {(draft.supporting_sources || []).map((s) => (
                <li key={s} className="truncate">
                  {s}
                </li>
              ))}
              {(!draft.supporting_sources || draft.supporting_sources.length === 0) && <li>No sources recorded.</li>}
            </ul>
          </Card>
        </div>
      </div>
    </div>
  );
}
