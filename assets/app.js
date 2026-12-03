(function () {
  var KEY = "rts-zh-view";
  var buttons = document.querySelectorAll(".views button");
  function apply(mode) {
    document.body.dataset.view = mode;
    buttons.forEach(function (b) { b.classList.toggle("on", b.dataset.mode === mode); });
    try { localStorage.setItem(KEY, mode); } catch (e) {}
  }
  var saved = null;
  try { saved = localStorage.getItem(KEY); } catch (e) {}
  if (saved === "zh" || saved === "en" || saved === "dual") apply(saved);
  buttons.forEach(function (b) {
    b.addEventListener("click", function () { apply(b.dataset.mode); });
  });
  document.addEventListener("keydown", function (e) {
    if (e.target && /INPUT|TEXTAREA/.test(e.target.tagName)) return;
    if (e.key === "1") apply("dual");
    if (e.key === "2") apply("zh");
    if (e.key === "3") apply("en");
  });
})();
