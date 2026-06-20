const state = {
  abortController: null,
  requestSequence: 0,
  locations: [],
  cuisines: [],
  restaurantTypes: [],
};

const $ = (id) => document.getElementById(id);

function setText(node, value) {
  node.textContent = value == null || value === "" ? "Unknown" : String(value);
}

function makeElement(tag, className, text) {
  const node = document.createElement(tag);
  if (className) {
    node.className = className;
  }
  if (text !== undefined) {
    setText(node, text);
  }
  return node;
}

function apiBase() {
  return $("apiBase").value.replace(/\/+$/, "");
}

function setStatus(message) {
  setText($("resultStatus"), message);
}

function setApiStatus(message) {
  setText($("apiStatus"), message);
}

function showFormError(message) {
  const box = $("formErrors");
  setText(box, message);
  box.hidden = !message;
}

function clearNode(node) {
  node.replaceChildren();
}

function option(value, label) {
  const node = document.createElement("option");
  node.value = value;
  setText(node, label);
  return node;
}

function selectedValues(select) {
  return Array.from(select.selectedOptions).map((item) => item.value);
}

function setSelectedValues(select, values) {
  const wanted = new Set(values.map((value) => value.toLocaleLowerCase()));
  for (const value of values) {
    if (!Array.from(select.options).some((item) => item.value === value)) {
      select.append(option(value, value));
    }
  }
  for (const item of select.options) {
    item.selected = wanted.has(item.value.toLocaleLowerCase());
  }
}

