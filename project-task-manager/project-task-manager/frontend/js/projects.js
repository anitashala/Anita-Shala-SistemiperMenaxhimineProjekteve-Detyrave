// projects.js – lista e projekteve, krijimi, editimi dhe fshirja

requireLogin();
document.getElementById("logout-btn").addEventListener("click", logout);

const projectForm = document.getElementById("project-form");
const projectMessage = document.getElementById("project-message");
const projectsState = document.getElementById("projects-state");
const projectsList = document.getElementById("projects-list");
const projectsCount = document.getElementById("projects-count");
const formTitle = document.getElementById("form-title");
const formHint = document.getElementById("form-hint");
const submitButton = document.getElementById("project-submit");
const cancelButton = document.getElementById("project-cancel");

// Projekti që po editohet (null = forma krijon projekt të ri)
let editingProject = null;

// Kthen formën në gjendjen "Projekt i ri"
function resetProjectForm() {
  editingProject = null;
  projectForm.reset();
  formTitle.textContent = "Projekt i ri";
  formHint.textContent = "Emri mjafton për të nisur. Përshkrimi dhe afati janë opsionale.";
  submitButton.textContent = "Krijo projektin";
  cancelButton.hidden = true;
}

// Mbush formën me të dhënat e projektit dhe e kalon në gjendjen "Ndrysho projektin"
function startEditProject(project) {
  editingProject = project;
  document.getElementById("project-name").value = project.name;
  document.getElementById("project-description").value = project.description || "";
  document.getElementById("project-deadline").value = project.deadline ? String(project.deadline).slice(0, 10) : "";
  formTitle.textContent = "Ndrysho projektin";
  formHint.textContent = "Po ndryshon projektin \u201c" + project.name + "\u201d. Ruaj për të aplikuar ndryshimet.";
  submitButton.textContent = "Ruaj ndryshimet";
  cancelButton.hidden = false;
  showMessage(projectMessage, "");
  projectForm.scrollIntoView({ behavior: "smooth", block: "start" });
  document.getElementById("project-name").focus();
}

cancelButton.addEventListener("click", () => {
  resetProjectForm();
  showMessage(projectMessage, "");
});

// Numri i projekteve nën titull, me njëjës ose shumës
function showCount(total) {
  projectsCount.textContent = total === 1 ? "1 projekt" : total + " projekte";
}

async function loadProjects() {
  setState(projectsState, "loading", "Duke ngarkuar projektet…");
  projectsList.textContent = "";
  projectsCount.textContent = "";

  try {
    const projects = (await apiRequest("/projects")) || [];
    showCount(projects.length);
    if (projects.length === 0) {
      setState(projectsState, "empty", "Nuk keni asnjë projekt. Krijoni të parin më sipër.");
      return;
    }
    setState(projectsState, "none");
    projects.forEach((project) => projectsList.appendChild(renderProject(project)));
  } catch (error) {
    projectsCount.textContent = "";
    setState(projectsState, "error", error.message, loadProjects);
  }
}

// Krijon kartën e një projekti. Çdo tekst vendoset me textContent (përmes el()), kështu që nuk ka rrezik XSS.
function renderProject(project) {
  const card = el("article", "card");

  // Shkronja e parë e emrit; ngjyra zgjidhet nga id-ja (5 nuanca), që kartat të dallohen
  const top = el("div", "card-top");
  const mark = el("span", "card-mark", project.name.charAt(0).toUpperCase());
  mark.dataset.tone = String(project.id % 5);
  top.appendChild(mark);
  top.appendChild(el("span", "badge badge-" + project.my_role, project.my_role === "OWNER" ? "Pronar" : "Anëtar"));
  card.appendChild(top);

  card.appendChild(el("h3", null, project.name));
  if (project.description) card.appendChild(el("p", "card-text", project.description));
  card.appendChild(renderDeadline(project.deadline));

  const actions = el("div", "card-actions");
  const open = el("a", "btn btn-small", "Hap projektin");
  open.href = "tasks.html?project=" + project.id;
  actions.appendChild(open);

  // Vetëm Owner-i e sheh butonat "Ndrysho" dhe "Fshij" (backend-i e kontrollon përsëri)
  if (project.my_role === "OWNER") {
    const edit = el("button", "btn btn-light btn-small", "Ndrysho");
    edit.type = "button";
    edit.addEventListener("click", () => startEditProject(project));
    actions.appendChild(edit);

    const remove = el("button", "btn btn-danger btn-small", "Fshij");
    remove.type = "button";
    remove.addEventListener("click", () => deleteProject(project));
    actions.appendChild(remove);
  }
  card.appendChild(actions);
  return card;
}

// Afati si etiketë; e kuqe nëse data ka kaluar
function renderDeadline(deadline) {
  const wrapper = el("div", "card-meta");
  if (!deadline) {
    wrapper.appendChild(el("span", "chip chip-none", "Pa afat"));
    return wrapper;
  }
  wrapper.appendChild(el("span", isPast(deadline) ? "chip chip-late" : "chip", "Afati: " + formatDate(deadline)));
  return wrapper;
}

async function deleteProject(project) {
  if (!confirm(`Të fshihet projekti "${project.name}" me të gjitha detyrat e tij?`)) return;
  try {
    await apiRequest("/projects/" + project.id, { method: "DELETE" });
    if (editingProject && editingProject.id === project.id) resetProjectForm();
    showMessage(projectMessage, "Projekti u fshi.", "success");
    loadProjects();
  } catch (error) {
    showMessage(projectMessage, error.message, "error");
  }
}

projectForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  showMessage(projectMessage, "");

  const name = document.getElementById("project-name").value.trim();
  const description = document.getElementById("project-description").value.trim();
  const deadline = document.getElementById("project-deadline").value;

  if (!name) {
    showMessage(projectMessage, "Emri i projektit është i detyrueshëm.", "error");
    return;
  }

  // Butoni çaktivizohet gjatë kërkesës, që projekti të mos krijohet ose ruhet dy herë
  const button = submitButton;
  button.disabled = true;
  const body = JSON.stringify({ name, description: description || null, deadline: deadline || null });
  try {
    if (editingProject) {
      // Editimi përdor endpoint-in PATCH /api/projects/{id} që ekziston në backend
      await apiRequest("/projects/" + editingProject.id, { method: "PATCH", body });
      resetProjectForm();
      showMessage(projectMessage, "Ndryshimet u ruajtën.", "success");
    } else {
      await apiRequest("/projects", { method: "POST", body });
      projectForm.reset();
      showMessage(projectMessage, "Projekti u krijua.", "success");
    }
    loadProjects();
  } catch (error) {
    showMessage(projectMessage, error.message, "error");
  } finally {
    button.disabled = false;
  }
});

loadProjects();