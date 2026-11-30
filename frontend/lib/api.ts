"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { components } from "./api-types";

export type Applicant = components["schemas"]["ApplicantOut"];
export type ApplicantInput = components["schemas"]["ApplicantIn"];

export type Why = {
  summary: string; raised_score: string[]; lowered_score: string[]; text: string;
  co_applicant?: { score: number; approved: boolean }; guarantor?: { score: number; approved: boolean }; cash_flow?: string;
};
export type ModelResult = { pd?: number; score: number; approved: boolean; why: Why };

export type Overview = {
  total: number;
  approved: { traditional: number; creditsaathi: number };
  no_credit_history: { total: number; traditional: number; creditsaathi: number };
  cs_approved_trad_declined: { count: number; ids: number[] };
};
export type Group = {
  key: string;
  label: string;
  count: number;
  traditional_approved: number;
  creditsaathi_approved: number;
  ids: number[];
};
export type TransferRow = {
  id: number;
  name_tag: string;
  traditional: { approved: boolean; why: string };
  se_only: ModelResult;
  with_transfer: ModelResult;
};
export type Transfer = {
  rows: TransferRow[];
  totals: { n: number; traditional: number; se_only: number; with_transfer: number; se_only_model: number; with_transfer_model: number };
};

export class ApiError extends Error {
  constructor(message: string, public fieldErrors: { field: string; message: string }[] = []) {
    super(message);
  }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`/api${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...init?.headers },
    });
  } catch {
    throw new ApiError("Can't reach the scoring server. Check that the backend is running.");
  }
  if (res.status === 204) return undefined as T;
  const body = await res.json().catch(() => null);
  if (!res.ok) {
    const detail = body?.detail;
    if (Array.isArray(detail)) throw new ApiError(detail.map((d) => d.message).join(" "), detail);
    throw new ApiError(typeof detail === "string" ? detail : "The request failed. Try again.");
  }
  return body as T;
}

export const useHealth = () =>
  useQuery({
    queryKey: ["health"],
    queryFn: () => call<{ status: string; model_name: string; model_version: string }>("/health"),
  });

export const useApplicants = (search = "") =>
  useQuery({
    queryKey: ["applicants", search],
    queryFn: () => call<Applicant[]>(`/applicants?search=${encodeURIComponent(search)}`),
  });

export const useApplicant = (id: number) =>
  useQuery({ queryKey: ["applicant", id], queryFn: () => call<Applicant>(`/applicants/${id}`) });

export const useOverview = () => useQuery({ queryKey: ["overview"], queryFn: () => call<Overview>("/overview") });

export const useFairness = () =>
  useQuery({ queryKey: ["fairness"], queryFn: () => call<{ total: number; groups: Group[] }>("/fairness") });

export const useTransfer = () => useQuery({ queryKey: ["transfer"], queryFn: () => call<Transfer>("/transfer") });

function useRefreshAll() {
  const qc = useQueryClient();
  return () => qc.invalidateQueries({ predicate: (q) => !["health"].includes(q.queryKey[0] as string) });
}

export function useSaveApplicant(id?: number) {
  const refresh = useRefreshAll();
  return useMutation({
    mutationFn: (body: ApplicantInput) =>
      call<Applicant>(id ? `/applicants/${id}` : "/applicants", {
        method: id ? "PUT" : "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: refresh,
  });
}

export function useDeleteApplicant() {
  const refresh = useRefreshAll();
  return useMutation({
    mutationFn: (id: number) => call<void>(`/applicants/${id}`, { method: "DELETE" }),
    onSuccess: refresh,
  });
}
