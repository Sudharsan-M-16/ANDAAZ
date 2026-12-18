import { useEffect, useRef, useState } from 'react';
import { Brand, Icon } from './Icons';
import { clock, heading, readLesson, selectedFrame, verifyMedia } from './lesson';
import type { Lesson, Line, Moment, Playback } from './lesson';
import './style.css';

function Credits({ lesson }: { lesson: Lesson }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const { source, provider, transcript } = lesson;
  return <>
    <button className="creditsButton" onClick={() => dialog.current?.showModal()}>
      <Icon name="source" /> Source &amp; credits
    </button>
    <dialog ref={dialog} aria-labelledby="credits-title">
      <div className="dialogTitle">
        <h2 id="credits-title">Source &amp; credits</h2>
        <button aria-label="Close credits" onClick={() => dialog.current?.close()}><Icon name="close" size={22} /></button>
      </div>
      <p className="label">Original recording</p>
      <a href={source.original_url} target="_blank" rel="noreferrer">{source.title} <Icon name="link" size={15} /></a>
      <p>By {source.creator} · <a href={source.license.url}>CC BY 3.0</a></p>
      <p>{source.transformations}</p>
      <p><a href={source.commons_url}>Wikimedia Commons</a> · <a href={source.license.evidence_url}>License review</a></p>
      <hr />
      <p className="label">How the lesson was made</p>
      <p>{transcript.provenance.engine} transcribed the English audio. The words and times may contain errors. Quantities are taken from those words, including approximations.</p>
      <p>{provider.model} selected stills and visual descriptions using {provider.route}. A still cannot confirm taste, texture or doneness.</p>
      <p><a href="/lesson/result.json" download>Download evidence JSON</a></p>
    </dialog>
  </>;
}

function CueButton({ moment, line, active, image, onSeek }: {
  moment: Moment; line: Line; active: boolean; image: Playback['image']; onSeek: () => void;
}) {
  const frame = selectedFrame(moment);
  return <button className="cueButton" aria-current={active ? 'true' : undefined} onClick={onSeek}>
    {frame ? <img className="thumbnail" src={image(frame)} alt="" /> :
      <span className="thumbnail speechOnly"><Icon name="speech" size={28} /></span>}
    <span className="cueText">
      <span className="cueTime">{clock(line.start_ms)}{!frame && <span>Speech only</span>}</span>
      <strong>{heading(moment, line.text)}</strong>
    </span>
    <span className="pointer"><Icon name={active ? 'play' : 'forward'} size={active ? 14 : 16} /></span>
  </button>;
}

function Details({ moment, line, image, seek }: {
  moment: Moment; line: Line; image: Playback['image']; seek: (ms: number, play: boolean) => void;
}) {
  const { alignment, amounts } = moment;
  const frame = selectedFrame(moment);
  const measures = amounts.flatMap(a => a.kind === 'stated' ? [a.quote] : []);
  return <section className="details" aria-label="Cue evidence">
    <div className="evidenceHeader">
      <h3 className="label"><Icon name="speech" />Original speech</h3>
      <span className="auto">Auto-transcribed</span>
      <button className="stamp" aria-label={'Play utterance at ' + clock(line.start_ms, true)} onClick={() => seek(line.start_ms, true)}>
        <Icon name="play" size={11} /> Play cue · {clock(line.start_ms)}
      </button>
    </div>
    <blockquote>“{line.text}”</blockquote>
    <div className="measures">
      <Icon name="spoon" size={16} />
      {measures.length ? <span>Spoken {measures.length > 1 ? 'measures' : 'measure'} <b>{measures.join(' · ')}</b></span>
        : <span>Amount unknown <span className="muted">· No measure identified in this line</span></span>}
    </div>
    <div className="observation">
      <div>
        <h3 className="label"><Icon name="eye" />AI observation</h3>
        <p>{alignment.kind === 'visual' ? alignment.observation :
          alignment.kind === 'abstain' ? 'No clear visual match. Listen to the original speech.' : 'Visual analysis unavailable.'}</p>
      </div>
      {frame && <button className="frameLink" onClick={() => seek(frame.at_ms, false)}
        title={'Pause at ' + clock(frame.at_ms, true)} aria-label={'Pause on selected frame at ' + clock(frame.at_ms, true)}>
        <img alt="" src={image(frame)} /><span>View frame <b>{clock(frame.at_ms)}</b></span>
      </button>}
    </div>
  </section>;
}

