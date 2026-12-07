/* Dashboard de dominio: logica pura (sin DOM), probada en test_mastery.py.

   Junta dos senales sobre cada concepto del know-how:
   - lo que midio el scorer en tus notas (concept.score = cobertura 0 a 100,
     concept.conflict_hits = lugares donde una nota contradice lo que ensenan
     los PDF), y
   - lo que tu declaras en este navegador (autoevaluacion 1 a 3, lecturas y
     practicas hechas).
   Ninguna basta sola: cobertura no es comprension, y decir "lo domino" sin
   notas que lo respalden no cuenta. Lo que el repo hace hoy (repo_today y
   work_notes del payload) no entra aqui: el tablero no lo usa.

   Estados:  sin_ver       sin notas y sin evaluar
             no_entiendo   marcaste 1, o una nota contradice lo que ensenan los PDF
             en_progreso   a medias, o hay notas pero no te evaluaste, o dices
                           que lo dominas y las notas no lo respaldan
             dominado      marcaste 3 y las notas cubren al menos CLAIMED %
*/
(function (root) {
  "use strict";

  var STATUS = ["sin_ver", "no_entiendo", "en_progreso", "dominado"];
  var STATUS_TEXT = { sin_ver: "sin ver", no_entiendo: "no entiendo", en_progreso: "en progreso", dominado: "dominado" };
  var BLOOM = ["recordar", "comprender", "aplicar", "analizar", "evaluar", "crear"];
  var CREDIT = { sin_ver: 0, no_entiendo: 0, en_progreso: 0.5, dominado: 1 };
  var ACTION_ORDER = ["corregir", "leer", "escribir", "explicar", "autoevaluar", "practicar"];
  var THRESHOLDS = { covered: 75, claimed: 60 };
  var MAX_ANSWER = 20000;

  function num(v) { return typeof v === "number" && isFinite(v) ? v : 0; }
  function isObj(v) { return !!v && typeof v === "object" && !Array.isArray(v); }

  function emptyLocal() { return { self: {}, practice: {}, reading: {}, answers: {} }; }

  // Lo que viene de localStorage o de un archivo importado: solo pasan ids que
  // existen en el know-how actual, con valores validos.
  function sanitizeLocal(raw, payload) {
    var out = emptyLocal();
    if (!isObj(raw)) return out;
    var cids = Object.create(null), pids = Object.create(null), rids = Object.create(null);
    ((payload && payload.concepts) || []).forEach(function (c) {
      cids[c.id] = true;
      (c.practice || []).forEach(function (p) { pids[p.id] = true; });
    });
    ((payload && payload.reading_list) || []).forEach(function (r) { rids[r.id] = true; });
    if (isObj(raw.self)) {
      Object.keys(raw.self).forEach(function (k) {
        var v = raw.self[k];
        if (cids[k] && (v === 1 || v === 2 || v === 3)) out.self[k] = v;
      });
    }
    if (isObj(raw.practice)) {
      Object.keys(raw.practice).forEach(function (k) { if (pids[k] && raw.practice[k]) out.practice[k] = true; });
    }
    if (isObj(raw.reading)) {
      Object.keys(raw.reading).forEach(function (k) { if (rids[k] && raw.reading[k]) out.reading[k] = true; });
    }
    if (isObj(raw.answers)) {
      Object.keys(raw.answers).forEach(function (k) {
        var a = raw.answers[k];
        if (!cids[k] || !isObj(a) || typeof a.text !== "string") return;
        out.answers[k] = {
          text: a.text.slice(0, MAX_ANSWER),
          score: Math.max(0, Math.min(100, Math.round(num(a.score)))),
          at: typeof a.at === "string" ? a.at.slice(0, 40) : ""
        };
      });
    }
    return out;
  }

  function deriveStatus(concept, ctx) {
    ctx = ctx || {};
    var local = ctx.local || emptyLocal();
    var self = (local.self || {})[concept.id];
    if (self !== 1 && self !== 2 && self !== 3) self = 0;
    var coverage = num(concept.score);
    var conflicts = num(concept.conflict_hits);
    var readDone = local.reading || {}, practiceDone = local.practice || {};
    var unread = (ctx.reading || []).filter(function (r) {
      return (r.covers || []).indexOf(concept.id) >= 0 && !readDone[r.id];
    });
    var pending = (concept.practice || []).filter(function (p) { return !practiceDone[p.id]; });
    var facts = concept.facts || [];
    var missing = facts.filter(function (f) { return !f.covered; }).length;

    var status, overclaim = false, reasons = [];
    if (conflicts > 0) {
      status = "no_entiendo";
      reasons.push("Tus notas contradicen lo que ense\u00F1an los PDF en " + conflicts + " lugar(es).");
    } else if (self === 1) {
      status = "no_entiendo";
      reasons.push("Marcaste que no lo entiendes.");
    } else if (self === 3 && coverage >= THRESHOLDS.claimed) {
      status = "dominado";
      reasons.push("Dices que lo dominas y tus notas cubren " + coverage + "%.");
    } else if (self === 3) {
      status = "en_progreso"; overclaim = true;
      reasons.push("Dices que lo dominas, pero tus notas cubren " + coverage + "%: falta respaldo en las notas.");
    } else if (self === 2) {
      status = "en_progreso";
      reasons.push("Lo entiendes a medias.");
    } else if (coverage > 0) {
      status = "en_progreso";
      reasons.push("Aun no te evaluaste; tus notas cubren " + coverage + "%.");
    } else {
      status = "sin_ver";
      reasons.push(concept.status === "mencionado" ? "Tus notas lo mencionan pero no lo desarrollan." : "Sin notas y sin evaluar.");
    }

    var practice = pending.length ? { type: "practicar", text: pending[0].text }
                                  : { type: "repasar", text: "Sin pendientes." };
    var next;
    if (conflicts > 0) {
      next = { type: "corregir", text: "Tus notas contradicen lo que ense\u00F1an los PDF en " + conflicts + " lugar(es)." };
    } else if (unread.length) {
      next = { type: "leer", text: unread.map(function (r) { return r.title; }).join("; ") };
    } else if (status === "dominado") {
      next = practice;
    } else if (overclaim || (self === 1 && coverage >= THRESHOLDS.covered)) {
      next = { type: "explicar", text: overclaim
        ? "Con tus palabras (checkpoint) o completa la nota: dices que lo dominas y tus notas no lo respaldan."
        : "Con tus palabras (checkpoint): tus notas lo cubren pero marcaste que no lo entiendes." };
    } else if (coverage < THRESHOLDS.covered) {
      next = { type: "escribir", text: facts.length
        ? "Lo que falta en tus notas (" + missing + " de " + facts.length + " hechos)."
        : "Lo que falta en tus notas." };
    } else if (self !== 3) {
      next = { type: "autoevaluar", text: "Marca tu nivel en este concepto." };
    } else {
      next = practice;
    }

    return {
      status: status, self: self, coverage: coverage, overclaim: overclaim, reasons: reasons, next: next,
      unreadReading: unread.map(function (r) { return r.id; }),
      pendingPractice: pending
    };
  }

  function bloomIndex(c) { var i = BLOOM.indexOf(c.bloom); return i < 0 ? BLOOM.length : i; }

  function progressOf(list) {
    var total = 0, earned = 0;
    list.forEach(function (it) {
      var w = it.concept.weight || 1;
      total += w; earned += w * CREDIT[it.d.status];
    });
    return total ? Math.round(100 * earned / total) : 0;
  }

  function countStatuses(list) {
    var counts = { sin_ver: 0, no_entiendo: 0, en_progreso: 0, dominado: 0 };
    list.forEach(function (it) { counts[it.d.status] += 1; });
    return counts;
  }

  function analyze(payload, local) {
    payload = payload || {};
    var concepts = payload.concepts || [];
    var ctx = { local: local || emptyLocal(), reading: payload.reading_list || [] };
    var items = [], byId = {};
    concepts.forEach(function (c, i) {
      var it = { concept: c, d: deriveStatus(c, ctx), index: i };
      items.push(it); byId[c.id] = it;
    });
    function idOf(it) { return it.concept.id; }

    var noEntiendo = items.filter(function (it) { return it.d.status === "no_entiendo"; });
    var porRevisar = items.filter(function (it) {
      return it.d.status !== "no_entiendo" && (it.d.self === 0 || it.d.overclaim || it.d.unreadReading.length > 0);
    });

    var acciones = [];
    items.forEach(function (it) {
      var base = { conceptId: it.concept.id, title: it.concept.title, weight: it.concept.weight || 1, index: it.index };
      var t = it.d.next.type;
      if (t !== "repasar" && t !== "practicar") acciones.push(Object.assign({ type: t, text: it.d.next.text }, base));
      it.d.pendingPractice.forEach(function (p) {
        acciones.push(Object.assign({ type: "practicar", text: p.text, practiceId: p.id }, base));
      });
    });
    acciones.sort(function (a, b) {
      return (ACTION_ORDER.indexOf(a.type) - ACTION_ORDER.indexOf(b.type)) || (b.weight - a.weight) || (a.index - b.index);
    });

    var siguiente = items.filter(function (it) { return it.d.status !== "dominado"; }).map(function (it) {
      var blockedBy = (it.concept.requires || []).filter(function (r) {
        return byId[r] && (byId[r].d.status === "sin_ver" || byId[r].d.status === "no_entiendo");
      });
      return { id: it.concept.id, blockedBy: blockedBy, it: it };
    });
    siguiente.sort(function (a, b) {
      var A = a.it.concept, B = b.it.concept;
      return ((a.blockedBy.length > 0 ? 1 : 0) - (b.blockedBy.length > 0 ? 1 : 0)) ||
        ((B.weight || 1) - (A.weight || 1)) || (bloomIndex(A) - bloomIndex(B)) ||
        (num(A.score) - num(B.score)) || (A.id < B.id ? -1 : A.id > B.id ? 1 : 0);
    });

    var byDomain = (payload.domains || []).map(function (dom) {
      var list = items.filter(function (it) { return it.concept.domain === dom.id; });
      return { id: dom.id, title: dom.title, total: list.length, byStatus: countStatuses(list),
               progress: progressOf(list), coverage: num(dom.score) };
    });

    return {
      items: items, byId: byId,
      noEntiendo: noEntiendo.map(idOf), porRevisar: porRevisar.map(idOf),
      siguiente: siguiente.map(function (s) { return { id: s.id, blockedBy: s.blockedBy }; }),
      acciones: acciones,
      summary: { total: items.length, byStatus: countStatuses(items), progress: progressOf(items),
                 coverage: payload.overall ? num(payload.overall.score) : 0, byDomain: byDomain }
    };
  }

  function clean(text) {
    return String(text).replace(/"/g, "'").replace(/\[/g, "(").replace(/\]/g, ")")
      .replace(/[<>]/g, "").replace(/\s+/g, " ").trim();
  }

  // Ruta de aprendizaje: un nodo por concepto, flechas de prerrequisito a
  // dependiente, color y texto por estado (el color nunca va solo).
  function buildRoute(payload, analysis) {
    var lines = ["flowchart LR"], nodeId = {}, n = 0;
    var concepts = (payload && payload.concepts) || [];
    var perStatus = { sin_ver: [], no_entiendo: [], en_progreso: [], dominado: [] };
    ((payload && payload.domains) || []).forEach(function (dom, di) {
      var inDom = concepts.filter(function (c) { return c.domain === dom.id; });
      if (!inDom.length) return;
      lines.push('  subgraph dom' + di + '["' + clean(dom.title) + '"]');
      inDom.forEach(function (c) {
        n += 1; nodeId[c.id] = "n" + n;
        var st = analysis.byId[c.id].d.status;
        perStatus[st].push("n" + n);
        lines.push('    n' + n + '["' + clean(c.title) + "<br/>(" + STATUS_TEXT[st] + ')"]');
      });
      lines.push("  end");
    });
    concepts.forEach(function (c) {
      (c.requires || []).forEach(function (r) {
        if (nodeId[r] && nodeId[c.id]) lines.push("  " + nodeId[r] + " --> " + nodeId[c.id]);
      });
    });
    if (n) {
      lines.push("  classDef sin_ver fill:#ECEFF1,stroke:#455A64,color:#1B1B1B");
      lines.push("  classDef no_entiendo fill:#FFCDD2,stroke:#C62828,color:#1B1B1B");
      lines.push("  classDef en_progreso fill:#FFF9C4,stroke:#F9A825,color:#1B1B1B");
      lines.push("  classDef dominado fill:#C8E6C9,stroke:#2E7D32,color:#1B1B1B");
      STATUS.forEach(function (st) { if (perStatus[st].length) lines.push("  class " + perStatus[st].join(",") + " " + st); });
    }
    return lines.join("\n");
  }

  root.ReaderMastery = {
    STATUS: STATUS, STATUS_TEXT: STATUS_TEXT, THRESHOLDS: THRESHOLDS,
    emptyLocal: emptyLocal, sanitizeLocal: sanitizeLocal, deriveStatus: deriveStatus,
    analyze: analyze, buildRoute: buildRoute
  };
})(typeof window !== "undefined" ? window : this);
