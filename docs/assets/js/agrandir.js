// Un clic sur une capture l'agrandit dans la page. Sans JavaScript, les liens vers les images restent.
// Ctrl, ⌘ ou le bouton du milieu gardent leur sens habituel (ouvrir l'image à part).
(function () {
  "use strict";
  var content = document.querySelector("main.content");
  if (!content || !window.HTMLDialogElement) return;

  var dialog = document.createElement("dialog");
  dialog.className = "zoom";
  dialog.setAttribute("aria-label", "Image agrandie");
  dialog.innerHTML = '<button type="button" class="zoom-close">Fermer ✕</button>' +
    '<figure><img alt=""><figcaption></figcaption></figure>';
  document.body.appendChild(dialog);
  var shown = dialog.querySelector("img"), caption = dialog.querySelector("figcaption"), opener = null;

  // un clic n'importe où (image, fond, bouton) referme ; Échap est géré par le navigateur
  dialog.addEventListener("click", function () { dialog.close(); });
  dialog.addEventListener("close", function () {
    document.documentElement.classList.remove("zoomed");
    if (opener) opener.focus({ preventScroll: true });
  });

  function open(link, image) {
    var figure = link.closest("figure"), legend = figure && figure.querySelector("figcaption");
    opener = link;
    shown.src = link.href;
    shown.alt = image.alt;
    caption.textContent = legend ? legend.textContent.trim() : image.alt;
    document.documentElement.classList.add("zoomed");
    dialog.showModal();
  }

  Array.prototype.forEach.call(content.querySelectorAll("img"), function (image) {
    var link = image.closest("a");
    if (link && !/\.(png|jpe?g|webp|gif|svg)$/i.test(link.getAttribute("href") || "")) return;
    if (!link) {                                   // image simple : un lien la rend accessible au clavier
      link = document.createElement("a");
      link.href = image.src;
      image.parentNode.insertBefore(link, image);
      link.appendChild(image);
    }
    link.classList.add("zoomable");
    link.title = "Agrandir l'image";
    link.addEventListener("click", function (event) {
      if (event.button || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      open(link, image);
    });
  });
})();
