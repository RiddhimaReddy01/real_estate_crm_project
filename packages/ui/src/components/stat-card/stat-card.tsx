export function StatCard({
  label,
  value,
  tone,
}: {
  label: string;
  value: string;
  tone?: "emerald" | "sky" | "violet";
}) {
  const leftBorder =
    tone === "emerald"
      ? "border-l-emerald-500"
      : tone === "sky"
      ? "border-l-sky-500"
      : "border-l-violet-500";

  return (
    <div className={`rounded-xl border border-border border-l-4 bg-card p-4 ${leftBorder}`}>
      <span className="text-xs text-muted-foreground">{label}</span>
      <div className="mt-2 text-2xl font-semibold text-foreground">
        {value}
      </div>
    </div>
  );
}