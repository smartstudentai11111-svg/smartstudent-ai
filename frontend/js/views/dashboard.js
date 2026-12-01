// Dashboard: today's tasks, deadlines, exams, courses and recent activity.

import { api } from "../api.js?v=20261211";
import * as ui from "../ui.js?v=20261211";
import { openDocumentView } from "./documents.js?v=20261204";
import { openTaskForm } from "./tasks.js?v=20261204";
import { setSearchQuery } from "./search.js?v=20261204";
import { t } from "../i18n.js?v=20261211";

let dashboardCtx = null;

function greeting() {
  const hour = new Date().getHours();
  if (hour < 12) return t("Good morning");
  if (hour < 18) return t("Good afternoon");
  return t("Good evening");
}

function statCard(label, value, meta) {
  return `<div class="card stat">
      <div class="label">${ui.escapeHtml(label)}</div>
      <div class="value">${value}</div>
      <div class="meta">${ui.escapeHtml(meta)}</div>
    </div>`;
}

function taskLine(task, { showCourse = true } = {}) {
  const overdue = ui.isOverdue(task.due_date);
  return `<div class="task-row" data-task="${ui.escapeHtml(task.task_id)}">
      <input type="checkbox" data-toggle="true" aria-label="Mark ${ui.escapeHtml(task.title)} as completed" />
      <div style="flex:1;min-width:0">
        <div class="task-title">${ui.escapeHtml(task.title)}</div>
        <div class="task-meta">
          ${showCourse && task.course ? `<span class="badge blue">${ui.escapeHtml(task.course)}</span>` : ""}
          ${ui.priorityBadge(task.priority)}
          ${
            task.due_date
              ? `<span class="${overdue ? "overdue" : ""}">${ui.fmtDate(task.due_date)} &middot; ${ui.relativeDays(task.due_date)}</span>`
              : `<span class="muted">${t("No deadline")}</span>`
          }
        </div>
      </div>
    </div>`;
}

