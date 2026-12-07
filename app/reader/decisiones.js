/* Decisiones del lector: la seccion que muestra, por task, que decisiones faltan (dibujo y ayudantes).
 *
 * El formato y la pila viven en app/decisiones.py; el servidor entrega el resultado en /api/decisiones
 * y este archivo solo lo dibuja. Tambien trae los ayudantes que usa el renderer de markdown del lector
 * para mostrar las etiquetas de decisiones dentro de una nota (markTags, blockHtml, closeAll).
 *
 * Todo texto que viene de las notas se pone con textContent: nada se interpreta como HTML. Los nombres
 * de etiqueta que se insertan como HTML en blockHtml ya pasaron por la expresion [a-z0-9-]+.
 */
(function (root) {
  "use strict";

  var TAG_OPEN = /^\s*<([a-z0-9][a-z0-9-]*)>\s*$/;
  var TAG_CLOSE = /^\s*<\/([a-z0-9][a-z0-9-]*)>\s*$/;
  var RESERVED = "resuelto";
  var WORDS = { resuelto: "Decidido", listo: "Para decidir ahora", espera: "Espera a sus subtemas" };
  var MARKS = { resuelto: "✔", listo: "▶", espera: "…" };

  // ---------- ayudantes puros ----------
  function tagLine(line) {
    var m = TAG_OPEN.exec(line);
    if (m) return { kind: "open", name: m[1] };
    m = TAG_CLOSE.exec(line);
    if (m) return { kind: "close", name: m[1] };
    return null;
  }

  function titleFromSlug(name) {
    var s = String(name).replace(/-/g, " ");
    return s.charAt(0).toUpperCase() + s.slice(1);
  }

  function statusWord(status) { return WORDS[status] || String(status); }

  function plural(n, one, many) { return n + " " + (n === 1 ? one : many); }

  // Reemplaza cada linea que es una etiqueta por una marca TEMAMARK<n> (el renderer de markdown la
  // reconoce con isMark y la dibuja con blockHtml). Las lineas de un bloque de codigo ya no estan aqui.
  function markTags(text) {
    var tags = [];
    var out = String(text).split("\n").map(function (line) {
      var tag = tagLine(line);
      if (!tag) return line;
      tags.push(tag);
      return "TEMAMARK" + (tags.length - 1);
    });
    return { text: out.join("\n"), tags: tags };
  }

  function isMark(line) { return /^TEMAMARK\d+$/.test(String(line).trim()); }

  function markIndex(line) { return parseInt(String(line).trim().replace(/^TEMAMARK/, ""), 10); }

  // Abre o cierra una caja. stack lleva los nombres abiertos. Un cierre que no corresponde a la caja
  // de arriba devuelve null: el renderer lo deja como texto en vez de esconder el error.
  function blockHtml(tag, stack) {
    if (tag.kind === "open") {
      stack.push(tag.name);
      if (tag.name === RESERVED) return '<div class="tema-res"><p class="tema-res-label">Decidido</p>';
      return '<div class="tema" data-tema="' + tag.name + '"><p class="tema-name">' + titleFromSlug(tag.name) + "</p>";
    }
    if (stack.length && stack[stack.length - 1] === tag.name) { stack.pop(); return "</div>"; }
    return null;
  }

  function closeAll(stack) {
    var html = "";
    while (stack.length) { stack.pop(); html += "</div>"; }
    return html;
  }

  // ---------- la seccion ----------
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }

  function create(host) {
    var state = { visible: false };

    function jump(file, topic) {
      return function () { host.openNote(file, topic); };
    }

    function button(cls, text, handler) {
      var b = el("button", cls, text);
      b.type = "button";
      b.addEventListener("click", handler);
      return b;
    }

    function nodeItem(n, file) {
      var li = el("li", "dec-node dec-st-" + n.status);
      li.setAttribute("data-tema", n.name);
      li.setAttribute("data-status", n.status);
      var head = el("div", "dec-nhead");
      head.appendChild(el("span", "dec-mark", (MARKS[n.status] || "") + " " + statusWord(n.status)));
      head.appendChild(button("dec-jump", n.name, jump(file, n.name)));
      if (n.title) head.appendChild(el("span", "dec-q", n.title));
      if (n.derived) head.appendChild(el("span", "dec-derived", "resumen de sus subtemas"));
      if (n.inconsistent) head.appendChild(el("span", "dec-warn", "resuelto con subtemas abiertos"));
      li.appendChild(head);
      if (n.resolved && n.resolution) li.appendChild(el("div", "dec-res", n.resolution));
      var kids = Array.isArray(n.children) ? n.children : [];
      if (kids.length) {
        var ul = el("ul", "dec-tree");
        kids.forEach(function (child) { ul.appendChild(nodeItem(child, file)); });
        li.appendChild(ul);
      }
      return li;
    }

    function taskCard(t) {
      var errors = Array.isArray(t.errors) ? t.errors : [];
      var done = t.open === 0 && !errors.length;
      var card = el("section", "dec-task" + (done ? " dec-done" : ""));
      card.setAttribute("data-file", t.file);
      var h = el("h3", "dec-title");
      h.appendChild(button("dec-open", t.title || t.file, jump(t.file, null)));
      h.appendChild(el("span", "dec-file", t.file));
      card.appendChild(h);
      var pct = t.total ? Math.round(t.resolved * 100 / t.total) : 0;
      var prog = el("div", "dec-progress");
      var bar = el("span", "dec-bar");
      var fill = el("i");
      fill.style.width = pct + "%";
      bar.appendChild(fill);
      prog.appendChild(bar);
      prog.appendChild(el("span", "dec-count", t.resolved + " de " + t.total + " decididos"));
      card.appendChild(prog);
      if (done) card.appendChild(el("p", "dec-alldone", "Todo decidido"));
      if (t.next) {
        var next = el("p", "dec-next", "Siguiente: ");
        next.appendChild(button("dec-jump dec-nextbtn", (t.next.path || [t.next.name]).join(" > "), jump(t.file, t.next.name)));
        if (t.next.title) next.appendChild(el("span", "dec-q", " " + t.next.title));
        card.appendChild(next);
      }
      if (errors.length) {
        card.appendChild(el("p", "dec-errtitle", "Etiquetas con errores. Corrige el archivo (python app/decisiones.py check):"));
        var errs = el("ul", "dec-errors");
        errors.forEach(function (e) { errs.appendChild(el("li", null, e)); });
        card.appendChild(errs);
      }
      var tree = Array.isArray(t.tree) ? t.tree : [];
      if (tree.length && !errors.length) {
        var ul = el("ul", "dec-tree");
        tree.forEach(function (n) { ul.appendChild(nodeItem(n, t.file)); });
        card.appendChild(ul);
      }
      return card;
    }

    function render(payload) {
      var tasks = Array.isArray(payload && payload.tasks) ? payload.tasks : [];
      var totals = (payload && payload.totals) || {};
      var wrap = el("div", "dec");
      wrap.id = "decs";
      wrap.appendChild(el("h2", null, "Decisiones"));
      if (!tasks.length) {
        wrap.appendChild(el("p", "dec-empty", "Ninguna task tiene decisiones con etiquetas."));
      } else {
        wrap.appendChild(el("p", "dec-sub",
          plural(totals.open || 0, "decision abierta", "decisiones abiertas") + " en " + plural(tasks.length, "task", "tasks")));
        var pending = tasks.filter(function (t) { return t.open > 0 || (t.errors && t.errors.length); });
        var finished = tasks.filter(function (t) { return pending.indexOf(t) < 0; });
        pending.concat(finished).forEach(function (t) { wrap.appendChild(taskCard(t)); });
      }
      host.container.textContent = "";
      host.container.appendChild(wrap);
    }

    function fail(err) {
      var wrap = el("div", "dec");
      wrap.id = "decs";
      wrap.appendChild(el("h2", null, "Decisiones"));
      wrap.appendChild(el("p", "dec-error", "No se pudo leer /api/decisiones: " + (err && err.message ? err.message : err)));
      host.container.textContent = "";
      host.container.appendChild(wrap);
    }

    function load() {
      return host.fetchJson("/api/decisiones").then(
        function (payload) { if (state.visible) render(payload); },
        function (err) { if (state.visible) fail(err); });
    }

    return {
      show: function () { state.visible = true; return load(); },
      hide: function () { state.visible = false; },
      refresh: function () { return state.visible ? load() : Promise.resolve(); }
    };
  }

  root.ReaderDecisiones = {
    create: create, tagLine: tagLine, titleFromSlug: titleFromSlug, statusWord: statusWord,
    markTags: markTags, isMark: isMark, markIndex: markIndex, blockHtml: blockHtml, closeAll: closeAll
  };
})(window);
