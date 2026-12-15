import dicionario from "./tecnologias.json";
import type { Vaga } from "./tipos";
import { tecnologiasEm, termosDoDicionario } from "./organizar";

/**
 * The "frente" (area) of a job, by deterministic rules over the title (no AI), so every job has one, old ones too.
 * The robot's own column only knew four values (Backend, Dados, IA, Misto) and left many jobs empty.
 * Order matters: the more specific rule first ("Full Stack" before "Front-end" and "Backend").
 */
export const FRENTES = [
  "Full Stack",
  "Mobile",
  "Front-end",
  "QA e Testes",
  "Segurança",
  "Arquitetura",
  "Analytics Engineering",
  "Ciência de Dados e ML",
  "Engenharia de Dados",
  "IA e Agentes",
  "Análise de Dados e BI",
  "DevOps, SRE e Cloud",
  "Produto e Agilidade",
  "ERP e Plataformas (SAP, ServiceNow…)",
  "Backend",
  "Outras áreas",
] as const;
export type Frente = (typeof FRENTES)[number];

const REGRAS: [Frente, RegExp][] = [
  ["Full Stack", /full[\s-]?stack/],
  ["Mobile", /\bmobile\b|android|\bios\b|flutter|react native|swift\b/],
  ["Front-end", /front[\s-]?end|\breact\b|angular|\bvue\b|\bui developer|desenvolvedor(a)? web\b/],
  ["QA e Testes", /\bqa\b|quality assurance|\bsdet\b|\btest(e|es|er|ing)?\b|qualidade de software/],
  ["Segurança", /seguranca|security|cyber|appsec|\bsoc\b|pentest|\biam\b/],
  ["ERP e Plataformas (SAP, ServiceNow…)", /\bsap\b|servicenow|salesforce|totvs|protheus|\berp\b|dynamics|oracle (ebs|apex)|outsystems|low[\s-]?code/],
  ["Arquitetura", /arquitet|architect/],
  ["Analytics Engineering", /analytics engineer/],
  ["Ciência de Dados e ML", /cientista de dados|data scien|machine learning|\bml\b|mlops|estatistic|modelagem estatistica/],
  ["Engenharia de Dados", /engenh\w* de dados|data engineer|engenharia de dados|\betl\b|dataops|big data|data platform|plataforma de dados/],
  ["IA e Agentes", /\bia\b|\bai\b|\bllm|agente|genai|inteligencia artificial|\bprompt/],
  ["Análise de Dados e BI", /analista de dados|data analy|\bbi\b|business intelligence|power ?bi|\banalytics\b|dados|\bdata\b/],
  ["DevOps, SRE e Cloud", /devops|\bsre\b|site reliability|\bcloud\b|infraestrutura|\binfra\b|platform engineer|engenh\w* de plataforma|kubernetes|devsecops/],
  ["Produto e Agilidade", /product (owner|manager)|\bpo\b|\bpm\b|scrum|agile|agilista|gerente de produto|produto digital/],
  [
    "Backend",
    /back[\s-]?end|\bjava\b|\.net|\bc#|python|node|golang|\bgo\b|\bphp\b|ruby|kotlin|rust|scala|elixir|desenvolvedor|developer|programador|engenh\w* de software|software (engineer|development)|engenharia de software|forward deployed|\bfde\b|\bdev\b/,
  ],
];

// fallback for vague titles ("Especialista I"): the area that most of the job's stack belongs to
const AREA_PARA_FRENTE: Record<string, Frente> = {
  backend: "Backend",
  plataforma_devops_sre: "DevOps, SRE e Cloud",
  arquitetura: "Arquitetura",
  engenharia_de_dados: "Engenharia de Dados",
  analytics_engineering: "Analytics Engineering",
  analise_de_dados_bi: "Análise de Dados e BI",
  ciencia_de_dados_ml: "Ciência de Dados e ML",
  ia_agentes_llm: "IA e Agentes",
};
const AREA_DO_TERMO = new Map((dicionario.termos as { nome: string; area: string }[]).map((t) => [plano(t.nome), t.area]));

function plano(s: string): string {
  return s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

const BACK_NO_TITULO = /\bjava\b|\.net|\bc#|python|node|golang|\bphp\b|ruby/;

const CACHE = new Map<number, Frente>();

/** The area of a job: rules over the title; for a vague title, the stack it asks for; otherwise "Outras áreas". */
export function frenteDaVaga(v: Pick<Vaga, "id" | "titulo" | "requisitos">): Frente {
  const pronta = CACHE.get(v.id);
  if (pronta) return pronta;
  // "Engenheiro(a)" -> "engenheiro"; spaces collapsed so "engenheiro de software" matches
  const titulo = plano(v.titulo ?? "").replace(/\((a|o|as|os)\)/g, "").replace(/\s+/g, " ");
  // the title without its notes first: "Java/.NET (foco em SRE)" is a backend job; the notes only break a tie
  const nucleo = titulo.replace(/\([^)]*\)|\[[^\]]*\]/g, " ");
  let f: Frente | undefined = REGRAS.find(([, r]) => r.test(nucleo))?.[0] ?? REGRAS.find(([, r]) => r.test(titulo))?.[0];
  // "Java / Angular", ".NET / React": a backend language and a front-end framework in the title is full stack
  if (f === "Front-end" && BACK_NO_TITULO.test(nucleo)) f = "Full Stack";
  if (!f) {
    const votos = new Map<string, number>();
    for (const t of tecnologiasEm(`${v.titulo ?? ""}. ${v.requisitos ?? ""}`, termosDoDicionario())) {
      const area = AREA_DO_TERMO.get(plano(t));
      if (area && AREA_PARA_FRENTE[area]) votos.set(area, (votos.get(area) ?? 0) + 1);
    }
    const [melhor] = [...votos.entries()].sort((a, b) => b[1] - a[1]);
    f = melhor && melhor[1] >= 2 ? AREA_PARA_FRENTE[melhor[0]] : "Outras áreas";
  }
  CACHE.set(v.id, f);
  return f;
}
