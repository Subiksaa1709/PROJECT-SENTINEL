import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center rounded px-2 py-0.5 text-[11px] font-mono font-medium uppercase tracking-wider border",
  {
    variants: {
      variant: {
        solid: "bg-white text-black border-white",
        outline: "bg-black text-white border-zinc-600",
        subtle: "bg-zinc-900 text-zinc-300 border-zinc-800",
        dashed: "bg-black text-zinc-200 border-dashed border-zinc-500",
      },
    },
    defaultVariants: {
      variant: "outline",
    },
  }
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}
