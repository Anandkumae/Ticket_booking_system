import type { ReactNode } from "react";

interface SkeletonProps {
  className?: string;
  children?: ReactNode;
  variant?: "text" | "rect" | "circle";
}

const VARIANT_CLASSES: Record<string, string> = {
  text: "h-4 w-full rounded-sm",
  rect: "h-24 w-full rounded-md",
  circle: "h-12 w-12 rounded-full",
};

export function Skeleton({
  className,
  children,
  variant = "rect",
}: SkeletonProps) {
  return (
    <div className={`skeleton ${VARIANT_CLASSES[variant]} ${className ?? ""}`}>
      {children}
    </div>
  );
}