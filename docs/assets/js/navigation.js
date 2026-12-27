// Aides à la lecture : sommaire « Sur cette page » qui suit le défilement, et pages précédente / suivante.
// Sans JavaScript, la page reste entière et la navigation de gauche suffit.
(function () {
  "use strict";
  var content = document.querySelector("main.content"), shell = document.querySelector(".shell");
  if (!content || !shell) return;

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  // ---- pages précédente et suivante, dans l'ordre du menu de gauche
  var links = Array.prototype.slice.call(document.querySelectorAll(".side a"));
  var here = links.findIndex(function (a) { return a.getAttribute("aria-current") === "page"; });
  if (here >= 0) {
    var pager = el("nav", "pager");
    pager.setAttribute("aria-label", "Pages précédente et suivante");
    [[here - 1, "previous", "← Page précédente"], [here + 1, "next", "Page suivante →"]].forEach(function (step) {
      var target = links[step[0]];
      if (!target) return;
      var link = el("a", step[1]);
      link.href = target.href;
      link.appendChild(el("span", "", step[2]));
      link.appendChild(el("strong", "", target.textContent.trim()));
      pager.appendChild(link);
    });
    content.insertBefore(pager, content.querySelector("footer"));
  }

  // une page qui intègre des dashboards leur laisse toute la largeur, sans colonne de sommaire
  if (content.querySelector("iframe")) {
    content.classList.add("wide");
    return;
  }

  // ---- sommaire de la page : chapitres, et le détail du chapitre en cours de lecture
  var headings = Array.prototype.slice.call(content.querySelectorAll("h2[id], h3[id], h4[id]"));
  if (headings.filter(function (h) { return h.tagName !== "H4"; }).length < 3) return;

  var aside = el("aside", "toc"), box = el("details"), root = el("ul");
  aside.setAttribute("aria-label", "Sur cette page");
  box.appendChild(el("summary", "", "Sur cette page"));
  box.appendChild(root);
  aside.appendChild(box);

  var lists = [{ level: 1, ul: root }], entries = [];
  headings.forEach(function (heading) {
    var level = Number(heading.tagName.charAt(1));
    while (lists[lists.length - 1].level >= level) lists.pop();
    var parent = lists[lists.length - 1];
    var item = el("li"), link = el("a", "", heading.textContent.trim()), sub = el("ul");
    link.href = "#" + heading.id;
    item.appendChild(link);
    item.appendChild(sub);
    parent.ul.appendChild(item);
    lists.push({ level: level, ul: sub });
    entries.push({ heading: heading, item: item, link: link });
  });
  Array.prototype.forEach.call(root.querySelectorAll("ul:empty"), function (ul) { ul.remove(); });

  // à droite sur un écran large ; sinon un volet replié sous le titre
  var wide = window.matchMedia("(min-width: 1200px)");
  function place() {
    if (wide.matches) {
      shell.appendChild(aside);
      box.open = true;
    } else {
      var title = content.querySelector("h1");
      content.insertBefore(aside, title ? title.nextSibling : content.firstChild);
      box.open = false;
    }
  }
  place();
  wide.addEventListener("change", place);
  root.addEventListener("click", function (event) {
    if (event.target.tagName === "A" && !wide.matches) box.open = false;
  });

  var current = null, waiting = false;
  function follow() {
    waiting = false;
    var found = entries[0];
    for (var i = 0; i < entries.length; i++) {
      if (entries[i].heading.getBoundingClientRect().top > 100) break;
      found = entries[i];
    }
    var bottom = window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 2;
    if (bottom) found = entries[entries.length - 1];
    if (found === current) return;
    current = found;
    entries.forEach(function (entry) {
      entry.link.removeAttribute("aria-current");
      entry.item.classList.remove("open");
    });
    found.link.setAttribute("aria-current", "location");
    for (var node = found.item; node && node !== root; node = node.parentNode) {
      if (node.tagName === "LI") node.classList.add("open");
    }
    // garde l'entrée lue visible dans le sommaire, sans déplacer la page
    if (wide.matches) {
      var seen = aside.getBoundingClientRect(), mine = found.link.getBoundingClientRect();
      if (mine.top < seen.top + 40 || mine.bottom > seen.bottom - 10) {
        aside.scrollTop += mine.top - seen.top - seen.height / 3;
      }
    }
  }
  function later() {
    if (waiting) return;
    waiting = true;
    window.requestAnimationFrame(follow);
  }
  window.addEventListener("scroll", later, { passive: true });
  window.addEventListener("resize", later);
  follow();
})();
