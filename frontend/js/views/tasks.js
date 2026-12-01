// Task and deadline management. Tasks are also indexed as searchable records.

import { api } from "../api.js?v=20261211";
import * as ui from "../ui.js?v=20261211";
import { t } from "../i18n.js?v=20261211";

let context = null;
let state = { filter: "all", course: "" };

function taskFormHtml(task = null, meta = {}) {
  const categories = meta.task_categories || [];
  const priorities = meta.task_priorities || ["low", "medium", "high"];
  const categoryOptions = [`<option value="">${t("Uncategorised")}</option>`]
    .concat(
      categories.map(
        (category) =>
          `<option value="${ui.escapeHtml(category)}"${task?.category === category ? " selected" : ""}>${ui.escapeHtml(
            t(category.replace(/_/g, " "))
          )}</option>`
      )
    )
    .join("");
  const priorityOptions = priorities
    .map(
      (priority) =>
        `<option value="${priority}"${(task?.priority || "medium") === priority ? " selected" : ""}>${t(priority)}</option>`
    )
    .join("");
  return `
    <form id="task-form" class="modal-body" style="display:flex;flex-direction:column;gap:13px">
      <div class="field">
        <label for="task-title">${t("Title")}</label>
        <input class="input" id="task-title" maxlength="160" required
               value="${ui.escapeHtml(task?.title || "")}" placeholder="e.g. Finish the CS320 evaluation table" />
      </div>
      <div class="field">
        <label for="task-description">${t("Details")}</label>
        <textarea class="textarea" id="task-description" rows="3" maxlength="2000"
                  placeholder="${ui.escapeHtml(t("What exactly needs to be done?"))}">${ui.escapeHtml(task?.description || "")}</textarea>
      </div>
      <div class="inline-fields">
        <div class="field">
          <label for="task-course">${t("Course")}</label>
          <input class="input" id="task-course" maxlength="20" value="${ui.escapeHtml(task?.course || "")}" placeholder="CS320" />
        </div>
        <div class="field">
          <label for="task-category">${t("Category")}</label>
          <select class="select" id="task-category">${categoryOptions}</select>
        </div>
        <div class="field">
          <label for="task-priority">${t("Priority")}</label>
          <select class="select" id="task-priority">${priorityOptions}</select>
        </div>
        <div class="field">
          <label for="task-due">${t("Due date")}</label>
          <input class="input" id="task-due" type="date" value="${ui.escapeHtml(task?.due_date || "")}" />
        </div>
      </div>
      ${
        task
          ? `<label class="row small" style="gap:8px"><input type="checkbox" id="task-completed" ${task.completed ? "checked" : ""} /> ${t("Completed")}</label>`
          : ""
      }
      <div class="notice err" id="task-error" style="display:none"></div>
    </form>`;
}

function readTaskForm(root, editing) {
  const get = (id) => root.querySelector(`#${id}`)?.value?.trim() || "";
  const payload = {
    title: get("task-title"),
    description: get("task-description"),
    course: get("task-course") || null,
    category: get("task-category") || null,
    priority: get("task-priority") || "medium",
    due_date: get("task-due") || null,
  };
  if (editing) payload.completed = root.querySelector("#task-completed").checked;
  return payload;
}

export function openTaskForm(task = null, ctxOverride = null, onSaved = null) {
  const meta = (ctxOverride || context)?.meta || {};
  const modal = ui.openModal(task ? t("Edit task") : t("New task"), taskFormHtml(task, meta), {
    footer: `<button class="btn" type="button" data-close>${t("Cancel")}</button>
             <button class="btn primary" type="submit" form="task-form">${task ? t("Save changes") : t("Create task")}</button>`,
  });
  const form = modal.root.querySelector("#task-form");
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const submit = modal.root.querySelector('[type="submit"][form="task-form"]');
    ui.loadingButton(submit, true, "Saving...");
    try {
      const payload = readTaskForm(modal.root, Boolean(task));
      const saved = task ? await api.updateTask(task.task_id, payload) : await api.createTask(payload);
      ui.toast(task ? `Updated ${saved.task_id}` : `Created ${saved.task_id}`, "success");
      modal.close();
      if (onSaved) await onSaved(saved);
      else await reload();
    } catch (error) {
      const box = modal.root.querySelector("#task-error");
      box.textContent = error.message;
      box.style.display = "block";
      ui.toast(error.message, "error");
    } finally {
      ui.loadingButton(submit, false);
    }
  });
}

