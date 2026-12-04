export type TrackEvent = {
  calculator_used: { direction: "long" | "short"; hasTarget: boolean; hasTicker: boolean };
  calculator_cta_clicked: { ticker: string | null; signedIn: boolean };
};

/** A stub until an analytics vendor is chosen: nothing leaves the browser. */
export function track<Name extends keyof TrackEvent>(name: Name, props: TrackEvent[Name]): void {
  console.debug("[track]", name, props);
}
