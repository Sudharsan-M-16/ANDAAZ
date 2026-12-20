import { useEffect, useRef, useState } from 'react';
import { Brand, Icon } from './Icons';
import { amountUnknown, clock, earlierFrame, folderOf, heading, inspectionPairs, leadIn, MissingLesson, openLesson, selectedFrame } from './lesson';
import type { Frame, Lesson, Line, Moment, PersonalLesson, Playback } from './lesson';
import { Archive, Evidence } from './Archive';
import { Transcript } from './Transcript';
import type { WordMarker } from './lookup';
import type { Decision, OwnerView } from './review';
import './style.css';
import './archive.css';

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
      <p>{transcript.provenance.engine} transcribed the English audio. The words and times may contain errors. The app keeps recognized measures as spoken. Unknowns refer only to the highlighted line.</p>
      <p>{provider.model} selected stills and visual descriptions using {provider.route}. A still cannot confirm taste, texture or doneness.</p>
      <p><a href={'./' + folderOf(lesson) + '/result.json'} download>Download evidence JSON</a></p>
    </dialog>
  </>;
}


export function Header({ lesson, evidence = false }: { lesson?: Lesson; evidence?: boolean }) {
  return <header><div className="wrap masthead">
    <a className="home" href="#cookbook" aria-label="ANDAAZ cookbook"><Brand /></a>
    <nav aria-label="Main">
      <a href="#cookbook" aria-current={!lesson && !evidence ? 'page' : undefined}>
        <Icon name="source" />Cookbook
      </a>
      <a href="#evidence" aria-current={evidence ? 'page' : undefined}>
        <Icon name="eye" />Evidence
      </a>
    </nav>
    {lesson && <Credits lesson={lesson} />}
  </div></header>;
}

function CueButton({ moment, line, active, image, onSeek, offset, decision }: {
  moment: Moment; line: Line; active: boolean; image: Playback['image']; onSeek: () => void; offset: number;
  decision?: Decision;
}) {
  const frame = selectedFrame(moment);
  return <button className="cueButton" aria-current={active ? 'true' : undefined} onClick={onSeek}>
    {frame ? <img className="thumbnail" src={image(frame)} alt="" /> :
      <span className="thumbnail speechOnly"><Icon name="speech" size={28} /></span>}
    <span className="cueText">
      <span className="cueTime">{clock((frame?.at_ms ?? line.start_ms) - offset)}
        {!frame && <span>Speech only</span>}
      </span>
      <strong>{heading(moment, line.text)}</strong>
      {decision && <small className="reviewLabel">{decision.amount ? 'User-confirmed amount' : 'Owner left unknown'}</small>}
    </span>
    <span className="pointer"><Icon name={active ? 'play' : 'forward'} size={active ? 14 : 16} /></span>
  </button>;
}