function renderTaskRow(task) {
  const overdue = !task.completed && ui.isOverdue(task.due_date);
  return `<div class="task-row" data-task="${ui.escapeHtml(task.task_id)}">
      <input type="checkbox" data-toggle="true" ${task.completed ? "checked" : ""}
             aria-label="Mark ${ui.escapeHtml(task.title)} as ${task.completed ? "open" : "completed"}" />
      <div style="flex:1;min-width:0">
        <div class="task-title" style="${task.completed ? "text-decoration:line-through;color:var(--muted)" : ""}">
          ${ui.escapeHtml(task.title)}
        </div>
        <div class="task-meta">
          <span class="badge">${ui.escapeHtml(task.task_id)}</span>
          ${task.course ? `<span class="badge blue">${ui.escapeHtml(task.course)}</span>` : ""}
          ${task.category ? `<span class="badge">${ui.escapeHtml(t(task.category.replace(/_/g, " "))) }</span>` : ""}
          ${ui.priorityBadge(task.priority)}
          ${
            task.due_date
              ? `<span class="${overdue ? "overdue" : ""}">${ui.fmtDate(task.due_date)}${
                  task.completed ? "" : ` &middot; ${ui.relativeDays(task.due_date)}`
                }</span>`
              : `<span class="muted">${t("No deadline")}</span>`
          }
          ${task.completed ? `<span class="badge green">${t("Completed")}</span>` : ""}
        </div>
        ${task.description ? `<div class="small muted" style="margin-top:3px">${ui.escapeHtml(task.description)}</div>` : ""}
      </div>
      <div class="row" style="gap:5px">
        <button class="btn small" data-edit="true">${t("Edit")}</button>
        <button class="btn small danger" data-delete="true">${t("Delete")}</button>
      </div>
    </div>`;
}

async function loadTasks() {
  const host = document.getElementById("task-list");
  if (!host) return;
  host.innerHTML = ui.skeletonList(3);
  const completed =
    state.filter === "open" ? false : state.filter === "completed" ? true : null;
  try {
    const data = await api.listTasks({ completed, course: state.course });
    const openCount = data.tasks.filter((task) => !task.completed).length;
    const counter = document.getElementById("task-count");
    if (counter) counter.textContent = t("{open} open / {total} shown", { open: openCount, total: data.tasks.length });
    if (!data.tasks.length) {
      host.innerHTML = ui.emptyState(
        "No tasks here",
        state.filter === "completed"
          ? "Complete a task and it will appear in this list."
          : "Create a task to start tracking your deadlines."
      );
      return;
    }
    host.innerHTML = `<div class="card">${data.tasks.map(renderTaskRow).join("")}</div>`;
    host.querySelectorAll("[data-task]").forEach((row) => {
      const taskId = row.dataset.task;
      row.querySelector("[data-toggle]").addEventListener("change", async (event) => {
        try {
          await api.updateTask(taskId, { completed: event.target.checked });
          ui.toast(`${taskId} marked ${event.target.checked ? "completed" : "open"}`, "success");
          await loadTasks();
        } catch (error) {
          event.target.checked = !event.target.checked;
          ui.toast(error.message, "error");
        }
      });
      row.querySelector("[data-edit]").addEventListener("click", async () => {
        try {
          const task = await api.getTask(taskId);
          openTaskForm(task);
        } catch (error) {
          ui.toast(error.message, "error");
        }
      });
      row.querySelector("[data-delete]").addEventListener("click", async () => {
        const confirmed = await ui.confirmDialog({
          title: t("Delete {id}?", { id: taskId }),
          message: t("The task will be removed from your workspace and from the search index."),
          confirmLabel: "Delete task",
        });
        if (!confirmed) return;
        try {
          await api.deleteTask(taskId);
          ui.toast(`Deleted ${taskId}`, "success");
          await loadTasks();
        } catch (error) {
          ui.toast(error.message, "error");
        }
      });
    });
  } catch (error) {
    host.innerHTML = `<div class="notice err">${ui.escapeHtml(error.message)}</div>`;
  }
}

async function reload() {
  if (context?.reloadMeta) await context.reloadMeta();
  await loadTasks();
}

export async function render(root, ctx) {
  context = ctx;
  const courses = ctx.meta?.courses || [];
  root.innerHTML = `
    ${ui.pageHead(
      "Tasks and deadlines",
      "Tasks are stored as records and projected into the search index, so questions like \"which tasks are due this week?\" retrieve them alongside documents.",
      `<button class="btn primary" id="new-task">${t("New task")}</button>`
    )}
    <div class="card" style="margin-bottom:16px">
      <div class="row between">
        <div class="method-tabs" role="tablist" aria-label="Task filter">
          ${["all", "open", "completed"]
            .map(
              (filter) =>
                `<button class="method-tab ${state.filter === filter ? "active" : ""}" data-filter="${filter}" role="tab" aria-selected="${state.filter === filter}">${t(filter)}</button>`
            )
            .join("")}
        </div>
        <div class="row">
          <select class="select" id="task-course-filter" style="width:170px">
            <option value="">${t("All courses")}</option>
            ${courses
              .map(
                (course) =>
                  `<option value="${ui.escapeHtml(course)}"${state.course === course ? " selected" : ""}>${ui.escapeHtml(course)}</option>`
              )
              .join("")}
          </select>
          <span class="badge" id="task-count">...</span>
        </div>
      </div>
    </div>
    <div id="task-list"></div>`;

  root.querySelector("#new-task").addEventListener("click", () => openTaskForm(null, ctx));
  root.querySelectorAll("[data-filter]").forEach((button) => {
    button.addEventListener("click", () => {
      state.filter = button.dataset.filter;
      root.querySelectorAll("[data-filter]").forEach((other) => {
        other.classList.toggle("active", other === button);
        other.setAttribute("aria-selected", String(other === button));
      });
      loadTasks();
    });
  });
  root.querySelector("#task-course-filter").addEventListener("change", (event) => {
    state.course = event.target.value;
    loadTasks();
  });

  await loadTasks();
}
