import { useCallback, useEffect, useState } from "react";
import { recorded } from "../api";
import { scenes } from "./scenes";
import { Stage } from "./Stage";
import "./story.css";

const deskWords = recorded ? "Open the desk" : "Open the live desk";
const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

/** The opening: how it works and why, in eight moving scenes. Arrow keys, buttons and the route all work. */
export function Story({ onDesk }: { onDesk: () => void }) {
  const [scene, setScene] = useState(0);
  const [playing, setPlaying] = useState(() => !still());
  const [memoryOn, setMemoryOn] = useState(false);
  const [round, setRound] = useState(0);  // changes on replay, so the first scene starts over
  const now = scenes[scene];
  const last = scene === scenes.length - 1;

  const go = useCallback((to: number) => {
    setPlaying(false);  // the speaker has taken over
    setScene(Math.min(scenes.length - 1, Math.max(0, to)));
  }, []);

  useEffect(() => {
    if (!playing || !now.ms) return;
    const timer = setTimeout(() => setScene((s) => s + 1), now.ms);
    return () => clearTimeout(timer);
  }, [playing, scene, now.ms, round]);

  // On the last scene the switch flips once by itself, then it belongs to the visitor.
  useEffect(() => {
    if (!last) return setMemoryOn(false);
    const timer = setTimeout(() => setMemoryOn(true), 2600);
    return () => clearTimeout(timer);
  }, [last]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "ArrowRight" || e.key === "PageDown") go(scene + 1);
      else if (e.key === "ArrowLeft" || e.key === "PageUp") go(scene - 1);
      else if (e.key === " " && !(e.target instanceof HTMLButtonElement)) { e.preventDefault(); setPlaying((p) => !p); }
    };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  }, [go, scene]);

  function replay() {
    setScene(0);
    setRound((r) => r + 1);
    setPlaying(!still());
  }

  return (
    <div className="story">
      <header className="top">
        <p className="brand">ReturnWitness</p>
        <p className="line">The returns agent that corrects its own mistakes</p>
        <button className="main" onClick={onDesk}>{deskWords}</button>
      </header>

      <main className="scene">
        <div className="caption" key={scene} aria-live="polite">
          <h1>{now.title}</h1>
          <p className="caption-text">{now.text}</p>
          {now.tool && <p className="tool"><strong>{now.tool}</strong>{now.toolText}</p>}
          {last && (
            <>
              <div className="memory-switch" role="group" aria-label="Memory">
                <button aria-pressed={!memoryOn} onClick={() => setMemoryOn(false)}>Memory off</button>
                <button aria-pressed={memoryOn} onClick={() => setMemoryOn(true)}>Memory on</button>
              </div>
              <div className="caption-actions">
                <button className="main" onClick={onDesk}>{recorded ? "Try the desk" : "Run it yourself"}</button>
                <button onClick={replay}>Play again</button>
              </div>
              <p className="small">This story uses our sample returns. {recorded ? "On the desk, you add the note and watch a recording of the real agent." : "On the live desk, you add the note and watch each step happen."}</p>
            </>
          )}
        </div>
        <div className="stage-frame" role="img" aria-label={now.picture}>
          <Stage key={round} scene={scene} memoryOn={memoryOn} />
        </div>
      </main>

      <nav className="route" aria-label="Story">
        <button onClick={() => go(scene - 1)} disabled={scene === 0}>Back</button>
        {!last && <button onClick={() => setPlaying(!playing)}>{playing ? "Pause" : "Play"}</button>}
        <ol style={{ "--done": scene / (scenes.length - 1) } as React.CSSProperties}>
          {scenes.map((s, i) => (
            <li key={s.stop} className={i < scene ? "passed" : ""}>
              <button aria-current={i === scene ? "step" : undefined} onClick={() => go(i)}><i />{s.stop}</button>
            </li>
          ))}
        </ol>
        <button className="main" onClick={() => (last ? onDesk() : go(scene + 1))}>{last ? deskWords : "Next"}</button>
      </nav>
    </div>
  );
}
