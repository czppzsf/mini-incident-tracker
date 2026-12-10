"use strict";

const form = document.querySelector("#incident-form");
const list = document.querySelector("#incident-list");
const refresh = document.querySelector("#refresh");
const formMessage = document.querySelector("#form-message");
const queueMessage = document.querySelector("#queue-message");
const count = document.querySelector("#incident-count");
const statuses = ["New", "In Progress", "Resolved"];
let queueRevision = 0;

async function request(path = "", options = {}) {
  const response = await fetch("/api/incidents" + path, { cache: "no-store", ...options });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.error || "The request failed. Please try again.");
  }
  return response.json();
}

function show(element, message, isError = false) {
  element.textContent = message;
  element.classList.toggle("error", isError);
  element.hidden = !message;
}

function renderIncident(incident) {
  const row = document.createElement("li");
  row.className = "incident";
  row.dataset.incidentId = incident.id;
  row.innerHTML = '<div><div class="meta"><span class="severity"></span><time></time></div><h3></h3><p class="description"></p></div><div class="status"><label>Status</label><select></select></div>';
  const badge = row.querySelector(".severity");
  badge.textContent = incident.severity;
  badge.classList.add(incident.severity.toLowerCase());
  const time = row.querySelector("time");
  time.dateTime = incident.created_at;
  time.textContent = new Date(incident.created_at).toLocaleString();
  row.querySelector("h3").textContent = incident.title;
  row.querySelector(".description").textContent = incident.description;
  const select = row.querySelector("select");
  select.id = "status-" + incident.id;
  row.querySelector("label").htmlFor = select.id;
  for (const status of statuses) select.add(new Option(status, status));
  select.value = incident.status;
  select.addEventListener("change", async () => {
    select.disabled = true;
    try {
      const updated = await request("/" + incident.id, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: select.value }),
      });
      incident.status = updated.status;
      await loadIncidents("Status updated.");
    } catch (error) {
      select.value = incident.status;
      show(queueMessage, error.message, true);
    } finally {
      select.disabled = false;
    }
  });
  return row;
}

async function loadIncidents(feedback = "") {
  const revision = ++queueRevision;
  refresh.disabled = true;
  try {
    const data = await request();
    if (revision !== queueRevision) return;
    list.replaceChildren(...data.incidents.map(renderIncident));
    count.textContent = data.incidents.length;
    count.hidden = false;
    show(queueMessage, data.incidents.length ? feedback : "No incidents yet.");
  } catch (error) {
    if (revision === queueRevision) show(queueMessage, error.message, true);
  } finally {
    if (revision === queueRevision) refresh.disabled = false;
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const submit = form.querySelector("button");
  submit.disabled = true;
  show(formMessage, "");
  try {
    const payload = Object.fromEntries(new FormData(form));
    await request("", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    form.reset();
    show(formMessage, "Incident created.");
    await loadIncidents();
  } catch (error) {
    show(formMessage, error.message, true);
  } finally {
    submit.disabled = false;
  }
});
refresh.addEventListener("click", () => loadIncidents());
loadIncidents();
