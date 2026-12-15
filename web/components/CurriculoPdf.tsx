import { Document, Link, Page, StyleSheet, Text, View } from "@react-pdf/renderer";
import { limpar, pdfSafe, TITULOS } from "@/lib/curriculo";
import type { Curriculo } from "@/lib/tipos";

// Coluna única, Helvetica, corpo 10.5pt: legível e compatível com ATS (texto selecionável, sem tabela nem imagem).
const COR = "#1F3A5F";
const s = StyleSheet.create({
  pagina: { paddingVertical: 40, paddingHorizontal: 45, fontFamily: "Helvetica", fontSize: 10.5, lineHeight: 1.35 },
  nome: { fontFamily: "Helvetica-Bold", fontSize: 20, color: COR, textAlign: "center", marginBottom: 4 },
  subtitulo: { fontSize: 12, textAlign: "center", marginTop: 2, marginBottom: 2 },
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

/** Density levels used to fit the resume on one page: 0 normal, 1 compact, 2 tight. */
const DENSITY = [
  { padV: 40, padH: 45, font: 10.5, line: 1.35, sectionTop: 10 },
  { padV: 32, padH: 40, font: 10, line: 1.28, sectionTop: 8 },
  { padV: 26, padH: 36, font: 9.6, line: 1.22, sectionTop: 6 },
] as const;

export default function CurriculoPdf({ cv, idioma, densidade = 0 }: { cv: Curriculo; idioma: "pt" | "en"; densidade?: 0 | 1 | 2 }) {
  const t = TITULOS[idioma] ?? TITULOS.pt;
  const d = DENSITY[densidade];
  return (
    <Document title={`${cv.nome} - ${cv.subtitulo}`} author={cv.nome}>
      <Page size="A4" style={[s.pagina, { paddingVertical: d.padV, paddingHorizontal: d.padH, fontSize: d.font, lineHeight: d.line }]}>
        {/* trailing space: keeps "Name Subtitle" apart when ATS/text extraction joins the lines */}
        <Text style={s.nome}>{`${cv.nome} `}</Text>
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
            <Text style={[s.secao, { marginTop: d.sectionTop }]}>{t.resumo}</Text>
            <Text>{cv.resumo}</Text>
          </View>
        ) : null}

        {cv.competencias.length > 0 && (
          <View>
            <Text style={[s.secao, { marginTop: d.sectionTop }]}>{t.competencias}</Text>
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
            <Text style={[s.secao, { marginTop: d.sectionTop }]}>{t.experiencias}</Text>
            {cv.experiencias.map((e, i) => (
              <View key={i}>
                {/* o cabeçalho nunca fica sozinho no fim da página */}
                <View wrap={false}>
                  <Text style={s.cargo}>{[e.cargo, e.empresa].filter(Boolean).join(" — ")}</Text>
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
            <Text style={[s.secao, { marginTop: d.sectionTop }]}>{t.projetos}</Text>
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
            <Text style={[s.secao, { marginTop: d.sectionTop }]}>{t.formacao}</Text>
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
            <Text style={[s.secao, { marginTop: d.sectionTop }]}>{t.certificacoes}</Text>
            <Topicos itens={cv.certificacoes!} />
          </View>
        )}

        {(cv.idiomas ?? []).length > 0 && (
          <View wrap={false}>
            <Text style={[s.secao, { marginTop: d.sectionTop }]}>{t.idiomas}</Text>
            <Topicos itens={cv.idiomas!} />
          </View>
        )}
      </Page>
    </Document>
  );
}

/** Number of pages in a generated PDF (counts page objects; react-pdf writes them uncompressed). */
export async function countPages(blob: Blob): Promise<number> {
  const text = new TextDecoder("latin1").decode(await blob.arrayBuffer());
  return (text.match(/\/Type\s*\/Page(?!s)/g) ?? []).length;
}

/** Ways to make a resume shorter, in order: fewer bullets per job, then drop projects, then certifications. */
export function shorten(cv: Curriculo, step: number): Curriculo {
  const maxBullets = [5, 4, 3, 3, 2][Math.min(step, 4)];
  return {
    ...cv,
    experiencias: cv.experiencias.map((e) => ({ ...e, topicos: e.topicos.slice(0, maxBullets) })),
    projetos: step >= 3 ? [] : cv.projetos,
    certificacoes: step >= 4 ? (cv.certificacoes ?? []).slice(0, 2) : cv.certificacoes,
  };
}

async function render(cv: Curriculo, idioma: "pt" | "en", densidade: 0 | 1 | 2): Promise<Blob> {
  const { pdf } = await import("@react-pdf/renderer");
  return pdf(<CurriculoPdf cv={cv} idioma={idioma} densidade={densidade} />).toBlob();
}

/**
 * Generates the PDF in the browser, aiming for ONE page: tries normal, compact and tight spacing, then trims
 * the least relevant content (bullets are already ordered by relevance to the job) until it fits.
 */
export async function gerarPdf(cv: Curriculo, idioma: "pt" | "en"): Promise<Blob> {
  const base = limpar(pdfSafe(cv)); // safe glyphs, no placeholders, no empty items
  let last: Blob | null = null;
  for (const densidade of [0, 1, 2] as const) {
    last = await render(base, idioma, densidade);
    if ((await countPages(last)) <= 1) return last;
  }
  for (let step = 0; step <= 4; step++) {
    last = await render(shorten(base, step), idioma, 2);
    if ((await countPages(last)) <= 1) return last;
  }
  return last!; // very long profiles may still need two pages
}
