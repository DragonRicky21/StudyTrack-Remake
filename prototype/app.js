/* StudyTrack prototype — implementation through November 6, 2026.
   Browser-only app. AI planning / accounts / backend are NOT implemented. */
"use strict";

const STORAGE_KEY = "studytrack.assignments.v1"; // keeps compatibility with earlier prototypes
const ALLOWED_DIFFICULTY = ["Easy", "Medium", "Hard"];
const ALLOWED_TIME = ["30 min", "1 hour", "2 hours", "3 hours", "4+ hours"];
const ui = Object.fromEntries([
  "assignmentList", "upcomingCount", "dueSoonCount", "completedCount", "listLabel",
  "assignmentForm", "formHeading", "formIntro", "course", "title", "dueDate",
  "time", "difficulty", "submitForm", "cancelEdit", "message", "formPanel", "resetDemo"
].map(id => [id, document.getElementById(id)]));

function localISO(date) {
  const yr = date.getFullYear();
  const mo = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${yr}-${mo}-${day}`;
}
function offsetISO(days) {
  const date = new Date();
  date.setHours(12, 0, 0, 0); // keep dates stable across daylight saving transitions
  date.setDate(date.getDate() + days);
  return localISO(date);
}
function prettyDate(iso) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(iso || "")) return "Unknown date";
  const d = new Date(`${iso}T12:00:00`);
  if (Number.isNaN(d.getTime())) return "Unknown date";
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}
function newId() {
  return `st-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}
