import { useEffect, useState, type CSSProperties, type ReactNode } from "react";
import { Stamp } from "../Stamp";
import type { Status } from "../types";

// The stage is 100 units wide and 76 high. One unit is 1em, so everything scales with the screen.
type Spot = [x: number, y: number, scale?: number, turn?: number, opacity?: number];

const at = ([x, y, scale = 1, turn = 0, opacity = 1]: Spot): CSSProperties => ({
  transform: `translate(${x}em, ${y}em) scale(${scale}) rotate(${turn}deg)`,
  opacity,
  visibility: opacity ? "visible" : "hidden",
});
const after = (ms: number) => ({ "--wait": `${ms}ms` }) as CSSProperties;

const returns = [
  { id: "R-118", name: "Asha", packed: 481, hub: 279, fixed: 479, serial: true },
  { id: "R-121", name: "Irfan", packed: 462, hub: 263, fixed: 463, serial: true },
  { id: "R-124", name: "Varun", packed: 482, hub: 281, fixed: 481, serial: false },
];

/** Where each return label sits in each scene. */
const spots: Spot[][] = [
  [[67, 17, 1, 4], [108, 20, 1, 6, 0], [112, 20, 1, 8, 0]],
  [[2, 2, 1, -2], [35, 4, 1, 1], [68, 2, 1, 3]],
  [[5, 0, 0.8, -1], [37, 0, 0.8, 1], [69, 0, 0.8, -1]],
  [[-32, 30, 0.8, -6, 0], [36, 84, 0.8, 0, 0], [106, 30, 0.8, 6, 0]],
  [[2, 26.6, 0.9, -1], [35, 27, 0.9, 1], [68, 26.6, 0.9, -1]],
  [[2, 18, 1, -2], [35.5, 20, 1, 1], [69, 18, 1, 2]],
  [[-34, 18, 1, -8, 0], [35, -40, 1, 0, 0], [108, 18, 1, 8, 0]],
  [[28, 6, 1.5, -3], [36, 90, 1, 0, 0], [108, 18, 1, 8, 0]],
];