function Inspection({ moment, offset, image, seek }: {
  moment: Moment; offset: number; image: Playback['image']; seek: (ms: number, play: boolean) => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const selected = selectedFrame(moment);
  const earlier = earlierFrame(moment);
  const pairs = inspectionPairs(moment);
  const [pairIndex, setPair] = useState(() =>
    Math.max(0, pairs.findIndex(([a, b]) => a === earlier && b === selected)));
  const pair = pairs[pairIndex];
  const [paired, setPaired] = useState(false);
  function jump(f: Frame) {
    dialog.current?.close();
    seek(f.at_ms, false);
  }
  const [view, setView] = useState<Frame>(selected ?? moment.candidates[0]);
  const stamp = (f: Frame) => clock(f.at_ms - offset, true);
  return <>
    <button className="compare" onClick={() => {
      document.querySelector('video')?.pause();
      dialog.current?.showModal();
    }}>
      <Icon name="eye" size={17} />Compare {moment.candidates.length} frames<Icon name="forward" size={15} />
    </button>
    <dialog className="inspector" ref={dialog} aria-labelledby="compare-title">
      <div className="dialogTitle"><h2 id="compare-title">Compare frames</h2>
        <button aria-label="Close comparison" onClick={() => dialog.current?.close()}><Icon name="close" /></button>
      </div>
      {pair && <div className="pairMode" role="group" aria-label="Comparison layout">
        <button aria-pressed={!paired} onClick={() => setPaired(false)}>Single frame</button>
        <button aria-pressed={paired} onClick={() => setPaired(true)}>
          {pair[1] === selected ? 'Earlier and selected' : 'Two frames'}
        </button>
      </div>}
      {paired && pair ? <>
        <p>{selected ? 'Model selection ' + selected.frame_id + '.' : 'The model made no selection.'}
          {' '}Choose a picture to pause there. Comparing frames leaves the result unchanged.</p>
        {pairs.length > 1 && <div className="pairChoice" role="group" aria-label="Choose two frames">
          {pairs.map(([a, b], i) => <button key={a.frame_id + b.frame_id} aria-pressed={i === pairIndex}
            onClick={() => setPair(i)}>{a.frame_id} and {b.frame_id}</button>)}
        </div>}
        <div className="pair">
          {pair.map((frame, i) =>
            <button key={frame.frame_id} onClick={() => jump(frame)}>
              <img src={image(frame)} alt="" />
              <span>{frame === selected ? 'Selected' : i ? 'Later' : 'Earlier'} · {stamp(frame)}
                <b>{frame.frame_id} <Icon name="forward" size={16} /></b></span>
            </button>)}
        </div>
      </> : <>
      <p>{selected ? 'The model chose ' + selected.frame_id + '. Compare it with the other two pictures.'
        : 'The model made no selection. Inspect any picture without changing the result.'}</p>
      <figure>
        <img src={image(view)} alt={'Frame ' + view.frame_id + ' from the recording at ' + stamp(view)} />
        <figcaption><b>{view.frame_id} · {stamp(view)}</b>
          {selected === view ? 'Model selection' : 'Candidate'}
        </figcaption>
      </figure>
      <div className="strip" role="group" aria-label="Candidate frames">
        {moment.candidates.map(f => <button key={f.frame_id} aria-pressed={view === f} onClick={() => setView(f)}
          aria-label={'Inspect ' + f.frame_id + ' · ' + stamp(f) + (selected === f ? ', model selection' : '')}>
          <img src={image(f)} alt="" /><span>{f.frame_id} · {stamp(f)}</span>
        </button>)}
      </div>
      <button className="jump" onClick={() => jump(view)}>
        Show {view.frame_id} in the video <Icon name="forward" />
      </button>
      </>}
    </dialog>
  </>;
}

function Details({ moment, line, image, seek, offset, evaluation, decision }: {
  moment: Moment; line: Line; image: Playback['image']; seek: (ms: number, play: boolean) => void;
  offset: number; evaluation: boolean; decision?: Decision;
}) {
  const { alignment, amounts } = moment;
  const frame = selectedFrame(moment);
  const measures = amounts.flatMap(a => a.kind === 'stated' ? [a.quote] : []);
  const unknown = amountUnknown(moment);
  return <section className="details" aria-label="Cue evidence">
    <div className="evidenceHeader">
      <h3 className="label"><Icon name="speech" />Original speech</h3>
      <span className="auto">Auto-transcribed</span>
      <button className="stamp" aria-label={'Play cue · ' + clock(line.start_ms - offset) + ' · Play utterance at ' + clock(line.start_ms - offset, true)}
        onClick={() => seek(line.start_ms, true)}>
        <Icon name="play" size={11} /> Play cue · {clock(line.start_ms - offset)}
      </button>
    </div>
    <blockquote>“{line.text}”</blockquote>
    <div className="measures">
      {!!measures.length && <span><Icon name="spoon" size={16} /> Spoken {measures.length > 1 ? 'measures' : 'measure'} <b>{measures.join(' · ')}</b></span>}
      {unknown && <span className="unknown"><Icon name="spoon" size={16} /> Amount unknown{decision && ' in the transcript'}</span>}
      {unknown && !decision && !measures.length && <span className="muted">No single ingredient amount identified here</span>}
    </div>
    {decision && <section className="ownerDecision" aria-label="Private owner decision">
      <h3 className="label">{decision.amount ? 'User-confirmed' : 'Owner left amount unknown'}</h3>
      {decision.amount && <p>{decision.amount.ingredient} · <strong>{decision.amount.value} {decision.amount.unit}</strong></p>}
      <small>Private review · revision {decision.revision} · record {decision.checksum.slice(0,12)}</small>
    </section>}
    <div className={'observation' + (evaluation ? ' caution' : '')}>
      <div>
        <h3 className="label"><Icon name="eye" />{!frame ? 'No frame selected' :
          evaluation ? 'Check the picture' : 'AI observation · check the frame'}</h3>
        {evaluation && alignment.kind === 'visual' ?
          <details><summary>Unverified AI description</summary>
            <p>“{alignment.observation}”</p><small>Descriptions can be wrong. Use the original video.</small>
          </details>
          : <p>{alignment.kind === 'visual' ? alignment.observation :
            alignment.kind === 'abstain' ? 'No clear visual match. Listen to the original speech.' : 'Visual analysis unavailable.'}</p>}
      </div>
      {frame && <button className="frameLink" onClick={() => seek(frame.at_ms, false)}
        title={'Pause at ' + clock(frame.at_ms - offset, true)}
        aria-label={'View frame ' + clock(frame.at_ms - offset, true) + ' · Pause on selected frame at ' + clock(frame.at_ms - offset, true)}>
        <img alt="" src={image(frame)} /><span>View frame <b>{clock(frame.at_ms - offset, true)}</b></span>
      </button>}
    </div>
    <Inspection moment={moment} offset={offset} image={image} seek={seek} />
  </section>;
}

function isPrivate(lesson: Lesson | PersonalLesson): lesson is PersonalLesson {
  return lesson.source.role === 'private';
}

export function Player({ lesson, video: clip, captions, image, initialCue, initialLine, markers = [], review }:
  Playback<Lesson | PersonalLesson> & {initialCue?:number; initialLine?:number; markers?:WordMarker[]; review?: OwnerView}) {
  const { source, moments } = lesson;
  const owner = isPrivate(lesson) ? review : undefined;
  const decisionAt = (i: number) => owner?.decisions.find(d => d.cue === i+1);
  const offset = source.start_ms;
  const lines = lesson.transcript.utterances;
  const video = useRef<HTMLVideoElement>(null);
  const [position, setPosition] = useState(offset);
  const opened = useRef(false);
  const [tab, setTab] = useState<'cues' | 'transcript'>(moments.length && !initialLine ? 'cues' : 'transcript');
  const [guided, setGuided] = useState(false);
  const [stop, setStop] = useState<number>();
  const [error, setError] = useState('');
  const [started, setStarted] = useState(false);
  const [pinned, setPinned] = useState<number>();
  const [announcement, announce] = useState('');
  const [unknownOnly, filterUnknown] = useState(false);
  const spoken = lines.findIndex(line => position >= line.start_ms && position < line.end_ms);
  const cueFor = (row: number) => moments.findIndex(m => m.utterance_index === row);
  const index = pinned ?? (started ? cueFor(spoken) : 0);
  const current = moments[index];
  const requested = useRef<number | undefined>(undefined);
  const evaluation = source.role === 'evaluation';
  const length = source.end_ms - offset;

  useEffect(() => {
    const node = video.current;
    if (!node || stop === undefined) return;
    let frame = 0;
    function checkEnd() {
      if (!node || stop === undefined || node.seeking || node.paused) return;
      if (offset + node.currentTime * 1000 >= stop) {
        node.pause();
        // Stay inside the chosen half-open interval so the next quote cannot replace it.
        requested.current = stop - 1;
        node.currentTime = (stop - 1 - offset) / 1000;
        setPosition(stop - 1);
        setStop(undefined);
        announce('Paused at the end of the selected line.');
      } else {
        cancelAnimationFrame(frame);
        frame = requestAnimationFrame(checkEnd);
      }
    }
    const events = ['playing', 'seeked', 'timeupdate'];
    events.forEach(name => node.addEventListener(name, checkEnd));
    checkEnd();
    return () => {
      cancelAnimationFrame(frame);
      events.forEach(name => node.removeEventListener(name, checkEnd));
    };
  }, [offset, stop]);

  function seek(ms: number, play: boolean, pin = index, until?: number) {
    const node = video.current;
    if (!node) return;
    setStop(until);
    setStarted(true);
    setPinned(pin < 0 ? undefined : pin);
    requested.current = ms;
    const { top, bottom } = node.getBoundingClientRect();
    if (top < 0 || bottom > window.innerHeight) node.scrollIntoView({ block: 'start' });
    if (!play) node.pause();
    node.currentTime = (ms - offset) / 1000;
    setPosition(ms);
    announce((play ? 'Playing ' : 'Paused ') + 'at ' + clock(ms - offset, true) + '. ' +
      (pin >= 0 && moments[pin] ? 'Moment ' + (pin + 1) + ' evidence shown.' :
        lines.some(line => ms >= line.start_ms && ms < line.end_ms) ? 'Original speech.' : ''));
    if (play) {
      void node.play().catch((e: unknown) => {
        if (!(e instanceof DOMException && e.name === 'AbortError')) {
          setError('Playback could not start. Use the video controls to try again.');
        }
      });
    }
  }

  function jump(i: number) {
    const moment = moments[i];
    seek(leadIn(moment, lines[moment.utterance_index], offset), false, i);
  }

  function clockChanged() {
    const node = video.current;
    if (!node) return;
    const now = offset + Math.round(node.currentTime * 1000);
    setPosition(now);
    if (pinned !== undefined && current) {
      const line = lines[current.utterance_index];
      if (now < Math.min(line.start_ms, leadIn(current, line, offset)) - 10 || now >= line.end_ms) setPinned(undefined);
    }
  }
  return <>
    {isPrivate(lesson) ? <header><div className="wrap masthead personal"><Brand /><b>Private lesson</b></div></header>
      : <Header lesson={lesson} />}
    <main className="wrap">
      <div className="intro">
        <div>
          <p className="label origin">{source.description}{evaluation && ' · Field test'}</p>
          <h2>{source.dish}</h2>
        </div>
        <div className="byline">
          <span><Icon name="clock" size={16} />{clock(length)} excerpt</span>
          {isPrivate(lesson) ? <span>Local use only</span> : <>
            <span>Video by <a href={lesson.source.original_url} target="_blank" rel="noreferrer">{lesson.source.creator}</a></span>
            <a href={lesson.source.license.url} target="_blank" rel="noreferrer">CC BY 3.0</a>
          </>}
        </div>
      </div>
      <div className="workspace">
        <div className="watch">
          <div className="screen">
            <video ref={video} controls playsInline preload="auto" aria-label={source.dish + ' cooking excerpt'}
              onLoadedMetadata={() => {
                if (!opened.current && initialCue && moments[initialCue-1]) jump(initialCue-1);
                if (!opened.current && initialLine && lines[initialLine-1]) {
                  const row = initialLine - 1;
                  seek(lines[row].start_ms, false, cueFor(row));
                }
                opened.current=true;
              }}
              src={clip} onTimeUpdate={clockChanged}
              onSeeking={event => {
                const target = offset + Math.round(event.currentTarget.currentTime * 1000);
                if (requested.current === undefined || Math.abs(target - requested.current) > 10) {
                  setStarted(true);
                  setPinned(undefined);
                  setStop(undefined);
                  announce('');
                }
              }}
              onSeeked={() => { requested.current = undefined; clockChanged(); }}
              onPlay={() => { setStarted(true); setError(''); }}
              onError={() => setError(isPrivate(lesson) ? 'Recording unavailable. Rebuild with make local-viewer.'
                : 'Video unavailable. Rebuild the local lessons with make archive.')}>
              <track kind="captions" src={captions ?? (isPrivate(lesson) ? undefined : './' + folderOf(lesson) + '/captions.vtt')} label="English (automatic)" srcLang="en" />
            </video>
            {!started && !error && <button className="heroPlay" aria-label="Play recording"
              onClick={() => seek(offset, true, cueFor(spoken))}><Icon name="play" size={26} /></button>}
          </div>
          {error && <p role="alert">{error}</p>}
          <span aria-live="polite" className="sr">{announcement}</span>
          <div className="timeline" role="group" aria-label="Moment timeline">
            {moments.map((m, i) => {
              const ms = (selectedFrame(m)?.at_ms ?? lines[m.utterance_index].start_ms) - offset;
              return <button key={i} className="tick" title={clock(ms, true)}
                aria-label={'Moment ' + (i + 1) + ' at ' + clock(ms, true)} aria-current={index === i ? 'true' : undefined}
                onClick={() => { setTab('cues'); filterUnknown(false); jump(i); }}>{i+1}</button>;
            })}
          </div>
          {current ? <>
            {current.utterance_index !== spoken && <p className="preview">
              Cue preview · speech begins at {clock(lines[current.utterance_index].start_ms - offset, true)}
            </p>}
            <Details key={index} moment={current} line={lines[current.utterance_index]} image={image}
              seek={seek} offset={offset} evaluation={evaluation || isPrivate(lesson)} decision={decisionAt(index)} />
          </> : started && spoken >= 0 ?
            <section className="details" aria-label="Speech only">
              <div className="evidenceHeader">
                <h3 className="label"><Icon name="speech" />Original speech</h3>
                <span className="auto">Auto-transcribed</span>
                <button className="stamp" onClick={() => seek(lines[spoken].start_ms, true, -1)}>
                  <Icon name="play" size={11} /> Replay · {clock(lines[spoken].start_ms - offset)}
                </button>
              </div>
              <blockquote>“{lines[spoken].text}”</blockquote>
              <p className="preview">No visual cue for this line. Check the original recording.</p>
            </section> :
            <p className="preview">{moments.length ? 'Between transcript lines. Choose a moment or keep watching.' :
              'No visual cues found. Read the timed transcript.'}</p>}
        </div>
        <aside aria-label="Navigate the recording">
          <div className="switch" role="group" aria-label="Browse by">
            <button disabled={!moments.length} aria-pressed={tab === 'cues'} onClick={() => setTab('cues')}>
              <Icon name="cue" />Moments <span>{moments.length}</span>
            </button>
            <button aria-pressed={tab === 'transcript'} onClick={() => setTab('transcript')}>
              <Icon name="transcript" />Transcript
            </button>
          </div>
          {tab === 'cues' ? <>
            <div className="toolbar">
              <span>Pause before a cue</span>
              <button aria-pressed={unknownOnly} onClick={() => filterUnknown(!unknownOnly)}>
                {unknownOnly ? 'Show all' : (owner ? 'Unknown in speech · ' : 'Unknown amounts · ') + moments.filter(amountUnknown).length}
              </button>
            </div>
            <ol className="cues" aria-label="Cooking moments">
              {moments.map((moment, i) => {
                if (unknownOnly && !amountUnknown(moment)) return null;
                const line = lines[moment.utterance_index];
                return <li key={line.start_ms}>
                  <CueButton moment={moment} line={line} active={i === index} image={image}
                    offset={offset} onSeek={() => jump(i)} decision={decisionAt(i)} />
                </li>;
              })}
            </ol>
            {evaluation && <p className="fieldNote">Some instructions have no card. Browse the full transcript or <a href="#evidence">see the comparison</a>.</p>}
          </> : <Transcript lines={lines} offset={offset} active={spoken} markers={markers} privateLookup={isPrivate(lesson)}
            guided={guided} toggle={on => { setGuided(on); if (!on) setStop(undefined); }}
            choose={(row, ms) => seek(ms, true, cueFor(row), guided ? lines[row].end_ms : undefined)} />}
        </aside>
      </div>
      {isPrivate(lesson) && <section className="privateNote">
        <h3>Source and processing</h3>
        {owner && <p>Private review copy · revision {owner.revision}. Later decisions require a new copy.</p>}
        <p>{lesson.source.credit}</p>
        <p>Timed English transcript by {lesson.transcript.provenance.engine}. {moments.length > 0 &&
          <>Visual selections by {lesson.provider.model} through {lesson.provider.route}. </>}
          Check automatic labels against the recording. Pictures cannot confirm quantities or doneness.</p>
      </section>}
    </main>
  </>;
}

function readPage() { return window.location.hash.slice(1); }

export function App() {
  const [playback, setPlayback] = useState<Playback>();
  const [second, setSecond] = useState<Playback>();
  const [message, setMessage] = useState('Opening the local recording…');
  const [issue, setIssue] = useState('');
  const [page, setPage] = useState(typeof window === 'undefined' ? '' : readPage);
  useEffect(() => {
    const controller = new AbortController();
    function go() {
      setPage(readPage());
      window.scrollTo(0,0);
    }
    window.addEventListener('hashchange', go);
    const error = (e: unknown) => e instanceof MissingLesson ?
      'Local playback is not configured. Run make sources and make archive, then reload.' :
      'The lesson could not be verified. Run make archive to rebuild it.';
    async function load() {
      try { setPlayback(await openLesson('lesson', controller.signal)); }
      catch (e) { if (!controller.signal.aborted) setMessage(error(e)); return; }
      try { setSecond(await openLesson('held-out', controller.signal)); }
      catch (e) { if (!controller.signal.aborted) setIssue(error(e)); }
    }
    void load();
    return () => { controller.abort(); window.removeEventListener('hashchange', go); };
  }, []);
  if (!playback) return <main className="wrap empty"><Brand /><p role="status">{message}</p>
    {!message.startsWith('Opening') && <a href="./">Retry after setup</a>}</main>;
  const match = /^(lesson|held-out)(?:\/([1-9])|\/line\/([1-9]\d{0,2}))?$/.exec(page);
  if (match) {
    const current=match[1]==='lesson'?playback:second;
    if (current) {
      if (Number(match[2]) > current.lesson.moments.length ||
          Number(match[3]) > current.lesson.transcript.utterances.length) {
        return <><Header /><main className="wrap empty"><p role="alert">That moment is unavailable.</p>
          <a href={'#' + match[1]}>Open the whole recording</a></main></>;
      }
      return <Player key={page} {...current} initialCue={Number(match[2])} initialLine={Number(match[3])} />;
    }
    if (!issue) return <main className="wrap empty"><Brand /><p role="status">Verifying the second recording…</p></main>;
  }
  if (page === 'evidence') return <><Header evidence /><Evidence first={playback} second={second} /></>;
  return <><Header /><Archive first={playback} second={second} issue={issue} /></>;
}