async function apiFetch(path, options = {}) {
  const response = await fetch(`${apiBase()}${path}`, {
    ...options,
    headers: {
      "content-type": "application/json",
      ...(options.headers || {}),
    },
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = payload.error || {};
    const message = error.message || `Request failed with HTTP ${response.status}`;
    const wrapped = new Error(message);
    wrapped.details = error.details || {};
    wrapped.code = error.code || "REQUEST_FAILED";
    wrapped.status = response.status;
    throw wrapped;
  }
  return payload;
}

function populateSelect(select, values, placeholder) {
  clearNode(select);
  if (placeholder) {
    select.append(option("", placeholder));
  }
  for (const value of values) {
    select.append(option(value, value));
  }
}

async function loadCatalog() {
  showFormError("");
  setApiStatus("Loading catalog...");
  try {
    const health = await apiFetch("/api/v1/health");
    const locations = await apiFetch("/api/v1/catalog/locations");
    const types = await apiFetch("/api/v1/catalog/restaurant-types");
    state.locations = locations.values || [];
    state.restaurantTypes = types.values || [];
    populateSelect($("locationSelect"), state.locations, "Choose a location");
    populateSelect($("typeSelect"), state.restaurantTypes, "");
    if (state.locations.includes("Indiranagar")) {
      $("locationSelect").value = "Indiranagar";
    }
    await refreshCuisines();
    setApiStatus(
      `Catalog ready. Artifact ${health.artifact_version || "unknown"}; LLM ${
        health.llm_available ? "available" : "disabled"
      }.`,
    );
  } catch (error) {
    setApiStatus("Catalog could not be loaded.");
    showFormError(`${error.code || "API_ERROR"}: ${error.message}`);
  }
}

async function refreshCuisines() {
  const location = currentLocation();
  const query = location ? `?location=${encodeURIComponent(location)}` : "";
  const cuisines = await apiFetch(`/api/v1/catalog/cuisines${query}`);
  state.cuisines = cuisines.values || [];
  populateSelect($("cuisineSelect"), state.cuisines, "");
  if (state.cuisines.includes("Italian")) {
    setSelectedValues($("cuisineSelect"), ["Italian"]);
  }
}

function currentLocation() {
  return $("locationText").value.trim() || $("locationSelect").value;
}

function currentCuisines() {
  const typed = $("cuisineText").value
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
  return typed.length ? typed : selectedValues($("cuisineSelect"));
}

function optionalBoolean(value) {
  if (value === "true") {
    return true;
  }
  if (value === "false") {
    return false;
  }
  return null;
}

function buildRequest() {
  const location = currentLocation();
  const cuisines = currentCuisines();
  const maxCost = Number($("budget").value);
  const minRatingRaw = $("minRating").value.trim();
  const resultCount = Number($("resultCount").value);
  if (!location) {
    throw new Error("Choose or type a location.");
  }
  if (!cuisines.length) {
    throw new Error("Choose or type at least one cuisine.");
  }
  if (!Number.isFinite(maxCost) || maxCost < 0) {
    throw new Error("Budget must be zero or greater.");
  }
  if (!Number.isFinite(resultCount) || resultCount < 1 || resultCount > 20) {
    throw new Error("Requested result count must be between 1 and 20.");
  }
  return {
    location,
    cuisines,
    max_cost_for_two_inr: maxCost,
    min_rating: minRatingRaw ? Number(minRatingRaw) : null,
    online_order: optionalBoolean($("onlineOrder").value),
    book_table: optionalBoolean($("bookTable").value),
    restaurant_types: selectedValues($("typeSelect")),
    free_text: $("freeText").value.trim() || null,
    result_count: resultCount,
    allow_relaxation: $("allowRelaxation").checked,
  };
}

async function submitRecommendation() {
  showFormError("");
  let payload;
  try {
    payload = buildRequest();
  } catch (error) {
    showFormError(error.message);
    return;
  }

  if (state.abortController) {
    state.abortController.abort();
  }
  const sequence = state.requestSequence + 1;
  state.requestSequence = sequence;
  state.abortController = new AbortController();
  $("submitButton").disabled = true;
  setStatus("Loading recommendations...");

  try {
    const response = await apiFetch("/api/v1/recommendations", {
      method: "POST",
      body: JSON.stringify(payload),
      signal: state.abortController.signal,
    });
    if (sequence !== state.requestSequence) {
      return;
    }
    renderResponse(response);
  } catch (error) {
    if (error.name === "AbortError") {
      return;
    }
    if (sequence === state.requestSequence) {
      renderError(error);
    }
  } finally {
    if (sequence === state.requestSequence) {
      $("submitButton").disabled = false;
    }
  }
}

function renderError(error) {
  clearResults();
  const badge = $("modeBadge");
  badge.hidden = false;
  setText(badge, "Error");
  setStatus(`${error.code || "API_ERROR"}: ${error.message}`);
  const suggestionList = $("suggestionList");
  const suggestions = error.details && error.details.suggestions ? error.details.suggestions : [];
  if (suggestions.length) {
    suggestionList.append(makeElement("h3", null, "Suggestions"));
    for (const suggestion of suggestions) {
      const row = makeElement("div", "suggestion");
      row.append(makeElement("p", null, suggestion));
      const button = makeElement("button", "small", "Use this value");
      button.type = "button";
      button.addEventListener("click", () => applyUnknownSuggestion(error.code, suggestion));
      row.append(button);
      suggestionList.append(row);
    }
  }
}

function clearResults() {
  for (const id of [
    "warningList",
    "guidance",
    "requestSummary",
    "relaxationList",
    "suggestionList",
    "recommendationList",
    "metadataPanel",
  ]) {
    clearNode($(id));
  }
}

function renderResponse(response) {
  clearResults();
  const badge = $("modeBadge");
  badge.hidden = false;
  setText(badge, response.status);
  setStatus(
    `${response.recommendations.length} recommendation(s). Mode: ${response.status}.`,
  );

  renderWarnings(response.warnings || []);
  if (response.guidance) {
    $("guidance").append(makeElement("p", null, response.guidance));
  }
  renderRequestSummary(response);
  renderRelaxations(response.applied_relaxations || []);
  renderSuggestions(response.unapplied_suggestions || []);
  renderRecommendations(response.recommendations || []);
  renderMetadata(response.metadata || {});
}

function renderWarnings(warnings) {
  const container = $("warningList");
  for (const warning of warnings) {
    container.append(makeElement("div", "warning", warning));
  }
}

function renderRequestSummary(response) {
  const container = $("requestSummary");
  container.append(summaryItem("Original request", summarizeRequest(response.original_request)));
  container.append(summaryItem("Effective request", summarizeRequest(response.effective_request)));
}

function summaryItem(label, value) {
  const item = makeElement("div", "summary-item");
  item.append(makeElement("strong", null, label));
  item.append(makeElement("span", null, value));
  return item;
}

function summarizeRequest(request) {
  if (!request) {
    return "Unknown";
  }
  return [
    `location ${request.location}`,
    `cuisines ${(request.cuisines || []).join(", ")}`,
    `budget INR ${request.max_cost_for_two_inr}`,
    request.min_rating == null ? "no minimum rating" : `rating ${request.min_rating}+`,
    request.online_order == null ? "online any" : `online ${request.online_order}`,
    request.book_table == null ? "booking any" : `booking ${request.book_table}`,
    (request.restaurant_types || []).length
      ? `types ${request.restaurant_types.join(", ")}`
      : "types any",
  ].join("; ");
}

function renderRelaxations(relaxations) {
  const container = $("relaxationList");
  if (!relaxations.length) {
    return;
  }
  container.append(makeElement("h3", null, "Applied relaxations"));
  for (const relaxation of relaxations) {
    const item = makeElement("div", "relaxation");
    item.append(
      makeElement(
        "p",
        null,
        `${relaxation.step}. ${relaxation.disclosure} (${relaxation.reason_code})`,
      ),
    );
    container.append(item);
  }
}

function renderSuggestions(suggestions) {
  const container = $("suggestionList");
  if (!suggestions.length) {
    return;
  }
  container.append(makeElement("h3", null, "Suggested changes"));
  const authorize = makeElement("button", "secondary", "Run with relaxation authorized");
  authorize.type = "button";
  authorize.addEventListener("click", () => {
    $("allowRelaxation").checked = true;
    submitRecommendation();
  });
  container.append(authorize);

  for (const suggestion of suggestions) {
    const item = makeElement("div", "suggestion");
    item.append(
      makeElement(
        "p",
        null,
        `${suggestion.disclosure} Proposed value: ${formatValue(suggestion.proposed_value)}`,
      ),
    );
    const button = makeElement("button", "small", "Apply to form as explicit request");
    button.type = "button";
    button.addEventListener("click", () => {
      applyRelaxationSuggestion(suggestion);
      submitRecommendation();
    });
    item.append(button);
    container.append(item);
  }
}

function formatValue(value) {
  if (Array.isArray(value)) {
    return value.join(", ");
  }
  if (value === null || value === undefined || value === "") {
    return "No preference";
  }
  return String(value);
}

function applyRelaxationSuggestion(suggestion) {
  switch (suggestion.constraint) {
    case "online_order":
      $("onlineOrder").value = "";
      break;
    case "book_table":
      $("bookTable").value = "";
      break;
    case "restaurant_types":
      setSelectedValues($("typeSelect"), []);
      break;
    case "min_rating":
      $("minRating").value = suggestion.proposed_value == null ? "" : suggestion.proposed_value;
      break;
    case "cuisines":
      $("cuisineText").value = "";
      setSelectedValues($("cuisineSelect"), suggestion.proposed_value || []);
      break;
    case "max_cost_for_two_inr":
      $("budget").value = suggestion.proposed_value;
      break;
    default:
      break;
  }
  $("allowRelaxation").checked = false;
}

function applyUnknownSuggestion(code, suggestion) {
  if (code === "UNKNOWN_LOCATION") {
    $("locationText").value = "";
    $("locationSelect").value = suggestion;
    refreshCuisines().catch((error) => showFormError(error.message));
  } else if (code === "UNKNOWN_CUISINE") {
    $("cuisineText").value = "";
    setSelectedValues($("cuisineSelect"), [suggestion]);
  }
}

function renderRecommendations(recommendations) {
  const container = $("recommendationList");
  if (!recommendations.length) {
    container.append(makeElement("p", null, "No restaurants returned for this response."));
    return;
  }
  for (const item of recommendations) {
    const card = makeElement("article", "recommendation");
    card.append(makeElement("h3", null, `${item.rank}. ${item.name}`));
    card.append(makeElement("p", null, item.explanation));
    const facts = makeElement("div", "facts");
    facts.append(makeElement("span", "fact", `Location: ${item.location}`));
    facts.append(makeElement("span", "fact", `Cuisines: ${(item.cuisines || []).join(", ")}`));
    facts.append(makeElement("span", "fact", `Votes: ${item.votes}`));
    facts.append(
      makeElement(
        "span",
        item.rating == null ? "fact unknown" : "fact",
        item.rating == null ? "Rating: Unknown" : `Rating: ${item.rating}`,
      ),
    );
    facts.append(
      makeElement(
        "span",
        item.cost_for_two_inr == null ? "fact unknown" : "fact",
        item.cost_for_two_inr == null
          ? "Cost for two: Unknown"
          : `Cost for two: INR ${item.cost_for_two_inr}`,
      ),
    );
    card.append(facts);
    card.append(
      makeElement("p", null, `Evidence reason codes: ${(item.reason_codes || []).join(", ")}`),
    );
    if (item.trade_offs && item.trade_offs.length) {
      const list = makeElement("ul");
      for (const tradeOff of item.trade_offs) {
        list.append(makeElement("li", null, tradeOff));
      }
      card.append(makeElement("strong", null, "Trade-offs and unknowns"));
      card.append(list);
    }
    container.append(card);
  }
}

function renderMetadata(metadata) {
  const panel = $("metadataPanel");
  panel.append(
    makeElement(
      "p",
      null,
      [
        `Request ${metadata.request_id || "unknown"}`,
        `artifact ${metadata.artifact_version || "unknown"}`,
        `scoring ${metadata.scoring_version || "unknown"}`,
        `exact candidates ${metadata.exact_candidate_count ?? "unknown"}`,
        `relaxed candidates ${metadata.relaxed_candidate_count ?? "unknown"}`,
        `LLM ${metadata.llm_used ? "used" : "not used"}`,
        `LLM status ${metadata.llm_validation_status || "unknown"}`,
      ].join("; "),
    ),
  );
}

function resetSample() {
  $("locationText").value = "";
  $("cuisineText").value = "";
  $("budget").value = "1200";
  $("minRating").value = "";
  $("onlineOrder").value = "";
  $("bookTable").value = "";
  $("resultCount").value = "5";
  $("allowRelaxation").checked = false;
  $("freeText").value = "quiet Italian place for a date";
  if (state.locations.includes("Indiranagar")) {
    $("locationSelect").value = "Indiranagar";
  }
  setSelectedValues($("cuisineSelect"), ["Italian"]);
  setSelectedValues($("typeSelect"), []);
}

function wireEvents() {
  $("recommendationForm").addEventListener("submit", (event) => {
    event.preventDefault();
    submitRecommendation();
  });
  $("reloadCatalog").addEventListener("click", loadCatalog);
  $("locationSelect").addEventListener("change", () => {
    $("locationText").value = "";
    refreshCuisines().catch((error) => showFormError(error.message));
  });
  $("resetButton").addEventListener("click", resetSample);
  $("apiBase").addEventListener("change", () => {
    localStorage.setItem("restaurantRecommenderApiBase", $("apiBase").value);
  });
}

function init() {
  const savedBase = localStorage.getItem("restaurantRecommenderApiBase");
  if (savedBase) {
    $("apiBase").value = savedBase;
  }
  wireEvents();
  loadCatalog().then(resetSample).catch(() => undefined);
}

document.addEventListener("DOMContentLoaded", init);
