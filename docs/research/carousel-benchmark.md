# Pesquisa: como outros montam carrosséis que explicam tecnologia como história

Data da pesquisa: 2026-12-16. Contexto: formato carrossel do motor de publicações (`docs/posts.md`, seção Carousel).

## Resumo

A melhor referência para o nosso formato não é um carrossel do LinkedIn. São os livros ilustrados com metáfora e personagem: o guia de Kubernetes da CNCF (Phippy) e o "Gently Down the Stream", sobre Kafka. Dos criadores de LinkedIn vale copiar a disciplina visual: passos numerados, um conceito por slide e uma folha-resumo no fim. Os números de desempenho vêm quase todos de empresas que vendem ferramentas de social media. Use como tendência, não como verdade.

O que não foi verificado:
- Nenhum carrossel foi aberto diretamente no LinkedIn, porque exige login.
- SwirlAI, Level Up Coding, Kurzgesagt, Grokking e Sketech aparecem só pelos resultados de busca.
- Não houve pesquisa sobre Astronomer, dbt Labs, Confluent, Databricks, Snowflake, AWS, Microsoft, Stripe, Notion, Figma, Duolingo nem The Pudding.

## 1. Exemplos

| # | Quem | Link | Formato | Por que funciona | O que pegar |
|---|---|---|---|---|---|
| 1 | CNCF, Illustrated Children's Guide to Kubernetes | https://www.cncf.io/phippy/the-childrens-illustrated-guide-to-kubernetes/ | Livro ilustrado, cerca de 14 páginas | Uma metáfora só, mapeada termo a termo (pod é a casa, label é o crachá), personagem fixo, arco completo, 1 a 3 frases por página | O arco, um conceito por página e o personagem |
| 2 | Gently Down the Stream (Kafka) | https://www.gentlydownthe.stream/ | Livro ilustrado com floresta e rio | O nome do produto (stream) vira o mundo da história | Tirar a metáfora do nome ou da função da ferramenta |
| 3 | ByteByteGo, System Design 101 | https://github.com/ByteByteGoHq/system-design-101 | Infográfico por tema | Título em pergunta, fluxo com passos numerados | Passos numerados no slide de fluxo |
| 4 | ByteByteGo Guides | https://bytebytego.com/guides | Biblioteca de infográficos | Promessa "explained in simple terms" | Fórmula de capa |
| 5 | Visualizing Google Cloud | https://cloud.google.com/blog/topics/developers-practitioners/introducing-visualizing-google-cloud-101-illustrated-references-cloud-engineers-and-architects/ | Sketchnote de uma página por serviço | Como funciona mais um caso de uso real | Fechar com um caso concreto |
| 6 | wizardzines (Julia Evans) | https://wizardzines.com/ | Zines em quadrinhos | Tom curioso, desenho à mão, uma ferramenta por quadrinho | Um conceito por quadro |
| 7 | Sketchplanations | https://sketchplanations.com/ | Um esboço por ideia | Metáfora do cotidiano com texto curto | Limite de texto |
| 8 | Grokking Algorithms | https://www.infoq.com/articles/grokking-algorithms-review/ (só busca) | Livro com mais de 400 desenhos | Desenho simples deixa leve um assunto pesado | Personagens simples |
| 9 | Kurzgesagt | https://kurzgesagt.org/youtube/ (só busca) | Vídeo flat vetorial | A metáfora visual da cena é decidida antes de ilustrar | Decidir a metáfora por slide antes de desenhar |
| 10 | Sketech | https://reletter.com/publications/sketech-news (só busca) | Diagramas à mão de backend | Parece anotação | Estilo nota no slide de resumo |
| 11 | SwirlAI | https://www.newsletter.swirlai.com/p/swirlai-table-of-contents (só busca) | Infográficos de dados e MLOps | Estilo autoral fixo | Uma identidade por série |
| 12 | Level Up Coding | https://levelupcoding.beehiiv.com (só busca) | Explicadores curtos | Uma ideia por peça | Escopo enxuto |
| 13 | Passionfroot (citado pela Buffer) | https://buffer.com/resources/linkedin-carousel-examples/ | Carrossel de caso | Problema, solução e resultado | Arco em três atos |
| 14 | Eddie Shleyner (citado pela Buffer) | mesmo link | Microaulas | Progresso visível e CTA no fim | Indicador de progresso |
| 15 | Raul Junco, Neo Kim, Sahn Lam | https://www.favikon.com/blog/who-is-sahn-lam (só busca) | Diagramas de system design no LinkedIn | Ranqueados entre os maiores criadores | Lista para olhar à mão |