function priorityFor(difficulty) {
  return difficulty === "Hard" ? "High" : difficulty === "Medium" ? "Medium" : "Low";
}
function sampleAssignments() {
  return [
    { id: newId(), course: "COMP 425", title: "Project status update", dueISO: offsetISO(1), time: "1 hour", difficulty: "Medium", completed: false },
    { id: newId(), course: "DATA 468", title: "Analytics worksheet", dueISO: offsetISO(2), time: "2 hours", difficulty: "Hard", completed: false },
    { id: newId(), course: "CSCI 410", title: "Chapter reading response", dueISO: offsetISO(6), time: "30 min", difficulty: "Easy", completed: false },
    { id: newId(), course: "COMP 425", title: "UML diagram review", dueISO: offsetISO(-1), time: "1 hour", difficulty: "Medium", completed: true }
  ];
}
function normalizeRecord(item) {
  if (!item || typeof item !== "object") return null;
  const course = String(item.course ?? "").trim().slice(0, 80);
  const title = String(item.title ?? "").trim().slice(0, 140);
  let dueISO = typeof item.dueISO === "string" ? item.dueISO : "";
  // Import old November 6 starter assignments that stored just 'Oct 2' labels.
  if (!dueISO && typeof item.due === "string") {
    const old = new Date(`${item.due}, 2026`);
    if (!Number.isNaN(old.getTime())) dueISO = localISO(old);
  }
  if (!course || !title || !/^\d{4}-\d{2}-\d{2}$/.test(dueISO) ||
      Number.isNaN(new Date(`${dueISO}T12:00:00`).getTime())) return null;
  return {
    id: typeof item.id === "string" && item.id ? item.id : newId(),
    course, title, dueISO,
    time: ALLOWED_TIME.includes(item.time) ? item.time : "2 hours",
    difficulty: ALLOWED_DIFFICULTY.includes(item.difficulty) ? item.difficulty : "Medium",
    completed: item.completed === true
  };
}
let storageAvailable = true;
function persist(items) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(items));
    return true;
  } catch (error) {
    storageAvailable = false;
    console.warn("StudyTrack cannot access local storage:", error);
    return false;
  }
}
function load() {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved === null) {
      const starters = sampleAssignments();
      persist(starters);
      return starters;
    }
    const parsed = JSON.parse(saved);
    if (!Array.isArray(parsed)) throw Error("Invalid assignments payload");
    const normalized = parsed.map(normalizeRecord).filter(Boolean);
    persist(normalized); // migrate November 6 records to consistent IDs/dates
    return normalized;
  } catch (error) {
    console.warn("Invalid or unavailable stored assignments; using demo data:", error);
    const starters = sampleAssignments();
    persist(starters);
    return starters;
  }
}
let assignments = load();
let editingId = null;
let statusTimeout = null;
function el(tag, className, text) {
  const n = document.createElement(tag);
  if (className) n.className = className;
  if (text !== undefined) n.textContent = String(text);
  return n;
}
function showMessage(text, isError = false) {
  clearTimeout(statusTimeout);
  ui.message.textContent = text;
  ui.message.classList.toggle("error", isError);
  ui.message.classList.remove("hidden");
  statusTimeout = setTimeout(() => ui.message.classList.add("hidden"), 5500);
}
function createTaskCard(task) {
  const article = el("article", `assignment${task.completed ? " completed" : ""}`);
  article.dataset.id = task.id;
  const info = el("div");
  const head = el("div", "task-head");
  head.append(el("h3", "task-title", task.title), el("span", `priority ${priorityFor(task.difficulty).toLowerCase()}`, priorityFor(task.difficulty)));
  info.append(head, el("p", "task-course", `${task.course}  ·  Due ${prettyDate(task.dueISO)}`));
  const tags = el("div", "tags");
  tags.append(el("span", "tag due", prettyDate(task.dueISO)), el("span", "tag", task.time), el("span", "tag", task.difficulty));
  tags.append(el("span", `tag${task.completed ? " done" : ""}`, task.completed ? "Completed" : "Not started"));
  info.append(tags);
  const actions = el("div", "task-actions");
  for (const [action, label, style] of [
    ["toggle", task.completed ? "Reopen" : "Complete", "complete-btn"],
    ["edit", "Edit", ""],
    ["delete", "Delete", "danger"]
  ]) {
    const button = el("button", `small-button ${style}`.trim(), label);
    button.type = "button";
    button.dataset.action = action;
    button.setAttribute("aria-label", `${label} ${task.title}`);
    actions.append(button);
  }
  article.append(info, actions);
  return article;
}
function refresh() {
  const visible = [...assignments].sort((a, b) => Number(a.completed) - Number(b.completed) || a.dueISO.localeCompare(b.dueISO));
  ui.assignmentList.replaceChildren(...visible.map(createTaskCard));
  if (visible.length === 0) ui.assignmentList.append(el("div", "empty", "No assignments yet. Add your first one on the right."));
  const open = assignments.filter(a => !a.completed);
  ui.upcomingCount.textContent = String(open.length);
  ui.completedCount.textContent = String(assignments.length - open.length);
  const start = localISO(new Date());
  ui.dueSoonCount.textContent = String(open.filter(a => a.dueISO >= start && a.dueISO <= offsetISO(3)).length);
  ui.listLabel.textContent = `${assignments.length} total`;
}
function resetForm() {
  editingId = null;
  ui.assignmentForm.reset();
  ui.formHeading.textContent = "New assignment";
  ui.formIntro.textContent = "Add a task and see it appear on your dashboard immediately.";
  ui.submitForm.innerHTML = "Add assignment <span>→</span>";
  ui.cancelEdit.classList.add("hidden");
}
function beginEdit(task) {
  editingId = task.id;
  ui.course.value = task.course;
  ui.title.value = task.title;
  ui.dueDate.value = task.dueISO;
  ui.time.value = task.time;
  ui.difficulty.value = task.difficulty;
  ui.formHeading.textContent = "Edit assignment";
  ui.formIntro.textContent = "Update details while keeping the assignment's current completion status.";
  ui.submitForm.innerHTML = "Save changes <span>→</span>";
  ui.cancelEdit.classList.remove("hidden");
  ui.formPanel.scrollIntoView({ behavior: "smooth", block: "center" });
  ui.course.focus({ preventScroll: true });
}
function commit() {
  const ok = persist(assignments);
  refresh();
  return ok;
}
ui.assignmentList.addEventListener("click", (event) => {
  const btn = event.target.closest("button[data-action]");
  if (!btn) return;
  const card = btn.closest(".assignment");
  if (!card) return;
  const task = assignments.find(a => a.id === card.dataset.id);
  if (!task) return;
  if (btn.dataset.action === "toggle") {
    task.completed = !task.completed;
    commit();
    showMessage(task.completed ? "Assignment marked complete." : "Assignment reopened.");
  } else if (btn.dataset.action === "edit") {
    beginEdit(task);
  } else if (btn.dataset.action === "delete") {
    if (!window.confirm(`Delete “${task.title}”? This cannot be undone.`)) return;
    assignments = assignments.filter(a => a.id !== task.id);
    if (editingId === task.id) resetForm();
    commit();
    showMessage("Assignment deleted.");
  }
});
ui.assignmentForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const course = ui.course.value.trim();
  const title = ui.title.value.trim();
  const dueISO = ui.dueDate.value;
  if (!course || !title || !/^\d{4}-\d{2}-\d{2}$/.test(dueISO)) {
    showMessage("Please enter a course, assignment name and valid due date.", true);
    return;
  }
  const details = {course, title, dueISO, time: ui.time.value, difficulty: ui.difficulty.value};
  const existing = editingId && assignments.find(a => a.id === editingId);
  if (existing) Object.assign(existing, details); // keep existing completion status and ID
  else assignments.push({id: newId(), ...details, completed: false});
  const saved = commit();
  showMessage(`${existing ? "Assignment updated" : "Assignment added"}.${saved ? " Saved in this browser." : " Browser storage unavailable; session only."}`);
  resetForm();
});
document.getElementById("openForm").addEventListener("click", () => {
  ui.formPanel.scrollIntoView({ behavior: "smooth", block: "center" });
  ui.course.focus({ preventScroll: true });
});
ui.cancelEdit.addEventListener("click", resetForm);
ui.resetDemo.addEventListener("click", () => {
  if (!window.confirm("Reset assignments to the sample data? Your changes will be lost.")) return;
  assignments = sampleAssignments();
  resetForm();
  commit();
  showMessage("Sample data restored. Ready for another demo.");
});
refresh();
