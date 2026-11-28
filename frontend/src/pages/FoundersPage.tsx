import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { BadgeCheck, Mail, MailX, Search, ShieldQuestion, UserPlus, Users } from "lucide-react";
import { useApi } from "../hooks/useApi";
import { errorMessage, get, post } from "../lib/api";
import { useToast } from "../context/ToastContext";
import { cn, prettyStatus } from "../lib/format";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Field,
  Modal,
  PageHeader,
  SkeletonCards,
} from "../components/ui";

export default function FoundersPage() {
  const toast = useToast();
  const navigate = useNavigate();
  const [q, setQ] = useState("");
  const [hasEmail, setHasEmail] = useState(false);
  const [verifiedOnly, setVerifiedOnly] = useState(false);
  const [confirming, setConfirming] = useState<any | null>(null);
  const [suppressing, setSuppressing] = useState<any | null>(null);
  const [busy, setBusy] = useState("");

  const { data, loading, error, reload } = useApi<any>(
    () => get("/founders", { q: q || undefined, has_email: hasEmail || undefined, verified_only: verifiedOnly || undefined, page_size: 60 }),
    [q, hasEmail, verifiedOnly],
  );

  const draft = async (founder: any) => {
    setBusy(`email-${founder.id}`);
    try {
      const res = await post<any>("/emails/generate", {
        startup_id: founder.startup_id,
        founder_id: founder.id,
        mode: "founder_outreach",
      });
      if (res.draft) navigate(`/email-studio/${res.draft.id}`);
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Founder Contacts"
        description="Only publicly listed or personally verified addresses are stored. We never guess or pattern-build emails."
      />

      <Card className="p-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-end">
          <div className="flex-1">
            <Field label="Search">
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                <input
                  className="input pl-9"
                  value={q}
                  onChange={(e) => setQ(e.target.value)}
                  placeholder="Name, role or company"
                />
              </div>
            </Field>
          </div>
          <label className="flex items-center gap-2 pb-2 text-sm text-slate-300">
            <input
              type="checkbox"
              checked={hasEmail}
              onChange={(e) => setHasEmail(e.target.checked)}
              className="h-4 w-4 rounded border-ink-600 bg-ink-900"
            />
            Has verified email
          </label>
          <label className="flex items-center gap-2 pb-2 text-sm text-slate-300">
            <input
              type="checkbox"
              checked={verifiedOnly}
              onChange={(e) => setVerifiedOnly(e.target.checked)}
              className="h-4 w-4 rounded border-ink-600 bg-ink-900"
            />
            Verified only
          </label>
        </div>
      </Card>

      {loading && !data ? (
        <SkeletonCards count={6} />
      ) : error && !data ? (
        <ErrorState message={error} onRetry={reload} />
      ) : !data?.items?.length ? (
        <EmptyState
          icon={Users}
          title="No founders discovered yet"
          description="Run research from a startup detail page to scan public team pages, or add a founder's verified email yourself."
        />
      ) : (
        <>
          <p className="text-xs text-slate-500">{data.total} contacts</p>
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {data.items.map((f: any) => (
              <Card key={f.id} className="flex flex-col gap-3">
                <div className="flex items-start gap-3">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-brand-500 to-violet-600 text-xs font-bold text-white">
                    {f.name?.slice(0, 2).toUpperCase()}
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-semibold text-slate-100">{f.name}</p>
                    <p className="truncate text-xs text-slate-500">{f.designation}</p>
                    {f.startup && (
                      <Link to={`/startups/${f.startup_id}`} className="truncate text-[11px] text-brand-300 hover:text-brand-200">
                        {f.startup.name}
                      </Link>
                    )}
                  </div>
                  {f.email_available ? (
                    <BadgeCheck className="h-4 w-4 text-emerald-400" />
                  ) : (
                    <ShieldQuestion className="h-4 w-4 text-slate-500" />
                  )}
                </div>

                <div className="rounded-xl border border-ink-700/60 px-3 py-2">
                  {f.email_available ? (
                    <>
                      <p className="truncate text-xs text-slate-200">{f.public_email}</p>
                      <p className="mt-0.5 text-[10px] text-slate-500">
                        {prettyStatus(f.email_verification_status)} · {f.email_source || "public source"}
                      </p>
                    </>
                  ) : (
                    <p className="text-[11px] text-slate-500">
                      No public address. If you verified one yourself, add it with its source URL.
                    </p>
                  )}
                </div>

                <div className="mt-auto flex flex-wrap gap-2">
                  <Button
                    size="sm"
                    icon={Mail}
                    onClick={() => draft(f)}
                    loading={busy === `email-${f.id}`}
                    disabled={!f.email_available}
                  >
                    Draft email
                  </Button>
                  <Button size="sm" variant="outline" icon={UserPlus} onClick={() => setConfirming(f)}>
                    {f.email_available ? "Update email" : "Add email"}
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    icon={MailX}
                    className="ml-auto text-slate-500 hover:text-rose-300"
                    onClick={() => setSuppressing(f)}
                  >
                    Suppress
                  </Button>
                </div>
              </Card>
            ))}
          </div>
        </>
      )}

      <ConfirmEmailModal
        founder={confirming}
        onClose={() => setConfirming(null)}
        onSaved={() => {
          setConfirming(null);
          void reload();
        }}
      />
      <SuppressModal
        founder={suppressing}
        onClose={() => setSuppressing(null)}
        onSaved={() => {
          setSuppressing(null);
          void reload();
        }}
      />
    </div>
  );
}

function ConfirmEmailModal({ founder, onClose, onSaved }: { founder: any; onClose: () => void; onSaved: () => void }) {
  const toast = useToast();
  const [email, setEmail] = useState("");
  const [source, setSource] = useState("");
  const [confirm, setConfirm] = useState(false);
  const [loading, setLoading] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      await post(`/founders/${founder.id}/email`, { email, source_url: source, confirm_public: confirm });
      toast.success("Verified email saved");
      onSaved();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <Modal
      open={Boolean(founder)}
      title={`Email for ${founder?.name || "founder"}`}
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button onClick={submit} loading={loading} disabled={!email.includes("@") || !confirm}>
            Save verified email
          </Button>
        </>
      }
    >
      <form onSubmit={submit} className="space-y-3">
        <Field label="Email address">
          <input className="input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
        </Field>
        <Field label="Where you found it" hint="A public profile, team page, or a direct confirmation from the person.">
          <input className="input" value={source} onChange={(e) => setSource(e.target.value)} placeholder="https://…" />
        </Field>
        <label className="flex items-start gap-2 text-xs text-slate-400">
          <input
            type="checkbox"
            checked={confirm}
            onChange={(e) => setConfirm(e.target.checked)}
            className="mt-0.5 h-4 w-4 rounded border-ink-600 bg-ink-900"
          />
          I confirm this address is publicly listed or was personally verified. It was not guessed.
        </label>
      </form>
    </Modal>
  );
}

function SuppressModal({ founder, onClose, onSaved }: { founder: any; onClose: () => void; onSaved: () => void }) {
  const toast = useToast();
  const [reason, setReason] = useState("asked not to be contacted");
  const [loading, setLoading] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      await post(`/founders/${founder.id}/suppress`, {
        email: founder.public_email || undefined,
        reason,
      });
      toast.info("Address added to your suppression list");
      onSaved();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <Modal
      open={Boolean(founder)}
      title={`Suppress ${founder?.name || "contact"}`}
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button variant="danger" onClick={submit} loading={loading}>
            Suppress address
          </Button>
        </>
      }
    >
      <form onSubmit={submit} className="space-y-3">
        <p className="text-sm text-slate-400">
          Suppressed addresses are never contacted, across every draft and campaign.
        </p>
        <Field label="Reason">
          <input className="input" value={reason} onChange={(e) => setReason(e.target.value)} />
        </Field>
        {!founder?.public_email && (
          <p className="text-xs text-amber-300">This founder has no stored address; suppression will record their current email only.</p>
        )}
      </form>
    </Modal>
  );
}
