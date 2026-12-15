/* Ilustrações da floresta em SVG (traço de cartoon). Todas decorativas: aria-hidden. */

const TRACO = "#0f1a13";

export function Folha({ tamanho = 30 }: { tamanho?: number }) {
  return (
    <svg className="balanca" width={tamanho} height={tamanho} viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="M20 4C11 4 5 9 5 16c0 1.4.3 2.7.9 3.9C8 14 12 10.5 17 8.5c-4 2.6-7.4 6.4-9.3 11.1 1 .3 2 .4 3 .4 7 0 9.3-7.2 9.3-16Z"
        fill="#7cc48f"
        stroke={TRACO}
        strokeWidth="1.4"
      />
    </svg>
  );
}

/** Copa das árvores no pé do cabeçalho: duas camadas deslizando devagar, em velocidades diferentes. */
const COPA = "C60 40 120 70 180 45 C240 20 300 60 380 40 C460 20 520 65 600 50 C680 35 760 70 840 45 C920 20 1000 60 1080 42 C1160 25 1220 55 1280 40";
export function CopaCabecalho() {
  // cada camada tem a silhueta duas vezes lado a lado; o deslize de -50% emenda sem salto
  return (
    <div className="pointer-events-none absolute inset-x-0 bottom-0 h-[64px] overflow-hidden" aria-hidden="true">
      <svg viewBox="0 0 2560 90" preserveAspectRatio="none" className="copa-desliza-lenta absolute bottom-0 h-full w-[200%]">
        <path d={`M0 90 L0 55 ${COPA.replace(/(\d+) (\d+)/g, (_, x, y) => `${x} ${Number(y) + 12}`)} ${COPA.replace(/(\d+) (\d+)/g, (_, x, y) => `${Number(x) + 1280} ${Number(y) + 12}`)} L2560 90Z`} fill="#1a4430" />
      </svg>
      <svg viewBox="0 0 2560 90" preserveAspectRatio="none" className="copa-desliza absolute bottom-0 h-[78%] w-[200%]">
        <path d={`M0 90 L0 40 ${COPA} ${COPA.replace(/(\d+) (\d+)/g, (_, x, y) => `${Number(x) + 1280} ${y}`)} L2560 90Z`} fill="#1f4d36" />
      </svg>
    </div>
  );
}

function Heliconia({ x, base, topo, cor = "#d1495b", classe = "balanca" }: { x: number; base: number; topo: number; cor?: string; classe?: string }) {
  const p = (dy: number) => topo + dy;
  return (
    <g className={classe}>
      <path d={`M${x - 10} ${base} L${x} ${topo}`} stroke={TRACO} strokeWidth="5" />
      <path
        d={`M${x} ${p(10)} L${x - 40} ${p(35)} L${x} ${p(46)}Z M${x} ${p(46)} L${x + 42} ${p(72)} L${x} ${p(86)}Z M${x} ${p(86)} L${x - 40} ${p(112)} L${x} ${p(124)}Z`}
        fill={cor}
        stroke={TRACO}
        strokeWidth="3"
        strokeLinejoin="round"
      />
    </g>
  );
}

function Bromelia({ x, base, classe = "balanca-2" }: { x: number; base: number; classe?: string }) {
  return (
    <g className={classe}>
      <path
        d={`M${x} ${base} C${x - 10} ${base - 50} ${x - 40} ${base - 80} ${x - 70} ${base - 90} C${x - 30} ${base - 88} ${x - 5} ${base - 60} ${x + 10} ${base - 25} C${x + 15} ${base - 70} ${x + 35} ${base - 100} ${x + 65} ${base - 112} C${x + 50} ${base - 75} ${x + 42} ${base - 40} ${x + 38} ${base}Z`}
        fill="#6a994e"
        stroke={TRACO}
        strokeWidth="3"
        strokeLinejoin="round"
      />
      <circle cx={x + 22} cy={base - 50} r="11" fill="#f4a259" stroke={TRACO} strokeWidth="3" />
    </g>
  );
}

function FlorRosa({ x, base, topo, classe = "balanca" }: { x: number; base: number; topo: number; classe?: string }) {
  return (
    <g className={classe}>
      <path d={`M${x} ${base} L${x + 4} ${topo}`} stroke={TRACO} strokeWidth="4" />
      <circle cx={x + 4} cy={topo - 4} r="15" fill="#f28482" stroke={TRACO} strokeWidth="3" />
      <circle cx={x + 4} cy={topo - 4} r="5" fill="#f6f3e6" stroke={TRACO} strokeWidth="2" />
    </g>
  );
}

