import { useCallback, useEffect, useRef, useState } from "react";
import { reduce, type EngineCtx, type EngineEvent, type Intent, type MatchState } from "@trivela/engine";
import { audio } from "@trivela/audio";

/** React hook running the pure engine locally (Mode B, single screen). */
export function useLocalMatch(initial: MatchState, ctx: EngineCtx) {
  const [state, setState] = useState(initial);
  const stateRef = useRef(state);
  stateRef.current = state;
  const [timerStart, setTimerStart] = useState<number>(Date.now());
  /** When the current countdown runs out; a time bonus moves it (and the bar's start) forward. */
  const deadline = useRef(0);
  const [arm, setArm] = useState(0);

  const dispatch = useCallback(
    (intent: Intent) => {
      const prev = stateRef.current;
      const next = reduce(prev, intent, ctx);
      if (next !== prev) {
        stateRef.current = next;
        setState(next);
        playEvents(next.events);
        const bonus = next.events.reduce((n, e) => n + (e.type === "time_bonus" ? e.ms : 0), 0);
        // a right name adds time, a wrong one takes some away (v23): never more than the full countdown, never during the
        // ten seconds of grace
        if (bonus && next.timer && next.timer.id === prev.timer?.id && !next.timer.grace) {
          const now = Date.now();
          const to = Math.max(now, Math.min(deadline.current + bonus, now + next.timer.ms));
          const delta = to - deadline.current;
          deadline.current = to;
          setTimerStart((s) => s + delta);
          setArm((a) => a + 1);
        }
      }
    },
    [ctx],
  );

  // Timers: the engine asks for one, the runtime fires TIMEOUT.
  useEffect(() => {
    const t = state.timer;
    if (!t) return;
    const now = Date.now();
    setTimerStart(now);
    deadline.current = now + t.ms;
    setArm((a) => a + 1);
  }, [state.timer?.id]);
  useEffect(() => {
    const t = stateRef.current.timer;
    if (!t) return;
    const id = window.setTimeout(() => dispatch({ type: "TIMEOUT", timerId: t.id }), Math.max(0, deadline.current - Date.now()));
    return () => window.clearTimeout(id);
  }, [arm, dispatch]);

  // Music intensity: tension in the last game, faster while a timer runs.
  useEffect(() => {
    const last = state.gameIdx === state.order.length - 1;
    audio.setIntensity(last && state.phase === "playing" ? 2 : state.timer ? 1 : 0);
  }, [state.timer?.id, state.phase, state.gameIdx, state.order.length]);

  return { state, dispatch, timerStart };
}

export function playEvents(events: EngineEvent[]): void {
  for (const e of events) {
    switch (e.type) {
      case "correct":
        audio.play(e.points > 0 ? "correct" : "blip");
        break;
      case "wrong":
        audio.play("wrong");
        break;
      case "goal":
        audio.play("goal");
        break;
      case "miss":
        audio.play(Math.random() < 0.5 ? "post" : "boo");
        break;
      case "malus":
        audio.play("sad");
        break;
      case "clue":
        audio.play("clue");
        break;
      case "buzz":
        audio.play("buzz");
        break;
      case "false_start":
        audio.play("wrong");
        break;
      case "timeout":
        audio.play("siren");
        break;
      case "grace":
        audio.play("tick");
        break;
      case "reveal":
        audio.play("reveal");
        break;
      case "game_start":
        audio.play("coin");
        break;
      case "match_over":
        audio.play("fanfare");
        break;
      case "notice":
        audio.play("correct");
        break;
      default:
        break;
    }
  }
}
