import { useCallback, useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import NeoButton from './NeoButton';
import { Card, Empty, ErrorBox, SectionTitle, Spinner, UserLink } from './ui';
import { admin, errorMessage } from '../services/api';

// The admin "Machine learning" tab: what each ML part does, with live numbers from the database.

const num = (v, digits = 2) => (v === null || v === undefined ? '–' : Number(v).toFixed(digits));
const count = (v) => Number(v).toLocaleString();

const Table = ({ cols, rows }) => (
  <div className="overflow-x-auto border border-border bg-surface-white">
    <table className="w-full text-left text-[14px]">
      <thead className="bg-text-main text-bg-base">
        <tr>{cols.map((c) => <th key={c} className="px-3 py-2 font-medium whitespace-nowrap">{c}</th>)}</tr>
      </thead>
      <tbody>
        {rows.map((cells, i) => (
          <tr key={i} className="border-t border-border align-top">{cells.map((cell, j) => <td key={j} className="px-3 py-2">{cell}</td>)}</tr>
        ))}
      </tbody>
    </table>
  </div>
);

const Steps = ({ items }) => (
  <ol className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
    {items.map(([title, text], i) => (
      <li key={title}>
        <Card className="h-full">
          <p className="font-display text-[2.2rem] leading-none text-accent-red">{String(i + 1).padStart(2, '0')}</p>
          <p className="font-medium mt-2">{title}</p>
          <p className="text-[13px] text-text-muted mt-1 leading-snug">{text}</p>
        </Card>
      </li>
    ))}
  </ol>
);

const Note = ({ children }) => <p className="text-[14px] text-text-muted mt-3 max-w-3xl">{children}</p>;

// the weights set by the database triggers in migration 007; the three feed ones come from the API
const triggerSignals = [
  ['Heart a book in the diary', '+1.0'], ['Rate a book: (stars − 3) ÷ 2', '−1.25 to +1.0'], ['Re-read', '+0.8'],
  ['Add to a list', '+0.8'], ['Want to read', '+0.7'], ['Reading now', '+0.6'], ['Follow an author (3 best-known books)', '+0.4'],
  ['Favourite genre (3 best-known books)', '+0.3'], ['Like a review', '+0.2'],
];
const feedLabels = { open: 'Open a book from Flips', dwell: 'Stay 8 seconds or more on a Flips book', skip: 'Skip in under 2 seconds' };
const signed = (w) => `${w > 0 ? '+' : '−'}${Math.abs(w)}`;

const AdminML = () => {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const load = useCallback(() => {
    setData(null);
    setError(null);
    admin.ml().then(setData).catch((e) => setError(errorMessage(e)));
  }, []);
  useEffect(load, [load]);
  if (error) return <ErrorBox>{error}</ErrorBox>;
  if (!data) return <Spinner label="Reading the models…" />;

  const { accuracy: acc, pipeline: p, themes, readers, settings: s } = data;
  const coverage = p.books ? Math.floor((100 * p.embedded) / p.books) : 0;
  const waiting = p.ratings_waiting + p.signals_waiting;

  return (
    <div className="space-y-12">
      <section>
        <SectionTitle mark="( Live )" right={<NeoButton size="sm" variant="white" onClick={load}><RefreshCw className="w-4 h-4 mr-1" /> Refresh</NeoButton>}>
          Is it working?
        </SectionTitle>
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
          {[
            [`${coverage}%`, 'Books with meaning data', `${count(p.embedded)} of ${count(p.books)}`],
            [count(acc.ratings), 'Ratings learned', `by ${count(acc.readers)} reader models`],
            [count(acc.signals), 'Other signals learned', 'hearts, shelves, lists, feed actions…'],
            [count(waiting), 'Waiting to be learned', p.books_waiting ? `${count(p.books_waiting)} books waiting for new vectors` : 'checked every few seconds'],
          ].map(([value, label, hint]) => (
            <Card key={label}>
              <p className="font-display text-[2.6rem] leading-none tabular-nums">{value}</p>
              <p className="caps mt-2">{label}</p>
              <p className="text-[13px] text-text-muted mt-1">{hint}</p>
            </Card>
          ))}
        </div>
      </section>

      <section>
        <SectionTitle mark="( Part 1 · NLP )">Understanding books</SectionTitle>
        <Steps items={[
          ['Read', 'Title, authors, genres, description and up to 3 public reviews of each book.'],
          ['Convert', `A small language model on this computer (${s.language_model}) turns the text into ${s.vector_size} numbers: a meaning vector.`],
          ['Compare', 'Books about similar things get vectors that are close together.'],
          ['Use', 'Search by feeling, similar books, themes, the chatbot search and the taste model.'],
        ]} />
        <Note>The language model is already trained. It runs locally, so this part uses no OpenAI credits. It can make mistakes.</Note>
      </section>

      <section>
        <SectionTitle mark="( Part 2 · NLP )">Themes found in the books</SectionTitle>
        {themes.length ? (
          <Table cols={['Theme', 'Books', 'Compared with this description']}
            rows={themes.map((t) => [<span className="font-medium whitespace-nowrap">{t.name}</span>, count(t.books), t.prompt])} />
        ) : <Empty title="No themes yet">They appear when the first build of the meaning data finishes.</Empty>}
        <Note>A theme goes to the books closest to its description, at most 3 themes per book. Moods are different: they come from fixed genre and keyword rules.</Note>
      </section>

      <section>
        <SectionTitle mark="( Part 3 · Online learning )">Learning each reader&apos;s taste</SectionTitle>
        <Steps items={[
          ['Start blank', 'No training on old data. Every reader gets an empty model.'],
          ['Something happens', 'A database trigger queues a rating or signal in the same transaction as the action. Flips actions are learned straight away.'],
          ['Predict, then learn', 'For a rating, the model first records its guess, then learns the real answer.'],
          ['Update', `A background worker updates the model (online Bayesian linear regression). Each book vector is shrunk to ${s.model_size} numbers first.`],
        ]} />
        <div className="grid lg:grid-cols-2 gap-6 mt-6">
          <div>
            <p className="font-medium mb-2">Two models per reader</p>
            <Table cols={['Model', 'Question', 'Learns from']} rows={[
              ['Rating', 'How far from the community average will you rate this?', 'Star ratings'],
              ['Interest', 'Are you likely to want books like this?', 'Every signal in the next table'],
            ]} />
            <Note>The Flips feed uses Thompson sampling: with little data it varies its picks more. When signed in it also reserves every 4th pick for exploring.</Note>
          </div>
          <div>
            <p className="font-medium mb-2">Learning signals (minus means less like this)</p>
            <Table cols={['Action', 'Strength']}
              rows={[...triggerSignals, ...Object.entries(s.feed_signals).map(([k, w]) => [feedLabels[k] || k, signed(w)])]} />
          </div>
        </div>
      </section>

      <section>
        <SectionTitle mark="( Part 4 · Honesty check )">Does it beat “just use the average”?</SectionTitle>
        <Table cols={['All readers together', 'Average error (MAE)', 'RMSE']} rows={[
          ['Taste model', num(acc.model_mae, 3), num(acc.model_rmse, 3)],
          ['Community average', num(acc.average_mae, 3), num(acc.average_rmse, 3)],
        ]} />
        <Note><b>{acc.verdict}</b> Tested on {count(acc.n)} ratings. Lower is better: MAE is the typical miss in stars, and RMSE counts big misses more. Each guess is made before the model learns that rating.</Note>
      </section>

      <section>
        <SectionTitle mark="( Safeguard )">Each reader&apos;s model</SectionTitle>
        {readers.length ? (
          <Table cols={['Reader', 'Ratings', 'Signals', 'Model error', 'Average’s error', 'Predicted rating shown']}
            rows={readers.map((r) => [
              <span><UserLink username={r.username} />{r.demo && <span className="label text-text-muted ml-2">demo</span>}</span>,
              r.ratings_seen, r.signals_seen, num(r.model_mae), num(r.average_mae),
              r.ratings_seen < s.min_ratings ? `None yet (needs ${s.min_ratings} ratings)`
                : r.beats_average ? <b className="text-accent-red">From their model</b> : 'Community average',
            ])} />
        ) : <Empty title="No reader models yet">A model appears after a reader rates, shelves or likes something.</Empty>}
        <Note>A reader&apos;s model is used only while it has done better than the average on their earlier ratings, counting big misses more, so it can differ from the two error columns. A tie goes to the average. The same rule decides whether rating predictions affect their feed. Doing better on past ratings does not prove it will on the next ones.</Note>
      </section>

      <section>
        <SectionTitle mark="( Part 5 · Chatbot )">Where AI is, and is not</SectionTitle>
        <Table cols={['Feature', 'How it works']} rows={[
          ['Search by feeling, similar books, themes', 'Local language model'],
          ['Predicted rating and Flips “For you”', 'Online learning, with the safeguard above'],
          ['Chatbot', 'OpenAI understands the request and picks. Cards are limited to books the database returned, including one just added from Open Library. Its written reasons can still be wrong.'],
          ['Moods and reader quiz', 'Fixed rules, not AI'],
          ['Typo-tolerant search', 'PostgreSQL text matching, not AI'],
        ]} />
      </section>
    </div>
  );
};

export default AdminML;