function Tucano({ x = 0, y = 0 }: { x?: number; y?: number }) {
  return (
    <g transform={`translate(${x} ${y})`}>
      <path d="M-50 70 C-10 60 50 70 90 60" stroke={TRACO} strokeWidth="6" fill="none" strokeLinecap="round" />
      <path d="M0 66 C-10 30 10 0 35 2 C55 4 62 32 50 62Z" fill="#141414" stroke={TRACO} strokeWidth="3" />
      <path d="M22 26 C30 18 46 22 48 36 C40 42 28 40 22 26Z" fill="#f6f3e6" />
      <path d="M42 14 C70 6 98 16 102 26 C80 32 60 28 46 24Z" fill="#f28c28" stroke={TRACO} strokeWidth="3" strokeLinejoin="round" />
      <circle cx="38" cy="16" r="3.5" fill="#f6f3e6" />
    </g>
  );
}

/** Cena inteira da tela de login: céu, sol, morros, árvores, rio, flores, tucano e vaga-lumes. */
export function CenaLogin() {
  return (
    <svg viewBox="0 0 640 820" preserveAspectRatio="xMidYMax slice" className="absolute inset-0 h-full w-full" aria-hidden="true">
      <rect width="640" height="820" fill="#1d3b3a" />
      <circle cx="470" cy="170" r="70" fill="#e9c46a" stroke={TRACO} strokeWidth="4" />
      <path d="M0 420 C90 330 170 380 250 320 C330 260 420 330 500 280 C560 245 610 270 640 260 L640 820 L0 820Z" fill="#24513a" stroke={TRACO} strokeWidth="4" />
      <g className="balanca-2">
        <path d="M70 470 C60 360 120 300 150 250 C180 300 230 360 210 470Z" fill="#2f6b45" stroke={TRACO} strokeWidth="4" />
        <path d="M140 470 L140 300" stroke={TRACO} strokeWidth="3" />
      </g>
      <g className="balanca">
        <path d="M380 470 C360 340 430 270 470 220 C510 280 570 350 540 470Z" fill="#2f6b45" stroke={TRACO} strokeWidth="4" />
        <path d="M460 470 L462 260" stroke={TRACO} strokeWidth="3" />
      </g>
      <path d="M0 560 C120 520 220 560 340 540 C460 520 560 550 640 530 L640 640 L0 640Z" fill="#2c7a74" stroke={TRACO} strokeWidth="4" />
      <g className="agua">
        <path
          d="M0 580 q20 -8 40 0 t40 0 t40 0 t40 0 t40 0 t40 0 t40 0 t40 0 t40 0 t40 0 t40 0 t40 0 t40 0 t40 0 t40 0 t40 0 t40 0 t40 0"
          fill="none"
          stroke="#9fd6cf"
          strokeWidth="3"
          strokeLinecap="round"
        />
      </g>
      <path d="M0 640 L640 640 L640 820 L0 820Z" fill="#123d27" />
      <g className="balanca">
        <path d="M40 820 C10 700 60 600 170 590 C260 585 300 660 260 740 C240 790 200 820 160 820Z" fill="#3f8f57" stroke={TRACO} strokeWidth="4" />
        <path d="M90 640 L140 700 M150 610 L170 690 M210 615 L190 700 M250 660 L200 720" stroke={TRACO} strokeWidth="4" strokeLinecap="round" />
      </g>
      <Heliconia x={345} base={820} topo={650} classe="balanca-2" />
      <Bromelia x={520} base={820} />
      <Tucano x={350} y={230} />
      <circle className="passeia" cx="120" cy="520" r="4" fill="#f4e285" />
      <circle className="pisca-2" cx="250" cy="470" r="3" fill="#f4e285" />
      <circle className="passeia" cx="560" cy="480" r="4" fill="#f4e285" style={{ animationDelay: "-3s, 0s" }} />
      <circle className="pisca-2" cx="430" cy="520" r="3" fill="#f4e285" />
      {FOLHAS_CAINDO.map((f, i) => (
        <path
          key={i}
          className="cai"
          d={`M${f.x} 0 c8 -10 22 -10 26 0 c-4 10 -18 12 -26 0Z`}
          fill={f.cor}
          stroke={TRACO}
          strokeWidth="2"
          style={{ animationDelay: `${f.atraso}s`, animationDuration: `${f.duracao}s` }}
        />
      ))}
    </svg>
  );
}