export function Player({ lesson, video: clip, image }: Playback) {
  const { source, moments } = lesson;
  const lines = lesson.transcript.utterances;
  const video = useRef<HTMLVideoElement>(null);
  const [position, setPosition] = useState(source.start_ms);
  const script = useRef<HTMLDivElement>(null);
  const [tab, setTab] = useState<'cues' | 'transcript'>('cues');
  const [error, setError] = useState('');
  const [started, setStarted] = useState(false);
  const index = moments.reduce((n, m, i) => lines[m.utterance_index].start_ms <= position ? i : n, 0);
  const current = moments[index];

  const spoken = lines.findIndex(line => position >= line.start_ms && position < line.end_ms);
  useEffect(() => {
    const panel = script.current;
    const row = panel?.querySelector<HTMLElement>('[aria-current="true"]');
    if (!panel || !row) return;
    const { top, bottom } = row.getBoundingClientRect();
    const bounds = panel.getBoundingClientRect();
    if (top < bounds.top || bottom > bounds.bottom) {
      panel.scrollTop += top - bounds.top - panel.clientHeight / 3;
    }
  }, [spoken, tab]);

  function seek(ms: number, play: boolean) {
    const node = video.current;
    if (!node) return;
    setStarted(true);
    if (node.getBoundingClientRect().top < 0) node.scrollIntoView({ block: 'start' });
    if (!play) node.pause();
    node.currentTime = (ms - source.start_ms) / 1000;
    setPosition(ms);
    if (play) {
      void node.play().catch((e: unknown) => {
        if (!(e instanceof DOMException && e.name === 'AbortError')) {
          setError('Playback could not start. Use the video controls to try again.');
        }
      });
    }
  }

  function clockChanged() {
    if (video.current) setPosition(source.start_ms + Math.round(video.current.currentTime * 1000));
  }

  return <>
    <header><div className="wrap masthead">
      <Brand /><p>Learn the moment, not just the recipe.</p>
      <Credits lesson={lesson} />
    </div></header>
    <main className="wrap">
      <div className="intro">
        <div>
          <p className="label origin">{source.description}</p>
          <h2>{source.dish}</h2>
        </div>
        <div className="byline">
          <span><Icon name="clock" size={16} />{clock(source.end_ms - source.start_ms)} excerpt</span>
          <span>Video by <a href={source.original_url} target="_blank" rel="noreferrer">{source.creator}</a></span>
          <a href={source.license.url} target="_blank" rel="noreferrer">CC BY 3.0</a>
        </div>
      </div>
      <div className="workspace">
        <div className="watch">
          <div className="screen">
            <video ref={video} controls playsInline preload="auto" aria-label={source.dish + ' cooking excerpt'}
              src={clip} onTimeUpdate={clockChanged} onSeeked={clockChanged}
              onPlay={() => { setStarted(true); setError(''); }}
              onError={() => setError('Video unavailable. Rebuild the local lesson with make replay.')}>
              <track kind="captions" src="/lesson/captions.vtt" label="English (automatic)" srcLang="en" />
            </video>
            {!started && !error && <button className="heroPlay" aria-label="Play recording"
              onClick={() => seek(source.start_ms, true)}><Icon name="play" size={26} /></button>}
          </div>
          {error && <p role="alert">{error}</p>}
          <Details moment={current} line={lines[current.utterance_index]} image={image} seek={seek} />
        </div>
        <aside aria-label="Navigate the recording">
          <div className="switch" role="group" aria-label="Browse by">
            <button aria-pressed={tab === 'cues'} onClick={() => setTab('cues')}>
              <Icon name="cue" />Moments <span>{moments.length}</span>
            </button>
            <button aria-pressed={tab === 'transcript'} onClick={() => setTab('transcript')}>
              <Icon name="transcript" />Transcript
            </button>
          </div>
          {tab === 'cues' ? <ol className="cues" aria-label="Cooking moments">
            {moments.map((moment, i) => {
              const line = lines[moment.utterance_index];
              return <li key={line.start_ms}>
                <CueButton moment={moment} line={line} active={i === index} image={image}
                  onSeek={() => seek(line.start_ms, true)} />
              </li>;
            })}
          </ol> : <div className="transcript" ref={script}>
            <p>Original speech · Automatic transcript</p>
            <ol aria-label="Timed transcript">
              {lines.map((line, i) => <li key={line.start_ms}>
                <button onClick={() => seek(line.start_ms, true)}
                  aria-current={spoken === i ? 'true' : undefined}>
                  <span>{clock(line.start_ms)}</span>{line.text}
                </button>
              </li>)}
            </ol>
          </div>}
        </aside>
      </div>
    </main>
  </>;
}

export function App() {
  const [playback, setPlayback] = useState<Playback>();
  const [message, setMessage] = useState('Opening the local recording…');
  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      try {
        const response = await fetch('/lesson/result.json', { signal: controller.signal, cache: 'no-store' });
        if (response.status === 404 || response.headers.get('Content-Type')?.includes('text/html')) {
          setMessage('Local playback is not configured. Run make source and make replay, then reload.');
          return;
        }
        if (!response.ok) throw new Error('Missing result');
        setPlayback(await verifyMedia(readLesson(await response.json()), controller.signal));
      } catch {
        if (!controller.signal.aborted) setMessage('The lesson could not be verified. Run make replay to rebuild it.');
      }
    }
    void load();
    return () => controller.abort();
  }, []);
  if (playback) return <Player {...playback} />;
  return <main className="wrap empty"><Brand /><p role="status">{message}</p></main>;
}
