const paths = {
  search: 'M16 16 21 21M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0',
  source: 'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14',
  cue: 'M3 5h3v3H3zM10 6.5h11M3 11h3v3H3zM10 12.5h11M3 17h3v3H3zM10 18.5h11',
  transcript: 'M3 5h18M3 10h14M3 15h18M3 20h10',
  speech: 'M2 10v4M6 7v10M10 3v18M14 6v12M18 9v6M22 10v4',
  eye: 'M2 12c5-10 15-10 20 0-5 10-15 10-20 0ZM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  clock: 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2',
  close: 'm6 6 12 12M6 18 18 6',
  forward: 'm9 5 7 7-7 7',
  play: 'M6 4v16l13-8z',
  link: 'M14 4h6v6M20 4 10 14M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5',
  spoon: 'M12 12c-2-2-1-5 2-8s6-3 7-2c2 2 1 5-1 8s-6 4-8 2Zm0 0L4 22c-1 1-3-1-2-2Z',
};
export function Icon({ name, size = 18 }: { name: keyof typeof paths; size?: number }) {
  return <svg aria-hidden="true" viewBox="0 0 24 24" width={size} height={size} fill={name === 'play' ? 'currentColor' : 'none'}
    stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
    <path d={paths[name]} />
  </svg>;
}

export function Brand() {
  return <div className="brand">
    <svg aria-hidden="true" width="46" height="42" viewBox="0 0 52 46" fill="none" stroke="currentColor" strokeWidth="2.3" strokeLinecap="round" strokeLinejoin="round">
      <path d="M3 23h46c-1 10-10 17-23 17S4 33 3 23Zm15 17-1 3h18l-1-3M6 28h40" />
      <path d="M18 18c1-4-5-5-1-10m10 10c4-6-7-7-1-16m9 16c-1-5 5-4 2-10" />
    </svg>
    <h1>ANDAAZ</h1>
  </div>;
}