/** Folhas que caem devagar sobre a cena do login, em tempos diferentes. */
const FOLHAS_CAINDO = [
  { x: 90, cor: "#7cc48f", atraso: 0, duracao: 13 },
  { x: 300, cor: "#e9c46a", atraso: 4, duracao: 15 },
  { x: 520, cor: "#6a994e", atraso: 7.5, duracao: 12 },
  { x: 200, cor: "#f4a259", atraso: 10, duracao: 16 },
];

/** Canteiro de flores da coluna lateral (Perfil, Sites). */
export function Canteiro() {
  return (
    <svg viewBox="0 0 300 340" className="block h-[300px] w-full" aria-hidden="true">
      <rect width="300" height="340" fill="#1d3b3a" />
      <circle cx="215" cy="70" r="34" fill="#e9c46a" stroke={TRACO} strokeWidth="3" />
      <path d="M0 250 C80 220 160 260 300 230 L300 340 L0 340Z" fill="#24513a" stroke={TRACO} strokeWidth="3" />
      <Heliconia x={80} base={340} topo={150} />
      <Bromelia x={180} base={340} />
      <FlorRosa x={250} base={340} topo={200} classe="balanca-2" />
      <circle className="pisca" cx="40" cy="120" r="3" fill="#f4e285" />
      <circle className="pisca-2" cx="150" cy="180" r="3" fill="#f4e285" />
    </svg>
  );
}

/** Tucano carregando a vaga (tela Adicionar vaga). */
export function TucanoCarteiro() {
  return (
    <svg className="voa shrink-0" width="120" height="96" viewBox="0 0 120 96" aria-hidden="true">
      <path d="M10 70 C30 66 60 70 80 66" stroke={TRACO} strokeWidth="5" fill="none" strokeLinecap="round" />
      <path d="M30 66 C20 36 38 12 60 14 C78 16 84 40 76 64Z" fill="#141414" stroke={TRACO} strokeWidth="3" />
      <path d="M48 34 C54 26 68 28 70 42 C62 48 52 46 48 34Z" fill="#f6f3e6" />
      <path d="M66 24 C90 16 112 26 114 34 C96 40 80 36 70 32Z" fill="#f28c28" stroke={TRACO} strokeWidth="3" strokeLinejoin="round" />
      <circle cx="62" cy="26" r="3" fill="#f6f3e6" />
      <rect x="88" y="36" width="24" height="30" rx="2" fill="#fbfaf3" stroke={TRACO} strokeWidth="2.5" transform="rotate(12 100 51)" />
      <path d="M93 45 L107 48 M92 51 L106 54 M91 57 L101 59" stroke="#2c7a74" strokeWidth="2" />
    </svg>
  );
}

/** Faixa de flores no rodapé. */
export function FaixaFlores() {
  return (
    <svg viewBox="0 0 1280 120" preserveAspectRatio="xMidYMax slice" className="mt-10 block h-[110px] w-full" aria-hidden="true">
      <path d="M0 120 L0 80 C120 60 220 90 340 70 C480 50 600 85 760 66 C900 50 1040 80 1280 60 L1280 120Z" fill="#24513a" stroke={TRACO} strokeWidth="3" />
      <Heliconia x={150} base={120} topo={20} />
      <FlorRosa x={420} base={120} topo={52} classe="balanca-2" />
      <Bromelia x={690} base={120} />
      <Heliconia x={985} base={120} topo={20} cor="#f4a259" classe="balanca-2" />
      <FlorRosa x={1180} base={120} topo={58} />
    </svg>
  );
}

const AVATARES = [
  { fundo: "#e9c46a", desenho: <path d="M14 30 C14 20 22 14 32 14 C32 24 26 30 14 30Z" fill="#3f8f57" stroke="#1b2a1e" strokeWidth="2.5" /> },
  {
    fundo: "#9fd6cf",
    desenho: <path d="M23 34 L23 16 M23 20 L16 15 L23 24 M23 26 L30 20 L23 30" stroke="#1b2a1e" strokeWidth="2.5" fill="#d1495b" strokeLinejoin="round" />,
  },
  { fundo: "#f4a259", desenho: <path d="M12 30 Q23 10 34 30Z" fill="#6a994e" stroke="#1b2a1e" strokeWidth="2.5" /> },
  {
    fundo: "#f28482",
    desenho: (
      <>
        <circle cx="23" cy="23" r="7" fill="#fbfaf3" stroke="#1b2a1e" strokeWidth="2.5" />
        <circle cx="23" cy="23" r="2.5" fill="#1b2a1e" />
      </>
    ),
  },
];

