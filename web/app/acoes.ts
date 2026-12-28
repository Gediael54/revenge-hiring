"use server";

import { revalidatePath } from "next/cache";
import { textoDoArquivo } from "@/lib/arquivo";
import { callApi } from "@/lib/api";
import type { Exchange, MapItem, Question, Relatorio } from "@/lib/interviewTypes";
import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { supabaseServidor } from "@/lib/supabase/server";
import type { Curriculo } from "@/lib/tipos";
import type { Catalog, CatalogCheck } from "@/lib/catalog";
import type { TrackRulesCheck, TrackRulesDraft } from "@/lib/trackRules";

/** `warning`: saved, but the person should look at it. */
export type Retorno = { erro?: string; ok?: string; warning?: boolean };

// ------------------------------------------------------------------ sessão
export async function entrar(_: Retorno, fd: FormData): Promise<Retorno> {
  const email = String(fd.get("email") ?? "").trim();
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return { erro: "E-mail inválido." };
  const h = await headers();
  const origem = h.get("origin") ?? `https://${h.get("host")}`;
  const supabase = await supabaseServidor();
  const { error } = await supabase.auth.signInWithOtp({
    email,
    // só entra quem já foi convidado: o robô roda na assinatura do Claude de quem administra
    options: { shouldCreateUser: false, emailRedirectTo: `${origem}/auth/callback` },
  });
  if (error) return { erro: "Não foi possível enviar o link. Confira se o seu e-mail foi convidado." };
  return { ok: "Enviamos um link de acesso para o seu e-mail." };
}

/** Login com Google. Só entra quem já foi convidado: com o cadastro fechado, o Supabase recusa e-mail novo. */
export async function entrarComGoogle() {
  const h = await headers();
  const origem = h.get("origin") ?? `https://${h.get("host")}`;
  const supabase = await supabaseServidor();
  const { data, error } = await supabase.auth.signInWithOAuth({
    provider: "google",
    options: { redirectTo: `${origem}/auth/callback`, queryParams: { prompt: "select_account" } },
  });
  if (error || !data.url) redirect("/login?erro=google");
  redirect(data.url);
}

export async function sair() {
  const supabase = await supabaseServidor();
  await supabase.auth.signOut();
  redirect("/login");
}

// ------------------------------------------------------------------ vagas
/** `resume`: the edited resume as the API stored it. */
export type ResumeSaved = Retorno & { resume?: Curriculo };

/** Saves part of a job through the API (PATCH /jobs/{id}), which checks it and answers the message to show. */
async function changeJob(id: number, change: { status?: string; notes?: string; resume?: Curriculo | null }): Promise<ResumeSaved> {
  const r = await callApi<{ message: string; resume?: Curriculo }>(`/jobs/${id}`, change, "PATCH");
  return r.erro !== undefined ? { erro: r.erro } : { ok: r.data.message, resume: r.data.resume };
}

export async function mudarStatus(id: number, status: string): Promise<Retorno> {
  const r = await changeJob(id, { status });
  if (r.ok) {
    revalidatePath("/");
    revalidatePath(`/vagas/${id}`);
  }
  return r;
}

export async function salvarNotas(id: number, notas: string): Promise<Retorno> {
  return changeJob(id, { notes: notas });
}

/** null restaura o currículo gerado pelo robô. */
export async function salvarCurriculo(id: number, curriculo: Curriculo | null): Promise<ResumeSaved> {
  const r = await changeJob(id, { resume: curriculo });
  if (r.ok) revalidatePath(`/vagas/${id}`);
  return r;
}

/**
 * The resume for one job assembled from the stories of Minha base (#17, by the API, no AI), saved as
 * the job's edited resume: the editor and the PDF are the ones the robot's resume already uses.
 */
/** The built resume comes back with the answer, so the editor shows it without waiting for the page (issue #37). */
export async function buildResumeForJob(id: number): Promise<Retorno & { curriculo?: Curriculo }> {
  const r = await callApi<{ resume: Curriculo }>("/resumes/from-stories", { job_id: id });
  if (r.erro !== undefined) return { erro: r.erro };
  revalidatePath(`/vagas/${id}`);
  return { ok: "Currículo salvo.", curriculo: r.data.resume };
}

