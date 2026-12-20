import { useRef } from 'react';
import { Icon } from './Icons';
import { LibrarySearch } from './Transcript';
import { amountUnknown, clock, folderOf, selectedFrame } from './lesson';
import type { Playback } from './lesson';
import proof from '../../docs/evaluation/strands-proof.json';
import scores from '../../evals/results/summary.json';
import run from '../../evals/results/run.json';

type Collection = { first: Playback; second?: Playback };

function Recording({ playback, cover }: { playback: Playback; cover: number }) {
  const { lesson, video } = playback;
  const { source, moments } = lesson;
  const shot = useRef<HTMLVideoElement>(null);
  const fieldTest = source.role === 'evaluation';
  const count = moments.filter(m => selectedFrame(m)).length;
  return <article>
    <button className="galleryCard"
      onClick={() => { window.location.hash = folderOf(lesson); }}>
      <span className="cover">
        <video muted playsInline aria-hidden="true" tabIndex={-1} ref={shot} preload="auto" src={video}
          onLoadedMetadata={() => { if (shot.current) shot.current.currentTime = cover; }} />
        <span className="time"><Icon name="clock" size={15} />{clock(source.end_ms - source.start_ms)}</span>
      </span>
      <span className="recipeTitle">
        <span className="label">{source.description}</span>
        <span className="dish"><span className="sr">Open </span>{source.dish}</span>
        <span className="go"><Icon name="forward" size={23} /></span>
      </span>
      <span className="facts">
        <span>{moments.length} moments</span>
        <span>{count} with a frame</span>
        <span>{moments.filter(amountUnknown).length} amounts unknown</span>
      </span>
    </button>
    <div className="creditLine"><span>English · <a href={source.original_url} rel="noreferrer" target="_blank">{source.creator}</a>
      {' · '}<a href={source.license.url}>CC BY 3.0</a></span>
      <span>{fieldTest ? 'Field test' : 'Featured lesson'}</span>
    </div>
  </article>;
}

export function Archive({ first, second, issue }: Collection & { issue: string }) {
  return <main className="wrap archive">
    <div className="welcome">
      <div><p className="label origin">The winter table</p>
        <h2>Learn the moment,<br /><em>not just the recipe.</em></h2>
      </div>
      <p>Cooking for a festive gathering? Revisit the exact moment a cook adds, stirs or pours. See what the recording shows and which amounts it leaves unclear.</p>
    </div>
    <section className="books" aria-label="Cooking excerpts">
      <Recording playback={first} cover={1.5} />
      {second ? <Recording playback={second} cover={104.625} /> :
        <p className="optional" role="status">{issue ? 'Second recording unavailable. ' + issue : 'Checking the second recording…'}</p>}
    </section>
    <LibrarySearch first={first} second={second} />
    <footer>
      <p>Adapted teaching excerpts · Automatic transcripts and AI selections can be wrong.</p>
      <a href="#evidence">How the frames were chosen <Icon name="forward" size={15} /></a>
    </footer>
  </main>;
}

function fraction(value: { count: number; total: number } | null) {
  return value?.total ? value.count + '/' + value.total : 'N/A';
}
function numeric(value: number | null) { return value === null ? 'N/A' : value + ' ms'; }

function Trial({ first, reversed }: { first: Playback; reversed: boolean }) {
  const { lesson, image } = first;
  const moment = lesson.moments.find(m => m.cue === 'hydrate');
  const probe = reversed ? proof.reversed : proof.forward;
  const { turn } = probe;
  const order = moment?.candidates.slice() ?? [];
  if (reversed) order.reverse();
  const letter = JSON.parse(probe.response).choice.frame_id;
  if (!moment || order.some((frame,i) => turn.image_sha256[i] !== frame.sha256) ||
      order.find((_,i) => 'ABC'[i] === letter)?.at_ms !== probe.selected_ms) {
    return <p role="alert">This comparison is unavailable for the current images.</p>;
  }
  return <section className="trial">
    <h3>{reversed ? 'Reversed order' : 'Original order'}</h3>
    <div className="proofStrip">
      {order.map((frame,i) => <figure key={frame.frame_id} className={letter === 'ABC'[i] ? 'chosen' : ''}>
        <img src={image(frame)} alt={'Candidate ' + 'ABC'[i] + ' at ' + clock(frame.at_ms,true)} />
        <figcaption>{'ABC'[i]} · {clock(frame.at_ms,true)}</figcaption>
      </figure>)}
    </div>
    <p><b>Selected {letter} · {clock(probe.selected_ms,true)}</b><span>{numeric(turn.elapsed_ms)}</span></p>
    <small>{turn.cycles} SDK turn · {turn.input_tokens.toLocaleString('en-US')} tokens in · {turn.output_tokens} out · {turn.stop}</small>
  </section>;
}

