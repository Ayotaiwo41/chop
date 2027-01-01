import { Check } from "lucide-react";
import type { ComponentProps, ReactNode } from "react";

import { cn } from "@/lib/utils";

type QuestionProps = { title: string; hint?: ReactNode; isTitleHidden?: boolean; children: ReactNode };

export function Question({ title, hint, isTitleHidden, children }: QuestionProps) {
  return (
    <fieldset className="mt-9 min-w-0 first:mt-0">
      <legend className={isTitleHidden ? "sr-only" : "font-heading text-xl"}>{title}</legend>
      {hint && <p className="mt-1 max-w-prose text-muted-foreground">{hint}</p>}
      <div className="mt-3">{children}</div>
    </fieldset>
  );
}

type ChoiceProps = Omit<ComponentProps<"input">, "type"> & { type?: "radio" | "checkbox"; detail?: string };

export function Choice({ type = "radio", detail, children, className, ...input }: ChoiceProps) {
  return (
    <label
      className={cn(
        "paper group relative flex min-h-12 cursor-pointer items-center gap-2 rounded-md px-4 py-2 transition-colors",
        "has-checked:block-ink has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-ring",
        "has-disabled:cursor-not-allowed has-disabled:opacity-60",
        className,
      )}
    >
      <input type={type} className="peer sr-only" {...input} />
      <span className="flex-1">
        <span className="font-medium">{children}</span>
        {detail && <span className="block text-sm opacity-85">{detail}</span>}
      </span>
      <Check aria-hidden="true" strokeWidth={3} className="invisible size-4 shrink-0 peer-checked:visible" />
    </label>
  );
}

type FieldProps = ComponentProps<"input"> & { label: string; prefix?: string; suffix?: string };

export function Field({ label, prefix, suffix, className, ...input }: FieldProps) {
  return (
    <label className={cn("block", className)}>
      <span className="font-medium">{label}</span>
      <span className="mt-1 flex min-h-12 items-center gap-1 rounded-md border-2 border-input px-3 focus-within:border-foreground focus-within:outline-2 focus-within:outline-foreground">
        {prefix && <span className="text-muted-foreground">{prefix}</span>}
        <input className="w-full min-w-0 bg-transparent py-2 tabular-nums outline-none" {...input} />
        {suffix && <span className="text-muted-foreground">{suffix}</span>}
      </span>
    </label>
  );
}

type SelectProps = ComponentProps<"select"> & { label: string };

export function Select({ label, className, children, ...select }: SelectProps) {
  return (
    <label className={cn("block", className)}>
      <span className="font-medium">{label}</span>
      <select className="mt-1 min-h-12 w-full rounded-md border-2 border-input bg-background px-3" {...select}>
        {children}
      </select>
    </label>
  );
}

export function Problem({ children }: { children: ReactNode }) {
  return (
    <p role="alert" className="border-l-4 border-block bg-card px-4 py-3 font-medium">
      {children}
    </p>
  );
}

export const toggled = <T,>(list: T[], item: T): T[] =>
  list.includes(item) ? list.filter((other) => other !== item) : [...list, item];
