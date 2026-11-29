import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowLeft, ArrowRight, Check, Github, Rocket, Sparkles, UserRound } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { errorMessage, post } from "../lib/api";
import { splitList } from "../lib/format";
import { Button, Progress } from "../components/ui";

const STEPS = [
  { label: "Basics", icon: UserRound },
  { label: "Skills & preferences", icon: Sparkles },
  { label: "Links & finish", icon: Check },
];

export default function Onboarding() {
  const { user, refresh } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const [step, setStep] = useState(0);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [form, setForm] = useState({
    full_name: user?.full_name || "",
    headline: "",
    public_email: user?.email || "",
    location: "",
    graduation_year: "" as string | number,
    summary: "",
    skills: "Java, Python, Spring Boot, React, SQL",
    preferred_roles: "Full Stack Developer, Software Engineering Intern",
    preferred_locations: "Bangalore, Hyderabad, Remote",
    employment_types: "Internship",
    linkedin_url: "",
    github_url: "",
    github_username: "",
  });

  const set = (key: string, value: string | number) => setForm((f) => ({ ...f, [key]: value }));

  const saveProfile = async () => {
    setError("");
    if (!form.full_name.trim()) {
      setError("Your full name is required.");
      return false;
    }
    setSaving(true);
    try {
      await post("/profile/manual", {
        full_name: form.full_name.trim(),
        headline: form.headline,
        email: form.public_email,
        location: form.location,
        summary: form.summary,
        graduation_year: form.graduation_year ? Number(form.graduation_year) : null,
        skills: splitList(form.skills),
        preferred_roles: splitList(form.preferred_roles),
        preferred_locations: splitList(form.preferred_locations),
        employment_types: splitList(form.employment_types),
        linkedin_url: form.linkedin_url,
        github_url: form.github_url,
      });
      return true;
    } catch (err) {
      setError(errorMessage(err));
      return false;
    } finally {
      setSaving(false);
    }
  };

  const next = async () => {
    if (step === 1) {
      const ok = await saveProfile();
      if (!ok) return;
    }
    setStep((s) => Math.min(2, s + 1));
  };

  const finish = async (skipGithub = false) => {
    setError("");
    setSaving(true);
    try {
      // Finish onboarding first so a slow or failing GitHub import can never
      // block it (it used to take 60s+ and surface as "Internal server error").
      await post("/profile/onboarding/complete");
      await refresh();
      if (!skipGithub && form.github_username.trim()) {
        void post("/github/public", { username: form.github_username.trim() })
          .then(() => toast.success("GitHub connected — public repositories analysed"))
          .catch((err) => toast.error(errorMessage(err)));
      }
      navigate("/", { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const StepIcon = STEPS[step].icon;

  return (
    <div className="flex min-h-screen items-center justify-center bg-ink-950 px-4 py-10">
      <div className="w-full max-w-2xl">
        <div className="mb-6 flex items-center gap-3">
          <div className="rounded-2xl bg-gradient-to-br from-brand-500 to-violet-600 p-3 text-white shadow-glow">
            <Rocket className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-slate-50">Set up your candidate profile</h1>
            <p className="text-xs text-slate-500">Three quick steps — everything can be edited later.</p>
          </div>
        </div>

        <div className="surface p-6">
          <div className="mb-5 flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-100">
              <StepIcon className="h-4 w-4 text-brand-300" />
              {STEPS[step].label}
            </div>
            <span className="text-xs text-slate-500">
              Step {step + 1} of {STEPS.length}
            </span>
          </div>
          <Progress value={((step + 1) / STEPS.length) * 100} className="mb-6" />

          {step === 0 && (
            <div className="grid gap-4 sm:grid-cols-2">
              <label className="block sm:col-span-2">
                <span className="label">Full name *</span>
                <input className="input" value={form.full_name} onChange={(e) => set("full_name", e.target.value)} />
              </label>
              <label className="block">
                <span className="label">Headline</span>
                <input
                  className="input"
                  value={form.headline}
                  onChange={(e) => set("headline", e.target.value)}
                  placeholder="Full stack developer building with Java & React"
                />
              </label>
              <label className="block">
                <span className="label">Location</span>
                <input
                  className="input"
                  value={form.location}
                  onChange={(e) => set("location", e.target.value)}
                  placeholder="Hyderabad, India"
                />
              </label>
              <label className="block">
                <span className="label">Graduation year</span>
                <input
                  className="input"
                  type="number"
                  value={form.graduation_year}
                  onChange={(e) => set("graduation_year", e.target.value)}
                  placeholder="2027"
                />
              </label>
              <label className="block">
                <span className="label">Public email</span>
                <input
                  className="input"
                  type="email"
                  value={form.public_email}
                  onChange={(e) => set("public_email", e.target.value)}
                />
              </label>
              <label className="block sm:col-span-2">
                <span className="label">Short summary</span>
                <textarea
                  className="input min-h-[90px]"
                  value={form.summary}
                  onChange={(e) => set("summary", e.target.value)}
                  placeholder="CS student building REST APIs and AI-powered web apps. Looking for a 3-month internship with PPO."
                />
              </label>
            </div>
          )}

          {step === 1 && (
            <div className="grid gap-4">
              <label className="block">
                <span className="label">Skills (comma separated)</span>
                <textarea
                  className="input min-h-[70px]"
                  value={form.skills}
                  onChange={(e) => set("skills", e.target.value)}
                />
              </label>
              <label className="block">
                <span className="label">Preferred roles</span>
                <input
                  className="input"
                  value={form.preferred_roles}
                  onChange={(e) => set("preferred_roles", e.target.value)}
                />
              </label>
              <label className="block">
                <span className="label">Preferred locations</span>
                <input
                  className="input"
                  value={form.preferred_locations}
                  onChange={(e) => set("preferred_locations", e.target.value)}
                />
              </label>
              <label className="block">
                <span className="label">Employment types</span>
                <input
                  className="input"
                  value={form.employment_types}
                  onChange={(e) => set("employment_types", e.target.value)}
                  placeholder="Internship, Remote"
                />
              </label>
            </div>
          )}

          {step === 2 && (
            <div className="space-y-4">
              <label className="block">
                <span className="label">LinkedIn profile URL (optional)</span>
                <input
                  className="input"
                  value={form.linkedin_url}
                  onChange={(e) => set("linkedin_url", e.target.value)}
                  placeholder="https://www.linkedin.com/in/your-handle"
                />
                <span className="mt-1 block text-[11px] text-slate-500">
                  We never scrape LinkedIn. Add the URL and upload your LinkedIn PDF export on the profile page.
                </span>
              </label>
              <label className="block">
                <span className="label">GitHub username (optional)</span>
                <div className="relative">
                  <Github className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                  <input
                    className="input pl-9"
                    value={form.github_username}
                    onChange={(e) => set("github_username", e.target.value)}
                    placeholder="Jaswanth-arjun"
                  />
                </div>
                <span className="mt-1 block text-[11px] text-slate-500">
                  Public repositories only. Adds verified project evidence and skills to your profile.
                </span>
              </label>
              <div className="rounded-xl border border-ink-700 bg-ink-850/60 p-4 text-xs leading-relaxed text-slate-400">
                By finishing, matches will be calculated from your skills and preferences. Every score is an
                interpretable fit indicator — never a claim that you will be hired.
              </div>
            </div>
          )}

          {error && (
            <div className="mt-4 rounded-xl border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-sm text-rose-200">
              {error}
            </div>
          )}

          <div className="mt-6 flex items-center justify-between">
            <Button
              variant="ghost"
              onClick={() => setStep((s) => Math.max(0, s - 1))}
              disabled={step === 0}
              icon={ArrowLeft}
            >
              Back
            </Button>
            <div className="flex items-center gap-2">
              {step === 2 && (
                <Button variant="ghost" onClick={() => finish(true)} loading={saving}>
                  Skip GitHub
                </Button>
              )}
              {step < 2 ? (
                <Button onClick={next} loading={saving}>
                  Continue <ArrowRight className="h-4 w-4" />
                </Button>
              ) : (
                <Button onClick={() => finish(false)} loading={saving} variant="success">
                  Finish setup <Check className="h-4 w-4" />
                </Button>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
