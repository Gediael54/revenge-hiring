"use server";

import { revalidatePath } from "next/cache";
import { textoDoArquivo } from "@/lib/arquivo";
import { callApi } from "@/lib/api";
import type { Exchange, MapItem, Question, Relatorio } from "@/lib/interviewTypes";
import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { pedidoDoFormulario, urlValida } from "@/lib/formulario";
import { checkPage, findDuplicate } from "@/lib/careerSites";
import { dispararRobo } from "@/lib/github";
import { supabaseServidor } from "@/lib/supabase/server";
import type { Curriculo } from "@/lib/tipos";

export type Retorno = { erro?: string; ok?: string };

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
/** Saves part of a job through the API (PATCH /jobs/{id}), which checks it and answers the message to show. */
async function changeJob(id: number, change: { status?: string; notes?: string; resume?: Curriculo | null }) {
  const r = await callApi<{ message: string }>(`/jobs/${id}`, change, "PATCH");
  return r.erro !== undefined ? { erro: r.erro } : { ok: r.data.message };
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
export async function salvarCurriculo(id: number, curriculo: Curriculo | null): Promise<Retorno> {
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
export async function adicionarPedido(_: Retorno, fd: FormData): Promise<Retorno> {
  const lido = pedidoDoFormulario(fd);
  if ("erro" in lido) return { erro: lido.erro };
  const supabase = await supabaseServidor();
  const { error } = await supabase.from("pedidos").insert(lido.dados);
  if (error) return { erro: error.message };
  revalidatePath("/adicionar");
  const disparado = await dispararRobo({ so_pedidos: "true" }).catch(() => false);
  return {
    ok: disparado
      ? "Vaga enviada. O robô já começou: em alguns minutos o currículo e o Sobre Mim aparecem aqui."
      : "Vaga enviada. O robô gera o currículo e o Sobre Mim na próxima execução.",
  };
}

export async function apagarPedido(id: number) {
  const supabase = await supabaseServidor();
  await supabase.from("pedidos").delete().eq("id", id);
  revalidatePath("/adicionar");
}

// ------------------------------------------------------------------ sites de carreira
export async function adicionarSite(_: Retorno, fd: FormData): Promise<Retorno> {
  const empresa = String(fd.get("empresa") ?? "").trim();
  const url = String(fd.get("url") ?? "").trim();
  if (!empresa) return { erro: "Informe a empresa." };
  if (!urlValida(url)) return { erro: "O link precisa começar com http:// ou https://." };
  const supabase = await supabaseServidor();

  // already monitored (same page or same company), automatic sources included
  const { data: existing } = await supabase.from("sites_carreira").select("empresa, url, sistema");
  const duplicate = findDuplicate(existing ?? [], empresa, url);
  if (duplicate) return { erro: `Já monitorada: ${duplicate.empresa} (${duplicate.sistema}). Não é preciso cadastrar de novo.` };

  // the page must open; if it shows no sign of jobs, save anyway with a warning (pages built by JavaScript)
  const check = await checkPage(url);
  if (!check.ok) return { erro: `Não consegui abrir essa página: ${check.reason}. Confira o endereço.` };

  const { error } = await supabase.from("sites_carreira").insert({ empresa, url });
  if (error) return { erro: error.code === "23505" ? "Esse site já está na lista." : error.message };
  revalidatePath("/sites");
  return check.looksLikeJobs
    ? { ok: "Site adicionado. O robô passa a ler essa página na próxima execução." }
    : {
        ok: "Site adicionado, mas a página não parece listar vagas. Confira se é a página de vagas (e não a página inicial). O robô vai tentar ler mesmo assim.",
      };
}

export async function apagarSite(id: number) {
  const supabase = await supabaseServidor();
  await supabase.from("sites_carreira").delete().eq("id", id);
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

export async function apagarEntrada(id: number) {
  const supabase = await supabaseServidor();
  await supabase.from("entradas_perfil").delete().eq("id", id);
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
