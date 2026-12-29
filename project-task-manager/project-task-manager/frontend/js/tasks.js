// tasks.js – faqja e një projekti: anëtarët, detyrat (krijim, editim, fshirje) dhe komentet

requireLogin();
document.getElementById("logout-btn").addEventListener("click", logout);

const projectId = new URLSearchParams(window.location.search).get("project");
// ?task=ID: detyra që duhet hapur direkt (vjen nga Dashboard); përdoret vetëm herën e parë
let pendingTaskId = new URLSearchParams(window.location.search).get("task");
if (!projectId) {
  window.location.href = "projects.html";
}

const projectTitle = document.getElementById("project-title");
const projectDescription = document.getElementById("project-description");
const membersState = document.getElementById("members-state");
const membersList = document.getElementById("members-list");
const memberForm = document.getElementById("member-form");
const memberMessage = document.getElementById("member-message");
const taskForm = document.getElementById("task-form");
const taskMessage = document.getElementById("task-message");
const assigneeSelect = document.getElementById("task-assignee");
const tasksState = document.getElementById("tasks-state");
const tasksList = document.getElementById("tasks-list");
const tasksCount = document.getElementById("tasks-count");
const progressBox = document.getElementById("progress");
const progressFill = document.getElementById("progress-fill");
const progressText = document.getElementById("progress-text");

let myRole = null;

const filterQ = document.getElementById("filter-q");
const filterStatus = document.getElementById("filter-status");
const filterPriority = document.getElementById("filter-priority");
const filterAssignee = document.getElementById("filter-assignee");
const filterSort = document.getElementById("filter-sort");
const filterReset = document.getElementById("filter-reset");
const DEFAULT_SORT = "created|asc";

// Ndërton query string-un nga filtrat e zgjedhur; filtrimi dhe renditja bëhen në backend
function buildTaskQuery() {
  const params = new URLSearchParams();
  const query = filterQ.value.trim();
  if (query) params.set("q", query);
  if (filterStatus.value) params.set("status", filterStatus.value);
  if (filterPriority.value) params.set("priority", filterPriority.value);
  if (filterAssignee.value) params.set("assigned_to", filterAssignee.value);
  const [sort, order] = filterSort.value.split("|");
  params.set("sort", sort);
  params.set("order", order);
  const text = params.toString();
  return text ? "?" + text : "";
}

// A ka filtra aktivë? (renditja vetëm nuk llogaritet si filtër)
function hasActiveFilters() {
  return Boolean(filterQ.value.trim() || filterStatus.value || filterPriority.value || filterAssignee.value);
}

let searchTimer = null;
filterQ.addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(loadTasks, 300); // pret pak që të mos bëhet kërkesë për çdo shkronjë
});
[filterStatus, filterPriority, filterAssignee, filterSort].forEach((control) =>
  control.addEventListener("change", loadTasks)
);
filterReset.addEventListener("click", () => {
  filterQ.value = "";
  filterStatus.value = "";
  filterPriority.value = "";
  filterAssignee.value = "";
  filterSort.value = DEFAULT_SORT;
  loadTasks();
});

const taskFormTitle = document.getElementById("task-form-title");
const taskFormHint = document.getElementById("task-form-hint");
const taskSubmit = document.getElementById("task-submit");
const taskCancel = document.getElementById("task-cancel");

// Detyra që po editohet (null = forma krijon detyrë të re)
let editingTask = null;

// Kthen formën në gjendjen "Detyrë e re"
function resetTaskForm() {
  editingTask = null;
  taskForm.reset();
  taskFormTitle.textContent = "Detyrë e re";
  taskFormHint.textContent = "Vetëm titulli është i detyrueshëm.";
  taskSubmit.textContent = "Krijo detyrën";
  taskCancel.hidden = true;
}

