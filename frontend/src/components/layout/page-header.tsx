import * as React from "react";

export interface BreadcrumbItem {
  label: string;
  href?: string;
}

export interface PageHeaderProps {
  title: string;
  description?: string;
  breadcrumbs?: readonly BreadcrumbItem[];
  actions?: React.ReactNode;
}

export function PageHeader({ title, description, breadcrumbs, actions }: PageHeaderProps) {
  return (
    <header className="flex flex-col gap-3 pb-6 sm:flex-row sm:items-end sm:justify-between">
      <div className="flex flex-col gap-1">
        {breadcrumbs && breadcrumbs.length > 0 ? (
          <nav aria-label="Trilha de navegação">
            <ol className="text-text-muted flex flex-wrap gap-1 text-sm">
              {breadcrumbs.map((item, index) => {
                const last = index === breadcrumbs.length - 1;
                return (
                  <li key={`${item.label}-${index}`} className="flex items-center gap-1">
                    {item.href && !last ? (
                      <a href={item.href} className="underline-offset-2 hover:underline">
                        {item.label}
                      </a>
                    ) : (
                      <span aria-current={last ? "page" : undefined}>{item.label}</span>
                    )}
                    {!last ? <span aria-hidden="true">/</span> : null}
                  </li>
                );
              })}
            </ol>
          </nav>
        ) : null}
        <h1 className="text-text text-[1.75rem] leading-tight font-normal">{title}</h1>
        {description ? <p className="text-text-muted text-sm">{description}</p> : null}
      </div>
      {actions ? <div className="flex flex-wrap gap-2 sm:justify-end">{actions}</div> : null}
    </header>
  );
}
