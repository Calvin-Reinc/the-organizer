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
  let activeTab = null;

  if (tabButtons.length !== tabNames.length || !toastContainer) {
    throw new Error("The organiser tab shell is missing required elements.");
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
