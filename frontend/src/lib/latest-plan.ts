import type { Plan } from "./types";

/** Memory only, because Kroger doesn't allow saving its prices. A refresh looks them up again. */
let latest: Plan | null = null;

export const rememberPlan = (plan: Plan) => {
  latest = plan;
};

export const recallPlan = (id: string) => (latest && (latest.id ?? "unsaved") === id ? latest : null);
