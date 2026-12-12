import type { ReactNode } from "react";

interface EventBadgeProps {
  variant: "category" | "sold-out" | "available" | "past";
  children: ReactNode;
}

const VARIANT_CLASSES: Record<string, string> = {
  category: "badge--category",
  "sold-out": "badge--sold-out",
  available: "badge--available",
  past: "badge--past",
};

export function EventBadge({ variant, children }: EventBadgeProps) {
  return (
    <span className={`badge ${VARIANT_CLASSES[variant]}`}>{children}</span>
  );
}