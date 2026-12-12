import { formatCurrency } from "../utils/format";

interface PriceTagProps {
  amount: string | number;
  size?: "large" | "small";
  muted?: boolean;
}

export function PriceTag({ amount, size = "large", muted = false }: PriceTagProps) {
  return (
    <span className={`price ${size === "small" ? "price--small" : ""} ${muted ? "text-slate-500" : ""}`}>
      {formatCurrency(amount)}
    </span>
  );
}