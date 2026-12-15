import { Document, Link, Page, StyleSheet, Text, View } from "@react-pdf/renderer";
import { TITULOS } from "@/lib/curriculo";
import type { Curriculo } from "@/lib/tipos";

// Coluna única, Helvetica, corpo 10.5pt: legível e compatível com ATS (texto selecionável, sem tabela nem imagem).
const COR = "#1F3A5F";
const s = StyleSheet.create({
  pagina: { paddingVertical: 40, paddingHorizontal: 45, fontFamily: "Helvetica", fontSize: 10.5, lineHeight: 1.35 },
  nome: { fontFamily: "Helvetica-Bold", fontSize: 20, color: COR, textAlign: "center" },
  subtitulo: { fontSize: 12, textAlign: "center", marginTop: 2 },
  contatos: { fontSize: 9.5, textAlign: "center", marginTop: 3 },
  link: { color: COR, textDecoration: "none" },
  secao: {
    fontFamily: "Helvetica-Bold", fontSize: 12, color: COR, marginTop: 10, paddingBottom: 2, marginBottom: 4,
    borderBottomWidth: 0.6, borderBottomColor: COR, textTransform: "uppercase",
  },
  negrito: { fontFamily: "Helvetica-Bold" },
  cargo: { fontFamily: "Helvetica-Bold", marginTop: 5 },
  detalhe: { fontFamily: "Helvetica-Oblique", fontSize: 9.5, marginBottom: 1 },
  topico: { flexDirection: "row", marginLeft: 8 },
  marcador: { width: 10 },
  topicoTexto: { flex: 1 },
});

function Topicos({ itens }: { itens: string[] }) {
  return (
    <>
      {itens.map((t, i) => (
        <View key={i} style={s.topico} wrap={false}>
          <Text style={s.marcador}>•</Text>
          <Text style={s.topicoTexto}>{t}</Text>
        </View>
      ))}
    </>
  );
}

export default function CurriculoPdf({ cv, idioma }: { cv: Curriculo; idioma: "pt" | "en" }) {
  const t = TITULOS[idioma] ?? TITULOS.pt;
  return (
    <Document title={`${cv.nome} - ${cv.subtitulo}`} author={cv.nome}>
      <Page size="A4" style={s.pagina}>
        <Text style={s.nome}>{cv.nome}</Text>
        {cv.subtitulo ? <Text style={s.subtitulo}>{cv.subtitulo}</Text> : null}
        <Text style={s.contatos}>
          {cv.contatos.map((c, i) => (
            <Text key={i}>
              {i > 0 ? "  |  " : ""}
              {c.url ? (
                <Link src={c.url} style={s.link}>
                  {c.texto}
                </Link>
              ) : (
                c.texto
              )}
            </Text>
          ))}
        </Text>

        {cv.resumo ? (
          <View>
            <Text style={s.secao}>{t.resumo}</Text>
            <Text>{cv.resumo}</Text>
          </View>
        ) : null}

        {cv.competencias.length > 0 && (
          <View>
            <Text style={s.secao}>{t.competencias}</Text>
            {cv.competencias.map((c, i) => (
              <Text key={i}>
                <Text style={s.negrito}>{c.categoria}: </Text>
                {c.itens}
              </Text>
            ))}
          </View>
        )}

        {cv.experiencias.length > 0 && (
          <View>
            <Text style={s.secao}>{t.experiencias}</Text>
            {cv.experiencias.map((e, i) => (
              <View key={i}>
                {/* o cabeçalho nunca fica sozinho no fim da página */}
                <View wrap={false}>
                  <Text style={s.cargo}>
                    {e.cargo}
                    {e.empresa ? ` — ${e.empresa}` : ""}
                  </Text>
                  <Text style={s.detalhe}>{[e.periodo, e.local].filter(Boolean).join(" | ")}</Text>
                  <Topicos itens={e.topicos.slice(0, 1)} />
                </View>
                <Topicos itens={e.topicos.slice(1)} />
              </View>
            ))}
          </View>
        )}

        {(cv.projetos ?? []).length > 0 && (
          <View>
            <Text style={s.secao}>{t.projetos}</Text>
            {cv.projetos!.map((p, i) => (
              <Text key={i}>
                <Text style={s.negrito}>{p.nome}: </Text>
                {p.descricao}
              </Text>
            ))}
          </View>
        )}

        {cv.formacao.length > 0 && (
          <View wrap={false}>
            <Text style={s.secao}>{t.formacao}</Text>
            {cv.formacao.map((f, i) => (
              <Text key={i}>
                <Text style={s.negrito}>{f.curso}</Text> — {f.instituicao}
                {f.periodo ? ` (${f.periodo})` : ""}
              </Text>
            ))}
          </View>
        )}

        {(cv.certificacoes ?? []).length > 0 && (
          <View wrap={false}>
            <Text style={s.secao}>{t.certificacoes}</Text>
            <Topicos itens={cv.certificacoes!} />
          </View>
        )}

        {(cv.idiomas ?? []).length > 0 && (
          <View wrap={false}>
            <Text style={s.secao}>{t.idiomas}</Text>
            <Topicos itens={cv.idiomas!} />
          </View>
        )}
      </Page>
    </Document>
  );
}

/** Gera o PDF no navegador. Import dinâmico: o @react-pdf é pesado e só roda no cliente. */
export async function gerarPdf(cv: Curriculo, idioma: "pt" | "en"): Promise<Blob> {
  const { pdf } = await import("@react-pdf/renderer");
  return pdf(<CurriculoPdf cv={cv} idioma={idioma} />).toBlob();
}
