import type { ReactNode } from 'react';
import type { Loadable } from '../api/client';
import { type Lang, strings, tr } from '../i18n/strings';

/** One plain section of the page: a heading, then its content. No card, no box: space and a hairline. */
export function Section({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <section className="section" aria-labelledby={`${id}-title`}>
      <div className="section-inner">
        <h2 id={`${id}-title`} className="section-title">{title}</h2>
        {children}
      </div>
    </section>
  );
}

/** Shows loading or error text for one API request, or its content when it has loaded. */
export function WhenLoaded<T>({ data, lang, children }: {
  data: Loadable<T> & { retry: () => void }; lang: Lang; children: (value: T) => ReactNode;
}) {
  if (data.state === 'loading') return <p className="muted" role="status">{tr(strings.loading, lang)}</p>;
  if (data.state === 'error') {
    return (
      <p className="section-error">
        {tr(strings.sectionError, lang)}{' '}
        <button type="button" className="text-button" onClick={data.retry}>{tr(strings.retry, lang)}</button>
      </p>
    );
  }
  return <>{children(data.data)}</>;
}
