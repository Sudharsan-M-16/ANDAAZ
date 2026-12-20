import { Fragment, useEffect, useMemo, useRef, useState } from 'react';
import { Icon } from './Icons';
import { clock, folderOf } from './lesson';
import { matches } from './lookup';
import type { Line, Playback } from './lesson';
import type { WordMarker } from './lookup';
import { mentions } from './phrases';
import type { Mention } from './phrases';

function Search({ value, change, label }: {value: string; change: (s:string) => void; label: string}) {
  const input = useRef<HTMLInputElement>(null);
  return <div className="find">
    <Icon name="search" />
    <input ref={input} aria-label={label} placeholder={label} type="search" maxLength={120}
      autoComplete="off" spellCheck={false} value={value} onChange={e => change(e.currentTarget.value)} />
    {value && <button aria-label="Clear search" onClick={() => { change(''); input.current?.focus(); }}>
      <Icon name="close" />
    </button>}
  </div>;
}

function Quote({ text, query }: {text: string; query: string}) {
  const term = query.trim();
  // Preserve the original code points even when normalization changes the length.
  const offset = text.toLowerCase().indexOf(term.toLowerCase());
  const end = offset + term.length;
  if (!term || offset < 0 || text.slice(offset, end).toLowerCase() !== term.toLowerCase()) return <>{text}</>;
  return <>{text.slice(0,offset)}<mark>{text.slice(offset,end)}</mark>{text.slice(end)}</>;
}

export function LibrarySearch({ first, second }: { first: Playback; second?: Playback }) {
  const [query, change] = useState('');
  const books = second ? [first, second] : [first];
  const hits = query.trim() ? books.flatMap(({lesson}) =>
    matches(lesson.transcript.utterances, query).map(index => ({ lesson, index }))) : [];
  return <section className="librarySearch" aria-label="Search the cookbook">
    <div>
      <h3>Find a spoken detail</h3>
      <p>Search the automatic transcripts, including lines without a picture.</p>
    </div>
    <Search label="Search all recordings" value={query} change={change} />
    {query.trim() && <div className="found">
      <p role="status">{hits.length ? hits.length + (hits.length === 1 ? ' match' : ' matches') + ' · Open a line to pause there.' :
        'No matching words in the available transcripts. Try a shorter phrase.'}</p>
      <ol>{hits.map(({ lesson, index }) => {
        const line = lesson.transcript.utterances[index];
        const href = '#' + folderOf(lesson) + '/line/' + (index + 1);
        return <li key={href}><a href={href}>
          <b>{lesson.source.dish} · {clock(line.start_ms - lesson.source.start_ms, true)}</b>
          <span><Quote text={line.text} query={query} /></span><Icon name="forward" />
        </a></li>;
      })}</ol>
    </div>}
  </section>;
}

function SourceLine({ text, spans }: { text: string; spans: Mention[] }) {
  // Keep conditional or ranged remarks together in their full context.
  if (spans.some(s => s.context)) return <>{text}</>;
  return <>{spans.map((s, i) => <Fragment key={s.from}>
    {text.slice(i ? spans[i-1].to : 0, s.from)}<mark>{text.slice(s.from,s.to)}</mark>
  </Fragment>)}{text.slice(spans.at(-1)?.to ?? 0)}</>;
}

export function Transcript({ lines, offset, active, markers, guided, toggle, choose, privateLookup }: {
  lines: Line[]; offset: number; active: number; markers: WordMarker[];
  privateLookup?: boolean;
  guided: boolean; toggle: (on:boolean) => void; choose: (row: number, ms: number) => void;
}) {
  const panel = useRef<HTMLDivElement>(null);
  const [query, change] = useState('');
  const [measured, setMeasured] = useState(false);
  const groups = useMemo(() => {
    const index = new Map<number, Mention[]>();
    if (privateLookup) {
      for (const item of mentions(lines.map(line => line.text))) {
        const group = index.get(item.line);
        if (group) group.push(item);
        else index.set(item.line, [item]);
      }
    }
    return index;
  }, [lines, privateLookup]);
  const filtered = measured && groups.size > 0;
  const shown = matches(lines, query).filter(i => !filtered || groups.has(i));
  const words = markers.filter(hit => shown.includes(hit.line));
  useEffect(() => {
    const box = panel.current;
    const row = box?.querySelector<HTMLElement>('[aria-current="true"]');
    if (!box || !row) return;
    const { top, bottom } = row.getBoundingClientRect();
    const bounds = box.getBoundingClientRect();
    if (top < bounds.top || bottom > bounds.bottom) box.scrollTop += top - bounds.top - box.clientHeight / 3;
  }, [active, query, filtered]);
  return <>
    <Search label="Search this transcript" value={query} change={change} />
    {groups.size > 0 && <label className="guided"><input type="checkbox" checked={filtered}
      onChange={e => setMeasured(e.currentTarget.checked)} />Lines with amounts or times ({groups.size})</label>}
    <label className="guided"><input type="checkbox" checked={guided}
      onChange={e => toggle(e.currentTarget.checked)} />Pause after the line I choose</label>
    {words.length > 0 && <details className="markers">
      <summary>{words.length} timed {words.length === 1 ? 'word' : 'words'}</summary>
      <p>Automatic word times. Play from a word to hear its context.</p>
      <div>{words.map(hit => <button key={hit.at_ms} onClick={() => choose(hit.line, hit.at_ms)}>
        {hit.term} <small>{clock(hit.at_ms - offset, true)}</small>
      </button>)}</div>
    </details>}
    <p className="lineCount" aria-live="polite">{filtered ?
      shown.length ? shown.length + ' of ' + lines.length + ' lines · Listen for context. Some mentions are conditional.' :
        'No match. Clear search or uncheck the amounts filter.' :
      query.trim() ?
      shown.length ? shown.length + ' of ' + lines.length + ' lines' : 'No match. Clear search to see all lines.' :
      'Original speech · Automatic transcript'}</p>
    <div className="transcript" ref={panel}>
      <ol aria-label="Timed transcript">
        {shown.map(i => <li key={i}>
          <button onClick={() => choose(i, lines[i].start_ms)} aria-current={active === i ? 'true' : undefined}>
            <span>{clock(lines[i].start_ms - offset)}</span>
            <span className="literal">{filtered && !query.trim()
              ? <SourceLine text={lines[i].text} spans={groups.get(i) ?? []} />
              : <Quote text={lines[i].text} query={query} />}</span>
          </button>
        </li>)}
      </ol>
    </div>
  </>;
}
