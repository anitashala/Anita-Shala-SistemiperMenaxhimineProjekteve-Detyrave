// dashboard.js – statistikat nga GET /api/dashboard

requireLogin();
document.getElementById("logout-btn").addEventListener("click", logout);

const dashboardState = document.getElementById("dashboard-state");
const dashboardContent = document.getElementById("dashboard-content");
const myTasksList = document.getElementById("my-tasks");
const dueSoonList = document.getElementById("due-soon");
const overviewText = document.getElementById("overview-text");
const STATUSES = ["TODO", "IN_PROGRESS", "DONE"];


function showOverview(byStatus) {
  const total = STATUSES.reduce((sum, status) => sum + (byStatus[status] || 0), 0);
  STATUSES.forEach((status) => {
    const share = total === 0 ? 0 : ((byStatus[status] || 0) / total) * 100;
    document.getElementById("bar-" + status).style.width = share + "%";
  });
  if (total === 0) {
    overviewText.textContent = "Nuk ka detyra ende.";
    return;
  }
  const percent = Math.round(((byStatus.DONE || 0) / total) * 100);
  overviewText.textContent = `${percent}% e detyrave janë përfunduar (${byStatus.DONE || 0} nga ${total}).`;
}

// Çdo rresht është një lidhje e plotë drejt projektit të detyrës
function renderTaskLinks(list, tasks, emptyText, showStatus) {
  list.textContent = "";
  if (tasks.length === 0) {
    list.appendChild(el("li", "muted list-empty", emptyText));
    return;
  }
  tasks.forEach((task) => {
    const item = el("li", "task-row");
    item.dataset.status = task.status;

    const link = el("a", "task-link", task.title);
    link.href = "tasks.html?project=" + task.project_id;
    item.appendChild(link);

    const meta = el("div", "task-row-meta");
    if (showStatus) {
      const status = el("span", "status-pill status-pill-sm", STATUS_LABELS[task.status]);
      status.dataset.status = task.status;
      meta.appendChild(status);
    }
    if (task.deadline) {
      // E kuqe vetëm nëse afati ka kaluar dhe detyra nuk është e përfunduar
      const late = task.status !== "DONE" && isPast(task.deadline);
      meta.appendChild(el("span", late ? "chip chip-late" : "chip", "Afati: " + formatDate(task.deadline)));
    }
    if (meta.childElementCount > 0) item.appendChild(meta);
    list.appendChild(item);
  });
}

async function loadDashboard() {
  setState(dashboardState, "loading", "Duke ngarkuar dashboard-in…");
  dashboardContent.hidden = true;

  try {
    const data = (await apiRequest("/dashboard")) || {};
    const byStatus = data.by_status || {};

    STATUSES.forEach((status) => {
      document.getElementById("count-" + status).textContent = byStatus[status] || 0;
    });
    showOverview(byStatus);
    renderTaskLinks(myTasksList, data.my_tasks || [], "Nuk ju është caktuar asnjë detyrë.", true);
    renderTaskLinks(dueSoonList, data.due_soon || [], "Nuk ka detyra që skadojnë së shpejti.", false);

    setState(dashboardState, "none");
    dashboardContent.hidden = false;
  } catch (error) {
    setState(dashboardState, "error", error.message, loadDashboard);
  }
}

loadDashboard();