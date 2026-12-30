(() => {
  const tabNames = ["overview", "capture", "tasks", "projects", "notes"];
  const tabButtons = Array.from(document.querySelectorAll("[role='tab'][data-tab]"));
  const tabPanels = new Map(
    tabNames.map((tabName) => [
      tabName,
      document.getElementById(`panel-${tabName}`),
    ]),
  );
  const homePanel = document.getElementById("panel-home");
  const homeHeading = document.getElementById("home-heading");
  const homeLink = document.getElementById("app-brand");
  const appLayout = document.getElementById("app-layout");
  const sidebarToggle = document.getElementById("sidebar-toggle");
  const overviewStatus = document.getElementById("overview-status");
  const overviewProgressText = document.getElementById("overview-progress-text");
  const overviewProgress = document.getElementById("overview-progress");
  const overviewProgressFill = document.getElementById("overview-progress-fill");
  const overviewProjects = document.getElementById("overview-projects");
  const overviewTasks = document.getElementById("overview-tasks");
  const overviewTasksEmpty = document.getElementById("overview-tasks-empty");
  if (appLayout && sidebarToggle) {
    const preferenceKey = "organiser-sidebar-collapsed";
    let isCollapsed = false;
    try {
      isCollapsed = localStorage.getItem(preferenceKey) === "true";
    } catch {}
    const updateSidebarToggle = () => {
      isCollapsed = appLayout.classList.contains("is-collapsed");
      sidebarToggle.setAttribute("aria-expanded", String(!isCollapsed));
      sidebarToggle.setAttribute("aria-label", `${isCollapsed ? "Expand" : "Collapse"} sidebar`);
      sidebarToggle.title = `${isCollapsed ? "Expand" : "Collapse"} sidebar`;
    };
    appLayout.classList.toggle("is-collapsed", isCollapsed);
    updateSidebarToggle();
    sidebarToggle.addEventListener("click", () => {
      appLayout.classList.toggle("is-collapsed");
      updateSidebarToggle();
      try {
        localStorage.setItem(preferenceKey, String(isCollapsed));
      } catch {}
    });
  }
  const tabOpenHooks = new Map(tabNames.map((tabName) => [tabName, new Set()]));
  const toastContainer = document.getElementById("toast-container");
  const composeForm = document.getElementById("compose-form");
  const composeFields = document.getElementById("compose-fields");
  const rawNote = document.getElementById("raw-note");
  const noteDate = document.getElementById("note-date");
  const noteType = document.getElementById("note-type");
  const projectHint = document.getElementById("project-hint");
  const charCount = document.getElementById("char-count");
  const extractButton = document.getElementById("extract-button");
  const extractButtonLabel = document.getElementById("extract-button-label");
  const extractSpinner = document.getElementById("extract-spinner");
  const extractStatus = document.getElementById("extract-status");
  const previewCard = document.getElementById("preview-card");
  const previewProjectName = document.getElementById("preview-project-name");
  const previewTitle = document.getElementById("preview-title");
  const detectedNoteType = document.getElementById("detected-note-type");
  const previewSummary = document.getElementById("preview-summary");
  const noTasksMessage = document.getElementById("no-tasks-message");
  const readyTasksSection = document.getElementById("ready-tasks-section");
  const clarificationTasksSection = document.getElementById(
    "clarification-tasks-section",
  );
  const readyTaskList = document.getElementById("ready-task-list");
  const clarificationTaskList = document.getElementById("clarification-task-list");
  const addTaskButton = document.getElementById("add-task-button");
  const discardPreviewButton = document.getElementById("discard-preview-button");
  const saveNoteButton = document.getElementById("save-note-button");
  const saveConfirmation = document.getElementById("save-confirmation");
  const projectNameOptions = document.getElementById("project-name-options");
  const projectHintOptions = document.getElementById("project-hint-options");
  const tasksProgressText = document.getElementById("tasks-progress-text");
  const tasksProgress = document.getElementById("tasks-progress");
  const tasksProgressFill = document.getElementById("tasks-progress-fill");
  const tasksOverdueCount = document.getElementById("tasks-overdue-count");
  const tasksWaitingCount = document.getElementById("tasks-waiting-count");
  const tasksClarificationCount = document.getElementById("tasks-clarification-count");
  const tasksProjectFilter = document.getElementById("tasks-project-filter");
  const tasksEmptyState = document.getElementById("tasks-empty-state");
  const tasksEmptyHeading = document.getElementById("tasks-empty-heading");
  const tasksEmptyDescription = document.getElementById("tasks-empty-description");
  const tasksEmptyAction = document.getElementById("tasks-empty-action");
  const tasksList = document.getElementById("tasks-list");
  const taskSummaryButtons = Array.from(
    document.querySelectorAll("[data-summary-filter]"),
  );
  const taskFilterButtons = Array.from(
    document.querySelectorAll("[data-task-filter]"),
  );
  const projectsStatus = document.getElementById("projects-status");
  const projectsGrid = document.getElementById("projects-grid");
  const projectsEmptyState = document.getElementById("projects-empty-state");
  const projectDetailPanel = document.getElementById("project-detail-panel");
  const projectDetailHeading = document.getElementById("project-detail-heading");
  const projectOpenTasksButton = document.getElementById("project-open-tasks");
  const projectCloseDetailButton = document.getElementById("project-close-detail");
  const projectDetailLoading = document.getElementById("project-detail-loading");
  const projectDetailError = document.getElementById("project-detail-error");
  const projectDetailSections = document.getElementById("project-detail-sections");
  const linkedTaskCount = document.getElementById("linked-task-count");
  const projectNoteCount = document.getElementById("project-note-count");
  const projectLinkedTasks = document.getElementById("project-linked-tasks");
  const projectNoteSummaries = document.getElementById("project-note-summaries");
  const notesStatus = document.getElementById("notes-status");
  const notesList = document.getElementById("notes-list");
  const notesEmptyState = document.getElementById("notes-empty-state");
  let existingProjectNamesPromise = null;
  let currentDraft = null;
  let taskRowElements = new Map();
  let isExtracting = false;
  let isSaving = false;
  let tasks = [];
  let projects = [];
  let taskSummary = null;
  let overviewRequestNumber = 0;
  let currentTaskFilter = "all";
  let selectedProjectId = "";
  let editingTaskId = null;
  let expandedQuoteTaskId = null;
  let savingTaskId = null;
  let taskRequestNumber = 0;
  let projectSummaries = [];
  let projectCardButtons = new Map();
  let activeProjectId = null;
  let projectListRequestNumber = 0;
  let projectDetailRequestNumber = 0;
  let hasLoadedProjectList = false;
  let savedNotes = [];
  const expandedNoteIds = new Set();
  const deletingNoteIds = new Set();
  let notesRequestNumber = 0;

  if (
    tabButtons.length !== tabNames.length ||
    [
      homePanel,
      homeHeading,
      homeLink,
      appLayout,
      sidebarToggle,
      overviewStatus,
      overviewProgressText,
      overviewProgress,
      overviewProgressFill,
      overviewProjects,
      overviewTasks,
      overviewTasksEmpty,
      toastContainer,
      composeForm,
      composeFields,
      rawNote,
      noteDate,
      noteType,
      projectHint,
      charCount,
      extractButton,
      extractButtonLabel,
      extractSpinner,
      extractStatus,
      previewCard,
      previewProjectName,
      previewTitle,
      detectedNoteType,
      previewSummary,
      noTasksMessage,
      readyTasksSection,
      clarificationTasksSection,
      readyTaskList,
      clarificationTaskList,
      addTaskButton,
      discardPreviewButton,
      saveNoteButton,
      saveConfirmation,
      projectNameOptions,
      projectHintOptions,
      tasksProgressText,
      tasksProgress,
      tasksProgressFill,
      tasksOverdueCount,
      tasksWaitingCount,
      tasksClarificationCount,
      tasksProjectFilter,
      tasksEmptyState,
      tasksEmptyHeading,
      tasksEmptyDescription,
      tasksEmptyAction,
      tasksList,
      projectsStatus,
      projectsGrid,
      projectsEmptyState,
      projectDetailPanel,
      projectDetailHeading,
      projectOpenTasksButton,
      projectCloseDetailButton,
      projectDetailLoading,
      projectDetailError,
      projectDetailSections,
      linkedTaskCount,
      projectNoteCount,
      projectLinkedTasks,
      projectNoteSummaries,
      notesStatus,
      notesList,
      notesEmptyState,
    ].some((element) => !element)
  ) {
    throw new Error("The organiser shell is missing required elements.");
  }

  function showToast(message, type = "info") {
    const toast = document.createElement("div");
    const text = document.createElement("span");
    const dismissButton = document.createElement("button");

    toast.className = `toast toast--${type}`;
    toast.setAttribute("role", type === "error" ? "alert" : "status");
    text.textContent = String(message);

    dismissButton.className = "toast-dismiss";
    dismissButton.type = "button";
    dismissButton.setAttribute("aria-label", "Dismiss notification");
    dismissButton.textContent = "×";
    dismissButton.addEventListener("click", () => toast.remove());

    toast.append(text, dismissButton);
    toastContainer.append(toast);
    window.setTimeout(() => toast.remove(), 6000);
  }

  async function apiFetch(url, options = {}) {
    const headers = new Headers(options.headers || {});
    if (!headers.has("Accept")) {
      headers.set("Accept", "application/json");
    }
    if (options.body && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }

    const response = await fetch(url, { ...options, headers });
    let responseBody = null;

    if (response.status !== 204) {
      const contentType = response.headers.get("content-type") || "";
      responseBody = contentType.includes("application/json")
        ? await response.json()
        : await response.text();
    }

    if (!response.ok) {
      const detail =
        responseBody && typeof responseBody === "object" && "detail" in responseBody
          ? responseBody.detail
          : responseBody;
      const message =
        typeof detail === "string"
          ? detail
          : detail
            ? JSON.stringify(detail)
            : `Request failed with status ${response.status}`;
      throw new Error(message);
    }

    return responseBody;
  }

  function getLocalDateString() {
    const today = new Date();
    const year = today.getFullYear();
    const month = String(today.getMonth() + 1).padStart(2, "0");
    const day = String(today.getDate()).padStart(2, "0");
    return `${year}-${month}-${day}`;
  }

  function updateCharacterCount() {
    const length = Array.from(rawNote.value).length;
    charCount.textContent = `${length.toLocaleString("en-US")} / 8,000`;
    charCount.classList.toggle("is-warning", length >= 7200);
    charCount.classList.toggle("is-over-limit", length > 8000);
    charCount.setAttribute("aria-label", `${length} of 8000 characters`);
  }

  function populateProjectDatalists(projectNames) {
    projectNameOptions.replaceChildren();
    projectHintOptions.replaceChildren();
    for (const name of projectNames) {
      for (const datalist of [projectNameOptions, projectHintOptions]) {
        const option = document.createElement("option");
        option.value = name;
        datalist.append(option);
      }
    }
  }

  async function loadExistingProjectNames() {
    if (!existingProjectNamesPromise) {
      existingProjectNamesPromise = apiFetch("/api/projects")
        .then((response) => {
          const names = Array.isArray(response?.projects)
            ? response.projects
                .map((project) => project?.name)
                .filter((name) => typeof name === "string" && name.trim())
            : [];
          const uniqueNames = [...new Set(names)];
          populateProjectDatalists(uniqueNames);
          return uniqueNames;
        })
        .catch(() => {
          existingProjectNamesPromise = null;
          return [];
        });
    }
    return existingProjectNamesPromise;
  }

  function setPreviewBusy(busy) {
    for (const control of previewCard.querySelectorAll("input, textarea, select, button")) {
      control.disabled = busy;
    }
    saveNoteButton.disabled = busy;
  }

  function createLabeledControl(labelText, control, className = "") {
    const label = document.createElement("label");
    const caption = document.createElement("span");
    label.className = `task-field ${className}`.trim();
    caption.textContent = labelText;
    label.append(caption, control);
    return label;
  }

  function isNeedsClarification(task) {
    return task.is_ambiguous === true || !String(task.owner ?? "").trim();
  }

  function updateTaskGroups() {
    const readyTasks = [];
    const clarificationTasks = [];

    for (const task of currentDraft.action_items) {
      (isNeedsClarification(task) ? clarificationTasks : readyTasks).push(task);
    }

    for (const task of readyTasks) {
      readyTaskList.append(taskRowElements.get(task));
    }
    for (const task of clarificationTasks) {
      clarificationTaskList.append(taskRowElements.get(task));
    }

    noTasksMessage.hidden = currentDraft.action_items.length !== 0;
    readyTasksSection.hidden = readyTasks.length === 0;
    clarificationTasksSection.hidden = clarificationTasks.length === 0;
  }

  function createPreviewTaskRow(task) {
    const row = document.createElement("article");
    const fields = document.createElement("div");
    const taskInput = document.createElement("input");
    const ownerInput = document.createElement("input");
    const dueDateInput = document.createElement("input");
    const prioritySelect = document.createElement("select");
    const ambiguityLabel = document.createElement("label");
    const ambiguityCheckbox = document.createElement("input");
    const ambiguityText = document.createElement("span");
    const removeButton = document.createElement("button");
    const taskHeader = document.createElement("div");
    const taskCaption = document.createElement("span");
    const taskField = document.createElement("label");

    row.className = "task-editor";
    fields.className = "task-editor-fields";

    taskCaption.textContent = "Task";
    taskField.className = "task-field task-description-field";
    taskInput.type = "text";
    taskInput.value = task.task ?? "";
    taskInput.autocomplete = "off";
    taskInput.addEventListener("input", () => {
      task.task = taskInput.value;
    });
    taskField.append(taskCaption, taskInput);

    ownerInput.type = "text";
    ownerInput.value = task.owner ?? "";
    ownerInput.autocomplete = "off";
    ownerInput.addEventListener("input", () => {
      task.owner = ownerInput.value;
    });
    ownerInput.addEventListener("change", updateTaskGroups);

    dueDateInput.type = "date";
    dueDateInput.value = task.due_date ?? "";
    dueDateInput.addEventListener("input", () => {
      task.due_date = dueDateInput.value;
    });

    for (const value of ["low", "medium", "high"]) {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = value[0].toUpperCase() + value.slice(1);
      prioritySelect.append(option);
    }
    prioritySelect.value = task.priority;
    const updatePriority = () => {
      task.priority = prioritySelect.value;
    };
    prioritySelect.addEventListener("input", updatePriority);
    prioritySelect.addEventListener("change", updatePriority);

    ambiguityLabel.className = "ambiguity-control";
    ambiguityCheckbox.type = "checkbox";
    ambiguityCheckbox.checked = task.is_ambiguous === true;
    ambiguityCheckbox.addEventListener("input", () => {
      task.is_ambiguous = ambiguityCheckbox.checked;
    });
    ambiguityCheckbox.addEventListener("change", updateTaskGroups);
    ambiguityText.textContent = "Needs clarification";
    ambiguityLabel.append(ambiguityCheckbox, ambiguityText);

    taskHeader.className = "task-editor-header";
    removeButton.className = "remove-task-button";
    removeButton.type = "button";
    removeButton.setAttribute("aria-label", "Remove task");
    removeButton.textContent = "×";
    removeButton.addEventListener("click", () => {
      currentDraft.action_items = currentDraft.action_items.filter(
        (item) => item !== task,
      );
      taskRowElements.delete(task);
      row.remove();
      updateTaskGroups();
    });
    taskHeader.append(taskField, removeButton);

    fields.append(
      createLabeledControl("Owner", ownerInput),
      createLabeledControl("Due date", dueDateInput),
      createLabeledControl("Priority", prioritySelect),
      ambiguityLabel,
    );

    row.append(taskHeader, fields);

    if (task.raw_date_phrase) {
      const datePhrase = document.createElement("p");
      const phraseLabel = document.createElement("span");
      const phrase = document.createElement("span");
      datePhrase.className = "date-phrase";
      phraseLabel.className = "date-phrase-label";
      phraseLabel.textContent = "Date phrase";
      phrase.className = "date-phrase-pill";
      phrase.textContent = task.raw_date_phrase;
      datePhrase.append(phraseLabel, phrase);
      row.append(datePhrase);
    }

    const quote = document.createElement("blockquote");
    quote.className = "source-quote";
    quote.textContent = task.source_quote ?? "";
    row.append(quote);
    return row;
  }

  function renderTaskRows() {
    taskRowElements = new Map();
    readyTaskList.replaceChildren();
    clarificationTaskList.replaceChildren();

    for (const task of currentDraft.action_items) {
      const row = createPreviewTaskRow(task);
      taskRowElements.set(task, row);
    }
    updateTaskGroups();
  }

  function renderPreview(result) {
    currentDraft = {
      title: result.title,
      project_name: result.project_name,
      detected_note_type: result.detected_note_type,
      summary: result.summary,
      action_items: result.action_items.map((task) => ({
        task: task.task,
        owner: task.owner,
        due_date: task.due_date,
        raw_date_phrase: task.raw_date_phrase,
        priority: task.priority,
        is_ambiguous: task.is_ambiguous,
        source_quote: task.source_quote,
      })),
    };

    previewTitle.value = currentDraft.title;
    previewProjectName.value = currentDraft.project_name;
    previewSummary.value = currentDraft.summary;
    detectedNoteType.textContent = currentDraft.detected_note_type.replaceAll("_", " ");
    previewCard.hidden = false;
    saveConfirmation.hidden = true;
    renderTaskRows();
    previewCard.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function setExtractionBusy(busy) {
    composeFields.disabled = busy;
    extractButton.disabled = busy;
    extractSpinner.hidden = !busy;
    extractButtonLabel.textContent = busy
      ? "Extracting…"
      : "Extract Action Items";
    extractStatus.hidden = !busy;
    composeForm.setAttribute("aria-busy", String(busy));
  }

  function trimmed(value) {
    return String(value ?? "").trim();
  }

  function createSavePayload() {
    return {
      raw_text: rawNote.value.trim(),
      title: trimmed(currentDraft.title),
      project_name: trimmed(currentDraft.project_name) || "General / Unassigned",
      note_date: noteDate.value,
      note_type: currentDraft.detected_note_type,
      summary: trimmed(currentDraft.summary),
      action_items: currentDraft.action_items.map((task) => ({
        task: trimmed(task.task),
        owner: trimmed(task.owner) || null,
        due_date: trimmed(task.due_date) || null,
        raw_date_phrase: trimmed(task.raw_date_phrase) || null,
        priority: task.priority,
        is_ambiguous: task.is_ambiguous === true,
        source_quote: trimmed(task.source_quote),
      })),
    };
  }

  function isTaskNeedsClarification(task) {
    return task.is_ambiguous === true || task.owner === null;
  }

  function isTaskOverdue(task, today = getLocalDateString()) {
    return (
      task.status === "open" &&
      typeof task.due_date === "string" &&
      task.due_date < today
    );
  }

  function getVisibleTasks() {
    const today = getLocalDateString();
    const visibleTasks = tasks.filter((task) => {
      if (
        selectedProjectId &&
        String(task.project_id) !== selectedProjectId
      ) {
        return false;
      }
      switch (currentTaskFilter) {
        case "me":
          return task.owner === "Me";
        case "waiting_on":
          return task.owner !== null && task.owner !== "Me";
        case "needs_clarification":
          return isTaskNeedsClarification(task);
        case "done":
          return task.status === "done";
        case "overdue":
          return isTaskOverdue(task, today);
        default:
          return true;
      }
    });

    return visibleTasks.sort((left, right) => {
      const leftDone = left.status === "done";
      const rightDone = right.status === "done";
      if (leftDone !== rightDone) {
        return leftDone ? 1 : -1;
      }
      if (!leftDone) {
        const leftOverdue = isTaskOverdue(left, today);
        const rightOverdue = isTaskOverdue(right, today);
        if (leftOverdue !== rightOverdue) {
          return leftOverdue ? -1 : 1;
        }
        if (left.due_date !== right.due_date) {
          if (!left.due_date) {
            return 1;
          }
          if (!right.due_date) {
            return -1;
          }
          return left.due_date.localeCompare(right.due_date);
        }
      }
      return left.id - right.id;
    });
  }

  function createTaskBadge(text, className = "") {
    const badge = document.createElement("span");
    badge.className = `task-badge ${className}`.trim();
    badge.textContent = text;
    return badge;
  }

  function createTaskDetails(labelText, value) {
    const item = document.createElement("p");
    const label = document.createElement("strong");
    const text = document.createElement("span");
    label.textContent = labelText;
    text.textContent = String(value ?? "");
    item.append(label, text);
    return item;
  }

  function createTaskEditor(task, row) {
    const drawer = document.createElement("div");
    const fields = document.createElement("div");
    const ownerInput = document.createElement("input");
    const dueDateInput = document.createElement("input");
    const prioritySelect = document.createElement("select");
    const projectSelect = document.createElement("select");
    const clarificationLabel = document.createElement("label");
    const clarificationCheckbox = document.createElement("input");
    const clarificationText = document.createElement("span");
    const actions = document.createElement("div");
    const saveButton = document.createElement("button");
    const cancelButton = document.createElement("button");

    drawer.className = "task-inline-editor";
    fields.className = "task-inline-editor-fields";
    ownerInput.type = "text";
    ownerInput.value = task.owner ?? "";
    ownerInput.autocomplete = "off";
    dueDateInput.type = "date";
    dueDateInput.value = task.due_date ?? "";
    for (const value of ["low", "medium", "high"]) {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = value[0].toUpperCase() + value.slice(1);
      prioritySelect.append(option);
    }
    prioritySelect.value = task.priority;
    for (const project of projects) {
      const option = document.createElement("option");
      option.value = String(project.id);
      option.textContent = project.name;
      projectSelect.append(option);
    }
    projectSelect.value = String(task.project_id);
    clarificationLabel.className = "task-clarification-control";
    clarificationCheckbox.type = "checkbox";
    clarificationCheckbox.checked = task.is_ambiguous === true;
    clarificationText.textContent = "Needs clarification";
    clarificationLabel.append(clarificationCheckbox, clarificationText);
    fields.append(
      createLabeledControl("Owner", ownerInput, "task-inline-field"),
      createLabeledControl("Due date", dueDateInput, "task-inline-field"),
      createLabeledControl("Priority", prioritySelect, "task-inline-field"),
      createLabeledControl("Project", projectSelect, "task-inline-field"),
      clarificationLabel,
    );

    actions.className = "task-inline-editor-actions";
    saveButton.className = "primary-button";
    saveButton.type = "button";
    saveButton.textContent = "Save";
    cancelButton.className = "secondary-button";
    cancelButton.type = "button";
    cancelButton.textContent = "Cancel";

    const setSaving = (isSavingNow) => {
      for (const control of drawer.querySelectorAll("input, select")) {
        control.disabled = isSavingNow;
      }
      saveButton.disabled = isSavingNow;
      cancelButton.disabled = isSavingNow;
    };

    saveButton.addEventListener("click", async () => {
      if (savingTaskId === task.id) {
        return;
      }
      const update = {};
      const owner = ownerInput.value.trim() || null;
      const dueDate = dueDateInput.value || null;
      const projectId = Number(projectSelect.value);
      if (owner !== task.owner) {
        update.owner = owner;
      }
      if (dueDate !== task.due_date) {
        update.due_date = dueDate;
      }
      if (prioritySelect.value !== task.priority) {
        update.priority = prioritySelect.value;
      }
      if (clarificationCheckbox.checked !== (task.is_ambiguous === true)) {
        update.is_ambiguous = clarificationCheckbox.checked;
      }
      if (projectId !== task.project_id) {
        update.project_id = projectId;
      }
      if (Object.keys(update).length === 0) {
        editingTaskId = null;
        renderTasks();
        return;
      }

      savingTaskId = task.id;
      setSaving(true);
      try {
        await apiFetch(`/api/tasks/${task.id}`, {
          method: "PATCH",
          body: JSON.stringify(update),
        });
        editingTaskId = null;
        expandedQuoteTaskId = null;
        await loadTasksAndProjects();
      } catch (error) {
        showToast(
          `Could not save task: ${error instanceof Error ? error.message : String(error)}`,
          "error",
        );
      } finally {
        savingTaskId = null;
        if (row.isConnected && editingTaskId === task.id) {
          setSaving(false);
        }
      }
    });
    cancelButton.addEventListener("click", () => {
      if (savingTaskId !== task.id) {
        editingTaskId = null;
        renderTasks();
      }
    });
    actions.append(saveButton, cancelButton);
    drawer.append(fields, actions);
    return drawer;
  }

  function createSavedTaskRow(task) {
    const row = document.createElement("article");
    const main = document.createElement("div");
    const checkboxLabel = document.createElement("label");
    const checkbox = document.createElement("input");
    const checkboxCaption = document.createElement("span");
    const content = document.createElement("div");
    const title = document.createElement("p");
    const metadata = document.createElement("div");
    const actions = document.createElement("div");
    const editButton = document.createElement("button");
    const quoteButton = document.createElement("button");
    const deleteButton = document.createElement("button");

    row.className = `task-row${task.status === "done" ? " task-row--done" : ""}`;
    main.className = "task-row-main";
    checkboxLabel.className = "task-done-control";
    checkbox.type = "checkbox";
    checkbox.checked = task.status === "done";
    checkbox.setAttribute(
      "aria-label",
      `${checkbox.checked ? "Mark open" : "Mark done"}: ${task.task}`,
    );
    checkbox.addEventListener("change", async () => {
      const previousStatus = task.status;
      checkbox.disabled = true;
      try {
        await apiFetch(`/api/tasks/${task.id}`, {
          method: "PATCH",
          body: JSON.stringify({
            status: checkbox.checked ? "done" : "open",
          }),
        });
        await loadTasksAndProjects();
      } catch (error) {
        checkbox.checked = previousStatus === "done";
        checkbox.disabled = false;
        showToast(
          `Could not update task: ${error instanceof Error ? error.message : String(error)}`,
          "error",
        );
      }
    });
    checkboxCaption.textContent = "Done";
    checkboxLabel.append(checkbox, checkboxCaption);

    content.className = "task-row-content";
    title.className = "task-row-title";
    title.textContent = task.task;
    metadata.className = "task-row-metadata";
    metadata.append(
      createTaskBadge(task.project_name, "task-badge--project"),
      createTaskBadge(
        task.owner === null ? "Unassigned" : task.owner,
        task.owner === null ? "task-badge--amber" : "",
      ),
      createTaskBadge(
        task.due_date ?? "No due date",
        isTaskOverdue(task) ? "task-badge--overdue" : "",
      ),
      createTaskBadge(
        task.priority,
        `task-badge--priority task-badge--${task.priority}`,
      ),
    );
    if (isTaskNeedsClarification(task)) {
      metadata.append(createTaskBadge("Needs clarification", "task-badge--amber"));
    }
    content.append(title, metadata);

    actions.className = "task-row-actions";
    for (const [button, label, className] of [
      [editButton, "Edit", "task-row-action"],
      [quoteButton, "Quote", "task-row-action"],
      [deleteButton, "Delete", "task-row-action task-row-action--delete"],
    ]) {
      button.type = "button";
      button.className = className;
      button.textContent = label;
      actions.append(button);
    }
    editButton.setAttribute("aria-expanded", String(editingTaskId === task.id));
    editButton.addEventListener("click", () => {
      editingTaskId = editingTaskId === task.id ? null : task.id;
      renderTasks();
    });
    quoteButton.setAttribute(
      "aria-expanded",
      String(expandedQuoteTaskId === task.id),
    );
    quoteButton.addEventListener("click", () => {
      expandedQuoteTaskId = expandedQuoteTaskId === task.id ? null : task.id;
      renderTasks();
    });
    deleteButton.addEventListener("click", async () => {
      if (!window.confirm("Delete this task? This cannot be undone.")) {
        return;
      }
      deleteButton.disabled = true;
      try {
        await apiFetch(`/api/tasks/${task.id}`, { method: "DELETE" });
        if (editingTaskId === task.id) {
          editingTaskId = null;
        }
        await loadTasksAndProjects();
      } catch (error) {
        deleteButton.disabled = false;
        showToast(
          `Could not delete task: ${error instanceof Error ? error.message : String(error)}`,
          "error",
        );
      }
    });
    main.append(checkboxLabel, content, actions);
    row.append(main);

    if (editingTaskId === task.id) {
      row.append(createTaskEditor(task, row));
    }
    if (expandedQuoteTaskId === task.id) {
      const details = document.createElement("div");
      details.className = "task-quote-details";
      details.append(
        createTaskDetails("Source quote", task.source_quote),
        createTaskDetails("Note", task.note_title),
      );
      if (task.raw_date_phrase) {
        details.append(createTaskDetails("Date phrase", task.raw_date_phrase));
      }
      row.append(details);
    }
    return row;
  }

  function updateTaskFilterState() {
    for (const button of taskFilterButtons) {
      const active = button.dataset.taskFilter === currentTaskFilter;
      button.setAttribute("aria-pressed", String(active));
    }
    for (const button of taskSummaryButtons) {
      const active = button.dataset.summaryFilter === currentTaskFilter;
      button.setAttribute("aria-pressed", String(active));
    }
  }

  function renderTasks() {
    if (!taskSummary) {
      return;
    }
    const { total, done, overdue, waiting_on, needs_clarification } = taskSummary;
    const percentage = total === 0 ? 0 : Math.round((done / total) * 100);
    tasksProgressText.textContent = `${done} / ${total} done · ${percentage}%`;
    tasksProgress.setAttribute("aria-valuemax", String(total));
    tasksProgress.setAttribute("aria-valuenow", String(done));
    tasksProgressFill.style.width = `${percentage}%`;
    tasksOverdueCount.textContent = String(overdue);
    tasksWaitingCount.textContent = String(waiting_on);
    tasksClarificationCount.textContent = String(needs_clarification);
    updateTaskFilterState();
    tasksList.replaceChildren();

    const visibleTasks = getVisibleTasks();
    tasksEmptyState.hidden = visibleTasks.length > 0;
    if (visibleTasks.length === 0) {
      const noTasksAtAll = total === 0;
      tasksEmptyHeading.textContent = noTasksAtAll
        ? "No tasks yet"
        : "No tasks match these filters";
      tasksEmptyDescription.textContent = noTasksAtAll
        ? "Capture a note to extract your first action items."
        : "Change a filter or project to see more tasks.";
      tasksEmptyAction.textContent = noTasksAtAll
        ? "Go to Capture"
        : "Show All Tasks";
      tasksEmptyAction.dataset.emptyAction = noTasksAtAll ? "capture" : "all";
      return;
    }
    for (const task of visibleTasks) {
      tasksList.append(createSavedTaskRow(task));
    }
  }

  function renderProjectOptions() {
    const selectedExists =
      !selectedProjectId ||
      projects.some((project) => String(project.id) === selectedProjectId);
    if (!selectedExists) {
      selectedProjectId = "";
    }
    tasksProjectFilter.replaceChildren();
    const allProjectsOption = document.createElement("option");
    allProjectsOption.value = "";
    allProjectsOption.textContent = "All projects";
    tasksProjectFilter.append(allProjectsOption);
    for (const project of projects) {
      const option = document.createElement("option");
      option.value = String(project.id);
      option.textContent = project.name;
      tasksProjectFilter.append(option);
    }
    tasksProjectFilter.value = selectedProjectId;
  }

  async function loadTasksAndProjects() {
    const requestNumber = ++taskRequestNumber;
    tasksList.setAttribute("aria-busy", "true");
    try {
      const [taskResponse, projectResponse] = await Promise.all([
        apiFetch("/api/tasks"),
        apiFetch("/api/projects"),
      ]);
      if (
        !Array.isArray(taskResponse?.tasks) ||
        !Array.isArray(projectResponse?.projects) ||
        !taskResponse?.summary
      ) {
        throw new Error("The organiser returned an invalid task response.");
      }
      if (requestNumber !== taskRequestNumber) {
        return;
      }
      tasks = taskResponse.tasks;
      taskSummary = taskResponse.summary;
      projects = projectResponse.projects;
      renderProjectOptions();
      renderTasks();
    } catch (error) {
      if (requestNumber === taskRequestNumber) {
        showToast(
          `Could not load tasks: ${error instanceof Error ? error.message : String(error)}`,
          "error",
        );
      }
    } finally {
      if (requestNumber === taskRequestNumber) {
        tasksList.setAttribute("aria-busy", "false");
      }
    }
  }

  function sortProjectSummaries(items) {
    return [...items].sort((left, right) => {
      const leftIsGeneral = left.name === "General / Unassigned";
      const rightIsGeneral = right.name === "General / Unassigned";
      if (leftIsGeneral !== rightIsGeneral) {
        return leftIsGeneral ? 1 : -1;
      }
      if (!leftIsGeneral && left.next_due_date !== right.next_due_date) {
        if (!left.next_due_date) {
          return 1;
        }
        if (!right.next_due_date) {
          return -1;
        }
        return left.next_due_date.localeCompare(right.next_due_date);
      }
      return left.name.localeCompare(right.name, undefined, {
        sensitivity: "base",
      });
    });
  }

  function renderOverviewProjects(projectItems) {
    overviewProjects.replaceChildren();
    const namedProjects = projectItems.filter(
      (project) => project.name !== "General / Unassigned",
    );
    const candidates = (namedProjects.length > 0 ? namedProjects : projectItems)
      .filter((project) => project.open_tasks > 0)
      .sort((left, right) => {
        if (left.next_due_date !== right.next_due_date) {
          if (!left.next_due_date) {
            return 1;
          }
          if (!right.next_due_date) {
            return -1;
          }
          return left.next_due_date.localeCompare(right.next_due_date);
        }
        return right.open_tasks - left.open_tasks;
      })
      .slice(0, 4);

    if (candidates.length === 0) {
      const empty = document.createElement("p");
      empty.className = "status-text";
      empty.textContent = "No active projects yet. Capture a note to get started.";
      overviewProjects.append(empty);
      return;
    }

    for (const project of candidates) {
      const card = document.createElement("article");
      const heading = document.createElement("div");
      const openProjectButton = document.createElement("button");
      const tasksButton = document.createElement("button");
      const progressLabel = document.createElement("span");
      const progress = document.createElement("div");
      const progressFill = document.createElement("div");
      const metrics = document.createElement("div");
      const percentage =
        project.total_tasks === 0
          ? 0
          : Math.round((project.done_tasks / project.total_tasks) * 100);

      card.className = "overview-project-card";
      heading.className = "overview-project-heading";
      openProjectButton.className = "overview-project-title";
      openProjectButton.type = "button";
      openProjectButton.textContent = project.name;
      openProjectButton.addEventListener("click", () => {
        activeProjectId = project.id;
        switchTab("projects");
      });
      tasksButton.className = "secondary-button overview-project-tasks";
      tasksButton.type = "button";
      tasksButton.textContent = "Tasks";
      tasksButton.addEventListener("click", () => {
        openTasksForProject(project.id);
      });
      heading.append(openProjectButton, tasksButton);

      progressLabel.className = "project-card-progress-label mono";
      progressLabel.textContent =
        `${project.done_tasks} / ${project.total_tasks} done · ${percentage}%`;
      progress.className = "project-card-progress";
      progress.setAttribute("role", "progressbar");
      progress.setAttribute("aria-label", `${project.name} completion`);
      progress.setAttribute("aria-valuemin", "0");
      progress.setAttribute("aria-valuemax", String(project.total_tasks));
      progress.setAttribute("aria-valuenow", String(project.done_tasks));
      progressFill.className = "project-card-progress-fill";
      progressFill.style.width = `${percentage}%`;
      progress.append(progressFill);

      metrics.className = "project-card-metrics";
      metrics.append(
        createProjectMetric("Open", project.open_tasks),
        createProjectMetric(
          "Unclear",
          project.needs_clarification_count,
          project.needs_clarification_count > 0 ? "project-metric--unclear" : "",
        ),
      );
      card.append(heading, progressLabel, progress, metrics);
      overviewProjects.append(card);
    }
  }

  function createOverviewTaskRow(task, today) {
    const row = document.createElement("article");
    const checkboxLabel = document.createElement("label");
    const checkbox = document.createElement("input");
    const content = document.createElement("div");
    const title = document.createElement("p");
    const metadata = document.createElement("div");
    const dueState = task.due_date < today ? "Overdue" : "Today";
    const dueClass =
      dueState === "Overdue" ? "task-badge--overdue" : "task-badge--today";

    row.className = "overview-task-row";
    checkboxLabel.className = "task-done-control";
    checkbox.type = "checkbox";
    checkbox.setAttribute("aria-label", `Mark done: ${task.task}`);
    checkbox.addEventListener("change", async () => {
      checkbox.disabled = true;
      try {
        await apiFetch(`/api/tasks/${task.id}`, {
          method: "PATCH",
          body: JSON.stringify({ status: checkbox.checked ? "done" : "open" }),
        });
        await loadOverview();
      } catch (error) {
        checkbox.checked = false;
        checkbox.disabled = false;
        showToast(
          `Could not update task: ${error instanceof Error ? error.message : String(error)}`,
          "error",
        );
      }
    });
    checkboxLabel.append(checkbox, document.createTextNode("Done"));
    content.className = "overview-task-content";
    title.className = "task-row-title";
    title.textContent = task.task;
    metadata.className = "task-row-metadata";
    metadata.append(
      createTaskBadge(dueState, dueClass),
      createTaskBadge(task.project_name),
      createTaskBadge(task.due_date),
    );
    if (isNeedsClarification(task)) {
      metadata.append(createTaskBadge("Needs clarification", "task-badge--amber"));
    }
    content.append(title, metadata);
    row.append(checkboxLabel, content);
    return row;
  }

  function renderOverview(taskResponse, projectResponse) {
    const summary = taskResponse.summary;
    const total = summary.total;
    const done = summary.done;
    const percentage = total === 0 ? 0 : Math.round((done / total) * 100);
    overviewProgressText.textContent = `${done} / ${total} done · ${percentage}%`;
    overviewProgress.setAttribute("aria-valuemax", String(total));
    overviewProgress.setAttribute("aria-valuenow", String(done));
    overviewProgressFill.style.width = `${percentage}%`;

    if (summary.open === 0) {
      overviewStatus.textContent = "All caught up — no open tasks.";
    } else if (summary.overdue > 0) {
      overviewStatus.textContent =
        `${summary.overdue} overdue ${summary.overdue === 1 ? "task" : "tasks"} need attention.`;
    } else if (summary.needs_clarification > 0) {
      overviewStatus.textContent =
        `${summary.needs_clarification} ${summary.needs_clarification === 1 ? "task needs" : "tasks need"} clarification.`;
    } else {
      overviewStatus.textContent =
        `${summary.open} open ${summary.open === 1 ? "task" : "tasks"} to focus on.`;
    }

    renderOverviewProjects(projectResponse.projects);
    const today = getLocalDateString();
    const dueTasks = taskResponse.tasks
      .filter(
        (task) =>
          task.status === "open" &&
          typeof task.due_date === "string" &&
          task.due_date <= today,
      )
      .sort((left, right) => left.due_date.localeCompare(right.due_date));
    overviewTasks.replaceChildren();
    overviewTasksEmpty.hidden = dueTasks.length > 0;
    for (const task of dueTasks) {
      overviewTasks.append(createOverviewTaskRow(task, today));
    }
  }

  async function loadOverview() {
    const requestNumber = ++overviewRequestNumber;
    overviewStatus.textContent = "Loading your workspace…";
    overviewTasks.setAttribute("aria-busy", "true");
    try {
      const [taskResponse, projectResponse] = await Promise.all([
        apiFetch("/api/tasks"),
        apiFetch("/api/projects"),
      ]);
      if (
        !Array.isArray(taskResponse?.tasks) ||
        !taskResponse?.summary ||
        !Array.isArray(projectResponse?.projects)
      ) {
        throw new Error("The organiser returned invalid overview data.");
      }
      if (requestNumber !== overviewRequestNumber) {
        return;
      }
      renderOverview(taskResponse, projectResponse);
    } catch (error) {
      if (requestNumber === overviewRequestNumber) {
        overviewStatus.textContent =
          `Could not load overview: ${error instanceof Error ? error.message : String(error)}`;
      }
    } finally {
      if (requestNumber === overviewRequestNumber) {
        overviewTasks.setAttribute("aria-busy", "false");
      }
    }
  }

  function updateProjectCardStates() {
    for (const [projectId, button] of projectCardButtons) {
      const isOpen = projectId === activeProjectId;
      button.setAttribute("aria-pressed", String(isOpen));
      button.setAttribute("aria-expanded", String(isOpen));
    }
  }

  function createProjectCard(project) {
    const button = document.createElement("button");
    const heading = document.createElement("span");
    const progressLabel = document.createElement("span");
    const progress = document.createElement("span");
    const progressFill = document.createElement("span");
    const metrics = document.createElement("span");
    const dueDate = document.createElement("span");
    const percentage =
      project.total_tasks === 0
        ? 0
        : Math.round((project.done_tasks / project.total_tasks) * 100);
    const isOverdue =
      project.open_tasks > 0 &&
      project.next_due_date !== null &&
      project.next_due_date < getLocalDateString();

    button.type = "button";
    button.className = "project-card";
    button.setAttribute("aria-controls", "project-detail-panel");
    button.dataset.projectId = String(project.id);
    button.addEventListener("click", () => {
      if (activeProjectId === project.id) {
        closeProjectDetail();
      } else {
        loadProjectDetails(project, { scrollIntoView: true });
      }
    });

    heading.className = "project-card-name";
    heading.textContent = project.name;
    progressLabel.className = "project-card-progress-label";
    progressLabel.textContent =
      `${project.done_tasks} / ${project.total_tasks} done · ${percentage}%`;
    progress.className = "project-card-progress";
    progress.setAttribute("role", "progressbar");
    progress.setAttribute("aria-label", `${project.name} completion`);
    progress.setAttribute("aria-valuemin", "0");
    progress.setAttribute("aria-valuemax", String(project.total_tasks));
    progress.setAttribute("aria-valuenow", String(project.done_tasks));
    progressFill.className = "project-card-progress-fill";
    progressFill.style.width = `${percentage}%`;
    progress.append(progressFill);

    metrics.className = "project-card-metrics";
    metrics.append(
      createProjectMetric("Open", project.open_tasks),
      createProjectMetric(
        "Unclear",
        project.needs_clarification_count,
        project.needs_clarification_count > 0 ? "project-metric--unclear" : "",
      ),
      createProjectMetric("Notes", project.note_count),
    );

    dueDate.className = `project-card-due${isOverdue ? " project-card-due--overdue" : ""}`;
    dueDate.textContent = project.next_due_date ?? "No due date";
    button.append(heading, progressLabel, progress, metrics, dueDate);
    return button;
  }

  function createProjectMetric(labelText, count, className = "") {
    const metric = document.createElement("span");
    const value = document.createElement("strong");
    const label = document.createElement("span");
    metric.className = `project-metric ${className}`.trim();
    value.textContent = String(count);
    label.textContent = labelText;
    metric.append(value, label);
    return metric;
  }

  function renderProjectCards() {
    projectCardButtons = new Map();
    projectsGrid.replaceChildren();
    for (const project of sortProjectSummaries(projectSummaries)) {
      const button = createProjectCard(project);
      button.setAttribute("aria-pressed", String(project.id === activeProjectId));
      button.setAttribute("aria-expanded", String(project.id === activeProjectId));
      projectCardButtons.set(project.id, button);
      projectsGrid.append(button);
    }
  }

  function closeProjectDetail() {
    activeProjectId = null;
    projectDetailRequestNumber += 1;
    projectDetailPanel.hidden = true;
    updateProjectCardStates();
  }

  function createProjectTask(task) {
    const row = document.createElement("article");
    const status = document.createElement("input");
    const content = document.createElement("div");
    const title = document.createElement("p");
    const metadata = document.createElement("div");
    const isDone = task.status === "done";

    row.className = `project-task-row${isDone ? " project-task-row--done" : ""}`;
    status.type = "checkbox";
    status.checked = isDone;
    status.disabled = true;
    status.setAttribute("aria-label", isDone ? "Done" : "Open");
    content.className = "project-task-content";
    title.className = "project-task-title";
    title.textContent = task.task;
    metadata.className = "project-task-metadata";
    metadata.append(
      createTaskBadge(
        task.owner === null ? "Unassigned" : task.owner,
        task.owner === null ? "task-badge--amber" : "",
      ),
      createTaskBadge(task.due_date ?? "No due date"),
      createTaskBadge(
        task.priority,
        `task-badge--priority task-badge--${task.priority}`,
      ),
    );
    if (task.is_ambiguous === true || task.owner === null) {
      metadata.append(createTaskBadge("Needs clarification", "task-badge--amber"));
    }
    content.append(title, metadata);
    row.append(status, content);
    return row;
  }

  function createProjectNote(note) {
    const article = document.createElement("article");
    const heading = document.createElement("div");
    const title = document.createElement("h4");
    const noteType = document.createElement("span");
    const metadata = document.createElement("div");
    const noteDate = document.createElement("time");
    const summary = document.createElement("p");
    const nestedTasks = Array.isArray(note.action_items) ? note.action_items : [];

    article.className = "project-note-card";
    heading.className = "project-note-heading";
    title.textContent = note.title;
    noteType.className = "project-note-type";
    noteType.textContent = String(note.note_type).replaceAll("_", " ");
    heading.append(title, noteType);

    metadata.className = "project-note-metadata";
    noteDate.textContent = note.note_date;
    noteDate.dateTime = note.note_date;
    metadata.append(noteDate);
    if (nestedTasks.length > 0) {
      const doneTasks = nestedTasks.filter((task) => task.status === "done").length;
      const ratio = document.createElement("span");
      ratio.textContent = `${doneTasks}/${nestedTasks.length} done`;
      metadata.append(ratio);
    }

    summary.className = "project-note-summary";
    summary.textContent = note.summary;
    article.append(heading, metadata, summary);
    return article;
  }

  function renderProjectDetails(taskResponse, noteResponse) {
    if (!Array.isArray(taskResponse?.tasks) || !Array.isArray(noteResponse?.notes)) {
      throw new Error("The organiser returned incomplete project details.");
    }

    projectLinkedTasks.replaceChildren();
    projectNoteSummaries.replaceChildren();
    linkedTaskCount.textContent = String(taskResponse.tasks.length);
    projectNoteCount.textContent = String(noteResponse.notes.length);
    if (taskResponse.tasks.length === 0) {
      const emptyTasks = document.createElement("p");
      emptyTasks.className = "project-detail-empty";
      emptyTasks.textContent = "No tasks are linked to this project.";
      projectLinkedTasks.append(emptyTasks);
    } else {
      for (const task of taskResponse.tasks) {
        projectLinkedTasks.append(createProjectTask(task));
      }
    }
    if (noteResponse.notes.length === 0) {
      const emptyNotes = document.createElement("p");
      emptyNotes.className = "project-detail-empty";
      emptyNotes.textContent = "No saved notes are linked to this project.";
      projectNoteSummaries.append(emptyNotes);
    } else {
      for (const note of noteResponse.notes) {
        projectNoteSummaries.append(createProjectNote(note));
      }
    }
  }

  async function loadProjectDetails(project, { scrollIntoView = false } = {}) {
    activeProjectId = project.id;
    updateProjectCardStates();
    projectDetailHeading.textContent = project.name;
    projectDetailPanel.hidden = false;
    projectDetailLoading.textContent = "Loading project details…";
    projectDetailLoading.hidden = false;
    projectDetailError.hidden = true;
    projectDetailSections.hidden = true;
    const requestNumber = ++projectDetailRequestNumber;

    if (
      scrollIntoView &&
      window.matchMedia("(max-width: 600px)").matches
    ) {
      const reducedMotion = window.matchMedia(
        "(prefers-reduced-motion: reduce)",
      ).matches;
      projectDetailPanel.scrollIntoView({
        behavior: reducedMotion ? "auto" : "smooth",
        block: "start",
      });
    }

    const query = new URLSearchParams({ project_id: String(project.id) });
    try {
      const [taskResponse, noteResponse] = await Promise.all([
        apiFetch(`/api/tasks?${query}`),
        apiFetch(`/api/notes?${query}`),
      ]);
      if (
        requestNumber !== projectDetailRequestNumber ||
        activeProjectId !== project.id
      ) {
        return;
      }
      renderProjectDetails(taskResponse, noteResponse);
      projectDetailLoading.hidden = true;
      projectDetailSections.hidden = false;
    } catch (error) {
      if (
        requestNumber === projectDetailRequestNumber &&
        activeProjectId === project.id
      ) {
        projectDetailLoading.hidden = true;
        projectDetailError.textContent =
          `Could not load project details: ${error instanceof Error ? error.message : String(error)}`;
        projectDetailError.hidden = false;
      }
    }
  }

  async function loadProjects() {
    const requestNumber = ++projectListRequestNumber;
    projectsGrid.setAttribute("aria-busy", "true");
    if (!hasLoadedProjectList) {
      projectsStatus.textContent = "Loading projects…";
      projectsStatus.hidden = false;
      projectsEmptyState.hidden = true;
    }
    try {
      const response = await apiFetch("/api/projects");
      if (!Array.isArray(response?.projects)) {
        throw new Error("The organiser returned an invalid projects response.");
      }
      if (requestNumber !== projectListRequestNumber) {
        return;
      }
      hasLoadedProjectList = true;
      projectSummaries = response.projects;
      projectsStatus.hidden = true;
      renderProjectCards();
      projectsEmptyState.hidden = projectSummaries.length > 0;

      if (activeProjectId !== null) {
        const activeProject = projectSummaries.find(
          (project) => project.id === activeProjectId,
        );
        if (activeProject) {
          await loadProjectDetails(activeProject);
        } else {
          closeProjectDetail();
        }
      }
    } catch (error) {
      if (requestNumber === projectListRequestNumber) {
        projectsEmptyState.hidden = true;
        projectsStatus.textContent =
          `Could not load projects: ${error instanceof Error ? error.message : String(error)}`;
        projectsStatus.hidden = false;
      }
    } finally {
      if (requestNumber === projectListRequestNumber) {
        projectsGrid.setAttribute("aria-busy", "false");
      }
    }
  }

  function openTasksForProject(projectId) {
    selectedProjectId = String(projectId);
    currentTaskFilter = "all";
    tasksProjectFilter.value = selectedProjectId;
    updateTaskFilterState();
    if (taskSummary) {
      renderTasks();
    }
    switchTab("tasks");
  }

  function sortNotesByDate(notes) {
    return [...notes].sort((left, right) => {
      const dateOrder = right.note_date.localeCompare(left.note_date);
      return dateOrder || right.id - left.id;
    });
  }

  function createNoteTask(task) {
    const row = document.createElement("article");
    const status = document.createElement("input");
    const content = document.createElement("div");
    const title = document.createElement("p");
    const metadata = document.createElement("div");
    const isDone = task.status === "done";

    row.className = `note-task-row${isDone ? " note-task-row--done" : ""}`;
    status.type = "checkbox";
    status.checked = isDone;
    status.disabled = true;
    status.setAttribute("aria-label", isDone ? "Done" : "Open");
    content.className = "note-task-content";
    title.className = "note-task-title";
    title.textContent = task.task;
    metadata.className = "note-task-metadata";
    metadata.append(
      createTaskBadge(
        task.owner === null ? "Unassigned" : task.owner,
        task.owner === null ? "task-badge--amber" : "",
      ),
      createTaskBadge(task.due_date ?? "No due date"),
      createTaskBadge(
        task.priority,
        `task-badge--priority task-badge--${task.priority}`,
      ),
    );
    if (task.is_ambiguous === true || task.owner === null) {
      metadata.append(createTaskBadge("Needs clarification", "task-badge--amber"));
    }
    content.append(title, metadata);
    row.append(status, content);
    return row;
  }

  function createNoteCard(note) {
    const card = document.createElement("article");
    const toggle = document.createElement("button");
    const heading = document.createElement("span");
    const title = document.createElement("span");
    const projectBadge = document.createElement("span");
    const metadata = document.createElement("span");
    const noteDate = document.createElement("time");
    const noteType = document.createElement("span");
    const taskRatio = document.createElement("span");
    const summary = document.createElement("span");
    const expandIcon = document.createElement("span");
    const detail = document.createElement("div");
    const tasksHeading = document.createElement("h4");
    const taskList = document.createElement("div");
    const rawHeading = document.createElement("h4");
    const rawText = document.createElement("pre");
    const actions = document.createElement("div");
    const deleteButton = document.createElement("button");
    const linkedTasks = Array.isArray(note.action_items) ? note.action_items : [];
    const doneTasks = linkedTasks.filter((task) => task.status === "done").length;
    const isExpanded = expandedNoteIds.has(note.id);

    card.className = "note-card";
    toggle.className = "note-summary-toggle";
    toggle.type = "button";
    toggle.setAttribute("aria-controls", `note-detail-${note.id}`);
    toggle.setAttribute("aria-expanded", String(isExpanded));
    toggle.setAttribute(
      "aria-label",
      `${isExpanded ? "Collapse" : "Expand"} note: ${note.title}`,
    );

    heading.className = "note-card-heading";
    title.className = "note-card-title";
    title.textContent = note.title;
    projectBadge.className = "note-project-badge";
    projectBadge.textContent = note.project_name;
    heading.append(title, projectBadge);

    metadata.className = "note-card-metadata";
    noteDate.className = "note-date";
    noteDate.textContent = note.note_date;
    noteDate.dateTime = note.note_date;
    noteType.className = "note-type-badge";
    noteType.textContent = String(note.note_type).replaceAll("_", " ");
    taskRatio.className = "note-task-ratio";
    taskRatio.textContent =
      linkedTasks.length === 0
        ? "0 tasks"
        : `${doneTasks}/${linkedTasks.length} done`;
    metadata.append(noteDate, noteType, taskRatio);

    summary.className = "note-card-summary";
    summary.textContent = note.summary;
    expandIcon.className = "note-expand-icon";
    expandIcon.setAttribute("aria-hidden", "true");
    expandIcon.textContent = isExpanded ? "−" : "+";
    toggle.append(heading, metadata, summary, expandIcon);

    detail.className = "note-detail";
    detail.id = `note-detail-${note.id}`;
    detail.hidden = !isExpanded;
    tasksHeading.className = "note-detail-heading";
    tasksHeading.id = `note-tasks-heading-${note.id}`;
    tasksHeading.textContent = "Linked tasks";
    taskList.className = "note-task-list";
    if (linkedTasks.length === 0) {
      const emptyTasks = document.createElement("p");
      emptyTasks.className = "note-detail-empty";
      emptyTasks.textContent = "This note has no linked tasks.";
      taskList.append(emptyTasks);
    } else {
      for (const task of linkedTasks) {
        taskList.append(createNoteTask(task));
      }
    }

    rawHeading.className = "note-detail-heading";
    rawHeading.textContent = "Original note";
    rawText.className = "note-raw-text";
    rawText.textContent = note.raw_text;
    actions.className = "note-detail-actions";
    deleteButton.className = "note-delete-button";
    deleteButton.type = "button";
    deleteButton.textContent = "Delete note";
    deleteButton.addEventListener("click", () => {
      deleteNote(note, deleteButton);
    });
    actions.append(deleteButton);
    detail.append(
      tasksHeading,
      taskList,
      rawHeading,
      rawText,
      actions,
    );

    toggle.addEventListener("click", () => {
      const shouldExpand = !expandedNoteIds.has(note.id);
      if (shouldExpand) {
        expandedNoteIds.add(note.id);
      } else {
        expandedNoteIds.delete(note.id);
      }
      toggle.setAttribute("aria-expanded", String(shouldExpand));
      toggle.setAttribute(
        "aria-label",
        `${shouldExpand ? "Collapse" : "Expand"} note: ${note.title}`,
      );
      expandIcon.textContent = shouldExpand ? "−" : "+";
      detail.hidden = !shouldExpand;
    });

    card.append(toggle, detail);
    return card;
  }

  function renderNotes() {
    notesList.replaceChildren();
    notesEmptyState.hidden = savedNotes.length > 0;
    for (const note of savedNotes) {
      notesList.append(createNoteCard(note));
    }
  }

  async function loadNotes() {
    const requestNumber = ++notesRequestNumber;
    notesStatus.textContent = "Loading saved notes…";
    notesStatus.hidden = false;
    try {
      const response = await apiFetch("/api/notes");
      if (!Array.isArray(response?.notes)) {
        throw new Error("The organiser returned an invalid notes response.");
      }
      if (requestNumber !== notesRequestNumber) {
        return;
      }
      savedNotes = sortNotesByDate(response.notes);
      const savedNoteIds = new Set(savedNotes.map((note) => note.id));
      for (const noteId of expandedNoteIds) {
        if (!savedNoteIds.has(noteId)) {
          expandedNoteIds.delete(noteId);
        }
      }
      renderNotes();
    } catch (error) {
      if (requestNumber === notesRequestNumber) {
        showToast(
          `Could not load notes: ${error instanceof Error ? error.message : String(error)}`,
          "error",
        );
      }
    } finally {
      if (requestNumber === notesRequestNumber) {
        notesStatus.hidden = true;
      }
    }
  }

  async function deleteNote(note, deleteButton) {
    if (deletingNoteIds.has(note.id)) {
      return;
    }
    const linkedTaskCount = Array.isArray(note.action_items)
      ? note.action_items.length
      : 0;
    const taskLabel = linkedTaskCount === 1 ? "task" : "tasks";
    if (
      !window.confirm(
        `Delete this note? This will also delete its ${linkedTaskCount} linked ${taskLabel}.`,
      )
    ) {
      return;
    }

    deletingNoteIds.add(note.id);
    deleteButton.disabled = true;
    try {
      await apiFetch(`/api/notes/${note.id}`, { method: "DELETE" });
      existingProjectNamesPromise = null;
      deletingNoteIds.delete(note.id);
      expandedNoteIds.delete(note.id);
      savedNotes = savedNotes.filter((savedNote) => savedNote.id !== note.id);
      renderNotes();
      showToast("Note and linked tasks deleted.", "success");
      await loadNotes();
    } catch (error) {
      deletingNoteIds.delete(note.id);
      if (deleteButton.isConnected) {
        deleteButton.disabled = false;
      }
      showToast(
        `Could not delete note: ${error instanceof Error ? error.message : String(error)}`,
        "error",
      );
    }
  }

  async function extractNote(event) {
    event.preventDefault();
    if (isExtracting) {
      return;
    }
    if (!rawNote.value.trim()) {
      showToast("Paste a note before extracting action items.", "error");
      rawNote.focus();
      return;
    }
    if (Array.from(rawNote.value).length > 8000) {
      showToast("Your note must be 8,000 characters or fewer.", "error");
      rawNote.focus();
      return;
    }

    isExtracting = true;
    setExtractionBusy(true);
    setPreviewBusy(true);
    saveConfirmation.hidden = true;

    try {
      const existingProjects = await loadExistingProjectNames();
      const result = await apiFetch("/api/extract", {
        method: "POST",
        body: JSON.stringify({
          raw_text: rawNote.value,
          note_date: noteDate.value,
          note_type: noteType.value,
          project_hint: projectHint.value.trim() || null,
          existing_projects: existingProjects,
        }),
      });
      renderPreview(result);
    } catch (error) {
      const message =
        error instanceof TypeError
          ? "Could not reach the organiser service. Check your connection and try again."
          : `Extraction failed: ${error instanceof Error ? error.message : String(error)}`;
      showToast(message, "error");
    } finally {
      isExtracting = false;
      setExtractionBusy(false);
      setPreviewBusy(false);
    }
  }

  async function saveNote() {
    if (isSaving || !currentDraft) {
      return;
    }
    if (!rawNote.value.trim()) {
      showToast("The original note is empty. Paste it again before saving.", "error");
      rawNote.focus();
      return;
    }
    if (currentDraft.action_items.some((task) => !trimmed(task.task))) {
      showToast("Add a description to each task or remove blank tasks before saving.", "error");
      return;
    }

    isSaving = true;
    setPreviewBusy(true);
    composeFields.disabled = true;

    try {
      await apiFetch("/api/notes", {
        method: "POST",
        body: JSON.stringify(createSavePayload()),
      });
      existingProjectNamesPromise = null;
      currentDraft = null;
      taskRowElements.clear();
      previewCard.hidden = true;
      rawNote.value = "";
      updateCharacterCount();
      saveConfirmation.hidden = false;
      saveConfirmation.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (error) {
      showToast(
        `Could not save the note: ${error instanceof Error ? error.message : String(error)}`,
        "error",
      );
    } finally {
      isSaving = false;
      composeFields.disabled = false;
      setPreviewBusy(false);
    }
  }

  noteDate.value = getLocalDateString();
  updateCharacterCount();
  rawNote.addEventListener("input", updateCharacterCount);
  composeForm.addEventListener("submit", extractNote);
  previewProjectName.addEventListener("input", () => {
    if (!currentDraft) {
      return;
    }
    currentDraft.project_name = previewProjectName.value;
  });
  previewTitle.addEventListener("input", () => {
    if (!currentDraft) {
      return;
    }
    currentDraft.title = previewTitle.value;
  });
  previewSummary.addEventListener("input", () => {
    if (!currentDraft) {
      return;
    }
    currentDraft.summary = previewSummary.value;
  });
  addTaskButton.addEventListener("click", () => {
    const task = {
      task: "",
      owner: null,
      due_date: null,
      raw_date_phrase: null,
      priority: "medium",
      is_ambiguous: true,
      source_quote: "",
    };
    currentDraft.action_items.push(task);
    const row = createPreviewTaskRow(task);
    taskRowElements.set(task, row);
    updateTaskGroups();
    row.querySelector("input[type='text']").focus();
  });
  discardPreviewButton.addEventListener("click", () => {
    currentDraft = null;
    taskRowElements.clear();
    previewCard.hidden = true;
    rawNote.focus();
  });
  saveNoteButton.addEventListener("click", saveNote);

  function registerTabOpenHook(tabName, callback) {
    const hooks = tabOpenHooks.get(tabName);
    if (!hooks) {
      throw new RangeError(`Unknown tab: ${tabName}`);
    }
    if (typeof callback !== "function") {
      throw new TypeError("A tab-open hook must be a function.");
    }

    hooks.add(callback);
    return () => hooks.delete(callback);
  }

  function runTabOpenHooks(tabName) {
    for (const callback of tabOpenHooks.get(tabName)) {
      try {
        Promise.resolve(callback()).catch((error) => {
          showToast(error instanceof Error ? error.message : String(error), "error");
        });
      } catch (error) {
        showToast(error instanceof Error ? error.message : String(error), "error");
      }
    }
  }

  function switchTab(tabName, options = {}) {
    const isHome = tabName === "home";
    if (!isHome && !tabOpenHooks.has(tabName)) {
      return false;
    }

    const { updateHash = true, focus = false } = options;

    for (const button of tabButtons) {
      const isSelected = !isHome && button.dataset.tab === tabName;
      button.setAttribute("aria-selected", String(isSelected));
      button.tabIndex =
        isSelected || (isHome && button.dataset.tab === "overview") ? 0 : -1;
    }
    for (const [name, panel] of tabPanels) {
      if (!panel) {
        throw new Error(`The ${name} tab panel is missing.`);
      }
      panel.hidden = isHome || name !== tabName;
    }
    homePanel.hidden = !isHome;
    appLayout.classList.toggle("is-home", isHome);
    if (isHome) {
      homeLink.setAttribute("aria-current", "page");
    } else {
      homeLink.removeAttribute("aria-current");
    }

    if (updateHash && window.location.hash !== `#${tabName}`) {
      window.history.pushState(
        null,
        "",
        `${window.location.pathname}${window.location.search}#${tabName}`,
      );
    }
    if (focus && !isHome) {
      document.getElementById(`tab-${tabName}`).focus();
    } else if (focus && isHome) {
      homeHeading.focus();
    }
    if (!isHome) {
      runTabOpenHooks(tabName);
    }
    return true;
  }

  function syncTabFromHash() {
    const requestedTab = window.location.hash.slice(1);
    if (
      requestedTab === "home" ||
      (!requestedTab && window.location.pathname === "/")
    ) {
      switchTab("home", {
        updateHash: false,
        focus: document.activeElement !== document.body,
      });
      return;
    }
    const tabName = tabOpenHooks.has(requestedTab) ? requestedTab : "overview";

    if (window.location.hash !== `#${tabName}`) {
      window.history.replaceState(
        null,
        "",
        `${window.location.pathname}${window.location.search}#${tabName}`,
      );
    }
    switchTab(tabName, { updateHash: false });
  }

  function handleTabKeydown(event) {
    const currentIndex = tabNames.indexOf(event.currentTarget.dataset.tab);
    let nextIndex;

    switch (event.key) {
      case "ArrowDown":
      case "ArrowRight":
        nextIndex = (currentIndex + 1) % tabNames.length;
        break;
      case "ArrowUp":
      case "ArrowLeft":
        nextIndex = (currentIndex - 1 + tabNames.length) % tabNames.length;
        break;
      case "Home":
        nextIndex = 0;
        break;
      case "End":
        nextIndex = tabNames.length - 1;
        break;
      default:
        return;
    }

    event.preventDefault();
    switchTab(tabNames[nextIndex], { focus: true });
  }

  for (const button of tabButtons) {
    button.addEventListener("click", () => switchTab(button.dataset.tab));
    button.addEventListener("keydown", handleTabKeydown);
  }
  for (const button of document.querySelectorAll("[data-switch-tab]")) {
    button.addEventListener("click", () => switchTab(button.dataset.switchTab));
  }
  homeLink.addEventListener("click", (event) => {
    if (
      event.button !== 0 ||
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey
    ) {
      return;
    }
    event.preventDefault();
    switchTab("home", { focus: true });
  });

  window.addEventListener("hashchange", syncTabFromHash);
  window.addEventListener("popstate", syncTabFromHash);
  window.switchTab = switchTab;
  window.registerTabOpenHook = registerTabOpenHook;
  window.apiFetch = apiFetch;
  window.showToast = showToast;

  for (const button of taskFilterButtons) {
    button.addEventListener("click", () => {
      currentTaskFilter = button.dataset.taskFilter;
      renderTasks();
    });
  }
  for (const button of taskSummaryButtons) {
    button.addEventListener("click", () => {
      const nextFilter = button.dataset.summaryFilter;
      currentTaskFilter = currentTaskFilter === nextFilter ? "all" : nextFilter;
      renderTasks();
    });
  }
  tasksProjectFilter.addEventListener("change", () => {
    selectedProjectId = tasksProjectFilter.value;
    renderTasks();
  });
  tasksEmptyAction.addEventListener("click", () => {
    if (tasksEmptyAction.dataset.emptyAction === "capture") {
      switchTab("capture");
      return;
    }
    currentTaskFilter = "all";
    selectedProjectId = "";
    tasksProjectFilter.value = "";
    renderTasks();
  });
  projectCloseDetailButton.addEventListener("click", closeProjectDetail);
  projectOpenTasksButton.addEventListener("click", () => {
    if (activeProjectId !== null) {
      openTasksForProject(activeProjectId);
    }
  });
  registerTabOpenHook("overview", loadOverview);
  registerTabOpenHook("tasks", loadTasksAndProjects);
  registerTabOpenHook("projects", loadProjects);
  registerTabOpenHook("notes", loadNotes);

  syncTabFromHash();
})();
