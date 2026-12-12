import { cva, type VariantProps } from "class-variance-authority";
import { forwardRef, type ButtonHTMLAttributes } from "react";
import { cn } from "./utils";

const buttonVariants = cva("ui-button", { variants: { variant: { primary: "ui-button-primary", secondary: "ui-button-secondary", ghost: "ui-button-ghost" }, size: { default: "ui-button-default", small: "ui-button-small" } }, defaultVariants: { variant: "primary", size: "default" } });
export type ButtonProps = Omit<ButtonHTMLAttributes<HTMLButtonElement>, "size"> & VariantProps<typeof buttonVariants>;
export const Button = forwardRef<HTMLButtonElement, ButtonProps>(({ className, variant, size, ...props }, ref) => <button ref={ref} className={cn(buttonVariants({ variant, size }), className)} {...props} />);
Button.displayName = "Button";