// Mbush formën me të dhënat e detyrës dhe e kalon në gjendjen "Ndrysho detyrën"
function startEditTask(task) {
  editingTask = task;
  document.getElementById("task-title").value = task.title;
  document.getElementById("task-description").value = task.description || "";
  document.getElementById("task-priority").value = task.priority;
  document.getElementById("task-deadline").value = task.deadline ? String(task.deadline).slice(0, 10) : "";
  assigneeSelect.value = task.assigned_to ? String(task.assigned_to) : "";
  taskFormTitle.textContent = "Ndrysho detyrën";
  taskFormHint.textContent = "Po ndryshon detyrën \u201c" + task.title + "\u201d. Statusi ndryshohet nga lista e detyrave.";
  taskSubmit.textContent = "Ruaj ndryshimet";
  taskCancel.hidden = false;
  showMessage(taskMessage, "");
  taskForm.scrollIntoView({ behavior: "smooth", block: "start" });
  document.getElementById("task-title").focus();
}

taskCancel.addEventListener("click", () => {
  resetTaskForm();
  showMessage(taskMessage, "");
});

// ---------- Ndihmëse për pamjen ----------
// Inicialet e emrit, p.sh. "Anita Shala" -> "AS"
function initials(name) {
  return name.trim().split(/\s+/).slice(0, 2).map((part) => part.charAt(0).toUpperCase()).join("");
}

// Nuanca e avatarit del nga emri, kështu që i njëjti person ka gjithmonë të njëjtën ngjyrë (5 nuanca në CSS)
function toneFor(name) {
  let sum = 0;
  for (const character of name) sum += character.charCodeAt(0);
  return String(sum % 5);
}

function makeAvatar(name, extraClass) {
  const avatar = el("span", extraClass ? "avatar " + extraClass : "avatar", initials(name));
  avatar.dataset.tone = toneFor(name);
  avatar.setAttribute("aria-hidden", "true");
  return avatar;
}

// Numri i detyrave dhe shiriti i përparimit (sa detyra janë "Përfunduar")
function showProgress(tasks) {
  tasksCount.textContent = tasks.length === 1 ? "1 detyrë" : tasks.length + " detyra";
  // Me filtra aktivë lista është vetëm një pjesë e projektit, ndaj shiriti i përparimit fshihet
  if (tasks.length === 0 || hasActiveFilters()) {
    progressBox.hidden = true;
    if (hasActiveFilters()) tasksCount.textContent += " (të filtruara)";
    return;
  }
  const done = tasks.filter((task) => task.status === "DONE").length;
  progressFill.style.width = Math.round((done / tasks.length) * 100) + "%";
  progressText.textContent = `${done} nga ${tasks.length} detyra të përfunduara`;
  progressBox.hidden = false;
}

// ---------- Projekti ----------
async function loadProject() {
  const projects = (await apiRequest("/projects")) || [];
  const project = projects.find((p) => String(p.id) === projectId);
  if (!project) {
    setState(tasksState, "error", "Projekti nuk u gjet ose nuk keni qasje në të.");
    projectTitle.textContent = "Projekti nuk u gjet";
    return false;
  }
  myRole = project.my_role;
  projectTitle.textContent = project.name;
  projectDescription.textContent = project.description || "";
  memberForm.hidden = myRole !== "OWNER";
  // Zgjedhësi i datës nuk lejon afat pas afatit të projektit (backend-i e kontrollon përsëri)
  const taskDeadline = document.getElementById("task-deadline");
  if (project.deadline) {
    taskDeadline.max = String(project.deadline).slice(0, 10);
    taskDeadline.title = "Afati nuk mund të jetë pas afatit të projektit (" + formatDate(project.deadline) + ")";
  }
  return true;
}