## 2. Padrões que se repetem

- **Uma metáfora por peça, mapeada termo a termo.** O termo real aparece ao lado do objeto da metáfora; sem isso o leitor acha fofo e não aprende.
- **Arco:** dor, chegada da ferramenta, um conceito por página, resolução.
- **Um conceito por slide**, em todas as fontes.
- **Fluxo numerado**, com no máximo 5 passos e setas numa direção só.
- **Resumo final:** folha "metáfora → termo real" ou caso de uso.
- **Progresso e aviso de deslize** desde a capa.
- **Visual:** flat vetorial com paleta curta, ou traço à mão; estilo fixo da série; personagem recorrente.
- **Texto:** 1 a 3 frases por página nos livros; no LinkedIn, menos de 60 palavras por slide e corpo de pelo menos 24 pt.

## 3. Dados de desempenho

| Dado | Fonte | Confiabilidade |
|---|---|---|
| Carrossel em PDF: engajamento mediano de 21,77%, contra 7,35% de vídeo e 6,52% de imagem (52 milhões de posts) | Buffer, State of Social Media Engagement 2026 | Média, base própria |
| Documento nativo: 6,90% contra 5,00% de imagem | Socialinsider | Média |
| 9 a 12 slides: mediana de 49 likes; 6 a 8 slides: 26 | MagicPost, citado pela Socialinsider | Baixa a média, correlação |
| Perfil pessoal rende 63% mais que página de empresa | Metricool, citado pela Oktopost | Média |
| Dwell time é sinal oficial de ranqueamento | Blog de engenharia do LinkedIn | Alta |

Leitura: 6 a 8 slides fica na faixa baixa do recomendado (5 a 15). Vale testar 8 contra 10.

## 4. Recomendação para o motor

Modelo de 8 slides:
1. Capa: metáfora como afirmação, personagem em destaque, promessa curta e aviso de deslize.
2. Dor: o cenário sem a ferramenta.
3. Virada: a ferramenta entra como ajudante.
4. Conceito 1: objeto da metáfora com o termo real escrito.
5. Conceito 2: idem.
6. Conceito 3 em fluxo: o diagrama completo, numerado.
7. Lição: antes e depois, ou quando usar e quando não usar.
8. Resumo "metáfora → termo real" e um CTA só.

Regras:
- Texto nunca dentro da imagem gerada pela IA; título e legenda são do código.
- Slides de fluxo com a mesma moldura; o diagrama cresce de um slide para o outro, passo atual em cor e anteriores apagados.
- Flat vetorial com 4 a 5 cores fixas; evitar 3D clay, que varia entre slides.
- Em 1080×1350: corpo com pelo menos 36 px, título da capa com pelo menos 64 px, margem de 60 px, contador "3/8".
- Link no texto do post, não no PDF: o LinkedIn não deixa clicar em link dentro do documento.

Fórmulas de capa:
- "[Ferramenta] é o [papel] do [mundo]."
- "Por que seus pipelines precisam de um [papel]."
- "[Ferramenta] explicado como [metáfora], em 8 slides."
- "O que acontece quando [dor] e como [ferramenta] resolve."

## 5. O que evitar

- Parede de texto e fonte pequena.
- Capa genérica, sem gancho nem aviso de deslize.
- Metáfora sem o termo real, metáfora que quebra no meio, várias metáforas misturadas.
- Estilo ou personagem mudando entre slides.
- Mais de uma ideia por slide, mais de 5 nós num fluxo.
- Vários CTAs, logo grande em todo slide, link dentro do PDF, isca de engajamento.

## Fontes

- https://www.socialinsider.io/blog/linkedin-carousel/
- https://www.oktopost.com/blog/linkedin-carousel-pdf-best-practices/
- https://buffer.com/resources/linkedin-carousel-examples/
- https://buffer.com/resources/state-of-social-media-engagement-2026/
- https://engineering.linkedin.com/blog/2020/understanding-feed-dwell-time
- https://www.cncf.io/phippy/the-childrens-illustrated-guide-to-kubernetes/
- https://www.gentlydownthe.stream/
- https://github.com/ByteByteGoHq/system-design-101
- https://bytebytego.com/guides
- https://wizardzines.com/
- https://sketchplanations.com/
