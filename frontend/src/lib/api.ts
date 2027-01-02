import type {
  Foods, PlanRequest, PlanResponse, Preferences, SavedThings, StoreLocation, TargetsRequest, TargetsResponse,
} from "./types";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {}

async function call<T>(path: string, body?: object): Promise<T> {
  const response = await send(path, body && {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return response.json();
}

const as = (token: string, method = "GET") => ({ method, headers: { Authorization: `Bearer ${token}` } });

async function send(path: string, options?: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, options);
  } catch {
    throw new ApiError("Chop's kitchen isn't answering. Check your connection and try again.");
  }
  if (response.ok) return response;
  const detail: unknown = (await response.json().catch(() => null))?.detail;
  throw new ApiError(
    typeof detail === "string" ? detail : "Something in those choices didn't work. Check them and try again.",
  );
}

export const getFoods = () => call<Foods>("/ingredients");
export const findStores = (zip: string) => call<StoreLocation[]>(`/stores?zip=${encodeURIComponent(zip)}`);
export const getTargets = (request: TargetsRequest) => call<TargetsResponse>("/targets", request);
export const readNote = (text: string, adult: boolean) =>
  call<Preferences>("/preferences/parse", { text, adult_confirmed: adult });
export const makePlan = (request: PlanRequest) => call<PlanResponse>("/plans", request);
export const getPlan = (id: string) => call<PlanResponse>(`/plans/${encodeURIComponent(id)}`);
export const getSaved = async (token: string): Promise<SavedThings> => (await send("/me/saved", as(token))).json();
export const changeSaved = (token: string, kind: "plans" | "recipes", id: string, keep: boolean) =>
  send(`/me/${kind}/${encodeURIComponent(id)}`, as(token, keep ? "PUT" : "DELETE"));
export const deleteAccount = (token: string) => send("/me", as(token, "DELETE"));
export const errorText = (error: unknown) =>
  error instanceof ApiError ? error.message : "Something went wrong. Try again.";
