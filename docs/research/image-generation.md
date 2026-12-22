# Pesquisa: como gerar a imagem do post diário do LinkedIn

Data da pesquisa: 2026-12-16. Contexto: passo 6 do `docs/plan.md` (repositório `vagas-dados-bot`, branch `main`),
"LinkedIn posts, one a day, with AI images". Decisão pendente lá: "image model after the 3-model test".

**Como ler.** Preços e modelos mudam rápido. Todo número tem fonte. Quando a fonte é um agregador ou um blog (não o
fornecedor), está marcado **(3º)**. Quando não consegui confirmar, está marcado **(não verificado)**. Valores com
**(est.)** são contas minhas. Vários nomes de modelo (gpt-image-2.6, Nano Banana 3, FLUX 3, Seedream 5.5) são
recentes: confirmar na hora do teste.

---

## 1. Resumo em 10 linhas

1. A forma mais segura é **híbrida**: a IA gera só a ilustração (sem texto) e o nosso código escreve título e
   números por cima (Satori/`next/og` no Next.js ou Pillow no Python). Texto em português sai exato, com acento.
2. Não achei nenhum teste público de 2026 sobre acentos em português em modelo de imagem. Precisa testar nós mesmos.
3. Para a ilustração, o caminho mais simples é o **Vercel AI Gateway**, que o projeto já usa: preço de lista do
   fornecedor, sem markup, e troca de modelo sem mudar código.
4. Modelos baratos e bons no Gateway: **FLUX.2 klein 4B (~US$ 0,014)**, **Seedream 5.5 (~US$ 0,02)**,
   **FLUX.2 pro (~US$ 0,03)**, **Nano Banana 3 (~US$ 0,034)**.
5. O mais barato de todos: **Cloudflare Workers AI, FLUX.1 schnell**, com cota grátis diária que cobre até
   ~100 imagens/dia (est.). Qualidade menor.
6. Custo para 30 imagens/mês: de US$ 0 a ~US$ 1. Para 3.000/mês: de ~US$ 0 a ~US$ 100, dependendo do modelo.
7. Auto-hospedar (GPU própria) não compensa nesse volume. CPU do GitHub Actions não serve para FLUX.
8. Risco real é **o modelo sumir**: a OpenAI desligou 6 modelos de imagem em 2026 e já marcou o `gpt-image-2` para
   2027-02-10. Por isso o modelo deve ser dado (tabela/config), não código.
9. LinkedIn mostra um ícone C2PA quando a imagem tem Content Credentials, e recomenda avisar quando o conteúdo
   depende muito de IA. Não proíbe imagem de IA.
10. Brasil: ainda não há lei de rotulagem em vigor (PL 2338/2023 na Câmara). LGPD não entra se o prompt não tiver
    dado pessoal.

---

## 2. O que a imagem precisa ter (requisitos)

| Requisito | Valor |
|---|---|
| Volume | 1 por pessoa por dia: ~30/mês hoje, até ~3.000/mês depois |
| Tamanhos | 1200x627 (1,91:1), 1080x1080 (1:1), 1080x1350 (4:5) |
| Texto na imagem | nenhum, ou título curto em português (ç, ã, é) |
| Dados pessoais | nenhum; prompt vem só do tema |
| Quem chama | robô Python no GitHub Actions ou Next.js na Vercel |
| Onde guarda | Supabase Storage, cache longo (já previsto no `plan.md` da `main`) |
| Publicação | manual: a pessoa baixa a imagem e cola o texto |

