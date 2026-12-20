// Closed labels. Never display an untrusted description supplied by the archive.
export const details={
  stream:'A continuous stream of liquid is visible.',
  tool:'A utensil is among the food.',
  pieces:'Several distinct cut pieces are visible.',
  lid:'A hand holds a lid over cookware.',
  dial:'A hand is on a control knob.',
  packet:'A hand holds a packet.',
  sieve:'A strainer sits under running water.',
  powder:'A powdery topping is visible.',
  bubbles:'Bubbles are visible on the liquid surface.',
  unknown:'No distinct detail is established.',
} as const;
export const absence={
  off_camera:'Off camera', occluded:'View obscured', inconclusive:'Picture inconclusive'
} as const;
export const order=['Earlier','Focus','Later'] as const;
export type Observation={
  choice:{
    operation:'OBSERVE';line:number;word:number;subject:string;
    frames:{at_ms:number;detail:keyof typeof details}[];missing:keyof typeof absence|null;
  };
  revision:number;checksum:string;seal:string;
};
