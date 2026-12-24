import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

export const buttonVariants = cva(
  "inline-flex shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-full font-medium transition-colors disabled:pointer-events-none disabled:opacity-45 [&_svg]:size-4 [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        dark: "bg-ink text-white hover:bg-ink-soft",
        light: "bg-white text-ink shadow-pill hover:bg-fill",
        soft: "bg-fill text-ink hover:bg-line",
        ghost: "text-ink hover:bg-fill",
        danger: "bg-red-700 text-white hover:bg-red-800",
      },
      size: { sm: "h-9 px-4 text-[13px]", md: "h-11 px-5 text-sm", icon: "h-11 w-11" },
    },
    defaultVariants: { variant: "dark", size: "md" },
  },
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, type = "button", ...props }, ref) => (
    <button
      ref={ref}
      type={type}
      className={cn(buttonVariants({ variant, size }), className)}
      {...props}
    />
  ),
);
Button.displayName = "Button";
