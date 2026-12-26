// Filtros y descripción de la lista de resultados (Películas y Series).
document.addEventListener("click", (event) => {
  const desc = event.target.closest(".sdx-desc");
  if (desc) desc.classList.toggle("open");

  const chip = event.target.closest(".sdx-chip");
  if (!chip) return;
  chip.setAttribute("aria-pressed", chip.getAttribute("aria-pressed") === "true" ? "false" : "true");

  const list = chip.closest(".sdx-results");
  const active = Array.from(list.querySelectorAll('.sdx-chip[aria-pressed="true"]'), (c) => c.dataset.filter);
  let visible = 0;
  list.querySelectorAll(".sdx-row").forEach((row) => {
    const keys = row.dataset.keys.split(" ");
    row.hidden = !active.every((key) => keys.includes(key));
    if (!row.hidden) visible += 1;
  });
  list.querySelector(".sdx-count").textContent = visible;
  list.querySelector(".sdx-empty").hidden = visible > 0;
});
