// aplica el tema guardado antes de pintar la página para evitar un parpadeo
(function () {
  var guardado = null;
  try { guardado = localStorage.getItem("evote-tema"); } catch (e) {}
  var tema = guardado || (window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark");
  document.documentElement.setAttribute("data-theme", tema);
})();
