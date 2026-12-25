// Runs before the page is drawn so a saved dark theme doesn't flash white.
(function () {
  let theme = null;
  try { theme = localStorage.getItem("theme"); } catch { /* Storage can be blocked. */ }
  if (!theme && matchMedia("(prefers-color-scheme: dark)").matches) theme = "dark";
  document.documentElement.dataset.theme = theme === "dark" ? "dark" : "light";
})();
