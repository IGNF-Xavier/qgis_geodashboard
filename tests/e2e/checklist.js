// Les points de contrôle d'un dashboard exporté (docs/06-tests.md), avec tests/e2e/probe.mjs.
(async () => {
  const wait = (ms = 350) => new Promise((r) => setTimeout(r, ms));
  await wait(900);
  const click = async (n) => { n.dispatchEvent(new MouseEvent("click", { bubbles: true })); await wait(); };
  const q = (s) => document.querySelector(s), all = (s) => [...document.querySelectorAll(s)];
  const shown = (n) => n && n.offsetParent !== null;
  const cards = () => all("main .tile b, main .card b").filter(shown).map((b) => b.textContent).join("|");
  const out = { title: q("#title").textContent, width: window.innerWidth, loadError: shown(q("#load-error")) };
  const tabs = all("#tabs button").filter(shown);
  out.tabs = [];
  for (const tab of tabs) {
    await click(tab);
    out.tabs.push([tab.textContent, all("main .tile").filter(shown).length]);
  }
  if (tabs.length) await click(tabs[out.tabs.reduce((best, t, i) => (t[1] > out.tabs[best][1] ? i : best), 0)]);
  out.map = [all("#map canvas, #map path").length, (q("#legend").textContent || "").length];
  out.charts = all(".chart, [id^=tile-] .tile-body svg").length;
  const start = cards();
  out.cards = start;
  const box = all(".filters details input[type=checkbox]").find((b) => shown(b.closest("details")) && !b.parentNode.hidden);
  if (box) {
    await click(box.closest("details").querySelector("summary"));
    box.click(); await wait();
    out.listFilter = cards() !== start;
    q("#reset").click(); await wait();
    out.reset = cards() === start;
  }
  const mark = all("[data-category][role=button]").find(shown);
  if (mark) {
    await click(mark);
    out.click = [mark.dataset.category, cards() !== start];
    const again = all("[data-category][role=button].chosen").find(shown);
    if (again) await click(again);
    out.unclick = cards() === start;
    mark.isConnected && mark.focus();
    const target = all("[data-category][role=button]").find(shown);
    target.focus();
    target.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true })); await wait();
    out.keyboard = cards() !== start && document.activeElement.hasAttribute("data-category");
    q("#reset").click(); await wait();
  }
  const row = all("tbody tr[data-row], #table-body tr").find(shown);
  if (row) { await click(row); out.row = GDApp.state().selected; await click(all("tbody tr.chosen, #table-body tr").find(shown)); }
  // exports d'une tuile : ce que le navigateur reçoit à télécharger
  const got = [], kept = HTMLAnchorElement.prototype.click, sizes = [];
  const make = URL.createObjectURL;
  URL.createObjectURL = (blob) => { sizes.push(blob.size); return make.call(URL, blob); };
  HTMLAnchorElement.prototype.click = function () { if (this.download) got.push(this.download); else kept.call(this); };
  for (const button of all(".menu-button").filter(shown).slice(0, 4)) {
    const n = button.parentNode.querySelectorAll(".menu-list button").length;
    for (let i = 0; i < n; i++) {
      await click(button);
      const item = button.parentNode.querySelectorAll(".menu-list button")[i];
      if (/CSV|PNG|SVG|Excel/i.test(item.textContent)) { item.click(); await wait(700); }
      else await click(button);
    }
  }
  out.downloads = got; out.smallest = sizes.length ? Math.min(...sizes) : 0;
  HTMLAnchorElement.prototype.click = kept;
  const focusable = all("button, summary, input, a[href], [tabindex='0']").filter(shown);
  out.focus = [focusable.length, focusable.filter((n) => !(n.textContent.trim() || n.getAttribute("aria-label")
    || n.getAttribute("title") || n.closest("label"))).length];
  out.overflow = document.documentElement.scrollWidth - window.innerWidth;
  return out;
})()
