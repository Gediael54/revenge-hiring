"use server";

import { revalidatePath } from "next/cache";
import { textoDoArquivo } from "@/lib/arquivo";
import { ehDocumento, lerDocumento } from "@/lib/documento";
import { answerQuestion, type Exchange, type MapItem, parseQuestion, profileState, type Question, summarize } from "@/lib/interview";
import { loadScopeQuestions, parseScope } from "@/app/interviewData";
import { type Destino, organizar, type Relatorio } from "@/lib/organizar";
import { loadTechDictionary } from "@/lib/technologies";
import { deTexto, normalizar as normalizarPerfil, paraTexto } from "@/lib/perfil";
import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { pedidoDoFormulario, perfilDoFormulario, statusValido, urlValida } from "@/lib/formulario";
import { checkPage, findDuplicate } from "@/lib/careerSites";
import { dispararRobo } from "@/lib/github";
import { supabaseServidor } from "@/lib/supabase/server";
import { normalizar, limpar } from "@/lib/curriculo";
import { buildResumeFromStories } from "@/lib/resumeFromStories";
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
export async function mudarStatus(id: number, status: string): Promise<Retorno> {
  if (!statusValido(status)) return { erro: "Status inválido." };
  const supabase = await supabaseServidor();
  const { error } = await supabase.from("vagas").update({ status }).eq("id", id);
  if (error) return { erro: error.message };
  revalidatePath("/");
  revalidatePath(`/vagas/${id}`);
  return { ok: "Status atualizado." };
}

export async function salvarNotas(id: number, notas: string): Promise<Retorno> {
  const supabase = await supabaseServidor();
  const { error } = await supabase.from("vagas").update({ notas: notas.slice(0, 5000) }).eq("id", id);
  return error ? { erro: error.message } : { ok: "Notas salvas." };
}

/** null restaura o currículo gerado pelo robô. */
export async function salvarCurriculo(id: number, curriculo: Curriculo | null): Promise<Retorno> {
  const supabase = await supabaseServidor();
  const valor = curriculo ? limpar(normalizar(curriculo)) : null;
  const { error } = await supabase.from("vagas").update({ curriculo_editado: valor }).eq("id", id);
  if (error) return { erro: error.message };
  revalidatePath(`/vagas/${id}`);
  return { ok: curriculo ? "Currículo salvo." : "Currículo original restaurado." };
}

/**
 * The resume for one job assembled from the stories of Minha base (#17, lib/resumeFromStories.ts, no AI), saved as
 * the job's edited resume: the editor and the PDF are the ones the robot's resume already uses.
 */
/** The built resume comes back with the answer, so the editor shows it without waiting for the page (issue #37). */
export async function buildResumeForJob(id: number): Promise<Retorno & { curriculo?: Curriculo }> {
  const supabase = await supabaseServidor();
  const [{ data: vaga }, { data: perfil }, dictionary] = await Promise.all([
    supabase.from("vagas").select("id, titulo, requisitos, atividades, idioma").eq("id", id).maybeSingle(),
    supabase.from("perfis").select("perfil, perfil_estruturado").maybeSingle(),
    loadTechDictionary(supabase),
  ]);
  if (!vaga || !perfil) return { erro: "Vaga ou perfil não encontrado." };
  const base = perfil.perfil_estruturado ? normalizarPerfil(perfil.perfil_estruturado) : deTexto(perfil.perfil ?? "");
  if (!base.experiencias.some((e) => e.conquistas.length)) return { erro: "Sua base ainda não tem histórias: responda a entrevista na Minha base." };
  const curriculo = limpar(normalizar(buildResumeFromStories(base, vaga, dictionary)));
  const r = await salvarCurriculo(id, curriculo);
  return r.erro ? r : { ...r, curriculo };
}

// ------------------------------------------------------------------ perfil
/** Saves "Meu perfil". Each account has exactly one profile, created by the database with the account; RLS lets a
 * person edit only their own. */
