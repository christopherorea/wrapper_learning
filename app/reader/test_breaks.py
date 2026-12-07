"""Pruebas de breaks.js (el recordatorio de descansos del lector).

No hay Node en esta maquina, asi que la logica pura (sin DOM) se ejecuta en
Chrome headless: todos los casos van en UNA sola pagina (un solo arranque del
navegador), cada caso es un fragmento de JS que devuelve un valor JSON, y
cada prueba de pytest compara ese valor con el esperado.

Tiempos de prueba (ms): trabajo 10000, descanso 4000, posponer 3000, hueco
maximo por tick 5000. El tiempo lo manda la prueba (el parametro `now` de
cada llamada), no el reloj real.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chrome_harness  # noqa: E402

BREAKS_JS = Path(__file__).resolve().parent / "breaks.js"

PRELUDE = """
function mk(o) {
  return ReaderBreaks.createBreakTimer(Object.assign(
    {workMs: 10000, breakMs: 4000, snoozeMs: 3000, maxGapMs: 5000}, o || {}));
}
function work(t, from, to, step) {  // ticks cada `step`, devuelve el ultimo evento no nulo
  var ev = null;
  for (var n = from; n <= to; n += step) { var e = t.tick(n); if (e) ev = e; }
  return ev;
}
// El conductor con un entorno falso: el reloj, el aviso, el guardado y el dibujo los registra la prueba.
function drv(o) {
  o = o || {};
  if (typeof ReaderBreaks.createDriver !== 'function') return null;
  var log = {alerts: [], saves: 0, renders: [], speech: 0};
  var clock = {t: 0};
  var env = {
    timer: o.timer || mk(),
    now: function () { return clock.t; },
    isAway: function () { return o.away === undefined ? true : o.away; },
    permission: function () { return o.permission || 'granted'; },
    audioReady: function () { return o.audio === undefined ? true : o.audio; },
    alert: function (plan) { log.alerts.push(plan); if (o.alertThrows) throw new Error('boom'); },
    pauseSpeech: function () { log.speech += 1; },
    save: function () { log.saves += 1; },
    render: function (now) { log.renders.push(now); }
  };
  var d = ReaderBreaks.createDriver(env);
  return {log: log, timer: env.timer, at: function (t) { clock.t = t; return d.step(); }};
}
function steps(s, from, to, step) {  // eventos no nulos de los pasos from..to
  var ev = [];
  for (var n = from; n <= to; n += step) { var e = s.at(n); if (e) ev.push(e); }
  return ev;
}
function plan(event, env) {
  if (typeof ReaderBreaks.alertPlan !== 'function') return 'sin alertPlan';
  return ReaderBreaks.alertPlan(event, env);
}
"""

# nombre -> (js que hace `return` de un valor JSON, valor esperado)
CASES = {
    # ---- acumulacion de tiempo trabajado ----
    "working_accumulates": (
        "var t = mk(); work(t, 0, 2000, 1000);"
        "var v = t.getView(2000); return [v.phase, v.workedMs, v.untilBreakMs];",
        ["working", 2000, 8000]),
    "no_break_before_threshold": (
        "var t = mk(); return [work(t, 0, 9000, 1000), t.getView(9000).phase];",
        [None, "working"]),
    "break_starts_at_threshold": (
        "var t = mk(); var ev = work(t, 0, 10000, 1000); var v = t.getView(10000);"
        "return [ev, v.phase, v.breakLeftMs];",
        ["break_start", "break", 4000]),
    "break_start_emitted_once": (
        "var t = mk(); work(t, 0, 10000, 1000);"
        "return [t.tick(11000), t.tick(12000)];",
        [None, None]),
    # ---- el descanso es controlado: cuenta atras por reloj de pared ----
    "break_countdown_uses_wall_clock": (
        "var t = mk(); work(t, 0, 10000, 1000); return t.getView(12500).breakLeftMs;",
        1500),
    "break_ends_and_resets_work": (
        "var t = mk(); work(t, 0, 10000, 1000); var ev = t.tick(14000); var v = t.getView(14000);"
        "return [ev, v.phase, v.workedMs];",
        ["break_end", "working", 0]),
    "break_ends_on_the_first_tick_after_its_end_time_even_after_a_long_silence": (
        "var t = mk(); work(t, 0, 10000, 1000); return t.tick(14000);",
        "break_end"),
    "break_not_over_one_ms_early": (
        "var t = mk(); work(t, 0, 10000, 1000); return [t.tick(13999), t.getView(13999).phase];",
        [None, "break"]),
    # ---- que cuenta como "tiempo trabajado": todo el tiempo con la pagina abierta, se mire o no ----
    "time_counts_even_when_the_caller_says_the_page_is_hidden": (
        "var t = mk(); t.tick(0, true); t.tick(1000, false); t.tick(2000, false);"
        "return t.getView(2000).workedMs;",
        2000),
    "hidden_gap_is_credited_when_the_page_is_visible_again": (
        "var t = mk(); t.tick(0, true); t.tick(1000, false); t.tick(4000, true);"
        "return t.getView(4000).workedMs;",
        4000),
    "a_page_that_is_always_hidden_still_reaches_the_break": (
        "var t = mk(); return [t.tick(0, false), t.tick(4000, false), t.tick(8000, false), t.tick(12000, false)];",
        [None, None, None, "break_start"]),
    "gap_after_sleep_is_capped": (
        "var t = mk(); t.tick(0); var ev = t.tick(1000000);"
        "return [ev, t.getView(1000000).workedMs];",
        [None, 5000]),
    "backwards_clock_does_not_subtract": (
        "var t = mk(); t.tick(5000); t.tick(6000); t.tick(2000);"
        "return t.getView(2000).workedMs;",
        1000),
    # ---- saltar / posponer / reiniciar ----
    "skip_ends_break": (
        "var t = mk(); work(t, 0, 10000, 1000); var ev = t.skip(11000); var v = t.getView(11000);"
        "return [ev, v.phase, v.workedMs];",
        ["break_end", "working", 0]),
    "skip_while_working_is_noop": (
        "var t = mk(); work(t, 0, 3000, 1000); return [t.skip(3000), t.getView(3000).workedMs];",
        [None, 3000]),
    "snooze_returns_to_work_with_margin": (
        "var t = mk(); work(t, 0, 10000, 1000); var ev = t.snooze(11000); var v = t.getView(11000);"
        "return [ev, v.phase, v.workedMs, v.untilBreakMs];",
        ["break_end", "working", 7000, 3000]),
    "snooze_then_break_comes_back": (
        "var t = mk(); work(t, 0, 10000, 1000); t.snooze(11000);"
        "return [t.tick(12000), t.tick(13000), t.tick(14000)];",
        [None, None, "break_start"]),
    "snooze_while_working_is_noop": (
        "var t = mk(); work(t, 0, 3000, 1000); return [t.snooze(3000), t.getView(3000).workedMs];",
        [None, 3000]),
    "snooze_longer_than_work_clamps_to_zero": (
        "var t = mk({snoozeMs: 99999}); work(t, 0, 10000, 1000); t.snooze(11000);"
        "return t.getView(11000).workedMs;",
        0),
    "reset_clears_worked": (
        "var t = mk(); work(t, 0, 6000, 1000); t.reset(6000); var v = t.getView(6000);"
        "return [v.phase, v.workedMs];",
        ["working", 0]),
    "reset_during_break_returns_to_work": (
        "var t = mk(); work(t, 0, 10000, 1000); t.reset(11000); return t.getView(11000).phase;",
        "working"),
    # ---- apagado / configuracion ----
    "disabled_never_counts_or_fires": (
        "var t = mk({enabled: false}); var ev = work(t, 0, 20000, 1000); var v = t.getView(20000);"
        "return [ev, v.phase, v.workedMs];",
        [None, "off", 0]),
    "disable_during_break_ends_it": (
        "var t = mk(); work(t, 0, 10000, 1000); t.setEnabled(false, 11000);"
        "return t.getView(11000).phase;",
        "off"),
    "reenable_resumes_working": (
        "var t = mk({enabled: false}); t.setEnabled(true, 0); t.tick(0); t.tick(1000);"
        "var v = t.getView(1000); return [v.phase, v.workedMs];",
        ["working", 1000]),
    "shorter_work_config_triggers_break_next_tick": (
        "var t = mk(); work(t, 0, 6000, 1000); t.setConfig({workMs: 5000});"
        "return t.tick(7000);",
        "break_start"),
    # ---- persistencia entre recargas (F5) ----
    "persist_working_roundtrip": (
        "var a = mk(); work(a, 0, 4000, 1000); var b = mk(); b.restore(a.serialize(), 5000);"
        "var v = b.getView(5000); return [v.phase, v.workedMs];",
        ["working", 4000]),
    "persist_break_still_running_after_reload": (
        "var a = mk(); work(a, 0, 10000, 1000); var b = mk(); b.restore(a.serialize(), 12000);"
        "var v = b.getView(12000); return [v.phase, v.breakLeftMs];",
        ["break", 2000]),
    "persist_break_expired_while_closed": (
        "var a = mk(); work(a, 0, 10000, 1000); var b = mk(); b.restore(a.serialize(), 999999);"
        "var v = b.getView(999999); return [v.phase, v.workedMs];",
        ["working", 0]),
    "restore_garbage_gives_fresh_state": (
        "var out = []; [null, undefined, 'x', 42, {}, {phase: 'break', breakEndsAt: 'x'},"
        " {phase: 'working', workedMs: -5}, {phase: 'working', workedMs: 'a'},"
        " {phase: 'break', breakEndsAt: null}, {phase: 'zzz', workedMs: 3}].forEach(function (g) {"
        "  var t = mk(); t.restore(g, 1000); var v = t.getView(1000); out.push([v.phase, v.workedMs]); });"
        "return out;",
        [["working", 0]] * 10),
    "restore_workedms_over_threshold_breaks_on_next_tick": (
        "var t = mk(); t.restore({phase: 'working', workedMs: 50000}, 1000);"
        "return t.tick(1000);",
        "break_start"),
    "restore_break_with_absurd_future_end_is_clamped_to_break_length": (
        "var t = mk(); t.restore({phase: 'break', breakEndsAt: 99999999999}, 1000);"
        "return t.getView(1000).breakLeftMs;",
        4000),
    # ---- configuracion del usuario (campos del popover) ----
    "sanitize_defaults": (
        "return ReaderBreaks.sanitizeConfig({});",
        {"enabled": True, "workMin": 25, "breakMin": 5}),
    "sanitize_garbage_uses_defaults": (
        "return [ReaderBreaks.sanitizeConfig(null), ReaderBreaks.sanitizeConfig('x'),"
        " ReaderBreaks.sanitizeConfig({workMin: 'abc', breakMin: NaN, enabled: 'si'})];",
        [{"enabled": True, "workMin": 25, "breakMin": 5}] * 3),
    "sanitize_clamps": (
        "return [ReaderBreaks.sanitizeConfig({workMin: 0, breakMin: -3}),"
        " ReaderBreaks.sanitizeConfig({workMin: 1000, breakMin: 90})];",
        [{"enabled": True, "workMin": 1, "breakMin": 1},
         {"enabled": True, "workMin": 240, "breakMin": 60}]),
    "sanitize_rounds_and_accepts_numeric_strings": (
        "return ReaderBreaks.sanitizeConfig({workMin: '45', breakMin: 7.6, enabled: false});",
        {"enabled": False, "workMin": 45, "breakMin": 8}),
    # ---- avisos cuando no estas mirando la pagina ----
    "alert_plan_when_away_with_permission_notifies_and_chimes": (
        "var p = plan('break_start', {away: true, permission: 'granted', audio: true}); "
        "return p === 'sin alertPlan' ? p : [p && p.notify && p.notify.title, p && p.notify && typeof p.notify.body, p && p.chime];",
        ["Hora de descansar", "string", True]),
    "alert_plan_for_the_end_of_the_break": (
        "var p = plan('break_end', {away: true, permission: 'granted', audio: true}); "
        "return p === 'sin alertPlan' ? p : [p && p.notify && p.notify.title, p && p.chime];",
        ["Descanso terminado", True]),
    "alert_plan_without_notification_permission_only_chimes": (
        "var p = plan('break_start', {away: true, permission: 'default', audio: true}); "
        "var q = plan('break_start', {away: true, permission: 'unsupported', audio: true}); "
        "return p === 'sin alertPlan' ? p : [p && p.notify, p && p.chime, q && q.notify, q && q.chime];",
        [None, True, None, True]),
    "alert_plan_with_permission_but_no_audio_only_notifies": (
        "var p = plan('break_start', {away: true, permission: 'granted', audio: false}); "
        "return p === 'sin alertPlan' ? p : [p && p.notify && p.notify.title, p && p.chime];",
        ["Hora de descansar", False]),
    "alert_plan_with_no_channel_is_nothing": (
        "return plan('break_start', {away: true, permission: 'denied', audio: false});",
        None),
    "alert_plan_is_nothing_when_the_page_is_in_front": (
        "var a = plan('break_start', {away: false, permission: 'granted', audio: true}); "
        "var b = plan('break_end', {away: false, permission: 'granted', audio: true}); return [a, b];",
        [None, None]),
    "alert_plan_ignores_unknown_events": (
        "var env = {away: true, permission: 'granted', audio: true}; "
        "return [null, undefined, 'tick', 'toString', '__proto__', 42].map(function (e) { return plan(e, env); });",
        [None] * 6),
    "alert_plan_survives_garbage_env_and_needs_away_to_be_exactly_true": (
        "return [null, undefined, 'x', 7, {}, {away: 'si', permission: 'granted', audio: true}]"
        ".map(function (e) { return plan('break_start', e); });",
        [None] * 6),
    # ---- el conductor: lo que hace cada paso del reloj (la pagina solo le da un entorno) ----
    "driver_counts_while_away_and_starts_the_break_on_time": (
        "var s = drv({away: true}); if (!s) return 'sin createDriver'; "
        "var ev = steps(s, 0, 10000, 1000); var v = s.timer.getView(10000); return [ev, v.phase, v.breakLeftMs];",
        [["break_start"], "break", 4000]),
    "driver_alerts_when_the_user_is_away_at_the_start_and_the_end_of_the_break": (
        "var s = drv({away: true, permission: 'granted', audio: true}); if (!s) return 'sin createDriver'; "
        "var ev = steps(s, 0, 14000, 1000); "
        "return [ev, s.log.alerts.map(function (a) { return [a.notify && a.notify.title, a.chime]; })];",
        [["break_start", "break_end"], [["Hora de descansar", True], ["Descanso terminado", True]]]),
    "driver_does_not_alert_when_the_page_is_in_front_but_still_saves_and_draws": (
        "var s = drv({away: false}); if (!s) return 'sin createDriver'; "
        "var ev = steps(s, 0, 14000, 1000); return [ev, s.log.alerts.length, s.log.saves, s.log.renders.length];",
        [["break_start", "break_end"], 0, 15, 15]),
    "driver_keeps_saving_and_drawing_when_the_alert_fails": (
        "var s = drv({alertThrows: true}); if (!s) return 'sin createDriver'; "
        "var ev = steps(s, 0, 10000, 1000); return [ev, s.log.alerts.length, s.log.saves, s.log.renders.length];",
        [["break_start"], 1, 11, 11]),
    "driver_pauses_the_voice_only_when_the_break_starts": (
        "var s = drv(); if (!s) return 'sin createDriver'; steps(s, 0, 14000, 1000); return s.log.speech;",
        1),
    "driver_with_the_reminder_off_never_counts_or_alerts": (
        "var s = drv({timer: mk({enabled: false})}); if (!s) return 'sin createDriver'; "
        "var ev = steps(s, 0, 20000, 1000); return [ev, s.log.alerts.length, s.timer.getView(20000).phase];",
        [[], 0, "off"]),
    "driver_without_notification_permission_alerts_with_the_chime_only": (
        "var s = drv({permission: 'default', audio: true}); if (!s) return 'sin createDriver'; steps(s, 0, 10000, 1000); "
        "return s.log.alerts.map(function (a) { return [a.notify, a.chime]; });",
        [[None, True]]),
    "driver_without_any_alert_channel_stays_silent": (
        "var s = drv({permission: 'denied', audio: false}); if (!s) return 'sin createDriver'; "
        "var ev = steps(s, 0, 10000, 1000); return [ev, s.log.alerts.length];",
        [["break_start"], 0]),
    # ---- reloj ----
    "format_clock": (
        "return [0, 1, 1500, 59001, 65000, 600000, 3600000, -50, NaN, undefined]"
        ".map(ReaderBreaks.formatClock);",
        ["0:00", "0:01", "0:02", "1:00", "1:05", "10:00", "60:00", "0:00", "0:00", "0:00"]),
}

@pytest.fixture(scope="module")
def results():
    return chrome_harness.run_cases([BREAKS_JS], PRELUDE, {name: js for name, (js, _) in CASES.items()})


@pytest.mark.parametrize("name", list(CASES))
def test_breaks_case(results, name):
    got = results[name]
    assert got["ok"], "el JS lanzo: %s" % got.get("error")
    assert got["value"] == CASES[name][1]