// ------------------------------------------------------------------ perfil
/** Saves "Meu perfil" as typed: the API (PUT /profiles/me) reads the fields, checks them and answers the message. */
export async function salvarPerfil(_: Retorno, fd: FormData): Promise<Retorno> {
  const field = (name: string) => String(fd.get(name) ?? "");
  const r = await callApi<{ message: string }>(
    "/profiles/me",
    {
      name: field("nome"),
      active: fd.get("ativo") === "on",
      roles: field("cargos"),
      unwanted: field("nao_quero"),
      work_modes: fd.getAll("modalidades").map(String),
      cities: field("cidades_aceitas"),
      affirmative_groups: fd.getAll("grupos_afirmativos").map(String),
      min_salary: field("salario_minimo"),
      benefits: field("beneficios_desejados"),
      search_terms: field("termos_busca"),
      include_words: field("palavras_incluir"),
      exclude_words: field("palavras_excluir"),
      max_jobs_per_day: field("max_vagas_dia"),
      sections: field("perfil_estruturado"),
    },
    "PUT",
  );
  if (r.erro !== undefined) return { erro: r.erro };
  revalidatePath("/perfil");
  // an answer, not a redirect: the message must not wait for a router navigation (issue #37)
  return { ok: r.data.message };
}

/** The text the robot reads for the sections on the screen, saved or not (the editor's "Avançado"). */
export async function profileText(sections: string): Promise<{ text?: string; erro?: string }> {
  const r = await callApi<{ text: string }>("/profiles/text", { sections });
  return r.erro !== undefined ? { erro: r.erro } : { text: r.data.text };
}

// ------------------------------------------------------------------ vagas adicionadas à mão
/** Sends the job as typed: the API (POST /job-requests) checks it, saves it and starts the robot when it can. */
export async function adicionarPedido(_: Retorno, fd: FormData): Promise<Retorno> {
  const field = (name: string) => String(fd.get(name) ?? "");
  const r = await callApi<{ message: string }>("/job-requests", {
    url: field("url"),
    title: field("titulo"),
    company: field("empresa"),
    description: field("descricao"),
    notes: field("observacoes"),
  });
  if (r.erro !== undefined) return { erro: r.erro };
  revalidatePath("/adicionar");
  return { ok: r.data.message };
}

export async function apagarPedido(id: number) {
  await callApi(`/job-requests/${id}`, undefined, "DELETE");
  revalidatePath("/adicionar");
}

// ------------------------------------------------------------------ sites de carreira
/** Sends the page as typed: the API (POST /career-sites) opens it, refuses a repeated one and saves it. */
export async function adicionarSite(_: Retorno, fd: FormData): Promise<Retorno> {
  const r = await callApi<{ message: string; warning: boolean }>("/career-sites", {
    company: String(fd.get("empresa") ?? ""),
    url: String(fd.get("url") ?? ""),
  });
  if (r.erro !== undefined) return { erro: r.erro };
  revalidatePath("/sites");
  return { ok: r.data.message, warning: r.data.warning };
}

export async function apagarSite(id: number) {
  await callApi(`/career-sites/${id}`, undefined, "DELETE");
  revalidatePath("/sites");
}

// ------------------------------------------------------------------ Minha base (texto bruto → histórias)
export type RetornoBase = { erro?: string; relatorio?: Relatorio; em?: number };

/**
 * Minha base's text, organized into the profile by the API (api/app/modules/profiles: which engine reads it, the
 * limits and the messages are there), which saves the profile and keeps the original text with its report.
 */
export async function organizarBase(_: RetornoBase, fd: FormData): Promise<RetornoBase> {
  const field = (name: string) => String(fd.get(name) ?? "");
  const r = await callApi<{ report: Relatorio }>("/profiles/raw-text", {
    text: field("texto"),
    answer: field("resposta"),
    target: field("destino"),
    new_company: field("nova_empresa"),
    new_role: field("nova_cargo"),
    new_period: field("nova_periodo"),
  });
  if (r.erro !== undefined) return { erro: r.erro };
  revalidatePath("/perfil");
  revalidatePath("/perfil/base");
  return { relatorio: r.data.report, em: Date.now() };
}

/** `history`: the exchanges of this visit, carried from the previous state; `texto`: the answer back on an error. */
const MAX_EXCHANGES = 3;
/** `questions` and `map`: the scope's questions read again after the answer, so the next one shows at once. */
export type InterviewReturn = { history: Exchange[]; erro?: string; texto?: string; questions?: Question[]; map?: MapItem[] };

type AnswerResult = Exchange & { questions: Question[] | null; map: MapItem[] | null };

