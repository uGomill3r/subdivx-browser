// Subtítulos embebidos: detección a pedido y extracción en segundo plano.
(function () {
  "use strict";

  const app = document.getElementById("series-app");
  const pathInput = document.getElementById("series-selected-path");
  const probeBtn = document.getElementById("series-embedded-probe");
  const statusDiv = document.getElementById("series-embedded-status");
  const picker = document.getElementById("series-embedded-picker");
  const fileLabel = document.getElementById("series-embedded-file");
  const select = document.getElementById("series-embedded-track");
  const extractBtn = document.getElementById("series-embedded-extract");
  const resultsList = document.getElementById("series-embedded-results");

  const LABELS = { ok: "✓", skipped: "–", error: "✗" };
  let probed = null; // { path, file } de la última detección
  let polling = false;

  function showStatus(message, isError) {
    statusDiv.textContent = message;
    statusDiv.classList.remove("hidden", "ok", "error");
    statusDiv.classList.add(isError ? "error" : "ok");
  }

  async function requestJson(url, options) {
    const resp = await fetch(url, options);
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.message || "Respuesta no exitosa del servidor.");
    return data;
  }

  function trackLabel(track) {
    const parts = [track.index, track.language || "sin idioma", track.title || "sin título", track.codec.toUpperCase()];
    if (track.forced) parts.push("forzada");
    if (!track.text) parts.push("imagen, no extraíble");
    return parts.join(" · ");
  }

  async function probe() {
    const path = pathInput.value;
    picker.classList.add("hidden");
    resultsList.innerHTML = "";
    probeBtn.disabled = true;
    showStatus("Analizando el primer video…", false);

    try {
      const data = await requestJson(`${app.dataset.apiEmbeddedTracks}?path=${encodeURIComponent(path)}`);
      if (path !== pathInput.value) return; // se cambió de carpeta mientras tanto

      if (!data.tracks.some((t) => t.text)) {
        showStatus(`${data.file} no tiene subtítulos de texto embebidos.`, true);
        return;
      }

      select.innerHTML = "";
      data.tracks.forEach((track) => {
        const option = new Option(trackLabel(track), track.index);
        option.disabled = !track.text;
        select.appendChild(option);
      });
      const fallback = data.tracks.find((t) => t.text).index;
      select.value = String(data.default_index ?? fallback);

      probed = { path, file: data.file };
      fileLabel.textContent = data.file;
      picker.classList.remove("hidden");
      showStatus(`${data.total_videos} video(s) en la carpeta. Elegí la pista.`, false);
    } catch (err) {
      console.error("Error al analizar subtítulos embebidos:", err);
      showStatus(err.message, true);
    } finally {
      probeBtn.disabled = false;
    }
  }

  async function extract() {
    if (!probed || probed.path !== pathInput.value) {
      picker.classList.add("hidden");
      showStatus("Cambió la carpeta: analizala de nuevo.", true);
      return;
    }

    extractBtn.disabled = true;
    try {
      await requestJson(app.dataset.apiEmbeddedExtract, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": app.querySelector('input[name="csrfmiddlewaretoken"]').value,
        },
        body: JSON.stringify({ path: probed.path, file: probed.file, index: Number(select.value) }),
      });
      poll();
    } catch (err) {
      console.error("Error al iniciar la extracción:", err);
      showStatus(err.message, true);
      extractBtn.disabled = false;
    }
  }

  function renderJob(job) {
    resultsList.innerHTML = "";
    job.results.forEach((result) => {
      const li = document.createElement("li");
      li.textContent = `${LABELS[result.status]} ${result.file} — ${result.message}`;
      resultsList.appendChild(li);
    });

    const folder = job.path.split("/").pop();
    if (job.running) {
      showStatus(`Extrayendo en «${folder}»: ${job.done} de ${job.total}…`, false);
    } else {
      const count = (status) => job.results.filter((r) => r.status === status).length;
      showStatus(
        `«${folder}»: ${count("ok")} extraído(s), ${count("skipped")} ya existía(n), ${count("error")} con error.`,
        count("error") > 0
      );
    }
  }

  async function poll() {
    if (polling) return;
    polling = true;
    extractBtn.disabled = true;
    probeBtn.disabled = true;

    try {
      let job;
      do {
        job = await requestJson(app.dataset.apiEmbeddedStatus);
        renderJob(job);
        if (job.running) await new Promise((resolve) => setTimeout(resolve, 3000));
      } while (job.running);
      if (job.path === pathInput.value) document.getElementById("series-refresh").click();
    } catch (err) {
      console.error("Error al consultar el avance:", err);
      showStatus("No se pudo consultar el avance. Recargá la página.", true);
    } finally {
      polling = false;
      extractBtn.disabled = false;
      probeBtn.disabled = false;
    }
  }

  // Si se recarga la página durante una extracción, retomar el avance.
  async function resume() {
    try {
      const job = await requestJson(app.dataset.apiEmbeddedStatus);
      if (job.running) poll();
    } catch (err) {
      console.error("Error al consultar el avance:", err);
    }
  }

  probeBtn.addEventListener("click", probe);
  extractBtn.addEventListener("click", extract);
  resume();
})();
