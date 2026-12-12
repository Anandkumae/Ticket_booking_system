interface AlertBannerProps {
  variant: "error" | "success" | "info";
  message: string;
}

const VARIANT_CLASSES: Record<AlertBannerProps["variant"], string> = {
  error: "border-rose-200 bg-rose-50 text-rose-800",
  success: "border-emerald-200 bg-emerald-50 text-emerald-800",
  info: "border-slate-200 bg-slate-100 text-slate-700",
};

export function AlertBanner({ variant, message }: AlertBannerProps) {
  return (
    <div
      role={variant === "error" ? "alert" : "status"}
      className={`rounded-md border px-4 py-3 text-sm ${VARIANT_CLASSES[variant]}`}
    >
      {message}
    </div>
  );
}
