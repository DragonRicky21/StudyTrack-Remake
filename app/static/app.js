"use strict";

const ALLOWED_TIME = {"30 min":30, "1 hour":60, "2 hours":120, "3 hours":180, "4+ hours":240};
const TIME_LABEL = Object.fromEntries(Object.entries(ALLOWED_TIME).map(([k,v])=>[v,k]));
const ui = Object.fromEntries([
  "authScreen","dashboard","authForm","authName","authEmail","authPassword","authMessage","nameGroup",
  "loginMode","registerMode","authSubmit","logoutBtn","assignmentList","upcomingCount","dueSoonCount",
  "completedCount","listLabel","assignmentForm","formHeading","formIntro","course","title","dueDate",
  "time","difficulty","submitForm","cancelEdit","message","formPanel","planForm","planMinutes","allowAI",
  "planResults","openForm"
].map(id => [id, document.getElementById(id)]));
let assignments = [];
let editingId = null;
let registerMode = false;

async function api(path, method="GET", body=null) {
  const options = {method, headers:{}};
  if (body !== null) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new Error("Cannot reach StudyTrack. Check that the server is running.");
  }
  if (!response.ok) {
    const error = await response.json().catch(()=>({}));
    const detail = error.detail;
    const readable = Array.isArray(detail)
      ? detail.map(item => `${item.loc.at(-1)}: ${item.msg}`).join("; ")
      : (typeof detail === "string" ? detail : "Request could not be completed.");
    throw new Error(readable);
  }
  return response.json();
}

function el(tag, className="", text=null) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== null) element.textContent = text;
  return element;
}
function showMessage(target, text, isError=false) {
  target.textContent=text;
  target.classList.toggle("error",isError);
  target.classList.remove("hidden");
}
function dateLabel(iso) {
  const d = new Date(`${iso}T12:00:00`);
  return Number.isNaN(d.valueOf()) ? iso : d.toLocaleDateString(undefined,{month:"short",day:"numeric",year:"numeric"});
}
function localISO(date) {
  return `${date.getFullYear()}-${String(date.getMonth()+1).padStart(2,"0")}-${String(date.getDate()).padStart(2,"0")}`;
}
function futureISO(days) {
  const d=new Date();d.setDate(d.getDate()+days);return localISO(d);
}
function priorityFor(difficulty) {return difficulty==="Hard"?"High":difficulty==="Medium"?"Medium":"Low";}

