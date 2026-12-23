(() => {
  const tabNames = ["capture", "tasks", "projects", "notes"];
  const tabButtons = Array.from(document.querySelectorAll("[role='tab'][data-tab]"));
  const tabPanels = new Map(
    tabNames.map((tabName) => [
      tabName,
      document.getElementById(`panel-${tabName}`),
    ]),
  );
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
  let existingProjectNamesPromise = null;
  let currentDraft = null;
  let taskRowElements = new Map();
  let isExtracting = false;
  let isSaving = false;
  let activeTab = null;

  if (
    tabButtons.length !== tabNames.length ||
    [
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
        .catch(() => []);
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

  function createTaskRow(task) {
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
      const row = createTaskRow(task);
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

    isSaving = true;
    setPreviewBusy(true);
    composeFields.disabled = true;

    try {
      await apiFetch("/api/notes", {
        method: "POST",
        body: JSON.stringify(createSavePayload()),
      });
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
    currentDraft.project_name = previewProjectName.value;
  });
  previewTitle.addEventListener("input", () => {
    currentDraft.title = previewTitle.value;
  });
  previewSummary.addEventListener("input", () => {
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
    const row = createTaskRow(task);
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
    if (!tabOpenHooks.has(tabName)) {
      return false;
    }

    const { updateHash = true, focus = false } = options;
    const changed = activeTab !== tabName;
    activeTab = tabName;

    for (const button of tabButtons) {
      const isSelected = button.dataset.tab === tabName;
      button.setAttribute("aria-selected", String(isSelected));
      button.tabIndex = isSelected ? 0 : -1;
    }
    for (const [name, panel] of tabPanels) {
      if (!panel) {
        throw new Error(`The ${name} tab panel is missing.`);
      }
      panel.hidden = name !== tabName;
    }

    if (updateHash && window.location.hash !== `#${tabName}`) {
      window.history.pushState(
        null,
        "",
        `${window.location.pathname}${window.location.search}#${tabName}`,
      );
    }
    if (focus) {
      document.getElementById(`tab-${tabName}`).focus();
    }
    if (changed) {
      runTabOpenHooks(tabName);
    }
    return true;
  }

  function syncTabFromHash() {
    const requestedTab = window.location.hash.slice(1);
    const tabName = tabOpenHooks.has(requestedTab) ? requestedTab : "capture";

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
      case "ArrowRight":
        nextIndex = (currentIndex + 1) % tabNames.length;
        break;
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

  window.addEventListener("hashchange", syncTabFromHash);
  window.addEventListener("popstate", syncTabFromHash);
  window.switchTab = switchTab;
  window.registerTabOpenHook = registerTabOpenHook;
  window.apiFetch = apiFetch;
  window.showToast = showToast;

  syncTabFromHash();
})();
