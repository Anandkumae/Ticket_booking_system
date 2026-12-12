import { type ButtonHTMLAttributes, type ReactNode, forwardRef } from "react";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "outline" | "ghost" | "danger";
  size?: "sm" | "md" | "lg";
  fullWidth?: boolean;
  loading?: boolean;
  children: ReactNode;
}

const VARIANT_CLASSES: Record<string, string> = {
  primary: "btn--primary",
  secondary: "btn--secondary",
  outline: "btn--outline",
  ghost: "btn--ghost",
  danger: "btn--danger",
};

const SIZE_CLASSES: Record<string, string> = {
  sm: "btn--sm",
  md: "",
  lg: "btn--lg",
};

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  (
    { variant = "primary", size = "md", fullWidth = false, loading = false, className, children, ...props },
    ref
  ) => {
    return (
      <button
        ref={ref}
        className={[
          "btn",
          VARIANT_CLASSES[variant],
          SIZE_CLASSES[size],
          fullWidth ? "btn--full" : "",
          loading ? "btn-loading" : "",
          className,
        ]
          .filter(Boolean)
          .join(" ")}
        disabled={loading || props.disabled}
        {...props}
      >
        {children}
      </button>
    );
  }
);

Button.displayName = "Button";