// ---------- Anëtarët ----------
async function loadMembers() {
  setState(membersState, "loading", "Duke ngarkuar anëtarët…");
  membersList.textContent = "";

  try {
    const members = (await apiRequest(`/projects/${projectId}/members`)) || [];
    setState(membersState, "none");

    assigneeSelect.textContent = "";
    const none = el("option", null, "Pa caktuar");
    none.value = "";
    assigneeSelect.appendChild(none);

    // Filtri i përgjegjësit: ruan zgjedhjen aktuale kur rifreskohet lista e anëtarëve
    const selectedAssignee = filterAssignee.value;
    filterAssignee.textContent = "";
    [["", "Të gjithë"], ["none", "Pa caktuar"]].forEach(([value, label]) => {
      const option = el("option", null, label);
      option.value = value;
      filterAssignee.appendChild(option);
    });

    members.forEach((member) => {
      const item = el("li", "member");
      item.appendChild(makeAvatar(member.full_name));

      const info = el("div", "member-info");
      const name = el("div", "member-name");
      name.appendChild(el("strong", null, member.full_name));
      name.appendChild(el("span", "badge badge-" + member.member_role, member.member_role === "OWNER" ? "Pronar" : "Anëtar"));
      info.appendChild(name);
      info.appendChild(el("span", "muted member-email", member.email));
      item.appendChild(info);

      if (myRole === "OWNER" && member.member_role !== "OWNER") {
        const remove = el("button", "btn btn-danger btn-small", "Hiq");
        remove.type = "button";
        remove.addEventListener("click", () => removeMember(member));
        item.appendChild(remove);
      }
      membersList.appendChild(item);

      const option = el("option", null, member.full_name);
      option.value = member.user_id;
      assigneeSelect.appendChild(option);

      const filterOption = el("option", null, member.full_name);
      filterOption.value = member.user_id;
      filterAssignee.appendChild(filterOption);
    });
    filterAssignee.value = selectedAssignee;
  } catch (error) {
    setState(membersState, "error", error.message, loadMembers);
  }
}

async function removeMember(member) {
  if (!confirm(`Të hiqet ${member.full_name} nga projekti?`)) return;
  try {
    await apiRequest(`/projects/${projectId}/members/${member.user_id}`, { method: "DELETE" });
    showMessage(memberMessage, "Anëtari u hoq.", "success");
    await loadMembers();
    await loadTasks();
  } catch (error) {
    showMessage(memberMessage, error.message, "error");
  }
}

memberForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  showMessage(memberMessage, "");
  const email = document.getElementById("member-email").value.trim();

  if (!email.includes("@")) {
    showMessage(memberMessage, "Shkruaj një email të vlefshëm.", "error");
    return;
  }

  try {
    await apiRequest(`/projects/${projectId}/members`, {
      method: "POST",
      body: JSON.stringify({ email }),
    });
    memberForm.reset();
    showMessage(memberMessage, "Anëtari u shtua.", "success");
    loadMembers();
  } catch (error) {
    showMessage(memberMessage, error.message, "error");
  }
});

// ---------- Detyrat ----------
async function loadTasks() {
  setState(tasksState, "loading", "Duke ngarkuar detyrat…");
  tasksList.textContent = "";

  try {
    const tasks = (await apiRequest(`/projects/${projectId}/tasks${buildTaskQuery()}`)) || [];
    showProgress(tasks);
    if (tasks.length === 0) {
      setState(
        tasksState,
        "empty",
        hasActiveFilters()
          ? "Asnjë detyrë nuk përputhet me kërkimin ose filtrat. Provo t’i pastrosh."
          : "Ky projekt nuk ka ende detyra. Krijo të parën më sipër."
      );
      return;
    }
    setState(tasksState, "none");
    tasks.forEach((task) => tasksList.appendChild(renderTask(task)));
    focusRequestedTask();
  } catch (error) {
    tasksCount.textContent = "";
    progressBox.hidden = true;
    setState(tasksState, "error", error.message, loadTasks);
  }
}

// Rrëshqet te detyra e kërkuar me ?task=ID dhe e thekson; nëse nuk ekziston, e njofton përdoruesin
function focusRequestedTask() {
  if (!pendingTaskId) return;
  const card = document.getElementById("task-" + pendingTaskId);
  pendingTaskId = null;
  if (!card) {
    showMessage(taskMessage, "Detyra e kërkuar nuk u gjet. Mund të jetë fshirë ose të mos i përkasë këtij projekti.", "error");
    return;
  }
  card.scrollIntoView({ behavior: "smooth", block: "center" });
  card.classList.add("task-highlight");
  card.setAttribute("tabindex", "-1");
  card.focus({ preventScroll: true });
}

