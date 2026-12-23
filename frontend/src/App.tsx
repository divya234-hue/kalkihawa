import { strings, tr } from './i18n/strings';

// Placeholder until the full page is built (after the hero design is approved).
// It shows no numbers at all: every number on the real page will come from the API.
export default function App() {
  return (
    <main className="p-6">
      <h1 className="text-2xl font-bold">{tr(strings.siteName, 'en')}</h1>
      <p>{tr(strings.buildingNotice, 'en')}</p>
    </main>
  );
}
