// STEMEd+ Roundup page: shows an issue from roundups.json (written daily by the Atlas build), filters it by
// field, and copies it as a list post (plain text) or formatted (HTML).
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var data = null, field = "";

  function el(tag, attrs, text) {
    var e = document.createElement(tag);
    if (attrs) Object.keys(attrs).forEach(function (k) { e.setAttribute(k, attrs[k]); });
    if (text != null) e.textContent = text;
    return e;
  }
  function esc(s) { return String(s || "").replace(/[&<>"]/g, function (c) { return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]; }); }
  function day(d) {
    if (!d) return "";
    var t = new Date(d.slice(0, 10) + "T12:00:00Z");
    return isNaN(t) ? d : t.toLocaleDateString("en-US", {month: "short", day: "numeric", year: "numeric"});
  }
  function current() {
    var m = $("month").value;
    return m === "preview" ? data.preview : data.issues[m];
  }
  function fits(i) { return !field || (i.d || []).indexOf(field) >= 0 || i.a; }

  // The issue as sections of items, filtered by field.
  function view(issue) {
    return issue.sections.map(function (s) {
      var items = s.items.filter(fits);
      var people = s.people && !field ? s.people : null;
      return {id: s.id, part: s.part, title: s.title, items: items, more: field ? 0 : s.more, board: s.board, people: people};
    }).filter(function (s) { return s.items.length || s.more || (s.people && s.people.count); });
  }
  function span(a, b) {
    if (!b || b === a) return day(a);
    var A = new Date(a + "T12:00:00Z"), B = new Date(b + "T12:00:00Z");
    return A.getUTCMonth() === B.getUTCMonth() && A.getUTCFullYear() === B.getUTCFullYear()
      ? A.toLocaleDateString("en-US", {month: "short", day: "numeric"}) + "–" + B.getUTCDate() + ", " + B.getUTCFullYear()
      : day(a) + " – " + day(b);
  }
  // What follows an item's title: where it's from, and the date that matters for its section.
  function detail(s, i) {
    var bits = [];
    if (i.x) bits.push(i.x);
    if (s.id === "deadlines") bits.push(i.w ? "due " + day(i.w) : "no deadline");
    else if (s.id === "jobs") bits.push(i.due ? "apply by " + day(i.due) : "open until filled");
    else if ((s.id === "events" || s.id === "happened") && i.w) bits.push(span(i.w, i.end));
    else if (s.id === "talks" && i.w) bits.push(day(i.w));
    else if (s.id === "projects" && i.w) bits.push("started " + day(i.w));
    return bits.join(" · ");
  }
  function partTitle(issue, part) {
    return part === "ahead" ? "Coming up in " + issue.ahead.label : "Looking back at " + issue.back;
  }
  function title(issue) { return "STEMEd+ Roundup: " + issue.label + (issue.preview ? " (so far)" : "") + (field ? " · " + field : ""); }

  function draw() {
    var issue = current(), box = $("issue");
    box.innerHTML = "";
    box.appendChild(el("h2", null, title(issue)));
    box.appendChild(el("p", {"class": "sub"}, issue.preview
      ? "This month so far. The full issue is ready on the 1st of next month, looking ahead to the two months after."
      : "Ready " + day(issue.sent) + "."));
    var secs = view(issue), lastPart = "";
    if (!secs.length) box.appendChild(el("p", {"class": "empty"}, "Nothing new here yet" + (field ? " in " + field : "") + "."));
    secs.forEach(function (s) {
      if (s.part !== lastPart) { box.appendChild(el("h2", {"class": "part"}, partTitle(issue, s.part))); lastPart = s.part; }
      var sec = el("section", {"class": "sec"});
      sec.appendChild(el("h3", null, s.title));
      if (s.id === "happened") {
        var line = el("p");
        s.items.forEach(function (i, k) {
          if (k) line.appendChild(document.createTextNode("; "));
          line.appendChild(el("a", {href: i.u}, i.t));
          var d = detail(s, i); if (d) line.appendChild(document.createTextNode(" (" + d + ")"));
        });
        line.appendChild(document.createTextNode("."));
        sec.appendChild(line);
      } else if (s.items.length) {
        var ul = el("ul");
        s.items.forEach(function (i) {
          var li = el("li"); li.appendChild(el("a", {href: i.u}, i.t));
          var d = detail(s, i); if (d) li.appendChild(el("span", {"class": "x"}, " — " + d));
          ul.appendChild(li);
        });
        sec.appendChild(ul);
      }
      if (s.people && s.people.count) {
        var p = el("p");
        p.appendChild(document.createTextNode((s.people.count === 1 ? "1 new member" : s.people.count + " new members") + " added interests to their profiles"
          + (s.people.some.length ? ", including " : ". ")));
        s.people.some.forEach(function (m, k) {
          if (k) p.appendChild(document.createTextNode(k === s.people.some.length - 1 ? " and " : ", "));
          p.appendChild(el("a", {href: m.u}, m.t));
        });
        if (s.people.some.length) p.appendChild(document.createTextNode(". "));
        p.appendChild(el("a", {href: s.people.page}, "Meet them on STEMEd+ People to Meet"));
        sec.appendChild(p);
      }
      if (s.more) { var m = el("p", {"class": "more"}); m.appendChild(el("a", {href: s.board}, "…and " + s.more + " more")); sec.appendChild(m); }
      box.appendChild(sec);
    });
  }

  function footerText() {
    return "You're getting this because you're a STEMEd+ Commons member. Past issues and the RSS feed: " + data.page
      + "\nTo get fewer emails from this list, open the list's Email Options on stemedplus.org.";
  }
  function asText() {
    var issue = current(), out = [title(issue), ""];
    var note = $("note").value.trim(); if (note) out.push(note, "");
    var lastPart = "";
    view(issue).forEach(function (s) {
      if (s.part !== lastPart) { var pt = partTitle(issue, s.part); out.push(pt, new Array(pt.length + 1).join("="), ""); lastPart = s.part; }
      out.push(s.title, new Array(s.title.length + 1).join("-"));   // underlined; uppercase would spoil "STEMEd+"
      if (s.id === "happened") {
        out.push(s.items.map(function (i) { var d = detail(s, i); return i.t + (d ? " (" + d + ")" : ""); }).join("; ") + ".");
        s.items = [];
      }
      s.items.forEach(function (i) { var d = detail(s, i); out.push("- " + i.t + (d ? " — " + d : ""), "  " + i.u); });
      if (s.people && s.people.count) out.push("- " + s.people.count + " new member" + (s.people.count === 1 ? "" : "s")
        + (s.people.some.length ? ", including " + s.people.some.map(function (m) { return m.t; }).join(", ") : "") + ". Meet them: " + s.people.page);
      if (s.more) out.push("- …and " + s.more + " more: " + s.board);
      out.push("");
    });
    out.push("--", footerText());
    return out.join("\n");
  }
  function asHtml() {
    var issue = current(), h = "<h2>" + esc(title(issue)) + "</h2>";
    var note = $("note").value.trim(); if (note) h += "<p>" + esc(note).replace(/\n/g, "<br>") + "</p>";
    var lastPart = "";
    view(issue).forEach(function (s) {
      if (s.part !== lastPart) { h += "<h2>" + esc(partTitle(issue, s.part)) + "</h2>"; lastPart = s.part; }
      if (s.id === "happened") {
        h += "<h3>" + esc(s.title) + "</h3><p>" + s.items.map(function (i) { var d = detail(s, i);
          return '<a href="' + esc(i.u) + '">' + esc(i.t) + "</a>" + (d ? " (" + esc(d) + ")" : ""); }).join("; ") + ".</p>";
        return;
      }
      h += "<h3>" + esc(s.title) + "</h3><ul>";
      s.items.forEach(function (i) { var d = detail(s, i); h += '<li><a href="' + esc(i.u) + '">' + esc(i.t) + "</a>" + (d ? " — " + esc(d) : "") + "</li>"; });
      if (s.people && s.people.count) h += "<li>" + s.people.count + " new member" + (s.people.count === 1 ? "" : "s")
        + (s.people.some.length ? ", including " + s.people.some.map(function (m) { return '<a href="' + esc(m.u) + '">' + esc(m.t) + "</a>"; }).join(", ") : "")
        + '. <a href="' + esc(s.people.page) + '">Meet them</a></li>';
      if (s.more) h += '<li><a href="' + esc(s.board) + '">…and ' + s.more + " more</a></li>";
      h += "</ul>";
    });
    return h + "<p><small>" + esc(footerText()).replace(/\n/g, "<br>") + "</small></p>";
  }
  function copy(btn, html) {
    var label = btn.textContent, text = asText();
    var done = function () { btn.textContent = "Copied ✓"; setTimeout(function () { btn.textContent = label; }, 2200); };
    var fail = function () { btn.textContent = "Couldn't copy: select the issue and press Ctrl/⌘+C"; setTimeout(function () { btn.textContent = label; }, 3500); };
    if (html && window.ClipboardItem) {
      navigator.clipboard.write([new ClipboardItem({"text/html": new Blob([asHtml()], {type: "text/html"}), "text/plain": new Blob([text], {type: "text/plain"})})]).then(done, fail);
    } else navigator.clipboard.writeText(text).then(done, fail);
  }

  function fields() {
    var issue = current(), counts = {};
    issue.sections.forEach(function (s) { s.items.forEach(function (i) { (i.d || []).forEach(function (d) { counts[d] = (counts[d] || 0) + 1; }); }); });
    var box = $("fields"); box.innerHTML = "";
    if (field && !counts[field]) field = "";
    [""].concat(Object.keys(counts).sort()).forEach(function (d) {
      var b = el("button", {type: "button", "class": "chip", "aria-pressed": String(field === d)}, d || "All fields");
      b.addEventListener("click", function () { field = d; fields(); draw(); });
      box.appendChild(b);
    });
  }

  $("month").addEventListener("change", function () { history.replaceState(null, "", "#" + $("month").value); fields(); draw(); });
  $("copy-text").addEventListener("click", function () { copy($("copy-text"), false); });
  $("copy-html").addEventListener("click", function () { copy($("copy-html"), true); });

  fetch("roundups.json", {cache: "no-cache"}).then(function (r) { return r.json(); }).then(function (d) {
    data = d; data.issues = d.issues || {};
    var sel = $("month");
    var months = Object.keys(data.issues).sort().reverse();
    months.forEach(function (m) { sel.appendChild(el("option", {value: m}, data.issues[m].label)); });
    if (data.preview) sel.insertBefore(el("option", {value: "preview"}, data.preview.label + " so far"), sel.firstChild);
    var want = location.hash.slice(1);
    sel.value = data.issues[want] ? want : (months[0] || "preview");
    fields(); draw();
    $("updated").textContent = "Updated " + day(d.generated) + " from the STEMEd+ Atlas.";
  }).catch(function () { $("issue").innerHTML = "<p>The roundup couldn't be loaded. Please try again later.</p>"; });
})();
