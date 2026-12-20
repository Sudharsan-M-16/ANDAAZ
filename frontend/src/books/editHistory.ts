import {insist,openLibrary,type Chapter} from './catalog';

function unique(entries: {revision:number;checksum:string}[]){
  insist(new Set(entries.map(row=>row.revision)).size===entries.length);
  insist(new Set(entries.map(row=>row.checksum)).size===entries.length);
}

/** Playback changes share a journal. Amount reviews use an independent one. */
export function verifyEdits(ch: Pick<Chapter,'replays'|'decisions'|'observations'>){
  unique([...ch.replays,...(ch.observations??[])]);
  unique(ch.decisions);
  insist(new Set(ch.decisions.map(row=>row.cue)).size===ch.decisions.length);
}

export async function openReviewedLibrary(root:HTMLElement){
  const library=await openLibrary(root);
  try{
    library.shelf.chapters.forEach(verifyEdits);
    return library;
  }catch(error){
    for(const url of library.urls) URL.revokeObjectURL(url);
    throw error;
  }
}
