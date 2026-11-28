import { createContext, useCallback, useContext, useState, ReactNode } from "react";
import { CheckCircle2, Info, X, XCircle } from "lucide-react";
import { cn } from "../lib/format";

type ToastKind = "success" | "error" | "info";

interface ToastItem {
  id: number;
  kind: ToastKind;
  message: string;
}

interface ToastCtx {
  push: (kind: ToastKind, message: string) => void;
  success: (message: string) => void;
  error: (message: string) => void;
  info: (message: string) => void;
}

const ToastContext = createContext<ToastCtx>({
  push: () => {},
  success: () => {},
  error: () => {},
  info: () => {},
});

let counter = 0;

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);

  const remove = useCallback((id: number) => {
    setItems((list) => list.filter((t) => t.id !== id));
  }, []);

  const push = useCallback(
    (kind: ToastKind, message: string) => {
      const id = ++counter;
      setItems((list) => [...list, { id, kind, message }]);
      window.setTimeout(() => remove(id), 5000);
    },
    [remove],
  );

  return (
    <ToastContext.Provider
      value={{
        push,
        success: (m) => push("success", m),
        error: (m) => push("error", m),
        info: (m) => push("info", m),
      }}
    >
      {children}
      <div className="pointer-events-none fixed bottom-4 right-4 z-[100] flex w-full max-w-sm flex-col gap-2">
        {items.map((toast) => (
          <div
            key={toast.id}
            className={cn(
              "pointer-events-auto flex items-start gap-3 rounded-xl border px-4 py-3 text-sm shadow-xl animate-fade-in",
              toast.kind === "success" && "border-emerald-500/40 bg-emerald-950/90 text-emerald-100",
              toast.kind === "error" && "border-rose-500/40 bg-rose-950/90 text-rose-100",
              toast.kind === "info" && "border-brand-500/40 bg-ink-850/95 text-slate-100",
            )}
          >
            {toast.kind === "success" && <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />}
            {toast.kind === "error" && <XCircle className="mt-0.5 h-4 w-4 shrink-0" />}
            {toast.kind === "info" && <Info className="mt-0.5 h-4 w-4 shrink-0" />}
            <span className="flex-1 leading-snug">{toast.message}</span>
            <button onClick={() => remove(toast.id)} className="opacity-70 transition hover:opacity-100">
              <X className="h-4 w-4" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  return useContext(ToastContext);
}
