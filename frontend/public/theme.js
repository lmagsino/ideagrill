// Runs before the page paints, so it never flashes the wrong colours.
// The app's look is dark. It is light only for someone who asked: ?theme=light wins, then the choice saved by the button.
// The device's own setting is not asked.
(function () {
  var asked = new URLSearchParams(location.search).get("theme");
  var saved = null;
  try { saved = localStorage.getItem("ig-theme"); } catch (e) {}
  var choice = asked || saved;
  document.documentElement.dataset.theme = choice === "light" ? "light" : "dark";
})();