/** Ícone ilustrado da vaga; o desenho varia pelo id para a lista não ficar repetitiva. */
export function AvatarVaga({ id, apagado = false }: { id: number; apagado?: boolean }) {
  // 38 px: o desenho continua legível e o cartão fica mais baixo
  if (apagado) {
    return (
      <svg width="38" height="38" viewBox="0 0 46 46" aria-hidden="true" className="shrink-0">
        <circle cx="23" cy="23" r="21" fill="#e5e2d3" stroke="#7a8a7c" strokeWidth="3" />
        <path d="M15 31 L31 15 M31 31 L15 15" stroke="#7a8a7c" strokeWidth="3" strokeLinecap="round" />
      </svg>
    );
  }
  const a = AVATARES[Math.abs(id) % AVATARES.length];
  return (
    <svg width="38" height="38" viewBox="0 0 46 46" aria-hidden="true" className="shrink-0">
      <circle cx="23" cy="23" r="21" fill={a.fundo} stroke="#1b2a1e" strokeWidth="3" />
      {a.desenho}
    </svg>
  );
}


/** Forest for the gap between the sidebar menu and the account footer: moon, trees, river, flowers. Anchored at the bottom; the top is cropped when there is little room. */
export function SidebarForest() {
  return (
    <svg viewBox="0 0 210 900" preserveAspectRatio="xMidYMax slice" className="absolute inset-0 h-full w-full" aria-hidden="true">
      <rect width="210" height="900" fill="#14332a" />
      <circle cx="160" cy="380" r="22" fill="#e9c46a" stroke={TRACO} strokeWidth="3" opacity="0.9" />
      <circle className="passeia" cx="40" cy="160" r="2.5" fill="#f4e285" />
      <circle className="pisca-2" cx="150" cy="240" r="2" fill="#f4e285" />
      <circle className="passeia" cx="90" cy="420" r="2.5" fill="#f4e285" style={{ animationDelay: "-4s, 0s" }} />
      {/* distant hills and canopy */}
      <path d="M0 520 C40 470 80 500 110 470 C140 440 180 480 210 455 L210 900 L0 900Z" fill="#1c4434" stroke={TRACO} strokeWidth="2.5" />
      <g className="balanca-2">
        <path d="M20 600 C12 540 40 500 58 470 C76 500 100 540 92 600Z" fill="#245a3f" stroke={TRACO} strokeWidth="3" />
        <path d="M56 600 L57 500" stroke={TRACO} strokeWidth="2.5" />
      </g>
      <g className="balanca">
        <path d="M118 610 C108 540 140 490 160 455 C182 490 206 540 196 610Z" fill="#2a6646" stroke={TRACO} strokeWidth="3" />
        <path d="M157 610 L158 485" stroke={TRACO} strokeWidth="2.5" />
      </g>
      <path d="M0 640 C50 615 110 650 210 625 L210 900 L0 900Z" fill="#1f4d36" stroke={TRACO} strokeWidth="2.5" />
      {/* river */}
      <path d="M0 735 C60 715 120 745 210 725 L210 775 L0 775Z" fill="#2c7a74" stroke={TRACO} strokeWidth="2.5" />
      <g className="agua">
        <path d="M0 750 q10 -5 20 0 t20 0 t20 0 t20 0 t20 0 t20 0 t20 0 t20 0 t20 0 t20 0 t20 0 t20 0 t20 0 t20 0 t20 0" fill="none" stroke="#9fd6cf" strokeWidth="2" strokeLinecap="round" />
      </g>
      <path d="M0 775 L210 775 L210 900 L0 900Z" fill="#123d27" />
      {/* flowers */}
      <Heliconia x={40} base={900} topo={770} />
      <Bromelia x={110} base={900} />
      <FlorRosa x={175} base={900} topo={810} classe="balanca-2" />
    </svg>
  );
}
