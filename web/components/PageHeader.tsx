/**
 * The header every page starts with (docs/ui-rules.md, rule 16): title, one line of context and the main action on
 * the right. It sits beside the menu square on wide screens; `children` adds more of the page's head there (the
 * jobs page puts its status tiles and search here). Whatever follows the header starts below the square.
 */
export default function PageHeader({
  title,
  context,
  action,
  help,
  children,
}: {
  title: React.ReactNode;
  context?: React.ReactNode;
  action?: React.ReactNode;
  /** a HelpTip beside the title; its card opens on the line below */
  help?: React.ReactNode;
  children?: React.ReactNode;
}) {
  return (
    <div className="page-head">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="min-w-0 flex-[1_1_20rem]">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="titulo-pagina min-w-0 break-words">{title}</h1>
            {help}
          </div>
          {context && <p className="suave mt-1.5 text-[15px]">{context}</p>}
        </div>
        {action && <div className="flex flex-wrap gap-2">{action}</div>}
      </div>
      {children}
    </div>
  );
}