/**
 * One answer of the interview (Minha base and the job page), sent as typed with the question it answers: the API
 * parses it by rules, adds it to the profile without overwriting anything and keeps it in entradas_perfil.
 */
export async function answerInterview(prev: InterviewReturn, fd: FormData): Promise<InterviewReturn> {
  const history = prev.history;
  const texto = String(fd.get("texto") ?? "");
  const r = await callApi<AnswerResult>("/profiles/interview/answers", {
    question: String(fd.get("question") ?? ""),
    text: texto,
    scope: String(fd.get("scope") ?? ""),
  });
  if (r.erro !== undefined) return { history, erro: r.erro, texto: texto.trim() };
  revalidatePath("/perfil");
  revalidatePath("/perfil/base");
  revalidatePath("/vagas/[id]", "page");
  const { questions, map, ...exchange } = r.data;
  return {
    history: [...history, exchange].slice(-MAX_EXCHANGES),
    ...(questions ? { questions } : {}),
    ...(map ? { map } : {}),
  };
}

/** The person's own translation of a line of the profile (PUT /resumes/translations), which the API checks. */
export async function saveTranslation(source: string, text: string): Promise<Retorno> {
  const r = await callApi<{ message: string; warning: boolean }>("/resumes/translations", { source, text }, "PUT");
  return r.erro !== undefined ? { erro: r.erro } : { ok: r.data.message, warning: r.data.warning };
}

/** What a draft of the track rules would change (POST /rules/tracks/check); nothing is saved. */
export async function checkTrackRules(draft: TrackRulesDraft, title: string): Promise<{ erro?: string; check?: TrackRulesCheck }> {
  const r = await callApi<TrackRulesCheck>("/rules/tracks/check", { draft, title });
  return r.erro !== undefined ? { erro: r.erro } : { check: r.data };
}

/** Replaces the track rules (PUT /rules/tracks). `version`: of the set just saved, for the next save. */
export async function saveTrackRules(version: string, draft: TrackRulesDraft): Promise<Retorno & { version?: string }> {
  const r = await callApi<{ message: string; version: string }>("/rules/tracks", { version, draft }, "PUT");
  return r.erro !== undefined ? { erro: r.erro } : { ok: r.data.message, version: r.data.version };
}

/** What a draft of the technologies and areas would change (POST /rules/catalog/check); nothing is saved. */
export async function checkCatalog(draft: Catalog): Promise<{ erro?: string; check?: CatalogCheck }> {
  const r = await callApi<CatalogCheck>("/rules/catalog/check", { draft });
  return r.erro !== undefined ? { erro: r.erro } : { check: r.data };
}

/** Replaces the technologies and areas (PUT /rules/catalog). `draft`: as it was stored, with the lines tidied. */
export async function saveCatalog(version: string, draft: Catalog): Promise<Retorno & { version?: string; draft?: Catalog }> {
  const r = await callApi<{ message: string; version: string; draft: Catalog }>("/rules/catalog", { version, draft }, "PUT");
  return r.erro !== undefined ? { erro: r.erro } : { ok: r.data.message, version: r.data.version, draft: r.data.draft };
}

export async function apagarEntrada(id: number) {
  await callApi(`/profiles/entries/${id}`, undefined, "DELETE");
  revalidatePath("/perfil/base");
}

/** Reads an uploaded resume (.docx, .pdf, .txt, .md) into plain text for the "Minha base" box, to review before organizing. */
export async function lerArquivo(fd: FormData): Promise<{ texto?: string; erro?: string }> {
  const supabase = await supabaseServidor();
  const { data } = await supabase.auth.getUser();
  if (!data.user) return { erro: "Entre de novo para enviar arquivos." };
  const arquivo = fd.get("arquivo");
  if (!(arquivo instanceof File) || !arquivo.size) return { erro: "Escolha um arquivo." };
  if (arquivo.size > 4 * 1024 * 1024) return { erro: "Arquivo grande demais (até 4 MB)." };
  try {
    const texto = await textoDoArquivo(arquivo.name, new Uint8Array(await arquivo.arrayBuffer()));
    if (!texto.trim()) return { erro: "Não achei texto neste arquivo (um PDF escaneado é só imagem)." };
    return { texto: texto.slice(0, 20000) };
  } catch {
    return { erro: "Não consegui ler este arquivo. Use .docx, .pdf, .txt ou .md." };
  }
}
