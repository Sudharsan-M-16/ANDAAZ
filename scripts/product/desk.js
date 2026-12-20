'use strict';
const byId = id => document.getElementById(id);
const show = byId('showCopy');
const fields = byId('copyFields');
show.addEventListener('click', () => {
  fields.hidden = !fields.hidden;
  show.setAttribute('aria-expanded', String(!fields.hidden));
  show.textContent = fields.hidden ? 'Show submission text' : 'Hide submission text';
  byId('copy-note').textContent = '';
});
for (const select of fields.querySelectorAll('button[data-select]')) {
  select.addEventListener('click', () => {
    const field = byId(select.dataset.select);
    field.focus();
    field.select();
    byId('copy-note').textContent = field.labels[0].textContent + ' selected. Use your device’s Copy command.';
  });
}
const video = document.querySelector('video');
const chapters = Array.from(document.querySelectorAll('[data-second]'));
const responses = Array.from(document.querySelectorAll('[data-response]'));
const below = byId('below');
const caption = byId('caption');
const subtitles = video.querySelector('track');
const track = subtitles.track;
let previousMode = null;
function renderCaption() {
  caption.textContent = caption.hidden || video.ended ? '' : track.activeCues?.[0]?.text || '';
}
function closeCaptions() {
  previousMode = null;
  caption.hidden = true;
  below.setAttribute('aria-pressed','false');
  renderCaption();
}
below.addEventListener('click', () => {
  if (caption.hidden) {
    previousMode = track.mode;
    track.mode = 'hidden';
    caption.hidden = false;
    below.setAttribute('aria-pressed','true');
    renderCaption();
  } else {
    const restore = previousMode;
    closeCaptions();
    if (restore !== null) track.mode = restore;
  }
});
// Respect a subsequent CC choice in the browser's native playback controls.
video.textTracks.addEventListener('change', () => {
  if (!caption.hidden && track.mode !== 'hidden') closeCaptions();
});
track.addEventListener('cuechange',renderCaption);
video.addEventListener('seeked',renderCaption);
video.addEventListener('ended',renderCaption);
subtitles.addEventListener('error', () => {
  closeCaptions();
  below.hidden = true;
  byId('seek').textContent = 'Captions unavailable. Open the English captions file.';
});
function offerCaptions() {
  below.hidden = Boolean(video.error || subtitles.readyState === HTMLTrackElement.ERROR);
}
video.addEventListener('loadedmetadata',offerCaptions);
if (video.readyState) offerCaptions();
function unavailable() {
  closeCaptions();
  below.hidden = true;
  for (const button of responses) button.hidden = true;
  video.hidden = true;
  byId('fallback').hidden = false;
  document.querySelector('.chapters').hidden = true;
  byId('seek').textContent = video.canPlayType('video/mp4; codecs="avc1.640028, mp4a.40.2"')
    ? 'Film unavailable. Keep this page in artifacts/product beside the original submission folder.'
    : 'This browser lacks H.264 or AAC support. Try Edge or play artifacts/submission/ANDAAZ.mp4 in a local media player.';
  for (const button of chapters) button.disabled = true;
}
video.addEventListener('error', unavailable);
if (video.error) unavailable();
for (const button of [...chapters, ...responses]) {
  button.addEventListener('click', () => {
    video.pause();
    video.currentTime = Number(button.dataset.second ?? button.dataset.response);
    for (const other of chapters) other.setAttribute('aria-pressed', String(button === other));
    byId('seek').textContent = button.dataset.note;
    if (button.dataset.response) {
      video.focus({preventScroll:true});
      video.scrollIntoView({block:'center'});
    }
  });
}
video.addEventListener('play', () => {
  for (const button of chapters) button.setAttribute('aria-pressed','false');
  byId('seek').textContent = 'Playing the original RC1 film.';
});
video.addEventListener('pause', () => {
  if (!video.seeking && !video.error && !video.ended && !document.querySelector('[data-second][aria-pressed="true"]'))
    byId('seek').textContent = 'Paused.';
});
video.addEventListener('ended', () => { byId('seek').textContent = 'End of the RC1 film.'; });
const which = byId('which');
function showStudy() {
  for (const section of document.querySelectorAll('[data-source]')) {
    section.hidden = section.dataset.source !== which.value;
    if (!section.hidden) byId('announce').textContent = section.dataset.note;
  }
}
which.addEventListener('change', showStudy);
showStudy();
const query = byId('query');
const filter = byId('filter');
const decisions = Array.from(document.querySelectorAll('details'));
function showDecisions() {
  const terms = query.value.toLowerCase().trim().split(/\s+/);
  let count = 0;
  for (const item of decisions) {
    const text = item.textContent.toLowerCase();
    item.hidden = Boolean(filter.value && item.dataset.status !== filter.value) ||
      !terms.every(word => text.includes(word));
    if (!item.hidden) count++;
  }
  for (const group of document.querySelectorAll('.group')) {
    group.hidden = !group.querySelector('details:not([hidden])');
  }
  byId('count').textContent = count ? count+' of '+decisions.length+' decisions. Open a row for the check and result.' :
    'No decisions match. Clear the filters to see all decisions.';
}
filter.addEventListener('change',showDecisions);
query.addEventListener('input',showDecisions);
byId('clear').addEventListener('click', () => {
  query.value = filter.value = '';
  showDecisions();
  query.focus();
});
showDecisions();