function renderTask(task) {
  const card = el("article", "task");
  card.id = "task-" + task.id;
  card.dataset.status = task.status;

  const head = el("div", "task-head");
  head.appendChild(el("h3", null, task.title));
  const priority = el("span", "badge badge-" + task.priority, PRIORITY_LABELS[task.priority]);
  priority.title = "Prioriteti";
  head.appendChild(priority);
  card.appendChild(head);

  const meta = el("div", "task-meta");
  if (task.assigned_to_name) {
    const person = el("span", "person");
    person.title = "Përgjegjësi";
    person.appendChild(makeAvatar(task.assigned_to_name, "avatar-sm"));
    person.appendChild(document.createTextNode(task.assigned_to_name));
    meta.appendChild(person);
  } else {
    meta.appendChild(el("span", "chip chip-none chip-plain", "Pa caktuar"));
  }
  if (task.deadline) {
    // Afati i kaluar tregohet me të kuqe vetëm nëse detyra nuk është e përfunduar
    const late = task.status !== "DONE" && isPast(task.deadline);
    meta.appendChild(el("span", late ? "chip chip-late" : "chip", "Afati: " + formatDate(task.deadline)));
  }
  card.appendChild(meta);
  if (task.description) card.appendChild(el("p", "task-text", task.description));

  const controls = el("div", "task-controls");

  if (task.can_change_status) {
    const select = el("select");
    select.setAttribute("aria-label", "Statusi i detyrës");
    Object.keys(STATUS_LABELS).forEach((status) => {
      const option = el("option", null, STATUS_LABELS[status]);
      option.value = status;
      option.selected = status === task.status;
      select.appendChild(option);
    });
    select.addEventListener("change", () => changeStatus(task, select.value));
    controls.appendChild(select);
  } else {
    // Pa të drejtë për statusin shfaqet vetëm teksti; "Fshij" shfaqet vetëm për Owner-in (can_manage)
    const status = el("span", "status-pill", STATUS_LABELS[task.status]);
    status.dataset.status = task.status;
    controls.appendChild(status);
  }

  const commentsPanel = el("div", "comments");
  commentsPanel.hidden = true;
  const toggle = el("button", "btn btn-light btn-small", "Komente");
  toggle.type = "button";
  toggle.addEventListener("click", () => {
    commentsPanel.hidden = !commentsPanel.hidden;
    if (!commentsPanel.hidden && commentsPanel.childElementCount === 0) {
      buildCommentsPanel(task.id, commentsPanel);
    }
  });

  const actions = el("div", "task-actions");
  actions.appendChild(toggle);
  if (task.can_manage) {
    // Vetëm Owner-i ndryshon detajet e detyrës dhe e fshin atë (backend-i e kontrollon përsëri)
    const edit = el("button", "btn btn-light btn-small", "Ndrysho");
    edit.type = "button";
    edit.addEventListener("click", () => startEditTask(task));
    actions.appendChild(edit);

    const remove = el("button", "btn btn-danger btn-small", "Fshij");
    remove.type = "button";
    remove.addEventListener("click", () => deleteTask(task));
    actions.appendChild(remove);
  }
  controls.appendChild(actions);

  card.appendChild(controls);
  card.appendChild(commentsPanel);
  return card;
}

async function changeStatus(task, status) {
  try {
    await apiRequest("/tasks/" + task.id, { method: "PATCH", body: JSON.stringify({ status }) });
    showMessage(taskMessage, "Statusi u ndryshua.", "success");
  } catch (error) {
    showMessage(taskMessage, error.message, "error");
  }
  loadTasks();
}

async function deleteTask(task) {
  if (!confirm(`Të fshihet detyra "${task.title}"?`)) return;
  try {
    await apiRequest("/tasks/" + task.id, { method: "DELETE" });
    if (editingTask && editingTask.id === task.id) resetTaskForm();
    showMessage(taskMessage, "Detyra u fshi.", "success");
  } catch (error) {
    showMessage(taskMessage, error.message, "error");
  }
  loadTasks();
}

taskForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  showMessage(taskMessage, "");

  const title = document.getElementById("task-title").value.trim();
  const description = document.getElementById("task-description").value.trim();
  const priority = document.getElementById("task-priority").value;
  const deadline = document.getElementById("task-deadline").value;
  const assignee = assigneeSelect.value;

  // Validimi në frontend është vetëm për përdorshmëri; vendimi final merret në backend
  if (!title) {
    showMessage(taskMessage, "Titulli është i detyrueshëm.", "error");
    return;
  }
  if (title.length > 150) {
    showMessage(taskMessage, "Titulli mund të ketë më së shumti 150 karaktere.", "error");
    return;
  }

  const button = taskSubmit;
  button.disabled = true;
  const fields = {
    title,
    description: description || null,
    priority,
    deadline: deadline || null,
    assigned_to: assignee ? Number(assignee) : null,
  };
  try {
    if (editingTask) {
      // Editimi përdor PATCH /api/tasks/{id}; statusi nuk dërgohet këtu (ka kontrollin e vet në listë)
      await apiRequest("/tasks/" + editingTask.id, { method: "PATCH", body: JSON.stringify(fields) });
      resetTaskForm();
      showMessage(taskMessage, "Ndryshimet u ruajtën.", "success");
    } else {
      await apiRequest("/tasks", {
        method: "POST",
        body: JSON.stringify({ project_id: Number(projectId), ...fields }),
      });
      taskForm.reset();
      showMessage(taskMessage, "Detyra u krijua.", "success");
    }
    loadTasks();
  } catch (error) {
    showMessage(taskMessage, error.message, "error");
  } finally {
    button.disabled = false;
  }
});

// ---------- Komentet ----------
function buildCommentsPanel(taskId, panel) {
  const state = el("div", "state");
  state.hidden = true;
  const list = el("div");
  const message = el("div", "message");
  message.hidden = true;

  const form = el("form", "comment-form");
  const input = el("input");
  input.type = "text";
  input.placeholder = "Shkruaj një koment…";
  input.setAttribute("aria-label", "Koment i ri");
  const send = el("button", "btn btn-small", "Posto");
  send.type = "submit";
  form.appendChild(input);
  form.appendChild(send);

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    showMessage(message, "");
    const content = input.value.trim();
    if (!content) {
      showMessage(message, "Komenti nuk mund të jetë bosh.", "error");
      return;
    }
    send.disabled = true;
    try {
      await apiRequest(`/tasks/${taskId}/comments`, {
        method: "POST",
        body: JSON.stringify({ content }),
      });
      input.value = "";
      loadComments(taskId, list, state);
    } catch (error) {
      showMessage(message, error.message, "error");
    } finally {
      send.disabled = false;
    }
  });

  panel.appendChild(state);
  panel.appendChild(list);
  panel.appendChild(message);
  panel.appendChild(form);
  loadComments(taskId, list, state);
}

async function loadComments(taskId, list, state) {
  setState(state, "loading", "Duke ngarkuar komentet…");
  list.textContent = "";

  try {
    const comments = (await apiRequest(`/tasks/${taskId}/comments`)) || [];
    if (comments.length === 0) {
      setState(state, "empty", "Nuk ka komente ende.");
      return;
    }
    setState(state, "none");
    comments.forEach((comment) => {
      const item = el("div", "comment");
      item.appendChild(makeAvatar(comment.author_name, "avatar-md"));

      const body = el("div", "comment-body");
      const head = el("p", "comment-head");
      head.appendChild(el("strong", null, comment.author_name));
      head.appendChild(el("span", "muted", formatDate(comment.created_at)));
      body.appendChild(head);
      body.appendChild(el("p", null, comment.content));
      item.appendChild(body);
      list.appendChild(item);
    });
  } catch (error) {
    setState(state, "error", error.message, () => loadComments(taskId, list, state));
  }
}

// ---------- Nisja ----------
async function init() {
  try {
    const found = await loadProject();
    if (!found) return;
  } catch (error) {
    setState(tasksState, "error", error.message, init);
    return;
  }
  await loadMembers();
  await loadTasks();
}

init();