/** Counts up or down to a number, like a scale settling. */
function Digits({ to, wait }: { to: number; wait: number }) {
  const [value, setValue] = useState(0);
  useEffect(() => {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return setValue(to);
    let frame = 0;
    const start = performance.now() + wait;
    const tick = (now: number) => {
      const t = Math.min(1, Math.max(0, (now - start) / 900));
      const wobble = Math.sin(t * 18) * 90 * (1 - t);
      setValue(t === 0 ? 0 : Math.round(to * (1 - (1 - t) ** 3) + wobble));
      if (t < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [to, wait]);
  return <>{Math.max(0, value)}</>;
}

function Scale() {
  return (
    <div className="st-scale">
      <svg viewBox="0 0 560 600" aria-hidden="true">
        <g className="st-parcel">
          <rect x="130" y="130" width="300" height="214" fill="#a67c4c" stroke="#000" strokeWidth="8" />
          <rect x="252" y="130" width="56" height="214" fill="#d9b98d" />
          <rect x="130" y="130" width="300" height="214" fill="none" stroke="#000" strokeWidth="8" />
          <rect x="322" y="246" width="92" height="76" fill="#fff" stroke="#000" strokeWidth="5" />
          <path d="M334 262v28M342 262v28M347 262v28M357 262v28M366 262v28M371 262v28M381 262v28M391 262v28M400 262v28M336 306h64" stroke="#000" strokeWidth="5" />
        </g>
        <rect x="50" y="348" width="460" height="30" fill="#000" />
        <path d="M110 378h340l44 198H66z" fill="#fff" stroke="#000" strokeWidth="8" />
        <rect x="140" y="410" width="280" height="128" fill="#000" />
      </svg>
      <p className="st-display"><Digits to={279} wait={650} /> g</p>
      <p className="st-hub">Hub 7</p>
      <p className="st-tag" style={after(300)}>Packed at <strong>481 g</strong></p>
    </div>
  );
}

function Mark({ children, wait }: { children: ReactNode; wait: number }) {
  return <mark style={after(wait)}>{children}</mark>;
}

const drawers = ["Hub 7", "Van 6", "Table 1"];
// Which return sends evidence to which drawer. R-121 was packed at another table.
const slips = [[0, 0], [1, 0], [2, 0], [0, 1], [1, 1], [2, 1], [0, 2], [2, 2]];

export function Stage({ scene, memoryOn }: { scene: number; memoryOn: boolean }) {
  const judged = scene === 5;
  const noteSpot: Spot = [[40, 80, 0.5, 8, 0], [30, 46, 0.62, 3], [30, 96, 0.6, 0, 0], [6, 4, 1, -1], [25, -1, 0.58, 0], [25, -46, 0.5, 0, 0], [25, -46, 0.5, 0, 0], [25, -46, 0.5, 0, 0]][scene] as Spot;

  return (
    <div className="stage" data-scene={scene}>
      {scene === 0 && <Scale />}

      {scene === 1 && (
        <div className="st-calendar" style={at([6, 49])}>
          <p>December</p>
          <div>{[8, 10, 12, 14, 17].map((d, i, all) => (
            <span key={d} className={i === all.length - 1 ? "last" : ""} style={after(500 + i * 420)}>{d}</span>
          ))}</div>
        </div>
      )}

      {scene === 2 && (
        <>
          <div className="st-cabinet">
            <p>Hindsight memory</p>
            <ul>{drawers.map((name) => <li key={name}><span>{name}</span><i /></li>)}</ul>
          </div>
          {slips.map(([from, to], i) => (
            <span key={i} className="st-slip" style={{
              ...after(700 + i * 420), "--x0": `${10 + from * 32}em`, "--x1": `${4 + to * 32.6 + from * 8.6}em`, "--turn": `${(from - 1) * 3}deg`,
            } as CSSProperties}><b>{returns[from].id}</b></span>
          ))}
        </>
      )}

      <svg className="st-threads" viewBox="0 0 100 76" aria-hidden="true">
        {scene === 4 && [24, 57, 90].map((x, i) => (
          <g key={x} style={after(700 + i * 450)}>
            <path d={`M50 17.5C50 22.5 ${x} 17 ${x} 23.6`} pathLength="1" />
            <circle cx={x} cy="24" r="1.15" />
          </g>
        ))}
      </svg>

      {returns.map((r, i) => {
        // Without memory the real model only guesses, and the guess changes. So the story shows what is always true: no proof.
        const status: Status | null = scene === 7 ? (memoryOn ? "genuine" : null) : judged && r.serial ? "genuine" : "suspicious";
        const corrected = judged || (scene === 7 && memoryOn);
        const stampWait = scene === 0 ? 2500 : judged ? 1000 + i * 1100 : 0;
        return (
          <div key={r.id} className={`st-card ${scene === 4 ? "st-pinned" : ""}`}
            style={{ ...at(spots[scene][i]), transitionDelay: scene === 0 ? "0ms" : `${i * 90}ms` }}>
            {scene === 4 && <p className="st-reopen" style={after(1500 + i * 450)}>Reopened</p>}
            <h3>{r.id}</h3>
            <p>{r.name}, packed {r.packed} g</p>
            <p className={`st-weight ${corrected ? "st-corrected" : ""}`} style={after(scene === 7 ? 0 : stampWait - 500)}>
              <span>Hub 7: {r.hub} g</span>{corrected && <b>really about {r.fixed} g</b>}
            </p>
            <p className={judged && !r.serial ? "st-serial st-alarm" : "st-serial"}>{r.serial ? "Serial matches" : "Serial differs"}</p>
            <div className="st-stampbox" key={`${scene === 0 || judged ? scene : "x"}-${status}`} style={after(stampWait)}>
              {judged && <Stamp status="suspicious" old />}
              <Stamp status={status} empty="No proof" fresh={scene === 0 || judged || scene === 7} />
            </div>
          </div>
        );
      })}

      <div className={`st-note ${scene === 3 ? "st-reading" : ""}`} style={at(noteSpot)}>
        <p>“{scene === 3 ? <Mark wait={900}>Hub 7</Mark> : "Hub 7"} weighing scale replaced yesterday evening. The old one was reading{" "}
          {scene === 3 ? <Mark wait={1700}>about 200 g low</Mark> : "about 200 g low"} {scene === 3 ? <Mark wait={2500}>since 3 December</Mark> : "since 3 December"}.”</p>
        <p className="st-by">Maintenance, 17 December</p>
      </div>

      {scene === 3 && (
        <dl className="st-finding">
          {[["Place", "Hub 7"], ["Problem", "200 g low"], ["From", "3 Dec"], ["To", "16 Dec"]].map(([name, value], i) => (
            <div key={name} style={after(3300 + i * 350)}><dt>{name}</dt><dd>{value}</dd></div>
          ))}
        </dl>
      )}

      {scene === 4 && (
        <ul className="st-left-alone">
          {[["R-116", "1 Dec, scale was fine"], ["R-119", "weighed at Hub 3"], ["R-127", "weighed at Hub 9"]].map(([id, why], i) => (
            <li key={id} style={after(2900 + i * 250)}><strong>{id}</strong><span>{why}</span></li>
          ))}
        </ul>
      )}

      {scene === 6 && (
        <div className="st-belief">
          <p className="st-belief-title">What it believes about the Hub 7 scale</p>
          <ol>
            <li style={after(400)}><strong>Right</strong><span>until 2 Dec</span></li>
            <li className="bad" style={after(1300)}><strong>200 g low</strong><span>3 to 16 Dec</span></li>
            <li style={after(2200)}><strong>Right again</strong><span>from 17 Dec</span></li>
          </ol>
          <p className="st-next" style={after(3300)}>The next light parcel is judged by the day it was weighed.</p>
        </div>
      )}
    </div>
  );
}
