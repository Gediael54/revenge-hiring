"use client";

import ListaConquistas from "@/components/ListaConquistas";
import HelpTip from "@/components/HelpTip";
import { useEffect, useState } from "react";
import { profileText } from "@/app/acoes";
import { BotoesItem, Campo, ListaTextos, Secao } from "@/components/PecasEditor";
import { mover } from "@/lib/curriculo";
import {
  novaExperiencia,
  novaFormacao,
  novoGrupoSkills,
  novoIdioma,
  novoProjeto,
  type Contatos,
  type PerfilEstruturado,
} from "@/lib/perfil";

type Listas = "skills" | "experiencias" | "formacao" | "idiomas" | "projetos";
type Item<K extends Listas> = PerfilEstruturado[K][number];

const EXEMPLO_XYZ =
  "Ex.: Reduzi o tempo de atualização dos painéis de 12 h para 11 min (medido pelo SLA das tabelas), reescrevendo o pipeline em Python com Polars e DuckDB";

const CONTATOS: { chave: keyof Contatos; rotulo: string; tipo?: "email" | "tel" | "url"; placeholder?: string }[] = [
  { chave: "nome", rotulo: "Nome" },
  { chave: "email", rotulo: "E-mail", tipo: "email" },
  { chave: "telefone", rotulo: "Telefone / WhatsApp", tipo: "tel" },
  { chave: "cidade", rotulo: "Cidade", placeholder: "Ex.: Caruaru, PE" },
  { chave: "linkedin", rotulo: "LinkedIn", tipo: "url", placeholder: "https://www.linkedin.com/in/…" },
  { chave: "github", rotulo: "GitHub", tipo: "url", placeholder: "https://github.com/…" },
  { chave: "portfolio", rotulo: "Portfólio / site", tipo: "url" },
];

const Contagem = ({ n }: { n: number }) => (n ? <span className="suave font-normal"> ({n})</span> : null);

/**
 * Editor do "Meu Perfil" em seções. Fica dentro do formulário do perfil e entrega um campo escondido,
 * perfil_estruturado (JSON das seções). O texto que o robô lê é escrito pela API.
 */
