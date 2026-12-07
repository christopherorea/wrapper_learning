/* Dashboard de dominio del lector: dibuja lo que calcula mastery.js a partir de
   /api/knowhow (cobertura de tus notas contra lo que ensenan los PDF y sus ligas)
   y de tu estado local (autoevaluacion, lecturas, practicas, respuestas). No
   muestra lo que el repo hace hoy. Solo DOM: la logica esta en mastery.js.

   El lector (index.html) le pasa un "host" con lo que necesita:
     container, scroller   elementos donde dibuja y que hace scroll
     fetchJson(url)        GET -> promesa del JSON
     postJson(url, body)   POST -> promesa del JSON
     storage {get(key), set(key, value)}   localStorage con try/catch
     openNote(rel, snip)   abre una nota del lector (y salta al fragmento)
     runMermaid(el)        dibuja un diagrama mermaid dentro de container
*/
(function (root) {
  "use strict";

  var VM = root.ReaderMastery;
  var TABS = [
    { id: "siguiente", label: "Siguiente paso" },
    { id: "no_entiendo", label: "No lo entiendo" },
    { id: "por_revisar", label: "Por revisar" },
    { id: "por_hacer", label: "Por hacer" },
    { id: "mapa", label: "Mapa completo" },
    { id: "ruta", label: "Ruta" },
    { id: "contradicciones", label: "Contradicciones" },
    { id: "lecturas", label: "Lecturas" }
  ];
  var ACTION_LABEL = { corregir: "Corregir", leer: "Leer", escribir: "Escribir", explicar: "Explicar",
                       autoevaluar: "Autoevaluar", practicar: "Practicar" };
  var ACTION_ICON = { corregir: "🛠", leer: "📖", escribir: "✍", explicar: "🗣",
                      autoevaluar: "🎚", practicar: "🧪", repasar: "✔" };
  var SELF_LABEL = { 1: "No lo entiendo", 2: "A medias", 3: "Lo entiendo" };
  var STATUS_ORDER = ["dominado", "en_progreso", "no_entiendo", "sin_ver"];
  var SIGUIENTE_LIMIT = 5;

  function esc(s) {
    return String(s === undefined || s === null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
      .replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function dots(n) { var out = ""; for (var i = 0; i < 3; i++) out += i < n ? "●" : "○"; return out; }

  function create(host) {
    var state = {
      visible: false, payload: null, error: null, loading: false,
      tab: "siguiente", domain: "", statusFilter: "", open: {}, drafts: {}, checks: {}, checking: {},
      local: VM.emptyLocal(), analysis: null, backup: ""
    };
    var storeKey = host.storeKey || "reader-mastery";

    // ---------- estado local (navegador) ----------
    function loadLocal() {
      var raw = null;
      try { raw = JSON.parse(host.storage.get(storeKey)); } catch (e) { raw = null; }
      state.local = VM.sanitizeLocal(raw, state.payload);
    }
    function saveLocal() {
      try { host.storage.set(storeKey, JSON.stringify(state.local)); } catch (e) { /* sin storage: no persiste */ }
    }

    // ---------- carga ----------
    function load() {
      state.loading = true;
      if (!state.payload) render();
      return host.fetchJson("/api/knowhow").then(function (payload) {
        state.payload = payload; state.error = null;
        loadLocal();
      }).catch(function (err) {
        state.error = "No se pudo leer /api/knowhow: " + err.message;
      }).then(function () {
        state.loading = false;
        render();
      });
    }

    // ---------- piezas de HTML ----------
    function statusText(st) { return VM.STATUS_TEXT[st] || st; }

    function stackBar(by, total) {
      if (!total) return '<div class="dsh-stack"></div>';
      var segs = STATUS_ORDER.map(function (st) {
        return by[st] ? '<i class="dsh-seg st-' + st + '" style="width:' + (100 * by[st] / total).toFixed(1) +
          '%" title="' + by[st] + " " + statusText(st) + '"></i>' : "";
      }).join("");
      return '<div class="dsh-stack">' + segs + "</div>";
    }

    function statusLegend(by) {
      return STATUS_ORDER.map(function (st) {
        return '<span class="dsh-leg"><i class="dsh-dot st-' + st + '"></i>' + by[st] + " " + statusText(st) + "</span>";
      }).join("");
    }

    function domainTitle(id) {
      var d = (state.payload.domains || []).filter(function (x) { return x.id === id; })[0];
      return d ? d.title : id;
    }

    function sourceLabel(src) {
      var meta = (state.payload.meta && state.payload.meta.sources) || [];
      var known = meta.filter(function (m) { return m.id === src.source; })[0];
      var base = known ? known.title : src.source;
      var where = src.where || (src.path ? src.path + (src.lines ? ":" + src.lines : "") : "");
      return esc(base) + (where ? " · " + esc(where) : "");
    }

    function evidenceLink(e) {
      var label = esc(e.file + ":" + e.line);
      return '<a href="#" data-act="open-note" data-rel="' + esc(e.file) + '" data-snip="' + esc(e.snippet) +
        '">' + label + "</a>";
    }

    function factHtml(f) {
      var html = '<li class="dsh-fact ' + (f.covered ? "ok" : "miss") + '">' +
        '<span class="dsh-mark">' + (f.covered ? "✓ En tus notas" : "✗ Falta") + "</span> " +
        '<span class="dsh-ftext">' + esc(f.text) + "</span>" +
        (f.taught_in ? ' <span class="dsh-ftaught">Lo enseña: ' + esc(f.taught_in) + "</span>" : "");
      if (f.covered && f.evidence && f.evidence.length) {
        html += '<div class="dsh-fev">Lo dices en ' + evidenceLink(f.evidence[0]) + ": “" + esc(f.evidence[0].snippet) + "”</div>";
      }
      (f.conflicts || []).forEach(function (c) {
        html += '<div class="dsh-fconf">⚠ Posible contradicción con lo que enseñan los PDF en ' + evidenceLink(c) + ": " + esc(c.note) + "</div>";
      });
      return html + "</li>";
    }

    function answerHtml(c) {
      var saved = state.local.answers[c.id];
      var draft = state.drafts[c.id] !== undefined ? state.drafts[c.id] : (saved ? saved.text : "");
      var res = state.checks[c.id];
      var out = '<div class="dsh-answer"><label for="dsh-ans-' + esc(c.id) + '"><b>Explícalo con tus palabras</b> ' +
        '<span class="dsh-muted">(se compara con los hechos de arriba; no se guarda en el servidor)</span></label>' +
        '<textarea id="dsh-ans-' + esc(c.id) + '" data-draft="' + esc(c.id) + '" rows="4" ' +
        'placeholder="Como se lo explicarias a alguien que no estuvo...">' + esc(draft) + "</textarea>" +
        '<button type="button" class="dsh-btn" data-act="check" data-cid="' + esc(c.id) + '"' +
        (state.checking[c.id] ? " disabled" : "") + ">" + (state.checking[c.id] ? "Evaluando..." : "Evaluar mi explicación") + "</button>";
      if (res && res.error) {
        out += '<div class="dsh-fconf">' + esc(res.error) + "</div>";
      } else if (res) {
        var done = res.facts.filter(function (f) { return f.covered; }).length;
        out += '<div class="dsh-checkres"><b>Tu explicación cubre ' + res.score + "%</b> (" + done + " de " + res.facts.length + " hechos)<ul>" +
          res.facts.map(function (rf) {
            var fact = c.facts.filter(function (x) { return x.id === rf.id; })[0];
            return "<li>" + (rf.covered ? "✓ Dicho: " : "✗ No aparece: ") + esc(fact ? fact.text : rf.id) + "</li>";
          }).join("") + "</ul></div>";
      } else if (saved) {
        out += '<div class="dsh-muted">Última evaluación guardada: ' + saved.score + "%" + (saved.at ? " (" + esc(saved.at) + ")" : "") + "</div>";
      }
      return out + "</div>";
    }

    function detailHtml(it) {
      var c = it.concept, d = it.d;
      var html = '<div class="dsh-detail"><p class="dsh-summary">' + esc(c.summary) + "</p>";
      html += '<div class="dsh-why">' + d.reasons.map(function (r) { return esc(r); }).join(" ") + "</div>";
      html += '<h4>Qué deberías poder decir</h4><ul class="dsh-facts">' + c.facts.map(factHtml).join("") + "</ul>";
      if ((c.questions || []).length) {
        html += "<h4>Preguntas de checkpoint</h4><ul>" + c.questions.map(function (q) {
          return "<li>" + (q.bloom ? '<span class="dsh-chip">' + esc(q.bloom) + "</span> " : "") + esc(q.q) + "</li>";
        }).join("") + "</ul>";
      }
      if ((c.practice || []).length) {
        html += "<h4>Para practicar</h4><ul class=\"dsh-checks\">" + c.practice.map(function (p) {
          var on = !!state.local.practice[p.id];
          return '<li><label><input type="checkbox" data-act="practice" data-pid="' + esc(p.id) + '"' + (on ? " checked" : "") + "> " +
            esc(p.text) + "</label></li>";
        }).join("") + "</ul>";
      }
      if ((c.sources || []).length) {
        html += "<h4>Fuentes</h4><ul>" + c.sources.map(function (s) { return "<li>" + sourceLabel(s) + "</li>"; }).join("") + "</ul>";
      }
      return html + answerHtml(c) + "</div>";
    }

    function cardHtml(it, opts) {
      opts = opts || {};
      var c = it.concept, d = it.d, open = !!state.open[c.id];
      var covered = c.facts.filter(function (f) { return f.covered; }).length;
      var html = '<article class="dsh-card st-' + d.status + '" data-cid="' + esc(c.id) + '">' +
        '<header class="dsh-chead" data-act="expand" data-cid="' + esc(c.id) + '" tabindex="0" role="button" aria-expanded="' + open + '">' +
        '<i class="dsh-dot st-' + d.status + '"></i><div class="dsh-ctitle"><strong>' + esc(c.title) + "</strong>" +
        '<span class="dsh-chip">' + esc(domainTitle(c.domain)) + '</span><span class="dsh-chip">' + esc(c.bloom) + "</span>" +
        '<span class="dsh-chip" title="Peso del concepto">' + dots(c.weight) + "</span></div>" +
        '<span class="dsh-cstatus">' + statusText(d.status) + "</span></header>" +
        '<div class="dsh-meter"><div class="dsh-bar"><i style="width:' + d.coverage + '%"></i></div><span>' + d.coverage +
        "% en tus notas · " + covered + "/" + c.facts.length + " hechos</span></div>";
      if (opts.blockedBy && opts.blockedBy.length) {
        html += '<div class="dsh-blocked">Antes: ' + opts.blockedBy.map(function (id) {
          var b = state.analysis.byId[id];
          return '<a href="#" data-act="goto" data-cid="' + esc(id) + '">' + esc(b ? b.concept.title : id) + "</a>";
        }).join(", ") + "</div>";
      }
      html += '<div class="dsh-next"><span class="dsh-ico">' + (ACTION_ICON[d.next.type] || "") + "</span> " +
        (ACTION_LABEL[d.next.type] ? "<b>" + ACTION_LABEL[d.next.type] + ":</b> " : "") + esc(d.next.text) + "</div>";
      html += '<div class="dsh-self" role="group" aria-label="Tu nivel en ' + esc(c.title) + '">' + [1, 2, 3].map(function (v) {
        return '<button type="button" class="dsh-selfbtn" data-act="self" data-cid="' + esc(c.id) + '" data-v="' + v + '" aria-pressed="' +
          (d.self === v) + '">' + SELF_LABEL[v] + "</button>";
      }).join("") + "</div>";
      return html + (open ? detailHtml(it) : "") + "</article>";
    }

    function visibleItems(ids) {
      var a = state.analysis;
      return ids.map(function (id) { return a.byId[id]; }).filter(function (it) {
        return it && (!state.domain || it.concept.domain === state.domain) &&
          (!state.statusFilter || it.d.status === state.statusFilter);
      });
    }

    function cardsFor(ids, emptyText) {
      var items = visibleItems(ids);
      if (!items.length) return '<p class="dsh-empty">' + esc(emptyText) + "</p>";
      return items.map(function (it) { return cardHtml(it); }).join("");
    }

    // ---------- pestanas ----------
    function tabSiguiente() {
      var a = state.analysis;
      var list = a.siguiente.filter(function (s) {
        var it = a.byId[s.id];
        return !state.domain || it.concept.domain === state.domain;
      });
      if (!list.length) return '<p class="dsh-empty">No queda nada pendiente en este filtro.</p>';
      var html = '<p class="dsh-muted">Se ordena por peso del concepto, luego nivel de Bloom (recordar antes que crear) y menor cobertura. ' +
        "Lo que depende de algo que aún no ves o no entiendes queda al final, con el prerrequisito señalado.</p>";
      html += list.slice(0, SIGUIENTE_LIMIT).map(function (s) { return cardHtml(a.byId[s.id], { blockedBy: s.blockedBy }); }).join("");
      if (list.length > SIGUIENTE_LIMIT) html += '<p class="dsh-muted">y ' + (list.length - SIGUIENTE_LIMIT) + " más en “Mapa completo”.</p>";
      return html;
    }

    function tabPorHacer() {
      var a = state.analysis;
      var acts = a.acciones.filter(function (x) { return !state.domain || a.byId[x.conceptId].concept.domain === state.domain; });
      if (!acts.length) return '<p class="dsh-empty">Nada por hacer en este filtro.</p>';
      var html = "";
      ["corregir", "leer", "escribir", "explicar", "autoevaluar", "practicar"].forEach(function (type) {
        var group = acts.filter(function (x) { return x.type === type; });
        if (!group.length) return;
        html += "<h3>" + ACTION_ICON[type] + " " + ACTION_LABEL[type] + " (" + group.length + ")</h3><ul class=\"dsh-actions\">";
        group.forEach(function (x) {
          var link = '<a href="#" data-act="goto" data-cid="' + esc(x.conceptId) + '">' + esc(x.title) + "</a>";
          if (x.practiceId) {
            html += '<li><label><input type="checkbox" data-act="practice" data-pid="' + esc(x.practiceId) + '"' +
              (state.local.practice[x.practiceId] ? " checked" : "") + "> " + esc(x.text) + "</label> — " + link + "</li>";
          } else {
            html += "<li>" + esc(x.text) + " — " + link + "</li>";
          }
        });
        html += "</ul>";
      });
      return html;
    }

    function tabLecturas() {
      var reads = state.payload.reading_list || [];
      if (!reads.length) return '<p class="dsh-empty">El know-how no trae lecturas.</p>';
      var done = reads.filter(function (r) { return state.local.reading[r.id]; }).length;
      var html = '<p class="dsh-muted">Marca lo que ya leíste de verdad. ' + done + " de " + reads.length + " leídas.</p><ul class=\"dsh-checks dsh-reads\">";
      reads.forEach(function (r) {
        var covers = (r.covers || []).map(function (id) {
          var it = state.analysis.byId[id];
          return it ? '<a href="#" data-act="goto" data-cid="' + esc(id) + '">' + esc(it.concept.title) + "</a>" : "";
        }).filter(Boolean).join(", ");
        html += '<li><label><input type="checkbox" data-act="reading" data-rid="' + esc(r.id) + '"' + (state.local.reading[r.id] ? " checked" : "") +
          "> <b>" + esc(r.title) + "</b></label>" + (r.path ? ' <code>' + esc(r.path) + "</code>" : "") +
          (r.minutes ? ' <span class="dsh-muted">~' + esc(r.minutes) + " min</span>" : "") +
          (r.why ? '<div class="dsh-muted">' + esc(r.why) + "</div>" : "") +
          (covers ? '<div class="dsh-muted">Cubre: ' + covers + "</div>" : "") + "</li>";
      });
      return html + "</ul>";
    }

    // Documentos que enseñan los PDF (o que ellos enlazan) y dicen cosas distintas sobre lo mismo. No tienen
    // dominio, asi que el filtro por dominio no los toca. Una entrada sin sus dos lados no se dibuja.
    function docConflicts() {
      var list = state.payload.meta && state.payload.meta.doc_conflicts;
      return (Array.isArray(list) ? list : []).filter(function (c) {
        return c && typeof c === "object" && c.a && typeof c.a === "object" && c.b && typeof c.b === "object";
      });
    }

    function tabContradicciones() {
      var conflicts = docConflicts();
      var html = '<p class="dsh-muted">Documentos que enseñan los PDF, o que ellos enlazan, y dicen cosas distintas sobre lo mismo. ' +
        "La nota de cada uno dice cuál manda cuando hay una regla.</p>";
      if (!conflicts.length) return html + '<p class="dsh-empty">No hay documentos que se contradigan.</p>';
      conflicts.forEach(function (c) {
        html += '<div class="dsh-diff"><b>' + esc(c.title) + "</b>" +
          '<div><span class="dsh-chip">' + esc(c.a.where) + "</span> " + esc(c.a.says) + "</div>" +
          '<div><span class="dsh-chip">' + esc(c.b.where) + "</span> " + esc(c.b.says) + "</div>" +
          (c.note ? '<div class="dsh-muted">' + esc(c.note) + "</div>" : "") + "</div>";
      });
      return html;
    }

    function tabRuta() {
      var src = VM.buildRoute(filteredPayload(), state.analysis);
      return '<p class="dsh-muted">Cada caja es un concepto; la flecha va del prerrequisito a lo que depende de él. ' +
        "El color siempre trae su texto: verde dominado, amarillo en progreso, rojo no lo entiendo, gris sin ver.</p>" +
        '<div class="mermaid-wrap"><div class="mermaid-toolbar">' +
        '<button type="button" class="mz-out" title="Achicar">−</button>' +
        '<button type="button" class="mz-reset" title="Tamaño original">100%</button>' +
        '<button type="button" class="mz-in" title="Agrandar">+</button></div>' +
        '<div class="mermaid">' + esc(src) + "</div></div>";
    }

    function filteredPayload() {
      var p = state.payload;
      if (!state.domain) return p;
      return Object.assign({}, p, {
        domains: p.domains.filter(function (d) { return d.id === state.domain; }),
        concepts: p.concepts.filter(function (c) { return c.domain === state.domain; })
      });
    }

    function tabBody() {
      var a = state.analysis;
      switch (state.tab) {
        case "siguiente": return tabSiguiente();
        case "no_entiendo": return cardsFor(a.noEntiendo, "Nada marcado como “no lo entiendo” y ninguna nota contradice lo que enseñan los PDF.");
        case "por_revisar": return '<p class="dsh-muted">Lo que aún no evaluaste, lo que dices dominar sin respaldo en tus notas y lo que tiene lecturas pendientes.</p>' +
          cardsFor(a.porRevisar, "Nada por revisar en este filtro.");
        case "por_hacer": return tabPorHacer();
        case "mapa": return statusChips() + cardsFor(state.payload.concepts.map(function (c) { return c.id; }), "No hay conceptos.");
        case "ruta": return tabRuta();
        case "contradicciones": return tabContradicciones();
        case "lecturas": return tabLecturas();
      }
      return "";
    }

    function statusChips() {
      return '<div class="dsh-chips">' + [""].concat(STATUS_ORDER).map(function (st) {
        return '<button type="button" class="dsh-chipbtn" data-act="status" data-st="' + st + '" aria-pressed="' + (state.statusFilter === st) + '">' +
          (st ? statusText(st) : "todos") + "</button>";
      }).join("") + "</div>";
    }

    function tabCount(id) {
      var a = state.analysis, p = state.payload;
      switch (id) {
        case "siguiente": return Math.min(SIGUIENTE_LIMIT, a.siguiente.length);
        case "no_entiendo": return a.noEntiendo.length;
        case "por_revisar": return a.porRevisar.length;
        case "por_hacer": return a.acciones.length;
        case "mapa": return p.concepts.length;
        case "contradicciones": return docConflicts().length;
        case "lecturas": return (p.reading_list || []).filter(function (r) { return !state.local.reading[r.id]; }).length;
        default: return "";
      }
    }

    function headerHtml() {
      var a = state.analysis, p = state.payload, s = a.summary;
      var kpi = function (n, label, hint) {
        return '<div class="dsh-kpi"><b>' + n + '</b><span>' + esc(label) + '</span><small>' + esc(hint) + "</small></div>";
      };
      var html = '<section class="dsh-top"><h2>' + esc((p.meta && p.meta.title) || "Dominio") + "</h2>" +
        '<p class="dsh-muted">Compara tus notas y tasks contra lo que enseñan los PDF y sus ligas. <b>Cobertura no es comprensión:</b> ' +
        "un concepto solo cuenta como dominado si tú lo marcas y tus notas lo respaldan. " +
        esc(p.corpus.files) + " archivos leídos, actualizado " + esc(p.generated_at) + ".</p>" +
        '<div class="dsh-kpis">' +
        kpi(s.coverage + "%", "cobertura en tus notas", "hechos del know-how que ya escribiste") +
        kpi(s.progress + "%", "avance de dominio", "dominado cuenta 1, en progreso 0.5") +
        kpi(s.byStatus.dominado + "/" + s.total, "conceptos dominados", s.byStatus.no_entiendo + " no los entiendes") +
        "</div>";
      html += '<div class="dsh-domains">' + s.byDomain.map(function (d) {
        return '<button type="button" class="dsh-dom" data-act="domain" data-id="' + esc(d.id) + '" aria-pressed="' + (state.domain === d.id) + '">' +
          '<span class="dsh-dtitle">' + esc(d.title) + '</span><span class="dsh-dnum">' + d.progress + "% dominio · " + d.coverage + "% notas</span>" +
          stackBar(d.byStatus, d.total) + '<span class="dsh-legend">' + statusLegend(d.byStatus) + "</span></button>";
      }).join("") + "</div>";
      return html + "</section>";
    }

    function backupHtml() {
      return '<details class="dsh-backup"><summary>Copia de seguridad de tu progreso</summary>' +
        '<p class="dsh-muted">Tu autoevaluación vive solo en este navegador (en el celular y la PC es distinta). Exporta para llevarla de uno a otro.</p>' +
        '<textarea id="dsh-backup" rows="3" data-backup>' + esc(state.backup) + "</textarea>" +
        '<button type="button" class="dsh-btn" data-act="export">Exportar</button> ' +
        '<button type="button" class="dsh-btn" data-act="import">Importar lo pegado</button>' +
        '<button type="button" class="dsh-btn" data-act="reset">Borrar mi progreso</button></details>';
    }

    function emptyHtml() {
      var p = state.payload;
      var html = '<section class="dsh-top"><h2>Dominio de las fuentes de verdad</h2>';
      if (state.loading && !p) return html + "<p>Cargando...</p></section>";
      if (state.error) return html + '<p class="dsh-fconf">' + esc(state.error) + "</p></section>";
      if (p && p.errors && p.errors.length) {
        return html + "<p><b>El know-how tiene errores y no se puede mostrar:</b></p><ul>" +
          p.errors.map(function (e) { return "<li>" + esc(e) + "</li>"; }).join("") +
          "</ul><p class=\"dsh-muted\">Corrige los archivos en <code>app/knowhow/</code>; esta página se actualiza sola.</p></section>";
      }
      return html + "<p>No hay know-how cargado todavía.</p><p class=\"dsh-muted\">Se espera uno o más archivos <code>*.json</code> " +
        "en <code>app/knowhow/</code> (ver el README de esa carpeta).</p></section>";
    }

    // ---------- dibujo ----------
    function render() {
      if (!state.visible) return;
      var p = state.payload;
      var y = host.scroller.scrollTop;
      var ae = document.activeElement;
      var keep = ae && ae.getAttribute && ae.getAttribute("data-draft");
      var caret = keep ? [ae.selectionStart, ae.selectionEnd] : null;
      if (!p || !p.available) {
        host.container.innerHTML = '<div id="dash" class="dsh">' + emptyHtml() + "</div>";
        return;
      }
      state.analysis = VM.analyze(p, state.local);
      var tabs = '<nav class="dsh-tabs" role="tablist">' + TABS.map(function (t) {
        var n = tabCount(t.id);
        return '<button type="button" role="tab" class="dsh-tab" data-act="tab" data-tab="' + t.id + '" aria-selected="' + (state.tab === t.id) + '">' +
          esc(t.label) + (n !== "" ? ' <span class="dsh-count">' + n + "</span>" : "") + "</button>";
      }).join("") + "</nav>";
      var filter = state.domain ? '<p class="dsh-muted">Filtrado por dominio: <b>' + esc(domainTitle(state.domain)) +
        '</b> <button type="button" class="dsh-btn" data-act="domain" data-id="' + esc(state.domain) + '">quitar filtro</button></p>' : "";
      host.container.innerHTML = '<div id="dash" class="dsh">' + headerHtml() + tabs + filter +
        '<section class="dsh-body">' + tabBody() + "</section>" + backupHtml() + "</div>";
      host.scroller.scrollTop = y;
      if (keep) {
        var ta = host.container.querySelector('[data-draft="' + keep.replace(/"/g, "") + '"]');
        if (ta) { ta.focus(); try { ta.setSelectionRange(caret[0], caret[1]); } catch (err) { /* sin seleccion */ } }
      }
      if (state.tab === "ruta" && host.runMermaid) host.runMermaid(host.container.querySelector(".mermaid"));
    }

    // ---------- eventos ----------
    function toggleKey(map, key) { if (map[key]) delete map[key]; else map[key] = true; }

    function gotoConcept(cid) {
      state.tab = "mapa"; state.domain = ""; state.statusFilter = ""; state.open[cid] = true;
      render();
      var el = host.container.querySelector('[data-cid="' + cid.replace(/"/g, "") + '"].dsh-card');
      if (el && el.scrollIntoView) el.scrollIntoView({ block: "start" });
    }

    function runCheck(cid) {
      var text = state.drafts[cid] !== undefined ? state.drafts[cid] : ((state.local.answers[cid] || {}).text || "");
      if (!text.trim()) { state.checks[cid] = { error: "Escribe algo primero." }; render(); return; }
      state.checking[cid] = true; render();
      host.postJson("/api/knowhow/check", { concept_id: cid, text: text }).then(function (res) {
        state.checks[cid] = res;
        state.local.answers[cid] = { text: text, score: res.score, at: new Date().toISOString().slice(0, 16).replace("T", " ") };
        saveLocal();
      }).catch(function (err) {
        state.checks[cid] = { error: "No se pudo evaluar: " + err.message };
      }).then(function () { delete state.checking[cid]; render(); });
    }

    function onClick(e) {
      if (!state.visible || !e.target.closest) return;
      var el = e.target.closest("[data-act]");
      if (!el || !host.container.contains(el)) return;
      var act = el.getAttribute("data-act"), cid = el.getAttribute("data-cid");
      if (el.tagName === "A") e.preventDefault();
      if (act === "tab") { state.tab = el.getAttribute("data-tab"); state.statusFilter = ""; render(); }
      else if (act === "domain") { var id = el.getAttribute("data-id"); state.domain = state.domain === id ? "" : id; render(); }
      else if (act === "status") { state.statusFilter = el.getAttribute("data-st"); render(); }
      else if (act === "expand") { toggleKey(state.open, cid); render(); }
      else if (act === "goto") { gotoConcept(cid); }
      else if (act === "self") {
        var v = parseInt(el.getAttribute("data-v"), 10);
        if (state.local.self[cid] === v) delete state.local.self[cid]; else state.local.self[cid] = v;
        saveLocal(); render();
      }
      else if (act === "check") { runCheck(cid); }
      else if (act === "open-note") { host.openNote(el.getAttribute("data-rel"), el.getAttribute("data-snip")); }
      else if (act === "export") { state.backup = JSON.stringify(state.local); render(); var ta = host.container.querySelector("[data-backup]"); if (ta) ta.select(); }
      else if (act === "import") {
        var box = host.container.querySelector("[data-backup]"), raw = null;
        try { raw = JSON.parse(box.value); } catch (err) { raw = null; }
        if (raw === null) { state.backup = "JSON no valido: " + box.value; render(); return; }
        state.local = VM.sanitizeLocal(raw, state.payload); saveLocal(); state.backup = ""; render();
      }
      else if (act === "reset") {
        if (host.confirm && !host.confirm("Borrar autoevaluacion, lecturas, practicas y respuestas de este navegador?")) return;
        state.local = VM.emptyLocal(); state.checks = {}; state.drafts = {}; saveLocal(); render();
      }
    }

    function onChange(e) {
      if (!state.visible) return;
      var el = e.target;
      var act = el.getAttribute && el.getAttribute("data-act");
      if (act === "practice") { toggleKey(state.local.practice, el.getAttribute("data-pid")); saveLocal(); render(); }
      else if (act === "reading") { toggleKey(state.local.reading, el.getAttribute("data-rid")); saveLocal(); render(); }
    }

    function onInput(e) {
      var cid = e.target.getAttribute && e.target.getAttribute("data-draft");
      if (cid) state.drafts[cid] = e.target.value;
    }

    function onKey(e) {
      if ((e.key === "Enter" || e.key === " ") && e.target.getAttribute && e.target.getAttribute("data-act") === "expand") {
        e.preventDefault(); toggleKey(state.open, e.target.getAttribute("data-cid")); render();
      }
    }

    host.container.addEventListener("click", onClick);
    host.container.addEventListener("change", onChange);
    host.container.addEventListener("input", onInput);
    host.container.addEventListener("keydown", onKey);

    return {
      show: function () { state.visible = true; return load(); },
      hide: function () { state.visible = false; },
      refresh: function () { if (state.visible) return load(); return Promise.resolve(); },
      isVisible: function () { return state.visible; },
      _state: state
    };
  }

  root.ReaderDashboard = { create: create, esc: esc };
})(typeof window !== "undefined" ? window : this);
