import { Folha } from "@/components/Floresta";

/**
 * Loading screens shaped like the page that is coming, so nothing jumps when it arrives.
 * Shown by each route's loading.tsx right on the click, while the server fetches the data.
 */
const cinza = { background: "#e2dfcf" };

export function Bloco({ className = "", style }: { className?: string; style?: React.CSSProperties }) {
  return <div className={`animate-pulse rounded-lg ${className}`} style={{ ...cinza, ...style }} />;
}

function Cabecalho({ texto, largura = "w-48", botao = false }: { texto: string; largura?: string; botao?: boolean }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <div className="flex items-center gap-3">
        <Folha tamanho={30} />
        <Bloco className={`h-9 ${largura}`} />
        <span className="sr-only">{texto}</span>
      </div>
      {botao && <Bloco className="h-10 w-36 rounded-xl" />}
    </div>
  );
}

function Cartao({ atraso = 0, alto = false }: { atraso?: number; alto?: boolean }) {
  return (
    <div className={`painel-leve flex animate-pulse gap-3.5 p-3.5 ${alto ? "min-h-32" : "min-h-24"}`} style={{ background: "#f6f4ea", animationDelay: `${atraso}ms` }}>
      <div className="h-[38px] w-[38px] shrink-0 rounded-full" style={cinza} />
      <div className="flex-1 space-y-2">
        <div className="h-4 w-2/3 rounded" style={cinza} />
        <div className="h-3 w-1/2 rounded" style={cinza} />
        <div className="flex gap-1.5 pt-1">
          <div className="h-5 w-28 rounded-full" style={cinza} />
          <div className="h-5 w-20 rounded-full" style={cinza} />
        </div>
      </div>
    </div>
  );
}

function Moldura({ texto, children }: { texto: string; children: React.ReactNode }) {
  return (
    <div className="space-y-4" aria-busy="true" aria-live="polite">
      <span className="sr-only">{texto}</span>
      {children}
    </div>
  );
}

export function EsqueletoVagas() {
  return (
    <Moldura texto="Carregando vagas…">
      <div className="grid items-start gap-6 lg:grid-cols-[260px_minmax(0,1fr)]">
        <div className="painel hidden flex-col gap-3 p-4 lg:flex">
          <Bloco className="h-6 w-20" />
          {[0, 1, 2, 3, 4].map((i) => (
            <Bloco key={i} className="h-10 w-full rounded-[9px]" />
          ))}
        </div>
        <div className="painel h-14 lg:hidden" />
        <div className="min-w-0 space-y-4">
          <Cabecalho texto="Vagas" largura="w-32" botao />
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 2xl:grid-cols-6">
            {[0, 1, 2, 3, 4, 5].map((i) => (
              <Bloco key={i} className="h-14 rounded-xl" />
            ))}
          </div>
          <div className="grid gap-3 xl:grid-cols-2">
            {[0, 1, 2, 3].map((i) => (
              <Cartao key={i} atraso={i * 120} alto />
            ))}
          </div>
        </div>
      </div>
    </Moldura>
  );
}

export function EsqueletoLista({ texto, largura }: { texto: string; largura?: string }) {
  return (
    <Moldura texto={`Carregando ${texto.toLowerCase()}…`}>
      <Cabecalho texto={texto} largura={largura} botao />
      <div className="painel h-28 animate-pulse" style={{ background: "#f6f4ea" }} />
      {[0, 1, 2].map((i) => (
        <Cartao key={i} atraso={i * 120} />
      ))}
    </Moldura>
  );
}

export function EsqueletoFormulario({ texto }: { texto: string }) {
  return (
    <Moldura texto={`Carregando ${texto.toLowerCase()}…`}>
      <Cabecalho texto={texto} largura="w-60" />
      <div className="painel grid gap-4 p-5 md:grid-cols-2">
        {[0, 1, 2, 3, 4, 5].map((i) => (
          <div key={i} className="space-y-1.5">
            <Bloco className="h-3.5 w-28" />
            <Bloco className="h-10 w-full rounded-[9px]" />
          </div>
        ))}
        <Bloco className="h-24 w-full rounded-[9px] md:col-span-2" />
      </div>
    </Moldura>
  );
}

export function EsqueletoVaga() {
  return (
    <Moldura texto="Carregando a vaga…">
      <Bloco className="h-4 w-24" />
      <Cabecalho texto="Vaga" largura="w-80 max-w-full" />
      <Bloco className="h-4 w-64 max-w-full" />
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_320px]">
        <div className="painel h-[420px] animate-pulse" style={{ background: "#f6f4ea" }} />
        <div className="space-y-3">
          <div className="painel h-40 animate-pulse" style={{ background: "#f6f4ea" }} />
          <div className="painel h-56 animate-pulse" style={{ background: "#f6f4ea" }} />
        </div>
      </div>
    </Moldura>
  );
}
