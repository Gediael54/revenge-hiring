# UI rules

Rules every screen of the site follows. They exist to stop the two recurring problems: things covering or cutting
other things, and screens that each look a little different. The prototype that shows them is
https://claude.ai/artifact/96Z1FKfera9CNsNZKcY32T (page "Regras e tela de vagas"). Rules marked *tested* are
checked by `e2e/layout.spec.ts` (`npm run visual` for the screenshot gallery).

## Layout: nothing on top, nothing hidden

1. **One scroll only: the page's.** No box has its own scrollbar. Long lists show 6 items and "Mostrar mais"; long text
   shows 3 lines and "Ver tudo". *tested (fails on any element with `overflow: auto|scroll` whose content is larger
   than the box).* One exception, marked `data-own-scroll`: the "Todos os filtros" panel fits the screen and its
   filters scroll inside it, with the title and the "Ver N vagas" button always in view.
2. **Menu and account live in a square at the top-left corner.** The rest of the screen is full-width content. On
   phones the square becomes the top bar.
3. **Four layers, always in this order:** content (0), sticky tool bar (10), an open filter list (20), drawer or
   dialog (30). No other `z-index`.
4. **Anything that opens on top has an owner and a way out:** anchored to the button that opened it, closes on outside
   click, Esc and ✕. On phones it becomes a bottom drawer.
5. **Help (ⓘ) and details open in the flow**, pushing what is below, never floating over other text. *tested*
6. **Grids size themselves:** `auto-fill` with `minmax(min(100%, X), 1fr)`, at most 4 card columns, no fixed-width
   columns.
7. **Width limits:** running text up to 75 characters per line, forms up to 900 px, content up to 2000 px.
8. **Nothing overflows at 390 px:** flex children get `min-width: 0`, button rows wrap, long words break. *tested*
9. **Touch targets of 40 px or more**, 8 px between buttons. *tested*

## Visual pattern: one way for each thing

10. **Lists of options always use the same component** (`OptionPicker`): title, how many are marked, search field, drawn
    check mark, count per option, "Limpar" and "Ver N vagas". No bare `<select>` mixed in.
11. **Three buttons, only three:** primary (green, hard shadow), secondary (light, border), danger (red text, no box).
12. **Fixed border, radius and shadow:** 2–2.5 px dark border; radius 9 (field), 12 (box), 14 (card), round (chip);
    4 px 4 px shadow with no blur.
13. **Colour has a job:** yellow = active or chosen; light green = filter applied; light orange = benefit or highlight;
    dashed = empty or discarded.
14. **A justification is a label plus chips** ("Descartada por:" + "nível Estágio"), never a paragraph.
15. **Fonts:** Fraunces for headings only, Inter for the rest; heading sizes grow with the screen (`clamp`).
16. **Same skeleton on every page:** menu square, header (title, one line of context, main action on the right), tool
    bar, content.

## Screen sizes that count

Phone (390), laptop (1280–1440), Full HD (1920) and ultrawide (3440). Tablet (768) is out of scope.