export async function salvarPerfil(_: Retorno, fd: FormData): Promise<Retorno> {
  const lido = perfilDoFormulario(fd);
  if ("erro" in lido) return { erro: lido.erro };
  const supabase = await supabaseServidor();
  const { error } = await supabase.from("perfis").update(lido.dados).eq("id", String(fd.get("id") ?? "")).select("id").single();
  if (error) return { erro: error.message };
  revalidatePath("/perfil");
  // an answer, not a redirect: the message must not wait for a router navigation (issue #37)
  return { ok: "Perfil salvo." };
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
 * Organizes raw text into the profile with rules only (lib/organizar.ts), saves the profile (structure and the
 * text the robot reads) and keeps the original text with its report in entradas_perfil.
 */
export async function organizarBase(_: RetornoBase, fd: FormData): Promise<RetornoBase> {
  const perfilId = String(fd.get("perfil_id") ?? "");
  const resposta = String(fd.get("resposta") ?? "");
  const digitado = String(fd.get("texto") ?? "");
  const texto = `${resposta}${digitado}`.trim();
  // the answer mark names a story id or "exp:<name>", and an experience name has spaces
  if (!texto.replace(/^\[#.+?\s+\w+\]/, "").trim()) return { erro: "Escreva ou cole algum texto." };
  if (texto.length > 20000) return { erro: "Texto grande demais: mande em partes de até 20 mil caracteres." };
  const escolha = String(fd.get("destino") ?? "");
  const destino: Destino =
    escolha === "nova"
      ? { nova: { empresa: String(fd.get("nova_empresa") ?? ""), cargo: String(fd.get("nova_cargo") ?? ""), periodo: String(fd.get("nova_periodo") ?? "") } }
      : escolha.startsWith("exp:")
        ? { experiencia: Number(escolha.slice(4)) }
        : {};

  const supabase = await supabaseServidor();
  const [{ data: perfil }, dictionary] = await Promise.all([
    supabase.from("perfis").select("id, perfil, perfil_estruturado").eq("id", perfilId).maybeSingle(),
    loadTechDictionary(supabase),
  ]);
  if (!perfil) return { erro: "Perfil não encontrado." };
  const base = perfil.perfil_estruturado ? normalizarPerfil(perfil.perfil_estruturado) : deTexto(perfil.perfil ?? "");
  // a whole resume (sections like "Experiência", "Formação") goes through the document reader; notes and answers
  // through the organizer
  const { perfil: novo, relatorio } = !resposta && ehDocumento(texto) ? lerDocumento(texto, base, dictionary) : organizar(texto, base, dictionary, destino);

  const { error } = await supabase.from("perfis").update({ perfil_estruturado: novo, perfil: paraTexto(novo) }).eq("id", perfilId);
  if (error) return { erro: error.message };
  await supabase.from("entradas_perfil").insert({ perfil_id: perfilId, texto, relatorio });
  revalidatePath("/perfil");
  revalidatePath("/perfil/base");
  return { relatorio, em: Date.now() };
}

/** `history`: the exchanges of this visit, carried from the previous state; `texto`: the answer back on an error. */
const MAX_EXCHANGES = 3;
/** `questions` and `map`: the scope's questions read again after the answer, so the next one shows at once. */
export type InterviewReturn = { history: Exchange[]; erro?: string; texto?: string; questions?: Question[]; map?: MapItem[] };

/**
 * One answer of the interview (Minha base and the job page): parsed by rules (lib/interview.ts), added to the
 * profile without overwriting anything, and kept as typed in entradas_perfil with the question it answered.
 */
export async function answerInterview(prev: InterviewReturn, fd: FormData): Promise<InterviewReturn> {
  const perfilId = String(fd.get("perfil_id") ?? "");
  const texto = String(fd.get("texto") ?? "").trim();
  const question = parseQuestion(String(fd.get("question") ?? ""));
  const history = prev.history;
  if (!question) return { history, erro: "Pergunta inválida: recarregue a página.", texto };
  if (!texto) return { history, erro: "Escreva a sua resposta.", texto };
  if (texto.length > 20000) return { history, erro: "Resposta grande demais: mande em partes de até 20 mil caracteres.", texto };

  const supabase = await supabaseServidor();
  const [{ data: perfil }, dictionary] = await Promise.all([
    supabase.from("perfis").select("id, perfil, perfil_estruturado, cargos, modalidades, salario_minimo, cidades_aceitas").eq("id", perfilId).maybeSingle(),
    loadTechDictionary(supabase),
  ]);
  if (!perfil) return { history, erro: "Perfil não encontrado.", texto };
  const before = profileState(perfil);
  const { state, report, columns } = answerQuestion(question, texto, before, dictionary);
  if (state !== before) {
    const { error } = await supabase
      .from("perfis")
      .update({ perfil_estruturado: state.base, perfil: paraTexto(state.base), ...columns })
      .eq("id", perfilId);
    if (error) return { history, erro: error.message, texto };
  }
  await supabase.from("entradas_perfil").insert({ perfil_id: perfilId, texto, relatorio: report });
  revalidatePath("/perfil");
  revalidatePath("/perfil/base");
  revalidatePath("/vagas/[id]", "page");
  const scope = parseScope(String(fd.get("scope") ?? ""));
  const fresh = scope ? await loadScopeQuestions(supabase, scope) : null;
  return {
    history: [...history, { question: report.question, answer: texto, summary: summarize(report) }].slice(-MAX_EXCHANGES),
    ...fresh,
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
