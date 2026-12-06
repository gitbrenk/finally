import type { ReactNode } from "react";

export function Panel({
  title,
  hint,
  children,
}: {
  title: string;
  hint?: string;
  children: ReactNode;
}) {
  return (
    <section className="bg-ground flex min-h-0 flex-col">
      <header className="flex items-baseline justify-between gap-2 px-3 pt-2 pb-1.5">
        <h2 className="text-ink text-sm font-medium">{title}</h2>
        {hint && <span className="text-dim text-xs">{hint}</span>}
      </header>
      <div className="min-h-0 flex-1">{children}</div>
    </section>
  );
}