Sobre os tamanhos: a ajuda oficial do LinkedIn confirma 1,91:1 (1200x627) para imagem de post com link
([LinkedIn Help](https://www.linkedin.com/help/linkedin/answer/a563309)). 1080x1080 e 1080x1350 aparecem só em
guias de terceiros ([Sendible](https://sendible.com/insights/linkedin-post-size),
[SocialPilot](https://www.socialpilot.co/blog/linkedin-post-sizes-guide)) **(3º)**. O plano já prefere quadrado ou
retrato.

Quase nenhum modelo gera exatamente 1080x1350. O padrão é gerar no tamanho suportado mais próximo (ex.: 1088x1360
na OpenAI, que exige múltiplos de 16) e recortar/redimensionar no nosso código.

---

## 3. Categoria 1: APIs dos próprios fabricantes de modelo

Preço por imagem em ~1 megapixel (1024x1024), que cobre os três tamanhos depois do recorte.

### 3.1 OpenAI (gpt-image)

- **Modelos vivos:** `gpt-image-2` (desliga em **2027-02-10**), `gpt-image-2.5`/`2.6` "sunburst"/"flare".
  Já desligados em 2026: `dall-e-2`, `dall-e-3`, `gpt-image-1`, `gpt-image-1-mini`, `gpt-image-1.5`
  ([deprecations](https://developers.openai.com/api/docs/deprecations), conferido por mim).
- **Preço gpt-image-2:** 1024²: low US$ 0,006, medium US$ 0,053, high US$ 0,211. 1536x1024: low US$ 0,005,
  medium US$ 0,041, high US$ 0,165 ([guia](https://developers.openai.com/api/docs/guides/image-generation)).
- **gpt-image-2.5/2.6:** cobrado por token (US$ 30 por 1M tokens de imagem de saída; US$ 15 em batch). Não há
  tabela por imagem; o custo real vem do campo `usage` ([pricing](https://developers.openai.com/api/docs/pricing)).
- **Tamanhos:** livres, lados múltiplos de 16, proporção entre 1:3 e 3:1.
- **Texto:** guia diz "significativamente melhor", mas ainda pode falhar em posição e nitidez. Português: sem dados.
- **Dados:** API não treina com seus dados; guarda 30 dias para abuso; Zero Data Retention com limitações
  ([your data](https://developers.openai.com/api/docs/guides/your-data)).
- **Marca d'água:** C2PA + SynthID ([help](https://help.openai.com/en/articles/8912793)).
- **SDK:** Python e JS oficiais. Grátis: não. Rate limit: não publicado no guia.
- **Risco:** alto de troca de modelo (ver lista acima).

### 3.2 Google (Gemini / "Nano Banana")

| Modelo | 1K | Batch 1K |
|---|---|---|
| Nano Banana 3 (`gemini-nano-banana-3`) | US$ 0,0336 | US$ 0,0168 |
| Nano Banana 2 Lite (`gemini-3.1-flash-lite-image`) | US$ 0,0336 | US$ 0,0168 |
| Nano Banana 2 (`gemini-3.1-flash-image`) | US$ 0,067 | — |
| Nano Banana Pro (`gemini-3-pro-image`) | US$ 0,134 | — |
| Gemini 2.5 Flash Image (desliga 2027-03-15) | US$ 0,039 | — |

Fonte: [pricing](https://aistudio.google.com/docs/pricing).

- **Imagen 4:** descontinuado em todo o Google, desligamento a partir de 2026-08-17
  ([Firebase](https://firebase.google.com/docs/ai-logic/imagen-models-migration)). Não usar.
- **Grátis:** "Not available" para modelos de imagem.
- **Texto:** docs prometem "legible, stylized text" para infográficos. Português: sem dados.
- **Dados:** no plano pago, prompts e saídas não melhoram produtos; logs por tempo limitado. No grátis, pode haver
  revisão humana. Google não reivindica a saída ([terms](https://aistudio.google.com/docs/terms)).
- **Marca d'água:** SynthID em todas ([docs](https://aistudio.google.com/docs/image-generation)).
- **SDK:** `google-genai` (Python e JS).

### 3.3 Black Forest Labs (FLUX)

| Modelo | 1º MP | MP extra |
|---|---|---|
| FLUX.2 klein 4B | US$ 0,014 | US$ 0,001 |
| FLUX.2 klein 9B | US$ 0,015 | US$ 0,002 |
| FLUX.2 pro | US$ 0,03 | US$ 0,015 |
| FLUX.2 flex | US$ 0,05 | US$ 0,05 |
| FLUX.2 max | US$ 0,07 | US$ 0,03 |

Fonte: [bfl.ai/pricing](https://bfl.ai/pricing). FLUX 3 Image / FLUX 3 Klein: preço não verificado (no Gateway há
menção a US$ 0,009 para FLUX 3 Klein 1K e US$ 0,048 para FLUX 3 Image 1K, **não verificado**).

- **Termos:** saída é sua, uso comercial permitido. **Entradas e saídas podem ser usadas para treino, com opt-out
  por e-mail**; não confirmei se os termos da API mudam isso. **Proibido remover metadados de marcação de IA**
  ([terms](https://bfl.ai/legal/terms-of-service)). Ver seção 9.
- **Texto:** FLUX.2 é bom em inglês; o card do klein 4B avisa que texto "pode sair impreciso".
- **SDK:** só REST. Grátis: não. Rate limit: não verificado.

### 3.4 Ideogram

- v3: Turbo/Flash US$ 0,03, Default US$ 0,06, Quality US$ 0,09. 4.0: 0,03 / 0,06 / 0,10. 4.5/4.6 (2K):
  0,03 / 0,06 / 0,10 ([api-pricing](https://www.ideogram.ai/features/api-pricing)).
- Foco conhecido: texto dentro da imagem. Um estudo de 2024 mostrou falhas em texto multilíngue no Ideogram 1.0
  ([arXiv](https://arxiv.org/html/2406.10208v2)). Português atual: sem dados.
- 10 requisições simultâneas por padrão; mudança de preço avisada com 14 dias.
- Treino em entradas, retenção, C2PA: não verificado.

### 3.5 Recraft

- V3/V4: US$ 0,04 raster, US$ 0,08 vetor. V4.1: US$ 0,035. V4.1 Pro: US$ 0,21. **V4.1 Flash V2: US$ 0,007**
  ([pricing](https://www.recraft.ai/docs/api-reference/pricing)).
- "Você é dono das imagens, pode usar comercialmente, exceto para treinar IA". Sem cota grátis.
- Diferencial: **saída SVG** e estilo de ilustração plana, bom para tema técnico.

### 3.6 ByteDance Seedream (BytePlus ModelArk)

- 4.0 US$ 0,03; 4.5 US$ 0,04; 5.0 lite US$ 0,035; 5.0 flash US$ 0,018; 5.0 pro US$ 0,045;
  **5.5 US$ 0,020** ([pricing](https://docs.byteplus.com/docs/en/modelark/model-pricing.md)).
- Saída bloqueada pela moderação não é cobrada. Termos, retenção, C2PA: não verificado.

### 3.7 Alibaba (Qwen-Image / Wan, Model Studio)

- qwen-image-3.0 US$ 0,03; 3.0-pro US$ 0,04; **2.1-turbo US$ 0,016**; wan2.6-t2i US$ 0,03; wan2.2-t2i-flash
  US$ 0,025 ([pricing](https://www.alibabacloud.com/help/en/model-studio/model-pricing)).
- Grátis: 10 imagens (qwen-image-3.0) e 200 (wan2.1), por 90 dias.
- Texto: forte em chinês e inglês, segundo o fabricante. Português: sem dados.

### 3.8 xAI (Grok Imagine)

- grok-imagine-image US$ 0,02; grok-imagine-image-2.0 US$ 0,04, 6 req/s, batch
  ([docs](https://docs.grok.com/docs/models)). grok-2-image saiu da lista. Demais termos: não verificado.

### 3.9 Stability AI

- Crédito = US$ 0,01; 25 créditos grátis ([pricing](https://docs.stability.ai/pricing)). Ultra 8 créditos
  (US$ 0,08), Core 3 (US$ 0,03), SD 3.5 Large 6,5, Medium 3,5
  ([puter](https://developer.puter.com/tutorials/stability-ai-api-pricing/)) **(3º)**.
- Licença, retenção, C2PA da API: não verificado.

### 3.10 Amazon Bedrock

- Titan Image Generator: US$ 0,01 por 1024² padrão ([Bedrock pricing](https://aws.amazon.com/bedrock/pricing/)).
- Nova Canvas: US$ 0,04 / 0,06 **(3º)**; um agregador diz que o ID `amazon.nova-canvas-v1:0` foi aposentado em
  2026-09-30 ([developersdigest](https://www.developersdigest.tech/models/image-generation/amazon-bedrock))
  **(não verificado na AWS)**.
- Só faz sentido se o projeto já estivesse na AWS. Não está.

### 3.11 Microsoft Azure / Foundry

- `gpt-image-2` GA no Foundry desde 2026-04-21
  ([blog](https://techcommunity.microsoft.com/blog/azure-ai-foundry-blog/introducing-openais-gpt-image-2-in-microsoft-foundry/4500571)).
- MAI-Image 2.5/2.6 da Microsoft, por token **(3º)**. Preço por imagem no Azure: não verificado.
- Mesmos modelos da OpenAI com mais burocracia de conta. Não compensa aqui.

### 3.12 Adobe Firefly Services

- 1 operação = 1 imagem ([Adobe](https://helpx.adobe.com/enterprise/kb/automation-operation-definition.html)).
  Preço só por contrato enterprise; terceiro fala em mínimo de ~US$ 1.000/mês
  ([toolradar](https://toolradar.com/tools/adobe-firefly/pricing)) **(3º, não verificado)**. Fora de escala.

### 3.13 Midjourney

- **Sem API oficial pública** no fim de 2026 ([apiframe](https://apiframe.ai/blog/best-midjourney-apis)) **(3º)**.
  "APIs" não oficiais automatizam a conta e arriscam banimento. **Descartar.**

### 3.14 Outros

| Fornecedor | Preço | Observação |
|---|---|---|
| Leonardo.ai | não verificado | API pré-paga ([docs](https://docs.leonardo.ai/docs/payg-guide)) |
| Luma | uni-1.1 US$ 0,04; Photon Flash (legado) US$ 0,004 | via [invideo](https://invideo.io/blog/ai-image-model-pricing/) **(3º)** |
| Tencent Hunyuan Image 3 | US$ 0,08–0,13/MP em revendas | preço oficial não verificado ([llm-stats](https://llm-stats.com/models/hunyuan-image-3)) **(3º)** |
| Runway | gen4_image US$ 0,05 (720p); turbo US$ 0,02 | [pricing](https://docs.dev.runwayml.com/guides/pricing/) |
| MiniMax image-01 | ~US$ 0,0035 | indo para "legacy" ([usagepricing](https://www.usagepricing.com/blueprint/activity/minimax-2026-11-10-h3-image-api-launch)) **(3º)** |
| Reve | ~US$ 0,18–0,25 | só via terceiros, sem preço oficial |

---

## 4. Categoria 2: agregadores e hosts de inferência

| Serviço | Modelos relevantes e preço | Grátis | Observação |
|---|---|---|---|
| **Vercel AI Gateway** | FLUX.2 (pro/flex/max/klein), FLUX 3, Kontext, Recraft v2–v4.1, Seedream 4.0–5.5, gpt-image-2/2.5/2.6, Nano Banana (via `generateText`), Grok Imagine, MiniMax, MAI | subconjunto de modelos com limite; valor não verificado | **Sem markup, preço de lista** ([pricing](https://vercel.com/docs/ai-gateway/pricing), [modelos](https://vercel.com/ai-gateway/models?type=image)). `generateImage` no AI SDK; SDK Python em beta; endpoint compatível OpenAI ([docs](https://vercel.com/docs/ai-gateway/modalities/image-generation)). ZDR por requisição grátis em créditos pagos. **Não tem** FLUX schnell, FLUX dev nem SDXL. |
| **Cloudflare Workers AI** | flux-1-schnell ~US$ 0,00063 (est.); flux-2-klein-4b ~US$ 0,0011 (est.); flux-2-klein-9b US$ 0,015; flux-2-dev ~US$ 0,046 (est.); Leonardo phoenix/lucid-origin | **10.000 neurons/dia** (zera 00:00 UTC) | US$ 0,011 por 1.000 neurons ([pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/)). schnell: até 8 passos, padrão 4; a página do modelo não mostra parâmetro de tamanho ([modelo](https://developers.cloudflare.com/workers-ai/models/flux-1-schnell/)) |
| **Replicate** | schnell US$ 0,003; dev US$ 0,025; FLUX 1.1 pro US$ 0,04; Ideogram v3 Quality US$ 0,09; Recraft V3 US$ 0,04 | não | Apaga entradas/saídas após **1 hora** ([retenção](https://replicate.com/docs/topics/predictions/data-retention)); [pricing](https://replicate.com/pricing) |
| **fal.ai** | schnell US$ 0,003/MP; FLUX.2 Flash e Z-Image Turbo US$ 0,005/MP; FLUX.2 US$ 0,012/MP; Qwen-Image US$ 0,02/MP; Seedream 4.5 US$ 0,04 | créditos pré-pagos | [pricing](https://fal.ai/pricing); retenção e rate limit não verificados |
| **Together AI** | SDXL US$ 0,0019; Qwen Image US$ 0,0058; FLUX.2 dev US$ 0,0154; Seedream 4.0 US$ 0,03; FLUX.2 pro US$ 0,03; Nano Banana US$ 0,039; Ideogram US$ 0,06 | não | preços "a partir de" ([pricing](https://www.together.ai/pricing)) |
| **DeepInfra** | FLUX-2-klein-9b ~US$ 0,015; FLUX-2-pro US$ 0,015; FLUX-1.1-pro US$ 0,04 | não verificado | [pricing](https://deepinfra.com/pricing) |
| **Runware** | Seedream 5.5 US$ 0,02; "FLUX 3.1" 1K US$ 0,015 (promo); Nano Banana 3 US$ 0,0336 | US$ 2 com e-mail corporativo | 447 modelos ([pricing](https://runware.ai/pricing)) |
| **OpenRouter** | Nano Banana, Seedream, GPT Image, Recraft, Hunyuan, Grok Imagine, FLUX.2/3 | — | Tem API de imagem dedicada ([docs](https://openrouter.ai/docs/guides/overview/multimodal/image-generation)); preços vistos só em trechos de busca **(3º)** |
| **Hugging Face Inference Providers** | repassa fal, Together, Replicate | PRO: US$ 2/mês | Sem markup ([pricing](https://huggingface.co/docs/inference-providers/pricing)) |
| **Fireworks** | não verificado | — | Página de preços sem modelos de imagem |

**Leitura:** o Gateway resolve o caso do Next.js sem conta nova. Para o robô Python, dá para chamar o endpoint
compatível com OpenAI do Gateway com a mesma chave/OIDC. A Cloudflare é o "plano B" quase grátis.

---

## 5. Categoria 3: modelos abertos (auto-hospedar)

### 5.1 Licenças

| Modelo | Licença | Uso comercial | Texto na imagem | VRAM |
|---|---|---|---|---|
| FLUX.1 schnell | Apache 2.0 | sim | fraco | ~16–24 GB (não verificado) |
| FLUX.2 klein 4B | Apache 2.0 | sim | "pode sair impreciso" | ~13 GB ([card](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B)) |
| FLUX.2 klein 9B | não comercial | pesos exigem licença paga | — | — |
| FLUX.1 dev | FLUX non-commercial | saídas podem ser comerciais (seção 2(d)), mas seção 4(a) parece conflitar ([LICENSE](https://huggingface.co/black-forest-labs/FLUX.1-dev/blob/main/LICENSE.md)) | bom | 24 GB+ |
| FLUX.2 dev (32B) | FLUX non-commercial | saídas sim; pesos comerciais com licença paga sem preço público ([card](https://huggingface.co/black-forest-labs/FLUX.2-dev), [licensing](https://bfl.ai/licensing)) | bom | 4090 só com 4 bits |
| Stable Diffusion 3.5 / SDXL Turbo | Stability Community License | grátis abaixo de US$ 1 mi/ano de receita; saídas suas ([license](https://stability.ai/license)) | médio | 8–16 GB |
| SDXL base | OpenRAIL++ | sim (termos não reconferidos) | fraco | 8–12 GB |
| HiDream-I1 (17B) | MIT + Llama 3.1 (encoder) | sim, com regras da Llama | não verificado | não verificado ([card](https://huggingface.co/HiDream-ai/HiDream-I1-Full)) |
| Qwen-Image (20B) | Apache 2.0 | sim | forte (chinês/inglês) | não informado ([card](https://huggingface.co/Qwen/Qwen-Image)) |
| **Z-Image Turbo (6B)** | Apache 2.0 | sim | diz ser preciso em inglês/chinês | **16 GB**, 8 passos ([card](https://huggingface.co/Tongyi-MAI/Z-Image-Turbo)) |
| HunyuanImage 2.1/3 | licença Tencent | **exclui UE, Reino Unido, Coreia** | — | 24 GB ([discussão](https://huggingface.co/tencent/HunyuanImage-2.1/discussions/3)) |
| Sana / Sana Sprint | NSCL v2-custom + Gemma | não verificado | — | baixa |

### 5.2 CPU do GitHub Actions: não serve

Medido pelo projeto FastSD CPU num i7-12700, 512x512 ([fastsdcpu](https://github.com/rupeshs/fastsdcpu)):
- SDXL Turbo, 1 passo: 2,5–10 s. Roda, mas qualidade baixa a 512 px.
- FLUX.1 schnell int4: **270 s e ~30 GB de RAM**. O runner padrão tem 16 GB. Não cabe.

Não achei medição no runner real de 4 vCPU.

### 5.3 GPU sob demanda (custo est. por imagem)

| Opção | Preço | Custo por imagem (est.) |
|---|---|---|
| GitHub runner GPU (T4 16 GB) | US$ 0,052/min ([pricing](https://docs.github.com/en/billing/reference/actions-runner-pricing), [runners](https://docs.github.com/en/actions/reference/runners/larger-runners)) | ~US$ 0,26 por job de 5 min (baixar 10–20 GB de pesos). Fazer todas as imagens do dia num job só. |
| Modal | **US$ 30 grátis/mês**; L4 US$ 0,000206/s, H100 US$ 0,001192/s ([pricing](https://modal.com/pricing)) | quente: ~US$ 0,002; com cold start de 60 s em L40S: ~US$ 0,033. 30/mês fica no grátis. |
| RunPod Serverless | L4 US$ 0,75/h, 4090 US$ 1,34/h, H100 US$ 5,89/h ([pricing](https://www.runpod.io/pricing)) | L4 a 6 s: ~US$ 0,00125 + cold start |
| Replicate (deploy próprio) | H100 US$ 0,001525/s | ~US$ 0,003 + cold start |

**Leitura:** só vale auto-hospedar se precisarmos de um modelo específico que ninguém hospeda barato (ex.:
Z-Image Turbo, Qwen-Image). Hoje fal/Together já hospedam os dois por menos de US$ 0,02.

---

## 6. Categoria 4: sem IA, determinístico

Mesma entrada gera a mesma imagem. Texto 100% exato, custo ~zero, sem rótulo de IA.

### 6.1 Template HTML/CSS para PNG

| Ferramenta | Onde roda | Notas |
|---|---|---|
| **Satori** / `next/og` (`ImageResponse`) | Next.js na Vercel | JSX para SVG; flexbox/grid; fontes TTF/OTF/WOFF/WOFF2; não é CSS completo; licença MPL-2.0 ([repo](https://github.com/vercel/satori)). PNG via resvg (no `next/og`) ou sharp |
| **Playwright / Puppeteer** screenshot | GitHub Actions ou servidor | CSS completo do Chromium; mais pesado (~150 MB de navegador) |
| **Pillow** (Python) | robô no GitHub Actions | desenha texto e formas; bom para sobrepor título numa imagem de IA |

Fonte com acentos: qualquer família Google Fonts com subconjunto "latin-ext" (ex.: Inter, Noto Sans) cobre
ç/ã/é. Fonte embutida no projeto, não baixada em tempo de execução.

### 6.2 Gráficos e diagramas a partir de dados

- **matplotlib / Plotly** (Python): gráfico com números reais das vagas coletadas ("Kafka aparece em 18% das
  vagas de dados desta semana"). Exato, rastreável, e usa dado que o projeto já tem.
- **Mermaid** (`mermaid-cli`, via Puppeteer) e **D2** (licença MPL-2.0): diagrama de arquitetura ou fluxo a partir
  de texto. O Claude já gera o texto do post; pode gerar também o código Mermaid/D2, que nós renderizamos.

### 6.3 APIs de design (template com campos)

| Serviço | Preço | Grátis | Fonte |
|---|---|---|---|
| Bannerbear | US$ 49/mês (1.000 créditos); US$ 149 Scale | 30 créditos, uma vez | [pricing](https://www.bannerbear.com/pricing), [créditos](https://www.bannerbear.com/help/articles/203-what-are-api-credits) |
| Placid | US$ 19/mês (500); US$ 39 (2.500) **(3º)** | 14 dias **(3º)** | [pricing](https://placid.app/pricing), [créditos](https://placid.app/help/how-do-placid-credits-work) |
| Templated | US$ 29 (1.000), US$ 79 (5.000), US$ 179 (25.000) **(3º)** | não verificado | [pricing](https://www.templated.io/pricing) |
| Canva Connect (Autofill) | exige usuário Canva Pro/Teams/Enterprise; docs antigos dizem só Enterprise | — | [autofill guide](https://www.canva.dev/docs/connect/autofill-guide/) |

**Leitura:** pagam o editor visual. Para nós, Satori/Pillow faz o mesmo de graça e fica no código, testável.

### 6.4 Fotos de banco de imagens

| Serviço | Limite | Regra que pesa aqui |
|---|---|---|
| Unsplash API | 50 req/h (demo), 5.000/h (produção) | **Exige atribuir fotógrafo + Unsplash com link e "hotlink"** (usar a URL deles) ([guidelines](https://help.unsplash.com/en/articles/2511245)). Como a pessoa baixa e posta no LinkedIn, o uso via API não encaixa bem nas regras. |
| Pexels API | 200 req/h, 20.000/mês | Link para a Pexels em cada uso; crédito ao fotógrafo "quando possível" ([docs](https://www.pexels.com/api/documentation/)) |
| Pixabay API | 100 req/60 s | Cache de 24 h; proibido hotlink permanente (baixar para o seu servidor); mostrar a origem ([docs](https://pixabay.com/api/docs/)) |

Foto genérica de "pessoa no notebook" é o que mais aparece no LinkedIn. Pouco valor para tema técnico.

### 6.5 Ícones e ilustrações

- **unDraw:** uso comercial sem atribuição; proibido montar serviço concorrente e **proibido usar para treinar IA**
  ([license](https://undraw.co/license)).
- Ícones de tecnologia (ex.: Lucide, Simple Icons): licenças abertas, mas **logos de marca** (Kafka, AWS) têm regras
  de marca próprias. Não verifiquei cada uma.

---

## 7. Categoria 5: híbrido (recomendado)

```
tema do dia -> Claude escreve o post + um "brief" visual (sem texto, sem dado pessoal)
            -> modelo de imagem gera só o fundo/ilustração (1 chamada)
            -> nosso código recorta para 1080x1350 (ou 1080x1080 / 1200x627)
            -> nosso código escreve título/número com fonte própria (Satori ou Pillow)
            -> salva no Supabase Storage
```

Por que:
- **Texto exato com acento.** Não depende do modelo acertar "Integração".
- **Identidade visual** igual todo dia (cores, logo do projeto, posição do título).
- **Troca de modelo barata.** Se o modelo sumir, só o fundo muda.
- **Plano B sem IA.** Se a API falhar, o mesmo template sai com fundo de cor sólida ou gráfico de dados.

Variante só determinística (gráfico de vagas ou diagrama Mermaid/D2) para alguns dias da semana: custo zero, sem
rótulo de IA, e conteúdo que nenhum outro perfil tem.

---

## 8. Texto em português dentro da imagem

- Não achei benchmark de 2026 com acentos do português. O STRICT cobre inglês, chinês e francês
  ([arXiv](https://arxiv.org/html/2505.18985v2)).
- Os fabricantes melhoraram texto (OpenAI, Google, Ideogram, Qwen-Image, Z-Image), mas todos dizem que ainda falha.
- Conclusão: **pedir "no text" no prompt e escrever o texto nós mesmos.** Testar texto gerado pelo modelo só como
  item do teste (prompt 3 abaixo), para saber se dá para usar em diagramas.

---

## 9. LinkedIn e regras de IA

- **Content Credentials (C2PA).** LinkedIn mostra um ícone em imagens com credenciais C2PA assinadas; ao clicar,
  aparece a ferramenta de IA usada. LinkedIn diz que ainda não consegue identificar todo conteúdo de IA
  ([help](https://www.linkedin.com/help/linkedin/answer/a6282984),
  [anúncio 2024](https://news.linkedin.com/2024/May/linkedin-rolls-out-c2pa-ai-generated-content-standard)).
- **Boas práticas oficiais:** revisar e aprovar o que a IA ajudou a fazer; refletir a perspectiva real da pessoa;
  "recomendamos avisar se você dependeu muito de IA (quando não for óbvio)". Há o botão "Seems like AI slop"; se
  muitos marcarem, o autor vê um aviso nas métricas ([help](https://www.linkedin.com/help/linkedin/answer/a1481496)).
- **2026:** conteúdo de IA "sem perspectiva clara" circula menos fora da rede da pessoa
  ([LinkedIn, jun/2026](https://news.linkedin.com/2026/keeping-conversations-real-on-linkedin)). A página não fala
  de imagens.
- **Mídia sintética enganosa** (que distorce fatos reais) precisa ser declarada
  ([help](https://www.linkedin.com/help/linkedin/answer/a1340752)). Ilustração conceitual não se enquadra, mas
  **nunca gerar pessoa real, logo de empresa ou print falso de produto.**

**Ponto de atenção no híbrido:** ao recortar e escrever por cima (Pillow/sharp), os metadados C2PA da OpenAI se
perdem (a imagem é recodificada). O SynthID (invisível, nos pixels) tende a continuar. Os termos da BFL **proíbem
remover metadados de marcação de IA** ([terms](https://bfl.ai/legal/terms-of-service)) e a licença do FLUX.1 dev
pede aviso de IA onde a lei exigir. Opções: (a) assinar de novo a imagem final com C2PA (`c2pa-python` / `c2patool`,
**não testei**), ou (b) uma pequena marca visível "ilustração gerada com IA" no rodapé, ou (c) a pessoa marca no
texto. Decidir com o usuário.

---

## 10. Pontos legais no Brasil

- **Lei de IA:** o PL 2338/2023 passou no Senado em dez/2024 e, em ago/2026, estava em comissão especial da Câmara,
  sem data de votação ([Agência Brasil](https://agenciabrasil.ebc.com.br/en/node/1698507),
  [Senado](https://www25.senado.leg.br/web/atividade/materias/-/materia/157233)). Prevê rotulagem e identificação
  por metadados de conteúdo sintético (segundo relatório do governo sobre deepfakes,
  [gov.br](https://www.gov.br/secom/pt-br/arquivos/2606_gt_relatorio-deepfake-v4-web.pdf/@@download/file)).
  **Não confirmei o status depois de agosto de 2026.**
- **PL 1528/2026:** proposta específica de marcação técnica e visual de conteúdo de IA, apensada à mesma comissão
  ([Câmara](https://www.camara.leg.br/propostas-legislativas/2612845)). Não é lei.
- **Direito autoral:** a Lei 9.610/98 (art. 11) só reconhece pessoa física como autora. Imagem feita só por IA,
  sem contribuição criativa humana relevante, provavelmente não tem proteção autoral
  ([ConJur, abr/2026](https://www.conjur.com.br/2026-abr-03/inteligencia-artificial-nao-pode-ser-titular-de-direitos-autorais//?print=1)).
  Efeito prático: podemos usar; não podemos impedir outros de copiar. A camada de texto e template, feita por nós,
  é nossa.
- **LGPD:** só se aplica se houver dado pessoal. Com o prompt montado a partir do tema (sem nome, empresa, foto ou
  história identificável da pessoa), a etapa de imagem não trata dado pessoal. Regra para o código: **o brief visual
  nunca recebe campos do perfil**, só o tema. (Conclusão minha, não de fonte jurídica.)
- **UE (AI Act, art. 50):** exige marcação legível por máquina para conteúdo sintético; obriga provedores, não a
  pessoa que posta ([gdprlocal](https://gdprlocal.com/ga/linkedin-content-credentials/)) **(3º)**. Relevante só se
  o projeto atender pessoas na UE.

---

## 11. Tabela comparativa

Custo só da geração (o overlay determinístico custa ~zero). Preço por imagem em ~1 MP. Mensal = preço x volume,
salvo quando há plano fixo.

| Opção | US$/imagem | 30/mês | 3.000/mês | Texto PT | Treina com entrada? | Risco |
|---|---|---|---|---|---|---|
| Template determinístico (Satori/Pillow) | 0 | 0 | 0 | exato | não se aplica | baixo |
| Gráfico/diagrama (matplotlib, Mermaid, D2) | 0 | 0 | 0 | exato | não se aplica | baixo |
| Cloudflare FLUX.1 schnell | ~0,00063 (est.) | 0 (cota grátis) | ~0 (≈100/dia cabe na cota, est.) | fraco | termos BFL | médio (qualidade) |
| fal FLUX.1 schnell | 0,003 | 0,09 | 9 | fraco | não verificado | médio |
| gpt-image-2 low (desliga fev/2027) | 0,006 | 0,18 | 18 | médio | não | **alto** (fim de vida) |
| Recraft V4.1 Flash V2 | 0,007 | 0,21 | 21 | ? | não verificado | médio |
| FLUX.2 klein 4B (BFL/Gateway) | 0,014 | 0,42 | 42 | fraco | opt-out (BFL) | médio |
| Qwen-Image 2.1 turbo (Alibaba) | 0,016 | 0,48 | 48 | ? | não verificado | médio |
| Seedream 5.5 (BytePlus/Gateway) | 0,020 | 0,60 | 60 | ? | não verificado | médio |
| FLUX.2 pro (BFL/Gateway) | 0,03 | 0,90 | 90 | médio | opt-out (BFL) | médio |
| Nano Banana 3 1K (Google) | 0,0336 (batch 0,0168) | 1,01 | 101 (batch 50) | ? | não (pago) | médio |
| Recraft V4.1 | 0,035 | 1,05 | 105 | ? | não verificado | médio |
| gpt-image-2 medium | 0,041–0,053 | ~1,50 | ~150 | médio | não | **alto** |
| Ideogram v3 Default | 0,06 | 1,80 | 180 | bom em inglês | não verificado | médio |
| Nano Banana Pro | 0,134 | 4,02 | 402 | ? | não (pago) | médio |
| Modal (auto-hospedado, Z-Image) | ~0,002 quente / ~0,033 frio (est.) | 0 (US$ 30 grátis) | ~6–10 (est.) | ? | não (é nosso) | trabalho de manutenção |
| GitHub runner GPU T4 (1 job/dia) | — | ~8 (est.) | ~8–15 (est.) | ? | não | lento, manutenção |
| Bannerbear | plano | 49 | 149 | exato (template) | — | preço fixo alto |
| Templated | plano | 29 | 79 | exato (template) | — | preço fixo |

"?" = sem dado sobre português. Preencher com o teste.

---

## 12. Recomendação para o projeto

1. **Híbrido com o Gateway (principal).** Ilustração sem texto por um modelo barato via Vercel AI Gateway; título e
   número escritos por nós com Satori (`next/og`) ou Pillow. Começar com **Seedream 5.5 ou FLUX.2 klein 4B**
   (US$ 0,014–0,02) e subir para **FLUX.2 pro ou Nano Banana 3** (~US$ 0,03) só se o teste mostrar diferença
   clara. 30/mês: < US$ 1. 3.000/mês: US$ 42–100.
2. **Cloudflare Workers AI (fallback quase grátis).** FLUX.1 schnell ou flux-2-klein-4b quando o Gateway falhar ou
   a cota estourar. Conta nova, mas cobre até ~100 imagens/dia sem custo (est.).
3. **Dias sem IA.** Gráfico das vagas coletadas ou diagrama Mermaid/D2 no mesmo template. Custo zero, exato, e
   diferencial real (dado que só o projeto tem).

Regras de implementação que saem da pesquisa:
- Modelo como dado (tabela/config), nunca fixo no código: 6 modelos da OpenAI morreram em 2026.
- Prompt sempre com "no text, no letters, no logos, no people's faces".
- Brief visual só com o tema; nenhum campo do perfil.
- Usar ZDR do Gateway quando disponível; evitar provedor que treina com a entrada sem opt-out (BFL direto: pedir
  opt-out ou usar via Gateway/ZDR, **a confirmar**).
- Decidir com o usuário como tratar o aviso de IA (seção 9).

**Descartados:** Midjourney (sem API), Adobe Firefly (preço enterprise), Imagen 4 e gpt-image-1.x (desligados),
Bedrock/Azure (conta nova sem ganho), Unsplash via API (regras de atribuição/hotlink), auto-hospedar no CPU do
Actions (não cabe na memória).

---

## 13. Plano de teste (mesmos 5 prompts, lado a lado)

### Candidatos (5)

| # | Opção | Por quê |
|---|---|---|
| A | FLUX.2 klein 4B (Gateway) | o mais barato no Gateway |
| B | Seedream 5.5 (Gateway) | barato, boa fama em estética |
| C | FLUX.2 pro (Gateway) | qualidade média-alta, preço médio |
| D | Nano Banana 3 (Gateway, via `generateText`) | Google, SynthID, promete texto legível |
| E | Cloudflare FLUX.1 schnell | piso de custo, fallback |

Opcional: gpt-image-2.6 (se o preço real por `usage` ficar abaixo de US$ 0,05) e Ideogram (só para o prompt 3).

### Prompts (temas reais do projeto, todos em 1080x1350 depois do recorte)

1. **Abstrato, sem texto:** "pipeline de dados fluindo entre servidores, estilo ilustração plana, paleta azul e
   verde, sem texto".
2. **Metáfora, sem texto:** "migração de banco de dados como mudança de casa, caixas rotuladas sem letras,
   isométrico".
3. **Texto em português no modelo:** título "Integração de dados: 3 lições" (testa ç, ã, dois-pontos e número).
4. **Diagrama:** "arquitetura simples: API, fila, worker, banco, setas, estilo diagrama técnico limpo".
5. **IA/ML:** "modelo de linguagem lendo documentos, conceito de RAG, sem pessoas, sem texto".

Cada prompt roda **3 vezes** por candidato (seeds diferentes) = 75 imagens. Custo total estimado < US$ 3.

### Como julgar

| Critério | Como medir | Peso |
|---|---|---|
| Texto exato (só prompt 3) | caracteres certos / total, incluindo acentos; erro de acento = reprovado | eliminatório para texto no modelo |
| "Sem texto" respeitado (1, 2, 4, 5) | imagem sem letras falsas, sim/não | 20% |
| Relevância ao tema | nota 1–5, cego (nomes trocados por letras) | 25% |
| Estética / "cara de LinkedIn" | nota 1–5, cego | 25% |
| Artefatos (mãos, bordas, ruído) | nota 1–5 | 10% |
| Custo real | do `usage` / fatura | 10% |
| Latência p50 / falhas | medido no script | 10% |

- Avaliadores: Gediael, Profile B e Profile C, de forma cega, numa página simples que mostra as imagens embaralhadas.
- Cada imagem também passa pelo template com título sobreposto, para julgar o resultado final, não só o fundo.
- Script do teste: Python, chama o Gateway e a Cloudflare, salva PNG + JSON (modelo, seed, custo, latência).
- Vence quem tiver maior nota ponderada com custo <= US$ 0,03. Empate: o mais barato.

---

## 14. O que não consegui verificar

- Preço por imagem de: Leonardo, FLUX 3 / FLUX 3 Klein (oficial), Hunyuan (oficial), Fireworks, Azure,
  Adobe (oficial), gpt-image-2.5/2.6 por imagem (só por token).
- Valor da cota grátis do Vercel AI Gateway para imagem.
- Tamanho máximo e parâmetros de tamanho do FLUX.1 schnell na Cloudflare (a página do modelo não mostra).
- Se a BFL treina com entradas quando a chamada vem pelo Vercel Gateway com ZDR.
- Retenção, treino e C2PA de: Ideogram, Recraft, Seedream, Alibaba, xAI, Stability, fal, Together, DeepInfra, Runware.
- Rate limits de quase todos (só Ideogram, xAI, Unsplash, Pexels e Pixabay publicam).
- Qualidade de acentos em português em **qualquer** modelo (não há benchmark público).
- Tempo real por imagem de cada modelo aberto em GPU; tempo no runner de 4 vCPU do GitHub.
- Preços de Placid e Templated na página oficial (só terceiros).
- Status do PL 2338/2023 depois de agosto de 2026.
- Se `c2pa-python`/`c2patool` re-assina bem a imagem final do híbrido.
- Nova Canvas aposentado (só fonte de terceiro).
- Licenças: SDXL OpenRAIL++ (não reconferida), Sana.
