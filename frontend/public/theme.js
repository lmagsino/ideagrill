// Runs before the page paints, so it never flashes the wrong colours.
// ?theme=dark|light wins, then the saved choice, then the system setting.
(function () {
  var asked = new URLSearchParams(location.search).get("theme");
  var saved = null;
  try { saved = localStorage.getItem("ig-theme"); } catch (e) {}
  var system = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  var choice = asked || saved || system;
  document.documentElement.dataset.theme = choice === "dark" ? "dark" : "light";
})();
