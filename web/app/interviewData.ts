import { callApi } from "@/lib/api";
import type { MapItem, Question } from "@/lib/interviewTypes";

/** Where an interview runs: Minha base (the whole profile map) or a job page (the job's missing technologies). */
export type InterviewScope = "base" | `job:${number}`;

/**
 * The open questions of a scope, from the API (api/app/modules/profiles: the gaps, their order and the questions
 * table are read there). Without an answer the page shows no questions instead of failing.
 */
export async function loadScopeQuestions(scope: InterviewScope): Promise<{ questions: Question[]; map: MapItem[] }> {
  const r = await callApi<{ questions: Question[]; map: MapItem[] | null }>(`/profiles/interview?scope=${scope}`);
  return r.erro === undefined ? { questions: r.data.questions, map: r.data.map ?? [] } : { questions: [], map: [] };
}