function Comparison() {
  const { text_only: text, nearest, andaaz } = scores;
  const rows = [
    ['Inside target',fraction(text.timing_hits),fraction(nearest.timing_hits),fraction(andaaz.timing_hits)],
    ['Within 2 s',fraction(text.within_2s),fraction(nearest.within_2s),fraction(andaaz.within_2s)],
    ['Median distance¹',numeric(text.median_error_ms),numeric(nearest.median_error_ms),numeric(andaaz.median_error_ms)],
    ['Correct abstentions',fraction(text.correct_abstentions),fraction(nearest.correct_abstentions),fraction(andaaz.correct_abstentions)],
    ['Missing amounts kept unknown',fraction(text.unknown_recovery),fraction(nearest.unknown_recovery),fraction(andaaz.unknown_recovery)],
    ['Unquoted measures',fraction(text.unquoted_measures),fraction(nearest.unquoted_measures),fraction(andaaz.unquoted_measures)],
  ];
  return <section className="benchmark" id="benchmark">
    <p className="label origin">Jollof rice · One held-out recording</p>
    <h2>What did vision add?</h2>
    <p className="note">Provisional AI labels from the original sound and pictures were frozen before inference. No independent human review.</p>
    <div className="resultGrid">
      <div>
        <table>
          <caption className="sr">Held-out comparison on Jollof rice</caption>
          <thead><tr><th scope="col">Measure</th><th scope="col">Text only</th><th scope="col">Nearest</th><th scope="col">ANDAAZ</th></tr></thead>
          <tbody>{rows.map(([name, ...values]) => <tr key={name}><th scope="row">{name}</th>
            {values.map((v,i) => <td key={i}>{v}</td>)}</tr>)}</tbody>
        </table>
        <small>¹ Distance to the target interval across all matched selections, including zero for hits. Text only received no pictures.</small>
      </div>
      <div className="explain">
        <p>We detected <b>{fraction(scores.cue_recall)} instructions</b>. Only {fraction(scores.candidate_recall)} matched cues had any picture inside the target interval.</p>
        <p>The nearest timestamp won on exact hits. Both methods tied with two seconds of slack. The model missed one interval by just 1 ms.</p>
        <p>On the tomato paste cue, the time matched but the AI described grains. Check the source before trusting a description.</p>
      </div>
    </div>
    <details className="runtime">
      <summary>Measured local processing · {(run.stages_ms.comparison_total / 1000).toFixed(3)} s</summary>
      <p>Fresh ASR, {run.calls.length} visual turns and {run.calls.length} text controls using the verified, pre-encoded clip.
        {' '}{run.calls.filter(t => t.control.status !== 'valid').length} text failures. Original encoding and downloads excluded.</p>
      <dl>{Object.entries(run.stages_ms).map(([key,ms]) => <div key={key}><dt>{key.replaceAll('_',' ')}</dt><dd>{ms} ms</dd></div>)}</dl>
      <p>Peak Python memory {run.peak_rss_kib.toLocaleString('en-US')} KiB. Separate Ollama and GPU memory excluded.
        No metered service calls. Hardware and electricity are outside this accounting.</p>
    </details>
  </section>;
}

export function Evidence({ first, second }: Collection) {
  const { provider, moments } = first.lesson;
  const visual = moments.filter(m => m.alignment.kind === 'visual').length;
  const abstentions = moments.filter(m => m.alignment.kind === 'abstain').length;
  const index = moments.findIndex(m => m.cue === 'hydrate');
  return <main className="wrap evidencePage">
    <p className="label origin">Recorded execution · Local inference</p>
    <h2>How the frames were chosen</h2>
    <div className="route">
      <section><span className="label">01 · Speech</span><h3>faster-whisper</h3>
        <p>English words and times, linked to the source. Amounts come from the quoted line.</p></section>
      <section><span className="label">02 · AWS open source</span><h3>Strands Agents {provider.route.split(' ')[1]}</h3>
        <p>Agent.invoke_async sends the quote and three JPEGs through OllamaModel. One turn, no tools.</p></section>
      <section><span className="label">03 · Local model</span><h3>Ollama · Qwen3-VL</h3>
        <p>{provider.model} returns a letter or abstains. ANDAAZ validates the choice and resolves its time.</p></section>
    </div>
    <section className="challenge">
      <p className="label origin">Mugu Bondibai · Two recorded calls</p>
      <h2>Same quote. Reversed pictures.</h2>
      <p className="note">Two fresh calls during capture. This page replays the saved evidence. The model chose the same water pour both times.</p>
      <div className="pair"><Trial first={first} reversed={false} /><Trial first={first} reversed /></div>
      <details className="runtime"><summary>Inspect the execution record</summary>
        <p>Recorded {proof.forward.turn.started.slice(0,10)} · Strands SDK agent · {proof.forward.turn.agent}
          {' · '}{proof.forward.turn.adapter} · {provider.model} · {provider.digest.slice(0,12)}</p>
        {index >= 0 && <blockquote>“{first.lesson.transcript.utterances[moments[index].utterance_index].text}”</blockquote>}
        <div className="responsePair">
          {[proof.forward, proof.reversed].map((probe,i) =>
            <div key={probe.turn.raw_sha256}>
              <b>{i ? 'Reversed' : 'Original'} · saved response</b>
              <pre>{probe.response.trim()}</pre>
              <small>Response SHA-256 · {probe.turn.raw_sha256.slice(0,16)}…</small>
            </div>)}
        </div>
        <p>Prompt {proof.provider.prompt_version} · input {proof.forward.turn.quote_sha256.slice(0,12)} · commit {proof.commit.slice(0,12)}.
          Local check <code>make aws-check</code>. New live probe <code>make vision-check</code>.</p>
        <p>Original recording run · {moments.length} cues · {moments.flatMap(m => m.candidates).length} candidates · {visual} selections · {abstentions} abstention · {moments.length-visual-abstentions} failures.
          The separate order check above covers one cue. Timings are for each SDK invocation.</p>
      </details>
      {index >= 0 && <a className="returnToCue" href={'#lesson/' + (index + 1)}>Replay the water pour <Icon name="forward" size={18}/></a>}
    </section>
    <Comparison />
    <footer><a href="#lesson">Open Mugu Bondibai</a>{second && <a href="#held-out">Open Jollof rice</a>}{second && <a href="#held-out/5">Check the tomato paste cue</a>}<a href="#cookbook">Back to cookbook</a></footer>
  </main>;
}