export default function EditorMeuPerfil({ inicial }: { inicial: PerfilEstruturado }) {
  const [p, setP] = useState<PerfilEstruturado>(inicial);

  const sections = JSON.stringify(p);

  const mudar = (parcial: Partial<PerfilEstruturado>) => setP((atual) => ({ ...atual, ...parcial }));

  function lista<K extends Listas>(chave: K) {
    const itens = p[chave] as Item<K>[];
    const definir = (nova: Item<K>[]) => mudar({ [chave]: nova } as Partial<PerfilEstruturado>);
    return {
      itens,
      adicionar: (item: Item<K>) => definir([...itens, item]),
      alterar: (i: number, parcial: Partial<Item<K>>) => definir(itens.map((x, j) => (j === i ? { ...x, ...parcial } : x))),
      botoes: (i: number, nome: string) => (
        <BotoesItem
          i={i}
          total={itens.length}
          nome={nome}
          aoMover={(para) => definir(mover(itens, i, para))}
          aoRemover={() => definir(itens.filter((_, j) => j !== i))}
        />
      ),
    };
  }

  const skills = lista("skills");
  const experiencias = lista("experiencias");
  const formacao = lista("formacao");
  const idiomas = lista("idiomas");
  const projetos = lista("projetos");

  return (
    <div className="space-y-3">
      <input type="hidden" name="perfil_estruturado" value={sections} />

      <Secao titulo="Contatos">
        <div className="grid gap-3 sm:grid-cols-2">
          {CONTATOS.map((c) => (
            <Campo
              key={c.chave}
              rotulo={c.rotulo}
              tipo={c.tipo}
              placeholder={c.placeholder}
              valor={p.contatos[c.chave]}
              aoMudar={(v) => mudar({ contatos: { ...p.contatos, [c.chave]: v } })}
            />
          ))}
        </div>
      </Secao>

      <Secao titulo="Resumo">
        <Campo
          rotulo="Resumo profissional"
          longo
          valor={p.resumo}
          aoMudar={(resumo) => mudar({ resumo })}
          placeholder="Quem você é, quanto tempo de experiência, em que é forte e o que busca. Duas a quatro frases."
        />
      </Secao>

      <Secao
        titulo={<>Skills<Contagem n={skills.itens.length} /></>}
        aoAdicionar={() => skills.adicionar(novoGrupoSkills())}
        rotuloAdicionar="+ Adicionar grupo de skills"
      >
        {skills.itens.map((s, i) => (
          <div key={i} className="flex items-start gap-2">
            <div className="grid flex-1 gap-2 sm:grid-cols-3">
              <Campo rotulo="Categoria" placeholder="Ex.: Linguagens" valor={s.categoria} aoMudar={(categoria) => skills.alterar(i, { categoria })} />
              <div className="sm:col-span-2">
                <Campo
                  rotulo="Itens"
                  longo
                  placeholder="Ex.: Python, Java (Spring), SQL (Oracle, PostgreSQL)"
                  valor={s.itens}
                  aoMudar={(itens) => skills.alterar(i, { itens })}
                />
              </div>
            </div>
            {skills.botoes(i, "grupo de skills")}
          </div>
        ))}
      </Secao>

      <Secao
        titulo={<>Experiências<Contagem n={experiencias.itens.length} /></>}
        aoAdicionar={() => experiencias.adicionar(novaExperiencia())}
        rotuloAdicionar="+ Adicionar experiência"
      >
        <div className="flex flex-wrap items-center gap-1.5 text-sm">
          <span className="suave">Conquistas no método XYZ</span>
          <HelpTip label="Método XYZ">
            <b style={{ color: "var(--rio)" }}>Conquistei [X], medido por [Y], fazendo [Z]</b>, com os números reais. Uma
            conquista por caixa; o robô escolhe as que combinam com cada vaga.
            <span className="suave mt-1 block text-xs">Ex.: {EXEMPLO_XYZ}</span>
          </HelpTip>
        </div>
        {experiencias.itens.map((e, i) => (
          <div key={i} className="space-y-2 border-t pt-3 first:border-t-0 first:pt-0" style={{ borderColor: "var(--borda)" }}>
            <div className="flex items-start justify-between gap-2">
              <div className="grid flex-1 gap-2 sm:grid-cols-2">
                <Campo rotulo="Empresa" valor={e.empresa} aoMudar={(empresa) => experiencias.alterar(i, { empresa })} />
                <Campo rotulo="Cargo" valor={e.cargo} aoMudar={(cargo) => experiencias.alterar(i, { cargo })} />
                <Campo
                  rotulo="Período"
                  placeholder="Ex.: jan/2024 – atual"
                  valor={e.periodo}
                  aoMudar={(periodo) => experiencias.alterar(i, { periodo })}
                />
                <Campo
                  rotulo="Local"
                  placeholder="Ex.: Caruaru, PE · remoto"
                  valor={e.local}
                  aoMudar={(local) => experiencias.alterar(i, { local })}
                />
              </div>
              {experiencias.botoes(i, "experiência")}
            </div>
            <ListaConquistas
              placeholder={EXEMPLO_XYZ}
              itens={e.conquistas}
              aoMudar={(conquistas) => experiencias.alterar(i, { conquistas })}
            />
          </div>
        ))}
      </Secao>

      <Secao
        titulo={<>Formação<Contagem n={formacao.itens.length} /></>}
        aoAdicionar={() => formacao.adicionar(novaFormacao())}
        rotuloAdicionar="+ Adicionar formação"
      >
        {formacao.itens.map((f, i) => (
          <div key={i} className="flex items-start gap-2">
            <div className="grid flex-1 gap-2 sm:grid-cols-2">
              <Campo rotulo="Curso" valor={f.curso} aoMudar={(curso) => formacao.alterar(i, { curso })} />
              <Campo rotulo="Instituição" valor={f.instituicao} aoMudar={(instituicao) => formacao.alterar(i, { instituicao })} />
              <Campo rotulo="Período" placeholder="Ex.: 2019 – 2023" valor={f.periodo} aoMudar={(periodo) => formacao.alterar(i, { periodo })} />
              <Campo
                rotulo="Situação"
                placeholder="Ex.: concluído, em andamento (previsão 2027)"
                valor={f.status}
                aoMudar={(status) => formacao.alterar(i, { status })}
              />
            </div>
            {formacao.botoes(i, "formação")}
          </div>
        ))}
      </Secao>

      <Secao titulo={<>Certificações<Contagem n={p.certificacoes.length} /></>}>
        <ListaTextos
          rotulo="Certificação"
          placeholder="Ex.: AWS Cloud Practitioner (2025)"
          itens={p.certificacoes}
          aoMudar={(certificacoes) => mudar({ certificacoes })}
        />
      </Secao>

      <Secao
        titulo={<>Idiomas<Contagem n={idiomas.itens.length} /></>}
        aoAdicionar={() => idiomas.adicionar(novoIdioma())}
        rotuloAdicionar="+ Adicionar idioma"
      >
        {idiomas.itens.map((d, i) => (
          <div key={i} className="flex items-start gap-2">
            <div className="grid flex-1 gap-2 sm:grid-cols-2">
              <Campo rotulo="Idioma" placeholder="Ex.: Inglês" valor={d.idioma} aoMudar={(idioma) => idiomas.alterar(i, { idioma })} />
              <Campo rotulo="Nível" placeholder="Ex.: intermediário (leitura técnica)" valor={d.nivel} aoMudar={(nivel) => idiomas.alterar(i, { nivel })} />
            </div>
            {idiomas.botoes(i, "idioma")}
          </div>
        ))}
      </Secao>

      <Secao
        titulo={<>Projetos<Contagem n={projetos.itens.length} /></>}
        aoAdicionar={() => projetos.adicionar(novoProjeto())}
        rotuloAdicionar="+ Adicionar projeto"
      >
        {projetos.itens.map((pr, i) => (
          <div key={i} className="flex items-start gap-2">
            <div className="grid flex-1 gap-2 sm:grid-cols-2">
              <Campo rotulo="Nome do projeto" valor={pr.nome} aoMudar={(nome) => projetos.alterar(i, { nome })} />
              <Campo rotulo="Link" tipo="url" placeholder="https://…" valor={pr.link} aoMudar={(link) => projetos.alterar(i, { link })} />
              <div className="sm:col-span-2">
                <Campo
                  rotulo="Descrição"
                  longo
                  placeholder="O que é, o que você fez e o resultado."
                  valor={pr.descricao}
                  aoMudar={(descricao) => projetos.alterar(i, { descricao })}
                />
              </div>
            </div>
            {projetos.botoes(i, "projeto")}
          </div>
        ))}
      </Secao>

      <Secao titulo="Outras informações">
        <Campo
          rotulo="Notas livres"
          longo
          valor={p.preferencias_texto}
          aoMudar={(preferencias_texto) => mudar({ preferencias_texto })}
          ajuda="Tudo o que não cabe nas seções acima. O robô lê como está."
        />
      </Secao>

      <RobotText sections={sections} />
    </div>
  );
}

const PREVIEW_DELAY_MS = 400; // waits for a pause in the typing before asking for the text again

/** The text the robot reads for the sections on the screen, asked of the API while the box is open. */
function RobotText({ sections }: { sections: string }) {
  const [open, setOpen] = useState(false);
  const [preview, setPreview] = useState<{ text?: string; erro?: string }>({});
  useEffect(() => {
    if (!open) return;
    let current = true;
    const timer = setTimeout(async () => {
      const answer = await profileText(sections);
      if (current) setPreview(answer); // an answer about older sections is ignored
    }, PREVIEW_DELAY_MS);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [open, sections]);
  return (
    <details className="painel-leve p-4" onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary className="cursor-pointer text-[15px] font-semibold">Avançado: ver o texto que o robô lê</summary>
      <p className="suave mb-2 mt-2 text-xs">Gerado a partir das seções acima. Para mudar, edite as seções.</p>
      <pre aria-label="Texto que o robô lê" className="campo m-0 whitespace-pre-wrap break-words font-mono text-xs">
        {preview.erro ?? (preview.text === undefined ? "Carregando…" : preview.text || "(vazio)")}
      </pre>
    </details>
  );
}