async function load(root) {
  let data;
  try {
    data = await api.dashboard();
  } catch (error) {
    root.innerHTML = `<div class="notice err">${ui.escapeHtml(error.message)}</div>`;
    return;
  }

  const today = data.today_tasks || [];
  const overdue = data.overdue_tasks || [];
  const exams = data.upcoming_exams || [];
  const courses = data.courses || [];
  const summaries = data.summary || {};

  const todaysBlock = today.length
    ? today.map((task) => taskLine(task)).join("")
    : ui.emptyState("Nothing due today", "Your checked-in tasks for today will appear here.");
  const overdueBlock = overdue.length
    ? `<div class="notice err" style="margin-bottom:10px">${t("{n} tasks overdue", { n: overdue.length })}</div>` +
      overdue.map((task) => taskLine(task)).join("")
    : "";

  root.innerHTML = `
    ${ui.pageHead(
      `${greeting()}`,
      t("Today is {date}. {open} open tasks, {documents} documents.", {
        date: ui.fmtDate(data.today),
        open: summaries.open_tasks,
        documents: summaries.documents,
      }),
      `<button class="btn" id="new-task">${t("New task")}</button>
       <button class="btn primary" id="dashboard-ask">${t("Ask the assistant")}</button>`
    )}
    <form class="searchbar" id="dashboard-search" style="margin-bottom:18px">
      <input class="input" id="dashboard-query" placeholder="${ui.escapeHtml(t("Ask your documents, e.g. what should I study before my statistics exam?"))}" maxlength="400" />
      <button class="btn primary" type="submit">${t("Search")}</button>
    </form>

    <div class="grid cols-4">
      ${statCard(t("Documents"), summaries.documents ?? 0, t("indexed by all four systems"))}
      ${statCard(t("Open tasks"), summaries.open_tasks ?? 0, t("{n} completed", { n: summaries.completed_tasks ?? 0 }))}
      ${statCard(t("Overdue"), summaries.overdue_tasks ?? 0, t("tasks past their deadline"))}
      ${statCard(t("Upcoming exams"), summaries.exams_upcoming ?? 0, t("scheduled assessments"))}
    </div>

    <div class="grid cols-2" style="margin-top:16px">
      <div class="card">
        <h2>${t("Today's tasks")}</h2>
        <div id="today-tasks">${todaysBlock}</div>
        ${overdueBlock ? `<h2 style="margin-top:18px">${t("Overdue")}</h2>${overdueBlock}` : ""}
      </div>
      <div class="card">
        <h2>${t("Upcoming deadlines")}</h2>
        ${
          (data.upcoming_deadlines || []).length
            ? data.upcoming_deadlines
                .map(
                  (task) => `<div class="deadline">
                    ${ui.dateChip(task.due_date)}
                    <div style="min-width:0">
                      <div class="task-title">${ui.escapeHtml(task.title)}</div>
                      <div class="task-meta">
                        ${task.course ? `<span class="badge blue">${ui.escapeHtml(task.course)}</span>` : ""}
                        <span>${ui.relativeDays(task.due_date)}</span>
                      </div>
                    </div>
                  </div>`
                )
                .join("")
            : ui.emptyState("No upcoming deadlines", "Add a due date to a task to see it here.")
        }
      </div>
    </div>

    <div class="grid cols-2" style="margin-top:16px">
      <div class="card">
        <h2>${t("Upcoming exams")}</h2>
        ${
          exams.length
            ? exams
                .map(
                  (exam) => `<div class="deadline">
                    ${ui.dateChip(exam.due_date)}
                    <div style="min-width:0;flex:1">
                      <div class="task-title">${ui.escapeHtml(exam.title)}</div>
                      <div class="task-meta">
                        ${exam.course ? `<span class="badge blue">${ui.escapeHtml(exam.course)}</span>` : ""}
                        <span>${ui.fmtDate(exam.due_date)}</span>
                      </div>
                    </div>
                    <button class="btn small" data-exam="${ui.escapeHtml(exam.doc_id)}">${t("View")}</button>
                  </div>`
                )
                .join("")
            : ui.emptyState("No exams scheduled", "Documents in the exam category with a date appear here.")
        }
      </div>
      <div class="card">
        <h2>${t("Courses")}</h2>
        ${
          courses.length
            ? `<table class="table">
                <thead><tr><th>${t("Course")}</th><th class="num">${t("Docs")}</th><th class="num">${t("Open")}</th><th>${t("Next due")}</th></tr></thead>
                <tbody>${courses
                  .map(
                    (course) => `<tr>
                      <td><strong>${ui.escapeHtml(course.course)}</strong></td>
                      <td class="num">${course.documents}</td>
                      <td class="num">${course.open_tasks}</td>
                      <td>${course.next_due ? ui.fmtDate(course.next_due) : '<span class="muted">-</span>'}</td>
                    </tr>`
                  )
                  .join("")}</tbody>
              </table>`
            : ui.emptyState("No courses yet", "Add a course code to a document or task.")
        }
      </div>
    </div>

    <div class="card" style="margin-top:16px">
      <h2>${t("Academic activity")}</h2>
      <div class="metric-hero">
        <div class="m"><div class="v">${summaries.total_queries ?? 0}</div><div class="k">${t("Searches served")}</div></div>
        <div class="m"><div class="v">${summaries.avg_latency_ms ?? 0} ms</div><div class="k">${t("Mean response")}</div></div>
        <div class="m"><div class="v">${summaries.completed_tasks ?? 0}</div><div class="k">${t("Tasks completed")}</div></div>
      </div>
    </div>`;

  root.querySelector("#dashboard-search").addEventListener("submit", (event) => {
    event.preventDefault();
    const query = root.querySelector("#dashboard-query").value.trim();
    if (!query) {
      ui.toast(t("Type a question first"), "error");
      return;
    }
    setSearchQuery(query);
    window.location.hash = "#/search";
  });
  root.querySelector("#dashboard-ask").addEventListener("click", () => {
    window.location.hash = "#/assistant";
  });
  root.querySelector("#new-task").addEventListener("click", () =>
    openTaskForm(null, dashboardCtx, async () => load(root))
  );

  root.querySelectorAll("[data-toggle]").forEach((checkbox) => {
    checkbox.addEventListener("change", async () => {
      const taskId = checkbox.closest("[data-task]").dataset.task;
      try {
        await api.updateTask(taskId, { completed: true });
        ui.toast(`${taskId} completed`, "success");
        await load(root);
      } catch (error) {
        checkbox.checked = false;
        ui.toast(error.message, "error");
      }
    });
  });
  root.querySelectorAll("[data-exam]").forEach((button) => {
    button.addEventListener("click", () => openDocumentView(button.dataset.exam));
  });
}

export async function render(root, ctx) {
  dashboardCtx = ctx;
  root.innerHTML =
    ui.pageHead("Dashboard", t("Loading your academic workspace...")) + ui.skeletonList(4);
  await load(root);
}