function taskCard(task) {
  const article=el("article",`assignment${task.completed?" completed":""}`);
  article.dataset.id=String(task.id);
  const info=el("div");
  const head=el("div","task-head");
  head.append(el("h3","task-title",task.title),el("span",`priority ${priorityFor(task.difficulty).toLowerCase()}`,priorityFor(task.difficulty)));
  info.append(head,el("p","task-course",`${task.course} · Due ${dateLabel(task.due_date)}`));
  const tags=el("div","tags");
  tags.append(el("span","tag",dateLabel(task.due_date)),el("span","tag",TIME_LABEL[task.estimated_minutes]||`${task.estimated_minutes} min`),
              el("span","tag",task.difficulty),el("span",`tag${task.completed?" done":""}`,task.completed?"Completed":"Not started"));
  if (task.overdue) tags.append(el("span","tag overdue","Overdue"));
  info.append(tags);
  const actions=el("div","task-actions");
  for(const [name,label,cls] of [["toggle",task.completed?"Reopen":"Complete","complete-btn"],["edit","Edit",""],["delete","Delete","danger"]]) {
    const b=el("button",`small-button ${cls}`.trim(),label);
    b.type="button";b.dataset.action=name;b.setAttribute("aria-label",`${label} ${task.title}`);actions.append(b);
  }
  article.append(info,actions);
  return article;
}
function render() {
  const sorted=[...assignments].sort((a,b)=>Number(a.completed)-Number(b.completed)||a.due_date.localeCompare(b.due_date));
  ui.assignmentList.replaceChildren(...sorted.map(taskCard));
  if (!sorted.length) ui.assignmentList.append(el("div","empty","No assignments yet. Add your first assignment."));
  const active=assignments.filter(a=>!a.completed);
  ui.upcomingCount.textContent=String(active.length);
  ui.completedCount.textContent=String(assignments.length-active.length);
  ui.dueSoonCount.textContent=String(active.filter(a=>a.due_date>=localISO(new Date()) && a.due_date<=futureISO(3)).length);
  ui.listLabel.textContent=`${assignments.length} total`;
}
async function refreshAssignments() {
  assignments=await api("/api/assignments");
  render();
}
function resetForm() {
  editingId=null;ui.assignmentForm.reset();
  ui.formHeading.textContent="New assignment";
  ui.formIntro.textContent="Add a task and save it in your account.";
  ui.submitForm.innerHTML="Add assignment <span>→</span>";
  ui.cancelEdit.classList.add("hidden");
}
function beginEdit(task) {
  editingId=task.id;
  ui.course.value=task.course;ui.title.value=task.title;ui.dueDate.value=task.due_date;
  ui.time.value=TIME_LABEL[task.estimated_minutes]||"2 hours";
  ui.difficulty.value=task.difficulty;
  ui.formHeading.textContent="Edit assignment";
  ui.formIntro.textContent="Update the details while keeping the current completion status.";
  ui.submitForm.innerHTML="Save changes <span>→</span>";
  ui.cancelEdit.classList.remove("hidden");
  ui.formPanel.scrollIntoView({behavior:"smooth",block:"center"});ui.course.focus({preventScroll:true});
}
function showDashboard(show) {
  ui.authScreen.classList.toggle("hidden",show);
  ui.dashboard.classList.toggle("hidden",!show);
}
function toggleRegister(next) {
  registerMode=next;
  ui.loginMode.classList.toggle("selected",!next);
  ui.registerMode.classList.toggle("selected",next);
  ui.nameGroup.classList.toggle("hidden",!next);
  ui.authName.required=next;
  ui.authSubmit.textContent=next?"Create account →":"Sign in →";
  ui.authMessage.classList.add("hidden");
}
ui.loginMode.addEventListener("click",()=>toggleRegister(false));
ui.registerMode.addEventListener("click",()=>toggleRegister(true));
ui.authForm.addEventListener("submit",async event=>{
  event.preventDefault();
  const payload={email:ui.authEmail.value.trim(),password:ui.authPassword.value};
  if (registerMode) payload.name=ui.authName.value.trim();
  try {
    await api(registerMode?"/api/register":"/api/login","POST",payload);
    ui.authPassword.value="";
    showDashboard(true);
    await refreshAssignments();
  } catch(error) {showMessage(ui.authMessage,error.message,true);}
});
ui.logoutBtn.addEventListener("click",async()=>{
  try {await api("/api/logout","POST");}catch(error){console.warn(error);}
  assignments=[];render();showDashboard(false);
});
ui.openForm.addEventListener("click",()=>{ui.formPanel.scrollIntoView({behavior:"smooth",block:"center"});ui.course.focus({preventScroll:true});});
ui.cancelEdit.addEventListener("click",resetForm);
ui.assignmentList.addEventListener("click",async event=>{
  const btn=event.target.closest("button[data-action]");if(!btn)return;
  const card=btn.closest(".assignment");if(!card)return;
  const task=assignments.find(x=>x.id===Number(card.dataset.id));if(!task)return;
  if(btn.dataset.action==="edit"){beginEdit(task);return;}
  if(btn.dataset.action==="delete" && !window.confirm(`Delete "${task.title}"? This cannot be undone.`))return;
  try {
    if(btn.dataset.action==="toggle")await api(`/api/assignments/${task.id}/completion`,"PATCH",{completed:!task.completed});
    if(btn.dataset.action==="delete")await api(`/api/assignments/${task.id}`,"DELETE");
    await refreshAssignments();
    showMessage(ui.message,btn.dataset.action==="delete"?"Assignment deleted.":"Assignment status updated.");
  } catch(error){showMessage(ui.message,error.message,true);}
});
ui.assignmentForm.addEventListener("submit",async event=>{
  event.preventDefault();
  const data={course:ui.course.value.trim(),title:ui.title.value.trim(),due_date:ui.dueDate.value,
              difficulty:ui.difficulty.value,estimated_minutes:ALLOWED_TIME[ui.time.value]};
  try {
    await api(editingId?`/api/assignments/${editingId}`:"/api/assignments",editingId?"PUT":"POST",data);
    await refreshAssignments();showMessage(ui.message,editingId?"Assignment updated in the database.":"Assignment saved in the database.");resetForm();
  } catch(error){showMessage(ui.message,error.message,true);}
});
ui.planForm.addEventListener("submit",async event=>{
  event.preventDefault();
  ui.planResults.replaceChildren(el("p","","Building study plan…"));
  try {
    const data=await api("/api/plan","POST",{available_minutes:Number(ui.planMinutes.value),allow_external_ai:ui.allowAI.checked});
    const notice=el("p","plan-notice",data.notice);
    ui.planResults.replaceChildren(notice);
    for(const [idx,item] of data.items.entries()) {
      const p=el("div","plan-item");
      p.append(el("strong","",`${idx+1}. ${item.title} · ${item.minutes} min`),el("span","",item.reason));
      ui.planResults.append(p);
    }
  } catch(error){ui.planResults.replaceChildren(el("p","message error",error.message));}
});
(async function bootstrap(){
  try {await api("/api/me");showDashboard(true);await refreshAssignments();}
  catch {showDashboard(false);}
})();
