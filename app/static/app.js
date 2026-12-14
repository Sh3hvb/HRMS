document.addEventListener("submit", function (e) {
  var msg = e.target.getAttribute("data-confirm") ||
    (e.submitter && e.submitter.getAttribute("data-confirm"));
  if (msg && !window.confirm(msg)) e.preventDefault();
});
document.addEventListener("click", function (e) {
  if (e.target.matches("[data-print]")) window.print();
});
// type-to-filter box above long employee lists
document.querySelectorAll("select[data-search]").forEach(function (select) {
  if (select.options.length < 15) return;
  var all = Array.prototype.slice.call(select.options);
  var box = document.createElement("input");
  box.type = "search";
  box.placeholder = select.getAttribute("data-search");
  box.style.marginBottom = "4px";
  box.addEventListener("input", function () {
    var q = box.value.trim().toLowerCase(), keep = select.value;
    select.innerHTML = "";
    all.forEach(function (o) {
      if (!q || !o.value || o.text.toLowerCase().indexOf(q) > -1) select.add(o);
    });
    select.value = keep;
    if (q && select.options.length > 1) select.selectedIndex = 1;
  });
  select.parentNode.insertBefore(box, select);
});
