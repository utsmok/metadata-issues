// Hides the table rows that do not match the filter form.
const form = document.querySelector("form.filters");
const rows = [...document.querySelectorAll("table.issues tbody tr")];
const shown = document.querySelector("p.shown");

function apply() {
  const want = Object.fromEntries(new FormData(form));
  const words = (want.q || "").toLowerCase().split(/\s+/).filter(Boolean);
  let count = 0;
  for (const row of rows) {
    const match =
      (!want.provider || row.dataset.provider.split(" ").includes(want.provider)) &&
      (!want.kind || row.dataset.kind === want.kind) &&
      (!want.severity || row.dataset.severity === want.severity) &&
      (!want.status || row.dataset.status === want.status) &&
      words.every((word) => row.textContent.toLowerCase().includes(word));
    row.hidden = !match;
    if (match) count += 1;
  }
  shown.textContent = count === rows.length ? "" : `Showing ${count} of ${rows.length} issues.`;
}

form.addEventListener("input", apply);
form.addEventListener("submit", (event) => event.preventDefault());
