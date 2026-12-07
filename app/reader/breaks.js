/* Recordatorio de descansos del lector: logica pura (sin DOM), probada en
   test_breaks.py. index.html la usa y solo agrega la interfaz.

   Dos fases: "working" (acumula tiempo trabajado) y "break" (cuenta atras de
   descanso por reloj de pared). Con enabled=false la fase es "off".

   Tiempo trabajado = todo el tiempo con la pagina abierta, se este mirando o
   no (se trabaja en otra ventana mientras el lector queda en segundo plano).
   Cada tick acredita el intervalo anterior, y un intervalo nunca vale mas de
   maxGapMs (suspension de la PC; los timers de una pestana oculta llegan a
   dispararse una vez por minuto, por eso el tope es de dos).

   Si el descanso empieza o termina mientras no se mira la pagina, alertPlan
   dice con que avisar y createDriver lo aplica en cada paso del reloj.
*/
(function (root) {
  "use strict";

  var DEFAULTS = { enabled: true, workMin: 25, breakMin: 5 };
  var LIMITS = { workMin: [1, 240], breakMin: [1, 60] };
  var MIN = 60000;

  function sanitizeConfig(raw) {
    var src = (raw && typeof raw === "object") ? raw : {};
    var out = { enabled: typeof src.enabled === "boolean" ? src.enabled : DEFAULTS.enabled };
    ["workMin", "breakMin"].forEach(function (k) {
      var n = Math.round(Number(src[k]));
      if (src[k] === null || src[k] === "" || !isFinite(n)) n = DEFAULTS[k];
      out[k] = Math.min(LIMITS[k][1], Math.max(LIMITS[k][0], n));
    });
    return out;
  }

  // Cuenta atras: redondea hacia arriba, asi "0:00" solo se ve al terminar.
  function formatClock(ms) {
    var total = Math.ceil(Number(ms) / 1000);
    if (!isFinite(total) || total < 0) total = 0;
    var m = Math.floor(total / 60), s = total % 60;
    return m + ":" + (s < 10 ? "0" + s : s);
  }

  function createBreakTimer(opts) {
    opts = opts || {};
    var cfg = {
      workMs: opts.workMs || DEFAULTS.workMin * MIN,
      breakMs: opts.breakMs || DEFAULTS.breakMin * MIN,
      snoozeMs: opts.snoozeMs === undefined ? 5 * MIN : opts.snoozeMs,
      maxGapMs: opts.maxGapMs || 2 * MIN
    };
    var enabled = opts.enabled !== false;
    var phase = enabled ? "working" : "off";
    var workedMs = 0;
    var breakEndsAt = 0;
    var lastTickAt = null;

    function startWorking() {
      phase = "working"; workedMs = 0; breakEndsAt = 0; lastTickAt = null;
    }

    function tick(now) {
      if (phase === "off") { lastTickAt = now; return null; }
      if (phase === "break") {
        lastTickAt = now;
        if (now >= breakEndsAt) { startWorking(); lastTickAt = now; return "break_end"; }
        return null;
      }
      if (lastTickAt !== null) {
        var delta = now - lastTickAt;
        if (delta > 0) workedMs += Math.min(delta, cfg.maxGapMs);
      }
      lastTickAt = now;
      if (workedMs >= cfg.workMs) {
        phase = "break"; breakEndsAt = now + cfg.breakMs;
        return "break_start";
      }
      return null;
    }

    function skip(now) {
      if (phase !== "break") return null;
      startWorking(); lastTickAt = now;
      return "break_end";
    }

    function snooze(now) {
      if (phase !== "break") return null;
      startWorking(); lastTickAt = now;
      workedMs = Math.max(0, cfg.workMs - cfg.snoozeMs);
      return "break_end";
    }

    function reset(now) { if (phase === "off") return; startWorking(); lastTickAt = now; }

    function setEnabled(on, now) {
      enabled = !!on;
      if (!enabled) { phase = "off"; breakEndsAt = 0; lastTickAt = now; return; }
      if (phase === "off") { phase = "working"; lastTickAt = now; }
    }

    function setConfig(c) {
      if (c.workMs) cfg.workMs = c.workMs;
      if (c.breakMs) cfg.breakMs = c.breakMs;
      if (c.snoozeMs !== undefined) cfg.snoozeMs = c.snoozeMs;
    }

    function getView(now) {
      return {
        phase: phase,
        workedMs: phase === "working" ? workedMs : 0,
        untilBreakMs: phase === "working" ? Math.max(0, cfg.workMs - workedMs) : 0,
        breakLeftMs: phase === "break" ? Math.max(0, breakEndsAt - now) : 0
      };
    }

    function serialize() {
      return { phase: phase, workedMs: workedMs, breakEndsAt: breakEndsAt };
    }

    // Un valor guardado roto o ajeno nunca debe dejar el timer en un estado
    // raro: cualquier cosa que no se entienda arranca de cero.
    function restore(saved, now) {
      startWorking(); lastTickAt = now;
      if (!enabled || !saved || typeof saved !== "object") { if (!enabled) phase = "off"; return; }
      if (saved.phase === "working" && isFinite(saved.workedMs) && typeof saved.workedMs === "number" && saved.workedMs >= 0) {
        workedMs = saved.workedMs;
      } else if (saved.phase === "break" && typeof saved.breakEndsAt === "number" && isFinite(saved.breakEndsAt) && saved.breakEndsAt > now) {
        phase = "break";
        // un fin de descanso absurdo (reloj movido) no puede alargarlo
        breakEndsAt = Math.min(saved.breakEndsAt, now + cfg.breakMs);
      }
    }

    return {
      tick: tick, skip: skip, snooze: snooze, reset: reset, setEnabled: setEnabled,
      setConfig: setConfig, getView: getView, serialize: serialize, restore: restore
    };
  }

  var ALERTS = {
    break_start: { title: "Hora de descansar", body: "Llevas el tiempo configurado trabajando. Estira las piernas un momento." },
    break_end: { title: "Descanso terminado", body: "Puedes volver al trabajo." }
  };

  // Con que avisar cuando el descanso empieza o termina. Solo si no se esta mirando la pagina: con ella a la
  // vista basta la pantalla de descanso. env: { away: true si la pestana esta oculta o sin foco,
  // permission: "granted" | "default" | "denied" | "unsupported", audio: true si se puede sonar un tono }.
  // Devuelve { notify: {title, body} | null, chime: bool } o null si no hay nada que hacer.
  function alertPlan(event, env) {
    var text = Object.prototype.hasOwnProperty.call(ALERTS, event) ? ALERTS[event] : null;
    var e = (env && typeof env === "object") ? env : {};
    if (!text || e.away !== true) return null;
    var notify = e.permission === "granted" ? { title: text.title, body: text.body } : null;
    var chime = e.audio === true;
    return notify || chime ? { notify: notify, chime: chime } : null;
  }

  // Un paso del reloj: mide el tiempo, pausa la voz si empieza el descanso, avisa si hace falta, guarda y dibuja.
  // La pagina solo pone el entorno (reloj, permisos, guardado, dibujo): no decide si el tiempo cuenta.
  function createDriver(env) {
    function step() {
      var now = env.now();
      var ev = env.timer.tick(now);
      if (ev === "break_start" && env.pauseSpeech) env.pauseSpeech();
      if (ev && env.alert) {
        var plan = alertPlan(ev, { away: env.isAway(), permission: env.permission(), audio: env.audioReady() });
        // un aviso que falla (permiso retirado, sin audio) no puede cortar el guardado ni el dibujo
        if (plan) { try { env.alert(plan); } catch (err) { /* sin aviso: queda el titulo de la pestana */ } }
      }
      if (env.save) env.save();
      if (env.render) env.render(now);
      return ev;
    }
    return { step: step };
  }

  root.ReaderBreaks = {
    createBreakTimer: createBreakTimer, sanitizeConfig: sanitizeConfig, formatClock: formatClock,
    alertPlan: alertPlan, createDriver: createDriver
  };
})(typeof window !== "undefined" ? window : this);
