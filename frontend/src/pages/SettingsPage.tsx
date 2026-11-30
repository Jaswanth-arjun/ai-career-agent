import { FormEvent, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  Ban,
  CheckCircle2,
  Github,
  Mail,
  Plus,
  Save,
  Server,
  Settings as SettingsIcon,
  ShieldCheck,
  Sparkles,
  Trash2,
  XCircle,
} from "lucide-react";
import { useApi } from "../hooks/useApi";
import { del, errorMessage, get, post, put } from "../lib/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { useTheme } from "../context/ThemeContext";
import { cn, formatDate, prettyStatus } from "../lib/format";
import {
  Badge,
  Button,
  Card,
  CardTitle,
  ErrorState,
  Field,
  PageHeader,
  Skeleton,
  Tabs,
  Toggle,
} from "../components/ui";

export default function SettingsPage() {
  const toast = useToast();
  const navigate = useNavigate();
  const { refresh, logout } = useAuth();
  const { theme, toggle } = useTheme();
  const { data, loading, error, reload } = useApi<any>(() => get("/settings"), []);
  const integrations = useApi<any>(() => get("/settings/integrations"), []);
  const suppression = useApi<any>(() => get("/settings/suppression"), []);
  const [tab, setTab] = useState("preferences");
  const [form, setForm] = useState<any>({});
  const [busy, setBusy] = useState("");
  const [newEmail, setNewEmail] = useState("");
  const [reason, setReason] = useState("manual opt-out");

  useEffect(() => {
    if (data?.settings) setForm({ ...data.settings });
  }, [data]);

  const set = (key: string, value: any) => setForm((f: any) => ({ ...f, [key]: value }));

  const save = async (e: FormEvent) => {
    e.preventDefault();
    setBusy("save");
    try {
      await put("/settings", {
        discovery_frequency: form.discovery_frequency,
        min_match_score: Number(form.min_match_score),
        remote_only: Boolean(form.remote_only),
        notify_high_match: Boolean(form.notify_high_match),
        notify_new_jobs: Boolean(form.notify_new_jobs),
        notify_email_ready: Boolean(form.notify_email_ready),
        notify_replies: Boolean(form.notify_replies),
        notify_email_channel: Boolean(form.notify_email_channel),
        auto_generate_emails: Boolean(form.auto_generate_emails),
        auto_send_outreach: Boolean(form.auto_send_outreach),
        auto_generate_min_score: Number(form.auto_generate_min_score),
        email_signature: form.email_signature || "",
        timezone: form.timezone,
        daily_scan_hour: Number(form.daily_scan_hour),
        daily_email_limit: Number(form.daily_email_limit),
        llm_temperature: Number(form.llm_temperature),
      });
      toast.success("Settings saved");
      await reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  const addSuppression = async (e: FormEvent) => {
    e.preventDefault();
    if (!newEmail.includes("@")) return;
    setBusy("suppress");
    try {
      await post("/settings/suppression", { email: newEmail, reason });
      toast.success(`${newEmail} will never be contacted`);
      setNewEmail("");
      await suppression.reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  const removeSuppression = async (id: string) => {
    try {
      await del(`/settings/suppression/${id}`);
      toast.info("Removed from suppression list");
      await suppression.reload();
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  const deleteAccount = async () => {
    if (!window.confirm("Delete your account and ALL data? This cannot be undone.")) return;
    setBusy("delete");
    try {
      await del("/settings/account");
      toast.info("Account deleted");
      await refresh();
      navigate("/register");
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  if (loading && !data) {
    return (
      <div className="space-y-4">
        <PageHeader title="Settings" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }
  if (error && !data) return <ErrorState message={error} onRetry={reload} />;
  if (!data) return null;

  const caps = data.capabilities || {};
  const accounts = integrations.data?.accounts || {};

  return (
    <div className="space-y-5">
      <PageHeader
        title="Settings"
        description="Preferences, notification channels, integrations and account controls."
        actions={
          <Button variant="secondary" icon={SettingsIcon} onClick={toggle}>
            {theme === "dark" ? "Switch to light" : "Switch to dark"}
          </Button>
        }
      />

      <Tabs
        items={[
          { key: "preferences", label: "Preferences" },
          { key: "notifications", label: "Notifications" },
          { key: "integrations", label: "Integrations" },
          { key: "suppression", label: "Suppression" },
          { key: "account", label: "Account" },
        ]}
        value={tab}
        onChange={setTab}
      />

      <form onSubmit={save}>
        {tab === "preferences" && (
          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardTitle>Discovery & matching</CardTitle>
              <div className="grid gap-3">
                <Field label="Discovery frequency">
                  <select className="input" value={form.discovery_frequency || "daily"} onChange={(e) => set("discovery_frequency", e.target.value)}>
                    <option value="daily">Daily</option>
                    <option value="weekly">Weekly</option>
                    <option value="manual">Manual only</option>
                  </select>
                </Field>
                <Field label="Minimum match score">
                  <input
                    className="input"
                    type="number"
                    min={0}
                    max={100}
                    value={form.min_match_score ?? 50}
                    onChange={(e) => set("min_match_score", e.target.value)}
                  />
                </Field>
                <Field label="Daily scan hour" hint="In your configured timezone.">
                  <input
                    className="input"
                    type="number"
                    min={0}
                    max={23}
                    value={form.daily_scan_hour ?? 8}
                    onChange={(e) => set("daily_scan_hour", e.target.value)}
                  />
                </Field>
                <Field label="Timezone">
                  <input className="input" value={form.timezone || "Asia/Kolkata"} onChange={(e) => set("timezone", e.target.value)} />
                </Field>
                <Toggle
                  checked={Boolean(form.remote_only)}
                  onChange={(v) => set("remote_only", v)}
                  label="Remote only"
                  description="Prefer remote roles when scoring."
                />
              </div>
            </Card>

            <Card>
              <CardTitle>Email sending</CardTitle>
              <div className="grid gap-3">
                <Field label="Daily send limit">
                  <input
                    className="input"
                    type="number"
                    min={1}
                    max={100}
                    value={form.daily_email_limit ?? 20}
                    onChange={(e) => set("daily_email_limit", e.target.value)}
                  />
                </Field>
                <Field label="Signature" hint="Appended to every generated email.">
                  <textarea
                    className="input min-h-[80px]"
                    value={form.email_signature || ""}
                    onChange={(e) => set("email_signature", e.target.value)}
                  />
                </Field>
                <Toggle
                  checked={Boolean(form.auto_generate_emails)}
                  onChange={(v) => set("auto_generate_emails", v)}
                  label="Auto-generate drafts after discovery"
                  description="One draft per published address: founders, co-founders and the company mailbox."
                />
                <Toggle
                  checked={Boolean(form.auto_send_outreach)}
                  onChange={(v) => set("auto_send_outreach", v)}
                  label="Auto-send the drafts the daily run creates"
                  description="Off by default. When on, drafts to published addresses are approved and sent by the daily run, capped by your daily email limit. Manual drafts keep the approval step."
                />
                <Field label="Auto-generate above score">
                  <input
                    className="input"
                    type="number"
                    min={0}
                    max={100}
                    value={form.auto_generate_min_score ?? 70}
                    onChange={(e) => set("auto_generate_min_score", e.target.value)}
                  />
                </Field>
                <Field label="LLM temperature" hint="Only used when an OpenAI key is configured.">
                  <input
                    className="input"
                    type="number"
                    step="0.05"
                    min={0}
                    max={1.5}
                    value={form.llm_temperature ?? 0.6}
                    onChange={(e) => set("llm_temperature", e.target.value)}
                  />
                </Field>
              </div>
            </Card>
          </div>
        )}

        {tab === "notifications" && (
          <Card>
            <CardTitle>Notification channels</CardTitle>
            <div className="grid gap-1 sm:grid-cols-2">
              <Toggle checked={Boolean(form.notify_high_match)} onChange={(v) => set("notify_high_match", v)} label="High matches" description="When a strong new fit is found." />
              <Toggle checked={Boolean(form.notify_new_jobs)} onChange={(v) => set("notify_new_jobs", v)} label="New openings" description="When a verified role matches you." />
              <Toggle checked={Boolean(form.notify_email_ready)} onChange={(v) => set("notify_email_ready", v)} label="Drafts ready" description="When a draft needs approval." />
              <Toggle checked={Boolean(form.notify_replies)} onChange={(v) => set("notify_replies", v)} label="Replies" description="When a founder replies." />
              <Toggle checked={Boolean(form.notify_email_channel)} onChange={(v) => set("notify_email_channel", v)} label="Email channel" description="Also notify by email when configured." />
            </div>
          </Card>
        )}

        {tab !== "integrations" && tab !== "suppression" && tab !== "account" && (
          <div className="mt-4 flex justify-end">
            <Button type="submit" icon={Save} loading={busy === "save"}>
              Save settings
            </Button>
          </div>
        )}
      </form>

      {tab === "integrations" && (
        <div className="grid gap-4 lg:grid-cols-3">
          <Card>
            <CardTitle>Accounts</CardTitle>
            <div className="space-y-3 text-sm">
              <IntegrationRow
                icon={Github}
                label="GitHub"
                ok={Boolean(accounts.github?.connected)}
                detail={
                  accounts.github?.connected
                    ? `${accounts.github.login} · ${accounts.github.mode}`
                    : caps.github_oauth
                      ? "OAuth configured"
                      : "Public username mode available"
                }
              />
              <IntegrationRow
                icon={Mail}
                label="Gmail"
                ok={Boolean(accounts.gmail?.connected)}
                detail={
                  accounts.gmail?.connected
                    ? accounts.gmail.email_address
                    : accounts.gmail?.configured
                      ? "OAuth configured, not connected"
                      : "Set GOOGLE_CLIENT_ID / SECRET"
                }
              />
              <IntegrationRow
                icon={Sparkles}
                label="AI"
                ok={Boolean(accounts.ai?.configured)}
                detail={accounts.ai?.configured ? accounts.ai.model : "Deterministic rules engine"}
              />
            </div>
          </Card>

          <Card className="lg:col-span-2">
            <CardTitle>Discovery sources</CardTitle>
            <div className="space-y-2">
              {(integrations.data?.sources || []).map((s: any) => (
                <div key={s.name} className="flex items-center justify-between gap-2 rounded-lg border border-ink-700/60 px-3 py-2 text-xs">
                  <div>
                    <p className="font-medium text-slate-200">{s.label}</p>
                    <p className="text-slate-500">{s.notes}</p>
                  </div>
                  <span
                    className={cn(
                      "shrink-0 rounded-full border px-2 py-0.5 text-[10px]",
                      s.state === "ok" || s.state === "ready"
                        ? "border-emerald-500/30 text-emerald-300"
                        : s.state === "error"
                          ? "border-rose-500/30 text-rose-300"
                          : "border-slate-500/30 text-slate-400",
                    )}
                  >
                    {s.state}
                  </span>
                </div>
              ))}
            </div>
            <p className="mt-3 text-[11px] text-slate-500">
              Scheduler: {integrations.data?.scheduler?.timezone} at {integrations.data?.scheduler?.hour}:00 ·{" "}
              {integrations.data?.scheduler?.celery ? "Celery" : "background thread fallback"}
            </p>
          </Card>

          <Card className="lg:col-span-3">
            <CardTitle>Capabilities</CardTitle>
            <div className="grid gap-2 text-xs sm:grid-cols-2 lg:grid-cols-3">
              <CapRow label="LLM extraction & writing" ok={caps.llm} />
              <CapRow label="GitHub OAuth" ok={caps.github_oauth} />
              <CapRow label="Gmail OAuth" ok={caps.gmail_oauth} />
              <CapRow label="Gmail simulation (local)" ok={caps.gmail_simulation} warn />
              <CapRow label="Live discovery" ok={caps.live_discovery} />
              <CapRow label={`Daily email limit ${caps.max_daily_emails}`} ok />
            </div>
          </Card>
        </div>
      )}

      {tab === "suppression" && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardTitle>Add an address</CardTitle>
            <p className="text-sm text-slate-400">
              Suppressed addresses are never contacted. Emails are matched case-insensitively.
            </p>
            <form onSubmit={addSuppression} className="mt-3 space-y-3">
              <Field label="Email">
                <input className="input" type="email" value={newEmail} onChange={(e) => setNewEmail(e.target.value)} required />
              </Field>
              <Field label="Reason">
                <input className="input" value={reason} onChange={(e) => setReason(e.target.value)} />
              </Field>
              <Button type="submit" icon={Ban} loading={busy === "suppress"}>
                Suppress address
              </Button>
            </form>
          </Card>

          <Card>
            <CardTitle action={<Badge>{suppression.data?.items?.length || 0}</Badge>}>Suppression list</CardTitle>
            {suppression.loading ? (
              <Skeleton className="h-20 w-full" />
            ) : !suppression.data?.items?.length ? (
              <p className="text-sm text-slate-500">No addresses suppressed.</p>
            ) : (
              <div className="space-y-2">
                {suppression.data.items.map((entry: any) => (
                  <div key={entry.id} className="flex items-center justify-between gap-2 rounded-lg border border-ink-700/60 px-3 py-2 text-xs">
                    <div>
                      <p className="text-slate-200">{entry.email}</p>
                      <p className="text-slate-500">
                        {entry.reason} · {formatDate(entry.created_at)}
                      </p>
                    </div>
                    <Button size="sm" variant="ghost" icon={Trash2} onClick={() => removeSuppression(entry.id)} className="text-rose-300">
                      Remove
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}

      {tab === "account" && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardTitle>Session</CardTitle>
            <p className="text-sm text-slate-400">
              Signing out rotates your token version, invalidating every existing session for this account.
            </p>
            <Button
              variant="outline"
              className="mt-3"
              onClick={async () => {
                await logout();
                navigate("/login");
              }}
            >
              Sign out everywhere
            </Button>
          </Card>
          <Card className="border-rose-500/30">
            <CardTitle>Danger zone</CardTitle>
            <div className="flex items-start gap-2 rounded-xl border border-rose-500/30 bg-rose-500/5 p-3 text-xs text-rose-200">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              Deleting your account removes your profile, matches, drafts, suppression list and tokens. This cannot be undone.
            </div>
            <Button variant="danger" icon={Trash2} className="mt-3" onClick={deleteAccount} loading={busy === "delete"}>
              Delete account and all data
            </Button>
          </Card>
        </div>
      )}
    </div>
  );
}

function IntegrationRow({ icon: Icon, label, ok, detail }: { icon: any; label: string; ok: boolean; detail: string }) {
  return (
    <div className="flex items-center gap-3">
      <div className={cn("rounded-lg p-2", ok ? "bg-emerald-500/10 text-emerald-300" : "bg-ink-800 text-slate-400")}>
        <Icon className="h-4 w-4" />
      </div>
      <div className="min-w-0 flex-1">
        <p className="text-sm font-medium text-slate-200">{label}</p>
        <p className="truncate text-[11px] text-slate-500">{detail}</p>
      </div>
      {ok ? <CheckCircle2 className="h-4 w-4 text-emerald-400" /> : <XCircle className="h-4 w-4 text-slate-500" />}
    </div>
  );
}

function CapRow({ label, ok, warn = false }: { label: string; ok?: boolean; warn?: boolean }) {
  return (
    <div className="flex items-center gap-2 rounded-lg border border-ink-700/60 px-3 py-2">
      {ok ? (
        warn ? (
          <AlertTriangle className="h-3.5 w-3.5 text-amber-400" />
        ) : (
          <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
        )
      ) : (
        <XCircle className="h-3.5 w-3.5 text-slate-500" />
      )}
      <span className="text-slate-300">{label}</span>
    </div>
  );
}
