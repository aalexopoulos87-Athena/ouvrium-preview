/* Collection page: the demo pulls revealed in this browser, each with "Verify this pull". */
(function () {
  "use strict";
  const O = window.OUV, D = window.OUVDemo, root = document.getElementById("collApp");
  if (!O || !D || !root) return;
  const T = (en, fr) => '<span data-l="en">' + en + '</span><span data-l="fr">' + fr + "</span>";
  function draw() {
    const list = D.pulls();
    let box = document.getElementById("demoPulls");
    if (!box) { box = document.createElement("div"); box.id = "demoPulls"; root.after(box); }
    box.hidden = !list.length;
    box.innerHTML = list.length ? "<h2>" + T("Demo pulls revealed in this browser", "Tirages démo révélés dans ce navigateur") + '</h2><ul class="pull-list">' +
      list.map((x) => "<li><span>" + O.esc(x.name.split(" - ")[0]) + '</span> <a class="btn ghost sm verify-link" href="' + O.esc(D.href(x.proof)) + '">' + T("Verify this pull", "Vérifier ce tirage") + "</a></li>").join("") + "</ul>" : "";
    O.applyLang(O.lang(), false);
  }
  document.addEventListener("DOMContentLoaded", draw);
  window.addEventListener("pageshow", draw);
})();
