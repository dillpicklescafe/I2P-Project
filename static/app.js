const goalSelect = document.querySelector("#goal");
const goalPicker = document.querySelector(".goal-picker");
const goalTrigger = document.querySelector("#goal-trigger");
const goalPopover = document.querySelector("#goal-popover");
const goalOptions = document.querySelector("#goal-options");
const goalSelected = document.querySelector("#goal-selected");
const plannerForm = document.querySelector("#planner-form");
const durationSelect = document.querySelector("#duration");
const equipmentOptions = document.querySelector("#equipment-options");
const recommendButton = document.querySelector("#recommend-button");
const plannerMessage = document.querySelector("#planner-message");
let currentPlanFeedback = null;
let currentEmptyFeedback = null;
let swappingPreview = false;
let generatingPreview = false;
const newWorkoutConfirmDialog = document.querySelector("#new-workout-confirm-dialog");
const newWorkoutConfirmTitle = document.querySelector("#new-workout-confirm-title");
const newWorkoutConfirmDescription = document.querySelector("#new-workout-confirm-description");
const newWorkoutConfirmMessage = document.querySelector("#new-workout-confirm-message");
const confirmNewWorkoutButton = document.querySelector("#confirm-new-workout-button");
const cancelNewWorkoutButton = document.querySelector("#cancel-new-workout-button");
const workoutSection = document.querySelector("#workout-section");
const exerciseList = document.querySelector("#exercise-list");
const workoutActions = document.querySelector("#workout-actions");
const startButton = document.querySelector("#start-button");
const saveAndClearButton = document.querySelector("#save-and-clear-button");
const continueWorkoutButton = document.querySelector("#continue-workout-button");
const workoutSheet = document.querySelector("#workout-sheet");
const workoutSheetPanel = document.querySelector("#workout-sheet-panel");
const closeWorkoutSheetButton = document.querySelector("#close-workout-sheet");
const activeStepAnimation = document.querySelector("#active-step-animation");
const workoutProgress = document.querySelector("#workout-progress");
const activeStepPosition = document.querySelector("#active-step-position");
const activeSetCounter = document.querySelector("#active-set-counter");
const activeExerciseTitle = document.querySelector("#active-exercise-title");
const activeExerciseKeywords = document.querySelector("#active-exercise-keywords");
const activeStepPrescription = document.querySelector("#active-step-prescription");
const workoutStepCarousel = document.querySelector("#workout-step-carousel");
const completeStepButton = document.querySelector("#complete-step-button");
const finishWorkoutButton = document.querySelector("#finish-workout-button");
const workoutCompletionOverlay = document.querySelector("#workout-completion-overlay");
const workoutCompletionMessage = document.querySelector("#workout-completion-message");
const activeStepMessage = document.querySelector("#active-step-message");
const activeWorkoutMessage = document.querySelector("#active-workout-message");
const historyList = document.querySelector("#history-list");
const historyMessage = document.querySelector("#history-message");
const pausedWorkoutSection = document.querySelector("#paused-workouts-section");
const pausedWorkoutList = document.querySelector("#paused-workout-list");
const pausedWorkoutMessage = document.querySelector("#paused-workout-message");
const authSection = document.querySelector("#auth-section");
const authForm = document.querySelector("#auth-form");
const authMessage = document.querySelector("#auth-message");
const authSubmit = document.querySelector("#auth-submit");
const signupNameFields = document.querySelector("#signup-name-fields");
const authFirstName = document.querySelector("#auth-first-name");
const authLastName = document.querySelector("#auth-last-name");
const authPassword = document.querySelector("#auth-password");
const passwordHint = document.querySelector("#password-hint");
const authSwitchCopy = document.querySelector("#auth-switch-copy");
const authSwitchLink = document.querySelector("#auth-switch-link");
const logoutButton = document.querySelector("#logout-button");
const appContent = document.querySelector("#app-content");
let latestPausedId = null;
const appNav = document.querySelector("#app-nav");
const librarySearchInput = document.querySelector("#library-search");
const libraryEquipmentFilters = document.querySelector("#library-equipment-filters");
const libraryTargetFilters = document.querySelector("#library-target-filters");
const libraryStatus = document.querySelector("#library-status");
const libraryResultCount = document.querySelector("#library-result-count");
const libraryExerciseGrid = document.querySelector("#library-exercise-grid");
const libraryEmpty = document.querySelector("#library-empty");
const exerciseHoverPreview = document.querySelector("#exercise-hover-preview");
const exerciseHoverPreviewContent = document.querySelector("#exercise-hover-preview-content");
const exercisePreviewDialog = document.querySelector("#exercise-preview-dialog");
const exercisePreviewDialogContent = document.querySelector("#exercise-preview-dialog-content");
const exercisePreviewCloseButton = document.querySelector("#exercise-preview-close");
let currentGoal = "";
let currentLevel = "";
let currentEquipment = [];
let currentExercises = [];
let currentDuration = 0;
let currentRecommendationSeed = null;
let currentPreviewRevision = null;
let workoutSteps = [];
let currentWorkoutStepIndex = 0;
let completedWorkoutSteps = new Set();
let currentWorkoutSessionId = null;
let currentWorkoutStructureMode = "stagger";
let currentRevision = 0;
let stepTimer;
let currentWorkoutNotes = "";
let pendingNewWorkoutAction = null;
let pendingWorkoutToPause = null;
let skipWorkoutConflictCheck = false;
let workoutCloseInProgress = false;
let historySelectionMode = false;
let pausedSelectionMode = false;
let latestHistory = [];
let latestPausedWorkouts = [];
const historySelected = new Set();
const pausedSelected = new Set();
let workoutProgressSaving = false;
let libraryExercises = [];
let libraryLoaded = false;
let libraryLoading = false;
const selectedLibraryEquipment = new Set();
const selectedLibraryTargets = new Set();
let authMode = "login";
let workoutSheetClosing = false;

function openWorkoutSheet() {
  workoutSheetClosing = false;
  workoutSheet.hidden = false;
  workoutSheetPanel.setAttribute("aria-hidden", "false");
  document.body.classList.add("workout-sheet-open");
  document.querySelectorAll("body > header, body > main, body > footer").forEach(node => node.inert = true);
  requestAnimationFrame(() => {
    if (!workoutSheet.hidden) workoutSheet.classList.add("is-open");
  });
  if (allSetsSettled() && continuation === "auto" && currentWorkoutSessionId) void finishWorkout();
  else (allSetsSettled() ? finishWorkoutButton : el("clock-toggle").hidden ? completeStepButton : el("clock-toggle")).focus();
  updateWakeLock();
}

function finishWorkoutSheetClose() {
  workoutSheetClosing = false;
  workoutSheet.hidden = true;
  playerAudio.pause();
  updateWakeLock();
  document.body.classList.remove("workout-sheet-open");
  document.querySelectorAll("body > header, body > main, body > footer").forEach(node => node.inert = false);
  if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  document.querySelector(
    workoutSection.hidden ? "#planner-title" : "#workout-title"
  ).focus();
}

async function closeWorkoutSheet() {
  if (workoutCloseInProgress) return;
  if (currentWorkoutSessionId) {
    if (clockSaving || workoutProgressSaving || finishWorkoutButton.disabled) {
      activeStepMessage.textContent = "Please wait for this set to save before exiting.";
      return;
    }
    workoutCloseInProgress = true;
    closeWorkoutSheetButton.disabled = true;
    try {
      await pauseWorkout({
        session_id: currentWorkoutSessionId,
        revision: currentRevision,
        current_key: workoutSteps[currentWorkoutStepIndex]?.key,
        structure_mode: currentWorkoutStructureMode,
        completed_set_keys: [...completedWorkoutSteps],
        notes: currentWorkoutNotes,
      });
      hideGeneratedWorkout();
      await Promise.all([loadPausedWorkouts(), loadStats()]);
    } catch (error) {
      activeStepMessage.textContent = `Could not save workout progress: ${error.message}`;
      return;
    } finally {
      workoutCloseInProgress = false;
      closeWorkoutSheetButton.disabled = false;
    }
  }
  if (!workoutSheet.classList.contains("is-open")) {
    finishWorkoutSheetClose();
    return;
  }
  workoutSheetClosing = true;
  workoutSheet.classList.remove("is-open");
  workoutSheetPanel.setAttribute("aria-hidden", "true");
  if (reducedMotion.matches) finishWorkoutSheetClose();
}

workoutSheetPanel.addEventListener("transitionend", (event) => {
  if (event.propertyName === "transform" && workoutSheetClosing && !workoutSheet.classList.contains("is-open")) {
    finishWorkoutSheetClose();
  }
});

closeWorkoutSheetButton.addEventListener("click", closeWorkoutSheet);
workoutSheet.querySelector(".workout-sheet-backdrop").addEventListener("click", closeWorkoutSheet);

const equipmentIcons = {
  bar: '<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M2 16h28M6 12v8M9 9v14M23 9v14M26 12v8"/></svg>',
  bench: '<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M5 13h22v5H5zM9 18v8M23 18v8"/></svg>',
  chair: '<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M9 7v11h16v-7H9M11 18v8M23 18v8M9 12H6v8h20"/></svg>',
  dumbbells: '<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M10 22 22 10M5 18l9 9M3 21l8 8M18 5l9 9M21 3l8 8"/></svg>',
  resistance_band: '<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M7 23C7 8 25 8 25 23M7 23h5m8 0h5"/></svg>',
  step: '<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M5 23h8v-6h7v-6h7M5 23v4h22v-4"/></svg>',
  wall: '<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M7 6h18v20H7zM7 13h18M7 20h18M13 6v7m7 0v7m-7 0v6"/></svg>',
};

function makeElement(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

let equipmentLabels = {};
function prettyLabel(value) {
  if (Object.hasOwn(equipmentLabels, value)) return equipmentLabels[value];
  return value.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

const goalImages = {
  accessibility: ["accessibility", "A wheelchair athlete using a resistance band"],
  balance: ["balance", "An athlete balancing on one leg"],
  cardio: ["cardio", "A runner mid-stride"],
  cool_down: ["cool-down", "An athlete sitting cross-legged on a mat"],
  coordination: ["coordination", "An athlete stepping through an agility ladder"],
  core_stability: ["core-stability", "An athlete holding a forearm plank"],
  first_pushup: ["first-push-up", "An athlete practicing an incline push-up on a bench"],
  hip_stability: ["hip-stability", "An athlete doing a hip bridge with a resistance loop"],
  lower_body_strength: ["lower-body-strength", "An athlete doing a kettlebell squat"],
  mobility: ["mobility", "An athlete reaching upward in a kneeling lunge"],
  overall_fitness: ["overall-fitness", "An athlete with a mat, dumbbell and training step"],
  posture: ["posture", "An athlete practicing a wall angel"],
  upper_body_strength: ["upper-body-strength", "An athlete pressing dumbbells overhead"],
  warm_up: ["warm-up", "An athlete warming up with a standing side bend"],
};

function renderGoalCard(goal) {
  const card = makeElement("button", "goal-card");
  card.type = "button";
  card.dataset.goal = goal;
  card.setAttribute("aria-pressed", "false");

  const artwork = goalImages[goal];
  const image = makeElement(artwork ? "img" : "span", artwork ? "goal-image" : "goal-image-placeholder");
  if (artwork) {
    const [name, description] = artwork;
    image.src = `/static/illustrations/goals/goal-${name}.webp`;
    image.alt = description;
    image.width = 432;
    image.height = 320;
    card.setAttribute("aria-label", prettyLabel(goal));
    image.loading = "lazy";
    image.decoding = "async";
  } else {
    image.setAttribute("role", "img");
    image.setAttribute("aria-label", `${prettyLabel(goal)} image placeholder`);
    image.innerHTML = '<svg viewBox="0 0 48 48" aria-hidden="true"><circle cx="24" cy="24" r="15"/><circle cx="24" cy="24" r="8"/><circle cx="24" cy="24" r="2"/><path d="m32 16 8-8m-5 0h5v5"/></svg><span>Image soon</span>';
  }
  card.append(image, makeElement("span", "goal-card-label", prettyLabel(goal)));
  card.addEventListener("click", () => selectGoal(goal));
  return card;
}

function renderEquipmentOption(item) {
  const label = makeElement("label", "equipment-chip");
  const checkbox = makeElement("input");
  checkbox.type = "checkbox";
  checkbox.name = "equipment";
  checkbox.value = item;

  const content = makeElement("span", "equipment-chip-content");
  const icon = makeElement("span", "equipment-icon");
  icon.innerHTML = equipmentIcons[item] || equipmentIcons.bar;
  const check = makeElement("span", "equipment-selection-indicator", "✓");
  check.setAttribute("aria-hidden", "true");
  content.append(icon, makeElement("span", "equipment-name", prettyLabel(item)), check);
  label.append(checkbox, content);
  return label;
}

function setGoalPickerOpen(open) {
  goalPopover.hidden = !open;
  goalTrigger.setAttribute("aria-expanded", String(open));
}

function selectGoal(goal) {
  goalSelect.value = goal;
  goalSelected.textContent = prettyLabel(goal);
  goalOptions.querySelectorAll(".goal-card").forEach((card) => {
    const selected = card.dataset.goal === goal;
    card.classList.toggle("is-selected", selected);
    card.setAttribute("aria-pressed", String(selected));
  });
  plannerMessage.textContent = "";
  recommendButton.disabled = generatingPreview;
  setGoalPickerOpen(false);
  refreshPreferenceFeedback();
}

async function requestJson(url, options) {
  if (url.startsWith("/api/stats?") || url.startsWith("/api/active-workout") || url === "/api/workouts") {
    const headers = new Headers(options?.headers);
    headers.set("X-Workout-Zone", Intl.DateTimeFormat().resolvedOptions().timeZone || "");
    headers.set("X-Workout-Offset", String(-new Date().getTimezoneOffset()));
    options = {...options, headers};
  }
  const response = await fetch(url, options);
  const contentType = response.headers.get("content-type") || "";
  if (!contentType.includes("application/json")) {
    const message = response.status === 404
      ? "The server does not recognize this API route. Restart Flask to load the latest changes."
      : `The server returned an unexpected response (${response.status}). Please try again.`;
    throw new Error(message);
  }
  const data = await response.json();
  if (!response.ok) {
    const error = new Error(data.error || "Something went wrong. Please try again.");
    error.status = response.status;
    error.feedback = data.feedback;
    throw error;
  }
  return data;
}

function isValidStoredExercise(exercise) {
  const optionalNumber = (value) => value === null || Number.isFinite(value);
  return exercise !== null
    && typeof exercise === "object"
    && Number.isInteger(exercise.id)
    && typeof exercise.name === "string"
    && Number.isInteger(exercise.sets)
    && exercise.sets >= 1
    && exercise.sets <= 20
    && Number.isFinite(exercise.duration)
    && optionalNumber(exercise.reps)
    && optionalNumber(exercise.hold_seconds)
    && optionalNumber(exercise.work_seconds)
    && optionalNumber(exercise.rest_seconds)
    && typeof exercise.level === "string"
    && (exercise.goals === undefined
      || (Array.isArray(exercise.goals)
        && exercise.goals.every((goal) => typeof goal === "string")))
    && (exercise.keywords === undefined
      || (Array.isArray(exercise.keywords)
        && exercise.keywords.every((keyword) => typeof keyword === "string")))
    && Array.isArray(exercise.instructions)
    && exercise.instructions.every((instruction) => typeof instruction === "string")
    && Array.isArray(exercise.equipment)
    && exercise.equipment.every((item) => typeof item === "string")
    && (exercise.media_url === null
      || (typeof exercise.media_url === "string" && exercise.media_url.startsWith("/static/")))
    && (exercise.media_type === null || ["gif", "mp4", "jpg", "jpeg", "webp", "png"].includes(exercise.media_type));
}

function isValidStoredWorkout(workout, availableGoals) {
  return workout !== null
    && typeof workout === "object"
    && workout.version === 1
    && typeof workout.session_id === "string"
    && workout.session_id.length > 0
    && availableGoals.includes(workout.goal)
    && ["beginner", "intermediate", "advanced"].includes(workout.level)
    && Number.isInteger(workout.duration)
    && workout.duration >= 15
    && workout.duration <= 180
    && workout.duration % 15 === 0
    && Array.isArray(workout.equipment)
    && workout.equipment.every((item) => typeof item === "string")
    && Array.isArray(workout.exercises)
    && workout.exercises.length > 0
    && Array.isArray(workout.sequence)
    && workout.exercises.every(isValidStoredExercise)
    && Array.isArray(workout.completed_set_keys)
    && workout.completed_set_keys.length <= 600
    && workout.completed_set_keys.every((key) => typeof key === "string")
    && typeof workout.saved === "boolean"
    && typeof workout.notes === "string";
}

function createExerciseMedia(
  exercise,
  mediaClass = "exercise-media",
  placeholderClass = "media-placeholder",
  autoplay = false,
  controls = true
) {
  if (exercise.media_url && exercise.media_type === "mp4") {
    const video = makeElement("video", mediaClass);
    video.controls = controls;
    video.muted = true;
    video.loop = true;
    video.playsInline = true;
    video.autoplay = autoplay;
    video.preload = autoplay ? "auto" : "metadata";
    video.addEventListener("loadedmetadata", () => {
      video.classList.toggle("is-portrait", video.videoHeight > video.videoWidth);
    });
    const source = makeElement("source");
    source.src = exercise.media_url;
    source.type = "video/mp4";
    source.addEventListener("error", () => video.replaceWith(makeElement("div", placeholderClass, "Demo unavailable")));
    video.append(source);
    return video;
  }
  if (exercise.media_url) {
    const image = makeElement("img", mediaClass);
    image.addEventListener("error", () => {
      // Older saved sessions may reference a retired demonstration.
      if (image.src.endsWith(".gif")) {
        image.alt = exercise.name + " illustration";
        image.src = "/static/illustrations/exercises/exercise-" + exercise.id + ".webp";
      } else image.replaceWith(makeElement("div", placeholderClass, "Demo unavailable"));
    });
    image.src = exercise.media_url;
    const isStaticIllustration = ["jpg", "jpeg", "png", "webp"]
      .includes(exercise.media_type);
    image.alt = isStaticIllustration
      ? `${exercise.name} key-position illustration`
      : `${exercise.name} demonstration`;
    return image;
  }
  return makeElement("div", placeholderClass, "Demo coming soon");
}

function populateExercisePreview(container, exercise, titleId, fullDetails = false) {
  const preview = makeElement("article", "exercise-preview");
  const mediaFrame = makeElement("div", "exercise-preview-visual");
  mediaFrame.append(fullDetails
    ? createExerciseMedia(exercise, "exercise-preview-media", "exercise-preview-placeholder", true)
    : createExerciseThumbnail(exercise, "exercise-preview-media"));
  preview.append(mediaFrame);

  const details = makeElement("div", "exercise-preview-details");
  const heading = makeElement("div", "exercise-preview-heading");
  const title = makeElement("h2", "exercise-preview-title", exercise.name);
  title.id = titleId;
  heading.append(title);
  details.append(heading);

  if (fullDetails && exercise.instructions?.length) {
    const section = makeElement("section", "exercise-preview-instructions");
    section.append(makeElement("h3", "", "Step-by-step instructions"));
    const steps = makeElement("ol");
    for (const instruction of exercise.instructions) {
      steps.append(makeElement("li", "", instruction));
    }
    section.append(steps);
    details.append(section);
  }

  const stats = makeElement("dl", "exercise-preview-stats");
  const facts = makeElement("dl", "exercise-preview-facts");
  const addInformation = (container, label, value, className) => {
    if (value === null || value === undefined || value === "") return;
    const item = makeElement("div", className);
    item.append(
      makeElement("dt", "", label),
      makeElement("dd", "", value)
    );
    container.append(item);
  };
  const addStat = (label, value) => {
    addInformation(stats, label, value, "exercise-preview-stat");
  };
  const addFact = (label, value) => {
    addInformation(facts, label, value, "exercise-preview-fact");
  };

  if (typeof exercise.level === "string" && exercise.level) {
    addStat("Difficulty", prettyLabel(exercise.level));
  }
  if (Number.isFinite(exercise.duration)) {
    addStat("Duration", `${exercise.duration} min`);
  }
  if (Number.isFinite(exercise.sets)) {
    addStat("Sets", String(exercise.sets));
  }
  if (Number.isFinite(exercise.reps)) {
    addStat("Reps", String(exercise.reps));
  } else if (Number.isFinite(exercise.hold_seconds)) {
    addStat("Hold", `${exercise.hold_seconds} sec`);
  } else if (Number.isFinite(exercise.work_seconds)) {
    addStat("Work", `${exercise.work_seconds} sec`);
  }
  if (stats.children.length) details.append(stats);

  if (Array.isArray(exercise.body_area) && exercise.body_area.length) {
    addFact("Target muscles", exercise.body_area.map(prettyLabel).join(", "));
  }
  if (Array.isArray(exercise.equipment)) {
    addFact(
      "Equipment",
      exercise.equipment.length
        ? exercise.equipment.map(prettyLabel).join(", ")
        : "None required"
    );
  }
  if (fullDetails && Number.isFinite(exercise.rest_seconds) && exercise.rest_seconds > 0) {
    addFact("Rest between sets", `${exercise.rest_seconds} sec`);
  }
  if (facts.children.length) details.append(facts);

  if (!fullDetails && exercise.instructions?.length) {
    details.append(makeElement("p", "exercise-preview-cue", exercise.instructions[0]));
  }

  preview.append(details);
  container.replaceChildren(preview);
}

const exercisePreviewHoverQuery = matchMedia("(min-width: 641px) and (hover: hover) and (pointer: fine)");
let activeExercisePreviewTrigger = null;
let exercisePreviewReturnFocus = null;
let previewOpenTimer;
let previewCloseTimer;

function closeExerciseHoverPreview() {
  clearTimeout(previewOpenTimer);
  clearTimeout(previewCloseTimer);
  hideExerciseHoverPreview();
}

function hideExerciseHoverPreview() {
  if (exerciseHoverPreview.hidden) return;
  activeExercisePreviewTrigger?.removeAttribute("aria-describedby");
  activeExercisePreviewTrigger = null;
  exerciseHoverPreview.classList.remove("is-visible");
  exerciseHoverPreview.setAttribute("aria-hidden", "true");
  exerciseHoverPreview.hidden = true;
  exerciseHoverPreviewContent.replaceChildren();
}

function positionExerciseHoverPreview(card) {
  const anchor = card.getBoundingClientRect();
  const panel = exerciseHoverPreview;
  const margin = 12;
  const gap = 10;
  const right = document.documentElement.clientWidth - margin;
  const bottom = window.innerHeight - margin;
  const width = panel.offsetWidth;
  let left;
  let top = Math.max(margin, anchor.top);
  if (anchor.right + gap + width <= right) {
    left = anchor.right + gap;
  } else if (anchor.left - gap - width >= margin) {
    left = anchor.left - gap - width;
  } else {
    // Wide workout rows can occupy the entire column.
    const above = anchor.top - margin - gap;
    const below = bottom - anchor.bottom - gap;
    const room = Math.max(above, below);
    if (room < 175) return false;
    panel.style.setProperty("--preview-space", room + "px");
    left = Math.min(right - width, Math.max(margin, anchor.left + (anchor.width - width) / 2));
    top = below >= above ? anchor.bottom + gap : anchor.top - gap - panel.offsetHeight;
  }
  panel.style.left = left + "px";
  panel.style.top = Math.max(margin, Math.min(top, bottom - panel.offsetHeight)) + "px";
  return true;
}

function scheduleExercisePreview(card, exercise) {
  if (!exercisePreviewHoverQuery.matches || exercisePreviewDialog.open) return;
  clearTimeout(previewOpenTimer);
  if (card === activeExercisePreviewTrigger) {
    clearTimeout(previewCloseTimer);
    return;
  }
  previewOpenTimer = setTimeout(() => {
    if (!card.isConnected || !card.getClientRects().length || document.querySelector("dialog[open]")) return;
    closeExerciseHoverPreview();
    populateExercisePreview(exerciseHoverPreviewContent, exercise, "exercise-hover-preview-title");
    exerciseHoverPreview.style.removeProperty("--preview-space");
    exerciseHoverPreview.hidden = false;
    if (!positionExerciseHoverPreview(card)) return closeExerciseHoverPreview();
    activeExercisePreviewTrigger = card;
    card.setAttribute("aria-describedby", "exercise-hover-preview-content");
    exerciseHoverPreview.setAttribute("aria-hidden", "false");
    exerciseHoverPreview.setAttribute("aria-label", exercise.name + " exercise preview");
    exerciseHoverPreview.classList.add("is-visible");
  }, 300);
}

function leaveExercisePreview() {
  clearTimeout(previewOpenTimer);
  clearTimeout(previewCloseTimer);
  // Allow crossing the gutter without cancelling a new card's pending preview.
  previewCloseTimer = setTimeout(hideExerciseHoverPreview, 180);
}

exerciseHoverPreview.addEventListener("pointerenter", () => {
  clearTimeout(previewCloseTimer);
  clearTimeout(previewOpenTimer);
});
exerciseHoverPreview.addEventListener("pointerleave", leaveExercisePreview);
exercisePreviewHoverQuery.addEventListener("change", closeExerciseHoverPreview);

function openExercisePreviewDialog(trigger, exercise) {
  closeExerciseHoverPreview();
  exercisePreviewReturnFocus = trigger;
  populateExercisePreview(
    exercisePreviewDialogContent,
    exercise,
    "exercise-preview-dialog-title",
    true
  );
  if ([4, 11, 17].includes(exercise.id)) {
    const link = makeElement("a", "coach-learn-link", "Learn with Coach");
    link.href = "/coach?movement=" + exercise.id;
    exercisePreviewDialogContent.append(link);
  }
  exercisePreviewDialog.showModal();
}

function attachExercisePreview(card, exercise) {
  card.tabIndex = 0;
  card.setAttribute("role", "button");
  card.setAttribute("aria-haspopup", "dialog");
  card.setAttribute("aria-controls", "exercise-preview-dialog");
  card.setAttribute("aria-label", `Open exercise preview for ${exercise.name}`);

  card.addEventListener("pointerenter", (event) => {
    if (event.pointerType === "mouse") scheduleExercisePreview(card, exercise);
  });
  card.addEventListener("pointerleave", leaveExercisePreview);
  card.addEventListener("focus", () => {
    if (!exercisePreviewReturnFocus && card.matches(":focus-visible")) scheduleExercisePreview(card, exercise);
  });
  card.addEventListener("blur", closeExerciseHoverPreview);
  card.addEventListener("click", () => {
    if (!exercisePreviewDialog.open) openExercisePreviewDialog(card, exercise);
  });
  card.addEventListener("keydown", (event) => {
    if (event.target !== card || !["Enter", " "].includes(event.key)) return;
    event.preventDefault();
    if (!exercisePreviewDialog.open) openExercisePreviewDialog(card, exercise);
  });
}

exercisePreviewCloseButton.addEventListener("click", () => {
  exercisePreviewDialog.close();
});
exercisePreviewDialog.addEventListener("click", (event) => {
  if (event.target === exercisePreviewDialog) exercisePreviewDialog.close();
});
exercisePreviewDialog.addEventListener("close", () => {
  exercisePreviewDialogContent.replaceChildren();
  if (exercisePreviewReturnFocus?.isConnected) exercisePreviewReturnFocus.focus();
  exercisePreviewReturnFocus = null;
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && exercisePreviewDialog.open) {
    event.preventDefault();
    exercisePreviewDialog.close();
    return;
  }
  if (event.key === "Escape") closeExerciseHoverPreview();
});
window.addEventListener("resize", closeExerciseHoverPreview);
window.addEventListener("blur", closeExerciseHoverPreview);
window.addEventListener("scroll", event => {
  if (!exerciseHoverPreview.contains(event.target)) closeExerciseHoverPreview();
}, true);

const el = id => document.getElementById(id);
let clockState = null;
let deadline = 0;
let clockGeneration = 0;
let clockSaving = false;
let continuation = "manual";
let previewEstimates = {};
let previewSequences = {};
let previewOpeningReady = 0;
let openingReady = 0;
let timedSets = new Set();
let recapSessionId = null;
let skippedWork = {};
let addedRest = {};

function settled(key) {
  return completedWorkoutSteps.has(key) || Object.hasOwn(skippedWork, key);
}

function allSetsSettled() {
  return workoutSteps.length > 0 && workoutSteps.every(({key}) => settled(key));
}
let restEvents = {};
let spokenExercises = new Set();
let preparedKey = null;
const playerAudio = createWorkoutAudio(workoutTracks, window, false);
let accountPreferences = null, accountIdentity = null, profileHydrating = false, profileAvailable = false, profileTimer = null;
let profileWrites = Promise.resolve();
const audioPanel = el("audio-panel");
let audioTrigger = null;
let playerTrigger = null;

async function loadPythonMusicPlaylist() {
  try {
    const prefs = playerAudio.preferences;
    const seed = crypto.getRandomValues(new Uint32Array(1))[0];
    const data = await requestJson("/api/music/playlist", {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify({
        track_ids: workoutTracks.map((_, index) => index),
        shuffle: prefs.shuffle,
        seed,
        cycles: 1,
      }),
    });
    playerAudio.setShufflePlaylist(data.playlist);
  } catch (error) {
    playerAudio.setShufflePlaylist([]);
  }
}

function refreshAudioControls() {
  const prefs = playerAudio.preferences;
  el("coach").value = prefs.voice;
  el("coach").disabled = !playerAudio.voiceSupported;
  el("preview-voice").disabled = el("replay").disabled = el("coach").disabled || prefs.voice === "off";
  el("chime").disabled = !window.AudioContext;
  el("chime").checked = prefs.effects;
  el("music-on").checked = prefs.music;
  el("music-volume").value = Math.round(prefs.volume * 100);
  el("shuffle").checked = prefs.shuffle;
  el("loop-track").checked = prefs.loop;
  el("track-name").textContent = playerAudio.title;
  if (el("music-track")) {
    if (!el("music-track").options.length) {
      el("music-track").replaceChildren(...workoutTracks.map(([name], index) =>
        new Option(name, String(index))));
    }
    el("music-track").value = String(playerAudio.trackIndex);
  }
  el("audio-status").textContent = playerAudio.status || (!playerAudio.voiceSupported ? "Voice Coach is unavailable in this browser." : "");
  el("music-play").textContent = playerAudio.musicPaused ? "Play music" : "Pause music";
}
playerAudio.onChange = () => { refreshAudioControls(); syncProfileAudio(); if (!profileHydrating) scheduleProfileSave(); };
refreshAudioControls();
el("coach").onchange = e => playerAudio.configure("voice", e.target.value);
for (const [id, key] of [["chime","effects"],["music-on","music"],["loop-track","loop"]]) {
  el(id).onchange = e => playerAudio.configure(key, e.target.checked);
}
el("shuffle").onchange = async e => {
  playerAudio.configure("shuffle", e.target.checked);
  await loadPythonMusicPlaylist();
};
el("music-volume").oninput = e => playerAudio.configure("volume", Number(e.target.value)/100);
el("music-track").onchange = e => playerAudio.selectTrack(Number(e.target.value));
el("music-play").onclick = () => playerAudio.toggleMusic();
el("previous-track").onclick = () => playerAudio.changeTrack(-1);
el("next-track").onclick = () => playerAudio.changeTrack(1, playerAudio.preferences.shuffle);
el("preview-voice").onclick = () => { playerAudio.cancel(); playerAudio.say(["Welcome to LockIn. Get ready when you are."]); };
document.querySelectorAll("[data-audio]").forEach(button => button.onclick = () => {
  audioTrigger = button;
  audioPanel.showModal();
});
const playerPanel = el("player-panel");
el("player-settings").onclick = () => { playerTrigger = el("player-settings"); paintClock(); playerPanel.showModal(); };
el("close-player").onclick = () => playerPanel.close();
el("close-audio").onclick = () => audioPanel.close();
audioPanel.addEventListener("close", () => { if (!audioPanel.open) audioTrigger?.focus(); });
playerPanel.addEventListener("close", () => { if (!playerPanel.open) playerTrigger?.focus(); });
for (const dialog of [audioPanel, playerPanel]) {
  let backdropDown = false;
  dialog.addEventListener("pointerdown", event => { backdropDown = event.target === dialog; });
  dialog.addEventListener("pointerup", event => {
    if (backdropDown && event.target === dialog) dialog.close();
    backdropDown = false;
  });
  dialog.addEventListener("pointercancel", () => { backdropDown = false; });
}

function exerciseGuidance(step, replay = false) {
  const lines = step.exercise.instructions || [];
  const repeated = spokenExercises.has(step.exercise.id) ||
    workoutSteps.some(s => s.exercise.id === step.exercise.id && completedWorkoutSteps.has(s.key));
  const intro = step.exercise.name + ", set " + step.setNumber + ".";
  const movement = lines.slice(1);
  const cue = movement.find(line => /\b(slowly|steady|controlled|breathe|keep|avoid)\b/i.test(line));
  if (clockState.phase === "Rest" && !replay)
    return [clockState.resume ? "Take a break. Then return to " + intro : "Rest. Up next, " + intro];
  if (replay) return [intro, ...lines];
  if (repeated || playerAudio.preferences.voice === "minimal") return [intro, cue];
  spokenExercises.add(step.exercise.id);
  return movement.length && preparedKey === step.key ? movement : [intro, ...lines];
}
el("replay").onclick = () => {
  if (!currentWorkoutSessionId) return;
  playerAudio.cancel();
  speakGuidance(workoutSteps[currentWorkoutStepIndex], true);
};

function speakGuidance(step, replay = false) {
  const instructions = step.exercise.instructions || [];
  playerAudio.say(exerciseGuidance(step, replay).filter(Boolean).map(text => ({
    text, key:step.key, exercise:step.exercise.name, index:instructions.indexOf(text)
  })));
}
playerAudio.onSpeech = (event, instruction) => {
  const list = el("instruction-timeline");
  if (!instruction || instruction.index < 0) return;
  if (instruction.key !== workoutSteps[currentWorkoutStepIndex]?.key) {
    if (event !== "start") el("finishing-instruction").hidden = true;
    return;
  }
  const row = list.querySelector(`[data-index="${instruction.index}"]`);
  if (!row) return;
  if (event === "start") {
    list.querySelectorAll(".speaking").forEach(item => item.classList.remove("speaking"));
    row.classList.remove("spoken");
    row.classList.add("speaking");
  } else {
    row.classList.remove("speaking");
    if (event === "end") row.classList.add("spoken");
  }
};

// Persist whole seconds as before, but don't add a partial second on each pause.
const pausedMillis = new WeakMap();
const workEnded = new WeakMap();
function freezeClock(stopAudio = true) {
  clockGeneration++;
  if (deadline && clockState) {
    const now = Date.now();
    if (clockState.phase === "Workout") workEnded.set(clockState, Math.min(now, deadline));
    const ms = Math.max(0, deadline - now);
    clockState.remaining = Math.ceil(ms / 1000);
    pausedMillis.set(clockState, ms);
  }
  deadline = 0;
  clearInterval(stepTimer);
  if (stopAudio) playerAudio.pause();
}

function formatDuration(value) {
  if (!Number.isFinite(value) || value < 0) return "—";
  const seconds = Math.round(value);
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor(seconds / 60) % 60;
  return hours ? hours + ":" + String(minutes).padStart(2, "0") + ":" + String(seconds % 60).padStart(2, "0")
    : minutes + ":" + String(seconds % 60).padStart(2, "0");
}

function newClock(phase, seconds, ready = 0, after = null) {
  return {phase, remaining:seconds, total:seconds, ready, ...(after ? {after} : {})};
}

// A pause within the first second can leave the full duration on the clock.
const startedClocks = new WeakSet();
function playerAction(step, previous) {
  const {phase, remaining, total} = clockState;
  const work = phase === "Workout";
  const stage = work ? "Exercise" : phase === "Get Ready" ? "Get ready"
    : clockState.resume ? "Extra rest" : previous?.recovery_kind === "optional" ? "Rest" : "Recovery";
  if (deadline) return [stage, "Pause Workout"];
  if (!remaining) {
    if (work && continuation === "manual" && step.exercise.reps != null)
      return ["Finish your reps", "Finish Set"];
    return [clockSaving || workoutProgressSaving ? "Saving progress…" : "Timer ended", "Try Again"];
  }
  if (remaining < total || startedClocks.has(clockState) || phase === "Rest")
    return [work ? "Workout paused" : stage + " paused", "Resume Workout"];
  if (phase === "Get Ready") return ["Ready to start", "Start Countdown"];
  if (!completedWorkoutSteps.size && !Object.keys(skippedWork).length)
    return ["Ready to start", "Start Set Timer"];
  return ["Ready to start", previous?.exercise.id === step.exercise.id ? "Start Next Set" : "Start Exercise"];
}

function paintClock() {
  if (!clockState) return;
  const {phase, total, remaining} = clockState;
  const step = workoutSteps[currentWorkoutStepIndex];
  const next = phase === "Workout" ? workoutSteps[currentWorkoutStepIndex + 1] : step;
  const percent = total ? Math.round(100 * remaining / total) : 0;
  el("clock-card").dataset.phase = phase;
  el("clock-card").style.setProperty("--remaining", percent + "%");
  const previous = workoutSteps.find(item => item.key === clockState.after) || workoutSteps[currentWorkoutStepIndex - 1];
  const [status, label] = playerAction(step, previous);
  const performed = completedWorkoutSteps.has(step?.key);
  const confirmReps = phase === "Workout" && !remaining && continuation === "manual" && step.exercise.reps != null;
  const automatic = continuation === "auto";
  const layout = el("clock-card").closest(".active-step-layout");
  if (layout.dataset.phase !== phase) layout.dataset.phase = phase;
  const same = next && next.exercise.id === (phase === "Workout" ? step : previous)?.exercise.id;
  const nextText = !next ? "" : same ? "Next: Set " + next.setNumber + " of " + next.exercise.sets
    : "Up next · " + next.exercise.name;
  const hint = confirmReps ? "Select Finish Set when you’re done."
    : phase === "Rest" && clockState.resume ? "Return to " + step.exercise.name
    : phase === "Get Ready" ? "" : nextText;
  const setText = (id, value) => {
    if (el(id).textContent !== value) el(id).textContent = value;
  };
  const preparing = phase === "Get Ready" && deadline && previous;
  setText("clock-phase", preparing ? (same ? "Next set" : "Next exercise") : status);
  const repSet = phase === "Workout" && step?.exercise.reps != null;
  el("clock-card").classList.toggle("rep-set", repSet);
  setText("clock-mode", repSet ? (performed ? "Set complete" : "Target " + step.exercise.reps + " reps") : automatic ? "" : "Manual");
  setText("clock-time", [Math.floor(remaining / 60), remaining % 60].map(n => String(n).padStart(2,"0")).join(":"));
  setText("clock-next", hint);
  el("clock-next").hidden = !hint;
  setText("clock-toggle", label);
  el("start-now").hidden = phase !== "Get Ready";
  el("start-now").disabled = clockSaving || workoutProgressSaving;
  if (!completeStepButton.hasAttribute("aria-busy")) setText("complete-step-button", performed ? "Mark Set Incomplete" :
    automatic && remaining ? "Finish Set Early" : "Finish Set");
  completeStepButton.classList.toggle("main-action", confirmReps);
  completeStepButton.hidden = phase !== "Workout" || Object.hasOwn(skippedWork, step?.key)
    || (step?.exercise.reps == null && continuation === "auto" && remaining > 0 && !performed);
  el("clock-toggle").hidden = allSetsSettled() || confirmReps;
  completeStepButton.disabled = workoutProgressSaving || clockSaving || phase !== "Workout";
  el("discard-workout").disabled = clockSaving || workoutProgressSaving;
  el("clock-toggle").disabled = clockSaving || workoutProgressSaving || (phase === "Workout" && !remaining && completedWorkoutSteps.has(step?.key));
  el("session-mode").value = continuation;
  setText("session-mode-tip", automatic
    ? "After you start, timers advance each set. Your workout saves automatically."
    : "Start each set when ready. Select Finish Set after your reps. Timed sets finish automatically.");
  el("session-mode").disabled = clockSaving || workoutProgressSaving;
  el("clock-extra").disabled = clockSaving || workoutProgressSaving;
  el("clock-skip").hidden = phase !== "Rest";
  el("work-skip").hidden = phase !== "Workout" || settled(step?.key);
  el("work-skip").disabled = clockSaving || workoutProgressSaving;
  el("clock-skip").disabled = clockSaving || workoutProgressSaving;
  el("clock-extra").hidden = phase === "Get Ready" || (phase === "Workout" && settled(step?.key));
  setText("clock-extra", phase === "Rest" ? "Add 15 Seconds" : "Rest 15 Seconds");
}

async function checkpointClock() {
  clockSaving = true;
  paintClock();
  try {
    await saveProgress(workoutSteps[currentWorkoutStepIndex].key);
  } finally {
    clockSaving = false;
    paintClock();
  }
}

async function clockExpired() {
  freezeClock(false);
  playerAudio.endSentence();
  if (clockState.phase === "Workout") {
    if (continuation === "auto" || workoutSteps[currentWorkoutStepIndex].exercise.reps == null) {
      await completeSet(true);
      return;
    }
    paintClock();
    try { await checkpointClock(); } catch (error) { activeStepMessage.textContent = error.message; }
    if (!deadline && clockState?.phase === "Workout" && !clockState.remaining && continuation === "manual")
      playerAudio.say(["Finish your reps, then select Finish Set."]);
    return;
  }
  const generation = clockGeneration;
  const expired = clockState;
  const wasReady = clockState.phase === "Get Ready";
  if (clockState.phase === "Rest" && clockState.resume) clockState = clockState.resume;
  else if (clockState.phase === "Rest" && clockState.ready) clockState = newClock("Get Ready", clockState.ready, 0, clockState.after);
  else clockState = newClock("Workout", workoutSteps[currentWorkoutStepIndex].work_seconds);
  paintClock();
  renderWorkoutStepCarousel();
  try {
    await checkpointClock();
    if (generation === clockGeneration && continuation === "manual" && !wasReady) playerAudio.say([expired.resume ? "Rest over. Resume when ready." : "Rest over. Start when ready."]);
    if (generation === clockGeneration && (continuation === "auto" || wasReady) && !el("end-dialog").open && workoutSheet.classList.contains("is-open")) runClock();
  } catch (error) {
    if (generation === clockGeneration) {
      clockState = expired;
      paintClock();
      renderWorkoutStepCarousel();
      activeStepMessage.textContent = error.message;
    }
  }
}

function speakSetup(step) {
  preparedKey = step.key;
  const text = step.exercise.instructions[0];
  playerAudio.say([{text:step.exercise.name + ". " + (text || ""), key:step.key, exercise:step.exercise.name, index:0}]);
}

function runClock() {
  if (deadline || !clockState) return;
  if (!clockState.remaining) {
    if ((continuation === "auto" || clockState.phase !== "Workout" || workoutSteps[currentWorkoutStepIndex].exercise.reps == null) && !workoutProgressSaving && !clockSaving) void clockExpired();
    return paintClock();
  }
  const step = workoutSteps[currentWorkoutStepIndex];
  const needsSetup = playerAudio.voiceSupported && playerAudio.preferences.voice === "guided" &&
    preparedKey !== step.key && !spokenExercises.has(step.exercise.id) &&
    !workoutSteps.some(s => s.exercise.id === step.exercise.id && completedWorkoutSteps.has(s.key));
  if (clockState.phase === "Workout" && needsSetup && !playerAudio.speaking) speakSetup(step);
  startedClocks.add(clockState);
  const ms = pausedMillis.get(clockState);
  deadline = Date.now() + (Math.ceil(ms / 1000) === clockState.remaining ? ms : clockState.remaining * 1000);
  pausedMillis.delete(clockState);
  playerAudio.start();
  playerAudio.cue();
  if (clockState.phase === "Get Ready") {
    const generation = clockGeneration;
    playerAudio.afterSentence(() => {
      if (generation === clockGeneration && deadline) {
        if (needsSetup) speakSetup(step);
        else playerAudio.say(["Get ready for " + step.exercise.name + "."]);
      }
    });
  } else speakGuidance(step);
  paintClock();
  const generation = clockGeneration;
  stepTimer = setInterval(() => {
    if (generation !== clockGeneration || !deadline) return;
    clockState.remaining = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
    paintClock();
    if (!clockState.remaining) clockExpired();
  }, 150);
}

el("start-now").onclick = () => {
  if (clockState?.phase !== "Get Ready" || clockSaving || workoutProgressSaving) return;
  freezeClock(false);
  clockState.remaining = 0;
  void clockExpired();
};
el("clock-toggle").onclick = async () => {
  if (clockSaving || workoutProgressSaving) return;
  if (deadline) {
    freezeClock();
    paintClock();
    try { await checkpointClock(); } catch (error) { activeStepMessage.textContent = error.message; }
  } else runClock();
};
el("session-mode").onchange = async () => {
  if (!currentWorkoutSessionId) { el("continue-mode").value = el("session-mode").value; el("continue-mode").onchange(); return; }
  const before = continuation;
  freezeClock();
  continuation = el("session-mode").value;
  try {
    await checkpointClock();
    activeStepMessage.textContent = "Mode saved.";
  } catch (error) {
    continuation = before;
    paintClock();
    activeStepMessage.textContent = error.message;
  }
};
async function changeInterval(action) {
  const step = workoutSteps[currentWorkoutStepIndex];
  if (!currentWorkoutSessionId || !step || clockSaving || workoutProgressSaving) return;
  const wasRunning = Boolean(deadline);
  const expectedPhase = action === "add" || action === "skip_work" ? "Workout" : "Rest";
  if (clockState?.phase !== expectedPhase) return;
  freezeClock(false);
  clockSaving = true;
  paintClock();
  try {
    const saved = await saveProgress(step.key, false, action);
    clockState = saved.clock;
    restEvents = saved.rest_events || {};
    skippedWork = saved.skipped_work || {};
    addedRest = saved.added_rest || {};
    currentWorkoutStepIndex = workoutSteps.findIndex(entry => entry.key === saved.current_key);
    el("workout-duration").textContent = `Estimated duration ${formatDuration(saved.estimated_seconds)}`;
    if (action === "skip" || action === "skip_added" || action === "skip_work") playerAudio.endSentence();
    renderCurrentWorkoutStep(allSetsSettled() ? "All sets finished." : "", true);
    if (allSetsSettled() && continuation === "auto") await finishWorkout();
    else if (!allSetsSettled() && (action === "add"
      || action === "skip_work" && clockState.phase === "Rest"
      || wasRunning && (continuation === "auto" || clockState.phase === "Rest"))) runClock();
  } catch (error) {
    activeStepMessage.textContent = error.message;
    if (wasRunning) runClock();
  } finally {
    clockSaving = false;
    if (clockState) paintClock();
  }
}

el("clock-skip").onclick = () => changeInterval(clockState.resume ? "skip_added" : "skip");
el("work-skip").onclick = () => changeInterval("skip_work");
el("clock-extra").onclick = () => changeInterval(
  clockState.phase === "Rest" ? (clockState.resume ? "extend_added" : "extend") : "add"
);

function renderCurrentWorkoutStep(message = "", keepSpeech = false) {
  const step = workoutSteps[currentWorkoutStepIndex];
  if (!step) return;

  el("recap-history").hidden = el("recap-home").hidden = true;
  el("feel-label").hidden = false;
  el("feedback-save-status").hidden = true;
  recapSessionId = null;
  const { exercise, exerciseIndex, setNumber } = step;
  freezeClock(!keepSpeech);
  activeStepPosition.textContent = `Exercise ${exerciseIndex + 1} of ${currentExercises.length}`;
  activeSetCounter.textContent = `Set ${setNumber} of ${exercise.sets}`;
  activeExerciseTitle.textContent = exercise.name;
  activeExerciseKeywords.textContent = (exercise.keywords || [])
    .map(prettyLabel)
    .join(" · ");

  activeStepPrescription.replaceChildren();
  let prescription = "";
  if (exercise.reps !== null) prescription = `${exercise.reps} reps per set`;
  else if (exercise.hold_seconds !== null) prescription = `${formatDuration(exercise.hold_seconds)} hold`;
  else if (exercise.work_seconds !== null) prescription = `${formatDuration(exercise.work_seconds)} work`;
  if (prescription) activeStepPrescription.append(makeElement("li", "active-step-main-prescription", prescription));
  if (!prescription) activeStepPrescription.append(makeElement("li", "", `${formatDuration(step.work_seconds)} movement`));
  const timeline = el("instruction-timeline");
  timeline.replaceChildren(...exercise.instructions.map((instruction, index) => {
    const item = makeElement("li", "", instruction);
    item.dataset.index = String(index);
    return item;
  }));
  timeline.dataset.exercise = String(exercise.id);
  const previousSpeech = playerAudio.currentInstruction;
  const finishing = el("finishing-instruction");
  finishing.hidden = !previousSpeech || previousSpeech.key === step.key || previousSpeech.index < 0;
  finishing.textContent = finishing.hidden ? "" : `Finishing ${previousSpeech.exercise}: ${previousSpeech.text}`;

  if (!clockState) clockState = newClock("Workout", step.work_seconds);
  paintClock();
  activeStepAnimation.replaceChildren(
    createExerciseMedia(exercise, "active-exercise-media", "active-step-placeholder", true)
  );
  const workoutComplete = allSetsSettled();
  const shouldFocusFinishButton = workoutComplete && workoutCompletionOverlay.hidden;
  finishWorkoutButton.hidden = !workoutComplete;
  workoutCompletionOverlay.hidden = !workoutComplete;
  workoutSheetPanel.classList.toggle("workout-complete", workoutComplete);
  workoutCompletionMessage.textContent = workoutComplete ? message : "";
  activeStepMessage.textContent = workoutComplete ? "" : message;
  renderWorkoutProgress();
  renderJourney();
  if (shouldFocusFinishButton) finishWorkoutButton.focus();
}

function renderWorkoutProgress() {
  workoutProgress.replaceChildren(...workoutSteps.map((step, index) => {
    const segment = makeElement("span", "workout-progress-segment");
    segment.setAttribute("aria-hidden", "true");
    segment.classList.toggle("is-complete", completedWorkoutSteps.has(step.key));
    segment.classList.toggle("is-skipped", Object.hasOwn(skippedWork, step.key));
    segment.classList.toggle("is-current", index === currentWorkoutStepIndex);
    return segment;
  }));
  workoutProgress.setAttribute("aria-valuemax", String(workoutSteps.length));
  const skipped = Object.keys(skippedWork).length;
  workoutProgress.setAttribute("aria-valuenow", String(completedWorkoutSteps.size + skipped));
  workoutProgress.setAttribute("aria-valuetext", `${completedWorkoutSteps.size} performed, ${skipped} skipped`);
  renderWorkoutStepCarousel();
}

const floorCovers = new Map([
  [47, "prone"], [48, "prone"], [49, "prone"],
  [92, "side-plank"], [99, "hollow"], [142, "kneeling"], [146, "supine"],
  [150, "side-lying"], [154, "push-up"], [164, "seated"]
]);

function createExerciseThumbnail(exercise, mediaClass) {
  const frame = makeElement("div", mediaClass + " exercise-cover");
  const pose = floorCovers.get(Number(exercise.id));
  if (pose) frame.dataset.pose = pose;
  const image = makeElement("img");
  image.loading = "lazy";
  image.decoding = "async";
  image.alt = ""; // Adjacent heading identifies the exercise.
  image.addEventListener("error", () => {
    frame.textContent = "Cover unavailable";
  });
  image.src = `/static/illustrations/exercises/exercise-${exercise.id}.webp`;
  frame.append(image);
  return frame;
}

function renderWorkoutStepCarousel() {
  workoutStepCarousel.replaceChildren(...workoutSteps.flatMap((step, index) => {
    const completed = completedWorkoutSteps.has(step.key);
    const skipped = Object.hasOwn(skippedWork, step.key);
    const thumbnail = makeElement("button", "workout-step-thumbnail");
    thumbnail.type = "button";
    thumbnail.classList.toggle("is-current", index === currentWorkoutStepIndex);
    thumbnail.classList.toggle("is-complete", completed);
    thumbnail.setAttribute("aria-current", index === currentWorkoutStepIndex ? "step" : "false");
    thumbnail.setAttribute(
      "aria-label",
      `${step.exercise.name}, set ${step.setNumber}${completed ? ", completed" : skipped ? ", skipped" : ""}`
    );

    thumbnail.append(createExerciseThumbnail(
      step.exercise,
      "workout-step-thumbnail-media"
    ));
    const details = makeElement("span", "workout-step-thumbnail-details");
    details.append(
      makeElement("span", "workout-step-thumbnail-name", step.exercise.name),
      makeElement("span", "workout-step-thumbnail-set", `Set ${step.setNumber}`),
      makeElement("span", "workout-step-thumbnail-status", completed ? "Complete" : skipped ? "Skipped" : index === currentWorkoutStepIndex ? "Current" : "Upcoming")
    );
    thumbnail.append(details);
    thumbnail.append(makeElement("span", "workout-step-thumbnail-check", completed ? "✓" : ""));
    thumbnail.addEventListener("click", async () => {
      if (completeStepButton.disabled || finishWorkoutButton.disabled || workoutProgressSaving || clockSaving || skipped || clockState?.phase !== "Workout") return;
      workoutProgressSaving = true;
      freezeClock();
      const previousClock = clockState;
      paintClock();
      try {
        if (clockState?.phase !== "Workout") return;
        clockState = newClock("Workout", step.work_seconds);
        await saveProgress(step.key, false, null, null, previousClock);
        currentWorkoutStepIndex = index;
        renderCurrentWorkoutStep();
      } catch (error) {
        clockState = previousClock;
        activeStepMessage.textContent = error.message;
      } finally {
        workoutProgressSaving = false;
        paintClock();
      }
    });
    const rows = [thumbnail];
    if (addedRest[step.key]) {
      const current = index === currentWorkoutStepIndex && !!clockState?.resume;
      const row = makeElement("div", "schedule-period", `Added rest · ${formatDuration(addedRest[step.key])}`);
      row.classList.toggle("is-current", current);
      rows.unshift(row);
    }
    for (const [phase, duration] of [["Rest", step.recovery_seconds], ["Get Ready", step.transition_seconds]]) {
      if (!duration) continue;
      const event = phase === "Rest" ? restEvents[step.key] : null;
      const label = phase === "Rest" ? (step.recovery_kind === "optional" ? "Optional rest" : "Recovery") : phase;
      const shownDuration = duration + (event?.added_seconds || 0);
      const row = makeElement("div", "schedule-period", `${label} · ${formatDuration(shownDuration)}`);
      const nextIsCurrent = clockState?.after ? clockState.after === step.key : index + 1 === currentWorkoutStepIndex;
      const current = nextIsCurrent && !clockState?.resume && clockState?.phase === phase;
      row.classList.toggle("is-current", current);
      const periodComplete = (completed || skipped) && !current && (!nextIsCurrent || (phase === "Rest" && clockState?.phase !== "Rest"));
      row.classList.toggle("is-complete", periodComplete);
      row.textContent += event?.status === "skipped" ? ` · Skipped after ${formatDuration(event.actual_seconds)}` : current ? " · Current" : periodComplete ? " · Complete" : " · Upcoming";
      rows.push(row);
    }
    return rows;
  }));
  if (openingReady) {
    const row = makeElement("div", "schedule-period", `Get Ready · ${formatDuration(openingReady)}`);
    const firstReady = currentWorkoutStepIndex === 0 && clockState?.phase === "Get Ready" && !clockState.after;
    row.classList.toggle("is-current", firstReady);
    row.classList.toggle("is-complete", !firstReady);
    workoutStepCarousel.prepend(row);
  }
  const currentThumbnail = workoutStepCarousel.querySelector(".workout-step-thumbnail.is-current");
  if (currentThumbnail && currentThumbnail.closest("details")?.open) {
    currentThumbnail.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth", block: "nearest", inline: "center" });
  }
}

function renderActiveWorkout(workout) {
  const availableGoals = [...goalOptions.querySelectorAll(".goal-card")]
    .map((card) => card.dataset.goal);
  if (!isValidStoredWorkout(workout, availableGoals)) {
    plannerMessage.textContent = "Your saved workout could not be restored. Please start a new workout.";
    return;
  }

  if (currentWorkoutSessionId !== workout.session_id)
    el("how-to").open = !matchMedia("(max-width: 700px)").matches;
  currentGoal = workout.goal;
  currentLevel = workout.level;
  currentEquipment = workout.feedback?.selected_equipment ?? workout.equipment;
  currentWorkoutSessionId = workout.session_id;
  currentWorkoutStructureMode = workout.structure_mode;
  currentWorkoutNotes = workout.notes || "";
  currentExercises = workout.exercises;
  currentDuration = workout.duration;
  freezeClock();
  spokenExercises = new Set();
  preparedKey = null;
  timedSets = new Set(workout.timed_set_keys || []);
  skippedWork = workout.skipped_work || {};
  addedRest = workout.added_rest || {};
  restEvents = workout.rest_events || {};
  clockState = workout.clock || null;
  openingReady = workout.opening_ready_seconds || 0;
  el("feel").value = "";
  syncFeeling();
  continuation = workout.continue_mode || "manual";
  currentRevision = workout.revision;
  el("continue-mode").value = continuation;
  el("continue-mode").onchange();
  document.querySelector("#structure-mode").value = workout.structure_mode;
  el("structure-mode").onchange();
  const indices = new Map(currentExercises.map((exercise, index) => [exercise.id, index]));
  workoutSteps = workout.sequence.map((step) => ({
    ...step, exerciseIndex: indices.get(step.exercise_id),
    exercise: currentExercises[indices.get(step.exercise_id)], setNumber: step.set_number,
  }));
  const validStepKeys = new Set(workoutSteps.map((step) => step.key));
  completedWorkoutSteps = new Set(
    workout.completed_set_keys.filter((key) => validStepKeys.has(key))
  );
  currentWorkoutStepIndex = workoutSteps.findIndex((step) => step.key === workout.current_key);
  if (currentWorkoutStepIndex === -1) currentWorkoutStepIndex = 0;
  selectGoal(workout.goal);
  durationSelect.value = String(workout.duration);
  document.querySelectorAll('input[name="level"]').forEach((input) => {
    input.checked = input.value === workout.level;
  });
  equipmentOptions.querySelectorAll('input[name="equipment"]').forEach((input) => {
    input.checked = currentEquipment.includes(input.value);
  });
  syncEquipment();
  document.querySelector("#workout-focus").textContent = prettyLabel(workout.goal);
  document.querySelector("#workout-level").textContent = prettyLabel(workout.level);
  document.querySelector("#workout-duration").textContent = `Estimated duration ${formatDuration(workout.estimated_seconds)}`;
  workoutActions.hidden = false;
  startButton.hidden = true;
  saveAndClearButton.hidden = false;
  continueWorkoutButton.hidden = false;
  setEmptyState(null);
  renderPlanFeedback(workout.feedback ?? null);
  workoutSection.classList.add("is-in-progress");
  workoutSection.hidden = false;
  activeWorkoutMessage.textContent = "";
  activeWorkoutMessage.className = "status-message";
  renderExercises();
  renderCurrentWorkoutStep();
  workoutSection.scrollIntoView({ behavior: "smooth", block: "start" });
}

function hideGeneratedWorkout() {
  freezeClock();
  clockState = null;
  setEmptyState(null);
  renderPlanFeedback(null);
  workoutSection.hidden = true;
  workoutSection.classList.remove("is-in-progress");
  workoutActions.hidden = true;
  startButton.hidden = true;
  saveAndClearButton.hidden = true;
  continueWorkoutButton.hidden = true;
  exerciseList.replaceChildren();
  currentWorkoutSessionId = null;
  currentExercises = [];
  currentDuration = 0;
  currentRecommendationSeed = null;
  workoutSteps = [];
  currentWorkoutStepIndex = 0;
  completedWorkoutSteps.clear();
  skippedWork = {};
  addedRest = {};
  finishWorkoutButton.hidden = true;
  workoutCompletionOverlay.hidden = true;
  workoutSheetPanel.classList.remove("workout-complete");
  activeWorkoutMessage.textContent = "";
}

async function pauseWorkout(workout) {
  if (!workout || typeof workout.session_id !== "string" || !workout.session_id) {
    throw new Error("There is no active workout to save.");
  }
  if (workout.session_id === currentWorkoutSessionId) freezeClock();
  await requestJson("/api/active-workout/pause", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      session_id: workout.session_id,
      revision: workout.revision,
      clock: workout.session_id === currentWorkoutSessionId ? clockState : workout.clock,
      work_ended_ms: workout.session_id === currentWorkoutSessionId ? workEnded.get(clockState) : undefined,
      current_key: workout.current_key,
      structure_mode: workout.structure_mode || "block",
      completed_set_keys: Array.isArray(workout.completed_set_keys)
        ? workout.completed_set_keys
        : [],
      notes: workout.notes || "",
    }),
  });
}

function promptToReplaceWorkout(action, workout, sessionId = null) {
  pendingNewWorkoutAction = { action, sessionId };
  pendingWorkoutToPause = workout;
  const hasActiveWorkout = Boolean(workout);
  const actionLabels = {
    create: ["Start a new workout?", "create new"],
    start: ["Start a new workout?", "create new"],
    redo: ["Redo this workout?", "redo workout"],
    resume: ["Resume another workout?", "resume workout"],
  };
  const [title, buttonLabel] = actionLabels[action];
  newWorkoutConfirmTitle.textContent = title;
  newWorkoutConfirmDescription.textContent = hasActiveWorkout
    ? "Your current workout and completed sets will be saved in History so you can resume it later."
    : "Your unfinished workouts are already saved in History and will remain available.";
  confirmNewWorkoutButton.textContent = hasActiveWorkout
    ? `Yes, save and ${buttonLabel}`
    : `Yes, ${buttonLabel}`;
  newWorkoutConfirmMessage.textContent = "";
  newWorkoutConfirmDialog.showModal();
}

function renderExercise(exercise) {
  const card = makeElement("article", "exercise-card");
  card.dataset.exerciseId = String(exercise.id);
  card.append(createExerciseThumbnail(exercise, "exercise-media"));

  const content = makeElement("div", "exercise-content");
  const heading = makeElement("div", "exercise-top");
  heading.append(makeElement("h3", "exercise-title", exercise.name));
  if (exercise.phase) heading.append(makeElement("span", "", `${prettyLabel(exercise.phase)} / ${prettyLabel(exercise.level)}`));
  content.append(heading);

  const keywords = (exercise.keywords || []).map(prettyLabel);
  if (keywords.length) {
    content.append(makeElement("p", "exercise-keywords", keywords.join(" · ")));
  }

  const equipment = makeElement("div", "exercise-equipment");
  equipment.setAttribute("aria-label", "Required equipment");
  if (exercise.equipment.length) {
    exercise.equipment.forEach((item) => {
      const equipmentItem = makeElement("span", "exercise-equipment-item");
      const icon = makeElement("span", "equipment-icon");
      icon.setAttribute("aria-hidden", "true");
      icon.innerHTML = equipmentIcons[item] || equipmentIcons.bar;
      equipmentItem.append(icon, makeElement("span", "exercise-equipment-name", prettyLabel(item)));
      equipment.append(equipmentItem);
    });
  } else {
    equipment.append(makeElement("span", "no-required-equipment", "No required equipment"));
  }
  content.append(equipment);

  const specifics = makeElement("ul", "exercise-specifics");
  const setCount = `${exercise.sets} ${exercise.sets === 1 ? "set" : "sets"}`;
  let prescription = "";
  if (exercise.reps !== null) prescription = ` × ${exercise.reps} reps`;
  else if (exercise.hold_seconds !== null) prescription = ` × ${formatDuration(exercise.hold_seconds)} hold`;
  else if (exercise.work_seconds !== null) prescription = ` × ${formatDuration(exercise.work_seconds)} work`;
  specifics.append(makeElement("li", "", `${setCount}${prescription}`));
  if (Number.isFinite(exercise.rest_seconds) && exercise.rest_seconds > 0) {
    specifics.append(makeElement("li", "", `${formatDuration(exercise.rest_seconds)} rest between sets`));
  }
  content.append(specifics);
  card.append(content);
  attachExercisePreview(card, exercise);
  return card;
}

function renderJourney() {
  const entries = currentExercises.map(e => {
    const done = Array.from({length:e.sets}, (_,i) => completedWorkoutSteps.has(e.id + ":" + (i+1))).filter(Boolean).length;
    const current = workoutSteps[currentWorkoutStepIndex]?.exercise.id === e.id && done < e.sets;
    const status = done === e.sets ? "Completed" : current ? "Current" : done ? "In progress" : "Upcoming";
    return makeElement("li", current ? "current" : "", `${prettyLabel(e.phase || "main")} · ${e.name} · ${prettyLabel(e.level)} · ${done}/${e.sets} sets · ${status}`);
  });
  workoutSection.querySelector("#journey").replaceChildren(...entries);

  const kit = [...new Set(currentExercises.flatMap(e => e.equipment))].map(prettyLabel);
  el("duration-guide").textContent = "Requested duration " + currentDuration + " min · Actual duration varies with pace, rests and activity.";
  el("why").textContent = `Goal: ${prettyLabel(currentGoal)}. Difficulty ceiling: ${prettyLabel(currentLevel)}. ${kit.length ? "Equipment used: " + kit.join(", ") : "No equipment required"}. ${el("workout-duration").textContent} within your ${currentDuration}-minute budget.`;
}

function renderPreviewSchedule() {
  const mode = el("structure-mode").value;
  const steps = previewSequences[mode];
  const panel = el("preview-schedule");
  panel.hidden = Boolean(currentWorkoutSessionId) || !currentExercises.length || !steps?.length;
  if (panel.hidden) return;
  const ready = el("continue-mode").value === "auto" ? previewOpeningReady : 0;
  const rows = [];
  const add = (label, seconds) => rows.push(makeElement("li", "", `${label} · ${formatDuration(seconds)}`));
  if (ready) add("Get Ready", ready);
  for (const step of steps) {
    const exercise = currentExercises.find(item => item.id === step.exercise_id);
    add(`${exercise.name}, set ${step.set_number}`, step.work_seconds);
    if (step.recovery_seconds) add(step.recovery_kind === "required" ? "Recovery" : "Rest", step.recovery_seconds);
    if (step.transition_seconds) add("Get Ready", step.transition_seconds);
  }
  el("preview-timeline").replaceChildren(...rows);
  el("workout-duration").textContent = `Estimated duration ${formatDuration(previewEstimates[mode] + ready)}`;
}

function loadPreviewTiming(data) {
  previewEstimates = data.estimates;
  previewSequences = data.sequences;
  previewOpeningReady = data.opening_ready_seconds;
  currentPreviewRevision = data.preview_revision ?? null;
}

function plannerPreferences() {
  return {
    goal: goalSelect.value,
    level: plannerForm.querySelector('input[name="level"]:checked')?.value,
    duration: Number(durationSelect.value),
    equipment: [...equipmentOptions.querySelectorAll("input:checked")].map(input => input.value),
  };
}

function matchesPlanPreferences() {
  const form = plannerPreferences();
  return form.goal === currentGoal && form.level === currentLevel && form.duration === currentDuration
    && [...form.equipment].sort().join() === [...currentEquipment].sort().join();
}

function setFeedbackText(element, value) {
  if (element.textContent !== value) element.textContent = value;
}

function renderPlanFeedback(notice = currentPlanFeedback) {
  currentPlanFeedback = notice;
  const banner = el("workout-feedback");
  const visible = Boolean(notice?.title && notice?.message && matchesPlanPreferences());
  if (visible) {
    setFeedbackText(el("workout-feedback-title"), notice.title);
    setFeedbackText(el("workout-feedback-message"), notice.message);
    banner.dataset.severity = notice.severity;
  }
  banner.hidden = !visible;
}

function refreshPreferenceFeedback() {
  renderPlanFeedback();
  if (currentEmptyFeedback) workoutSection.hidden = !matchesPlanPreferences();
}

function validatePreview(data, seed) {
  if (!Array.isArray(data?.exercises) || !data.exercises.length
      || !data.exercises.every(isValidStoredExercise)
      || !Number.isSafeInteger(data.recommendation_seed)
      || (seed !== undefined && data.recommendation_seed !== seed)
      || !Number.isInteger(data.preview_revision)
      || !Number.isFinite(data.opening_ready_seconds)
      || !Number.isFinite(data.estimated_seconds)) throw new Error("Invalid workout preview.");
  const ids = new Set(data.exercises.map(exercise => exercise.id));
  if (ids.size !== data.exercises.length || !["stagger", "block"].every(mode =>
    Number.isFinite(data.estimates?.[mode]) && Array.isArray(data.sequences?.[mode])
      && data.sequences[mode].length && data.sequences[mode].every(step => step
        && ids.has(step.exercise_id) && Number.isInteger(step.set_number)
        && Number.isFinite(step.work_seconds)))) throw new Error("Invalid workout schedule.");
}

function applySwapPreview(data, index) {
  loadPreviewTiming(data);
  currentExercises = data.exercises;
  renderPlanFeedback(data.feedback ?? null);
  plannerMessage.textContent = data.feedback?.message ? "" : data.plan_note || "";
  renderExercises();
  exerciseList.querySelectorAll(".swap-action")[index]?.focus({ preventScroll: true });
}

async function swapExercise(id, button, inlineFeedback) {
  if (swappingPreview || generatingPreview || startButton.disabled || currentWorkoutSessionId) return;
  const originalPreview = currentExercises;
  const index = originalPreview.findIndex(exercise => exercise.id === id);
  const seed = currentRecommendationSeed;
  const revision = currentPreviewRevision;
  const isCurrent = () => !currentWorkoutSessionId && currentExercises === originalPreview;
  swappingPreview = true;
  startButton.disabled = true;
  const buttons = exerciseList.querySelectorAll(".swap-action");
  buttons.forEach(item => item.disabled = true);
  button.textContent = "Swapping…";
  setFeedbackText(inlineFeedback, "");
  try {
    const data = await requestJson("/api/recommendations", {method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({goal:currentGoal, level:currentLevel, duration:currentDuration, equipment:currentEquipment,
        structure_mode:el("structure-mode").value, continue_mode:el("continue-mode").value, swaps:[id],
        recommendation_seed:seed, preview_revision:revision})});
    validatePreview(data, seed);
    if (data.preview_revision <= revision) throw new Error("Invalid Swap revision.");
    if (isCurrent()) applySwapPreview(data, index);
  } catch (error) {
    if (!isCurrent()) return;
    if (error.feedback?.status === "stale_revision") {
      try {
        const latest = await requestJson(`/api/recommendations/${seed}`);
        validatePreview(latest, seed);
        if (isCurrent() && latest.preview_revision > revision) {
          applySwapPreview(latest, index);
          plannerMessage.textContent = "Refreshed the saved preview.";
          return;
        }
      } catch {
        // Keep the visible plan if the authoritative preview is unavailable.
      }
    }
    if (isCurrent()) {
      setFeedbackText(inlineFeedback, error.feedback?.message || "Couldn't swap this exercise. Please try again.");
    }
  } finally {
    swappingPreview = false;
    if (currentRecommendationSeed === seed && !currentWorkoutSessionId) startButton.disabled = false;
    button.textContent = "Swap";
    buttons.forEach(item => item.disabled = false);
  }
}

function renderExercises() {
  closeExerciseHoverPreview();
  exerciseList.replaceChildren(...currentExercises.map(e => {
    const card = renderExercise(e);
    if (!currentWorkoutSessionId) {
      const swap = makeElement("button", "swap-action", "Swap");
      swap.type = "button";
      const inlineFeedback = makeElement("p", "swap-feedback");
      inlineFeedback.id = `swap-feedback-${e.id}`;
      inlineFeedback.setAttribute("role", "status");
      inlineFeedback.setAttribute("aria-atomic", "true");
      swap.setAttribute("aria-describedby", inlineFeedback.id);
      swap.onclick = event => { event.stopPropagation(); swapExercise(e.id, swap, inlineFeedback); };
      card.querySelector(".exercise-content").append(swap, inlineFeedback);
    }
    return card;
  }));
  renderPreviewSchedule();
  renderJourney();
}


function sameClockCheckpoint(saved, expected) {
  if (!saved || !expected) return saved === expected;
  return ["phase", "remaining", "total", "ready", "after"].every(field => saved[field] === expected[field])
    && sameClockCheckpoint(saved.resume, expected.resume);
}

async function saveProgress(currentKey, keepalive = false, restAction = null, finishedInterval = null, workClock = clockState) {
  const payload = {
    session_id: currentWorkoutSessionId, revision: currentRevision,
    structure_mode: currentWorkoutStructureMode, completed_set_keys: [...completedWorkoutSteps],
    continue_mode: continuation, timed_set_keys: [...timedSets], clock: clockState, current_key: currentKey, notes: currentWorkoutNotes,
    ...(restAction ? {rest_action:restAction} : {}),
    work_ended_ms: workEnded.get(workClock),
    ...(workClock !== clockState && !finishedInterval ? {departing_remaining: workClock.remaining} : {}),
    ...(finishedInterval ? {finished_interval: finishedInterval} : {}),
  };
  const request = {
    keepalive, method: "PUT", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  };
  let workout;
  try {
    ({active_workout: workout} = await requestJson("/api/active-workout", request));
  } catch (error) {
    if (keepalive || restAction || (error.status && error.status < 500)) throw error;
    // A lost response can follow a committed write. Inspect its revision before retrying.
    const {active_workout: latest} = await requestJson("/api/active-workout");
    const equalKeys = (saved, expected) => saved.length === expected.length && expected.every(key => saved.includes(key));
    if (!latest || latest.session_id !== payload.session_id) throw error;
    if (latest.revision === payload.revision) {
      ({active_workout: workout} = await requestJson("/api/active-workout", request));
    } else if (latest.revision === payload.revision + 1 && latest.current_key === payload.current_key
        && latest.continue_mode === payload.continue_mode && latest.structure_mode === payload.structure_mode
        && latest.notes === payload.notes && sameClockCheckpoint(latest.clock, payload.clock)
        && equalKeys(latest.completed_set_keys, payload.completed_set_keys)
        && equalKeys(latest.timed_set_keys || [], payload.timed_set_keys)) {
      workout = latest;
    } else {
      throw error;
    }
  }
  if (currentWorkoutSessionId === workout.session_id) currentRevision = workout.revision;
  return workout;
}

completeStepButton.addEventListener("click", () => completeSet(false));

async function completeSet(fromTimer) {
  if (workoutCloseInProgress) return;
  const step = workoutSteps[currentWorkoutStepIndex];
  if (!step || clockState?.phase !== "Workout" || workoutProgressSaving || clockSaving || Object.hasOwn(skippedWork, step.key)) return;

  if (!currentWorkoutSessionId) {
    activeStepMessage.textContent = "Please start your workout first.";
    return;
  }

  // Keep a copy in case saving fails.
  const previousCompletedSets = new Set(completedWorkoutSteps);
  freezeClock(false);
  const previousTimed = new Set(timedSets);
  const previousClock = clockState;
  const previousStepIndex = currentWorkoutStepIndex;

  if (completedWorkoutSteps.has(step.key)) {
    completedWorkoutSteps.delete(step.key);
    timedSets.delete(step.key);
  } else {
    completedWorkoutSteps.add(step.key);
    if (fromTimer) timedSets.add(step.key);

    const next = workoutSteps.findIndex((item, index) =>
      index > currentWorkoutStepIndex && !settled(item.key));
    const firstRemaining = workoutSteps.findIndex((item) => !settled(item.key));
    if (firstRemaining >= 0) currentWorkoutStepIndex = next >= 0 ? next : firstRemaining;
  }

  const restoreSet = busyButton(completeStepButton, completedWorkoutSteps.has(step.key) ? "Finishing set…" : "Updating set…");
  workoutProgressSaving = true;
  el("discard-workout").disabled = true;
  activeStepMessage.textContent = "";

  try {
    playerAudio.endSentence();
    const nextStep = workoutSteps[currentWorkoutStepIndex];
    clockState = newClock("Workout", nextStep.work_seconds);
    if (completedWorkoutSteps.has(step.key) && !allSetsSettled()) {
      if (step.recovery_seconds) clockState = newClock("Rest", step.recovery_seconds, step.transition_seconds, step.key);
      else if (step.transition_seconds) clockState = newClock("Get Ready", step.transition_seconds, 0, step.key);
    }
    const interval = completedWorkoutSteps.has(step.key) ? {key: step.key, remaining: previousClock.remaining} : null;
    await saveProgress(workoutSteps[currentWorkoutStepIndex].key, false, null, interval, previousClock);
    if (interval && !workoutSheet.hidden) {
      const toast = el("set-saved");
      clearTimeout(toast.hideTimer);
      toast.hidden = false;
      toast.hideTimer = setTimeout(() => { toast.hidden = true; }, 950);
    }
    const message = allSetsSettled()
      ? (continuation === "auto" ? "All sets finished." : "Select Save Workout to add this workout to History.")
      : completedWorkoutSteps.has(step.key)
        ? "Set completed. Progress saved!"
        : "Set marked incomplete. Progress saved!";

    renderCurrentWorkoutStep(allSetsSettled() ? message : "", true);
    if (allSetsSettled() && continuation === "auto") {
      await finishWorkout();
    }
    if (allSetsSettled()) playerAudio.afterSentence(() => {
      if (allSetsSettled()) { playerAudio.pause(); updateWakeLock(); }
    });
    if (!allSetsSettled() && (clockState.phase === "Rest" || continuation === "auto")) runClock();

  } catch (error) {
    // Restore the previous state if saving fails.
    timedSets = previousTimed;
    completedWorkoutSteps = previousCompletedSets;
    clockState = previousClock;
    currentWorkoutStepIndex = previousStepIndex;

    renderCurrentWorkoutStep("Could not save progress: " + error.message);
  } finally {
    restoreSet();
    workoutProgressSaving = false;
    paintClock();
  }
}

el("discard-workout").onclick = () => { if (clockSaving || workoutProgressSaving) return; freezeClock(); paintClock(); el("end-dialog").showModal(); };
el("keep").onclick = () => el("end-dialog").close();
el("save-exit").onclick = () => { el("end-dialog").close(); closeWorkoutSheet(); };
el("end-now").addEventListener("click", async (event) => {
  el("end-dialog").close();
  const button = event.currentTarget;
  button.disabled = true;
  try {
    await requestJson("/api/active-workout", {
      method: "DELETE", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({session_id: currentWorkoutSessionId, revision: currentRevision}),
    });
    clearInterval(stepTimer);
    currentWorkoutSessionId = null;
    closeWorkoutSheet();
    workoutSection.hidden = true;
    plannerMessage.textContent = "Workout discarded. You can choose a new plan.";
  } catch (error) {
    activeStepMessage.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});

finishWorkoutButton.addEventListener("click", () => finishWorkout());

async function finishWorkout() {
  if (!currentWorkoutSessionId || finishWorkoutButton.disabled) return;
  if (!allSetsSettled()) {
    activeStepMessage.textContent = "Finish or skip each scheduled set before saving.";
    return;
  }

  finishWorkoutButton.disabled = true;
  workoutCompletionMessage.textContent = "Saving workout to your history...";
  finishWorkoutButton.textContent = "Saving...";

  try {
    const completionRequest = {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        session_id: currentWorkoutSessionId,
        revision: currentRevision, feedback: el("feel").value,
        structure_mode: currentWorkoutStructureMode,
        completed_set_keys: [...completedWorkoutSteps],
        notes: currentWorkoutNotes
      })
    };
    let saved;
    try {
      saved = await requestJson("/api/workouts", completionRequest);
    } catch (error) {
      if (error.status && error.status < 500) throw error;
      // The session ID makes resubmission safe if the response was lost.
      saved = await requestJson("/api/workouts", completionRequest);
    }

    const detail = await requestJson("/api/history/" + encodeURIComponent(saved.session_id));
    currentWorkoutSessionId = null;
    hideGeneratedWorkout();
    updateWakeLock();

    workoutCompletionOverlay.hidden = false;
    workoutSheetPanel.classList.add("workout-complete");
    el("recap-history").hidden = el("recap-home").hidden = false;
    recapSessionId = continuation === "auto" ? saved.session_id : null;
    el("feel-label").hidden = !recapSessionId;
    const sets = detail.exercises.reduce((n,e) => n + e.sets_completed, 0);
    const skipped = Object.keys(detail.plan.skipped_work || {}).length;
    const timing = ["Estimated duration " + formatDuration(detail.plan.estimated_seconds)];
    if (detail.elapsed_seconds != null) timing.unshift("Actual duration " + formatDuration(detail.elapsed_seconds));
    const progress = [`${detail.plan.timed_set_keys?.length || 0} finished by timer`];
    if (skipped) progress.push(`${skipped} skipped`);
    workoutCompletionMessage.replaceChildren(
      makeElement("span", "recap-goal", `Saved · ${prettyLabel(detail.goal)}`),
      makeElement("strong", "recap-counts", `${detail.exercises.length} exercises · ${sets} sets`),
      makeElement("span", "", progress.join(" · ")),
      makeElement("span", "", timing.join(" · "))
    );
    const awards = LockInAnalytics.announce(saved.unlocked || []);
    if (awards.length) {
      workoutCompletionMessage.append(makeElement("strong", "badge-notice", "Unlocked · " + awards.join(", ")));
    }
    playerAudio.say(["Workout saved."]);
    el("recap-history").focus();
    await Promise.all([loadHistory(), loadStats()]);

  } catch (error) {
    workoutCompletionMessage.textContent = "Could not finish workout: " + error.message;
  } finally {
    finishWorkoutButton.disabled = false;
    finishWorkoutButton.textContent = "Save Workout";
  }
}

function syncFeeling() {
  const field = el("feel");
  for (const button of el("feel-options").children) {
    button.disabled = field.disabled;
    button.setAttribute("aria-pressed", String(button.value === field.value));
  }
}
for (const option of el("feel").options) {
  if (!option.value) continue;
  const choice = makeElement("button","feel-choice",option.text);
  choice.type = "button";
  choice.value = option.value;
  choice.onclick = () => {
    const field = el("feel");
    field.value = field.value === choice.value ? "" : choice.value;
    field.dispatchEvent(new Event("change",{bubbles:true}));
  };
  el("feel-options").append(choice);
}
syncFeeling();
el("feel").onchange = async (event) => {
  syncFeeling();
  const id = recapSessionId;
  if (!id) return; // Manual mode submits the value with its Finish action.
  const field = event.currentTarget;
  const status = el("feedback-save-status");
  field.disabled = true;
  syncFeeling();
  status.hidden = false;
  status.textContent = "Saving feedback…";
  try {
    await requestJson(`/api/history/${encodeURIComponent(id)}/feedback`, {
      method: "PATCH", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({feedback: field.value}),
    });
    if (recapSessionId === id) status.textContent = "Feedback saved.";
  } catch (error) {
    if (recapSessionId === id) status.textContent = error.message;
  } finally {
    field.disabled = false;
    syncFeeling();
  }
};

function setEmptyState(notice) {
  currentEmptyFeedback = notice;
  el("no-results").hidden = !notice;
  workoutSection.querySelector(".journey-panel").hidden = Boolean(notice);
  if (notice) {
    setFeedbackText(el("no-results-title"), notice.title);
    setFeedbackText(el("no-results-message"), notice.message);
  }
}

function renderEmptyWorkout(preferences, notice) {
  currentGoal = preferences.goal;
  currentLevel = preferences.level;
  currentEquipment = preferences.equipment;
  currentDuration = preferences.duration;
  currentRecommendationSeed = null;
  currentPreviewRevision = null;
  currentExercises = [];
  workoutSteps = [];
  currentWorkoutStepIndex = 0;
  completedWorkoutSteps.clear();
  storeDraftPreview(null);
  renderPlanFeedback(null);
  el("workout-focus").textContent = prettyLabel(currentGoal);
  el("workout-level").textContent = prettyLabel(currentLevel);
  el("workout-duration").textContent = `${currentDuration} minutes`;
  closeExerciseHoverPreview();
  exerciseList.replaceChildren();
  workoutSection.hidden = false;
  setEmptyState(notice);
  refreshPreferenceFeedback();
  workoutActions.hidden = true;
  startButton.hidden = true;
  continueWorkoutButton.hidden = true;
  saveAndClearButton.hidden = true;
  activeWorkoutMessage.textContent = "";
  workoutSection.scrollIntoView({ behavior: "smooth", block: "start" });
}

el("edit-workout-preferences").onclick = () => goalTrigger.focus();
plannerForm.addEventListener("change", refreshPreferenceFeedback);

function makeRecordDeleteButton(label, action) {
  const button = makeElement("button", "record-delete-button");
  button.type = "button";
  button.setAttribute("aria-label", label);
  button.title = label;
  button.innerHTML = '<svg class="icon-outline" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6h18M8 6V4.5A1.5 1.5 0 0 1 9.5 3h5A1.5 1.5 0 0 1 16 4.5V6M5.5 6l1 13h11l1-13M10 10v5M14 10v5"/></svg>';
  button.addEventListener("click", action);
  return button;
}

let pendingRecordDeletion = null;
const recordDeleteDialog = el("record-delete-dialog");
const recordDeleteDescription = el("record-delete-description");
const recordDeleteConfirm = el("record-delete-confirm");
const recordDeleteCancel = el("record-delete-cancel");

async function deleteWorkouts([kind, ...ids]) {
  if (!ids.length) return;
  const count = ids.length;
  pendingRecordDeletion = { kind, ids };
  recordDeleteDescription.textContent = count === 1
    ? "Permanently delete this workout?"
    : `Permanently delete ${count} selected workouts?`;
  recordDeleteConfirm.textContent = count === 1 ? "Delete workout" : `Delete ${count} workouts`;
  recordDeleteDialog.showModal();
}

recordDeleteCancel.addEventListener("click", () => recordDeleteDialog.close());
recordDeleteDialog.addEventListener("cancel", (event) => {
  if (recordDeleteConfirm.disabled) {
    event.preventDefault();
  } else {
    pendingRecordDeletion = null;
  }
});
recordDeleteDialog.addEventListener("click", (event) => {
  if (event.target === recordDeleteDialog && !recordDeleteConfirm.disabled) {
    recordDeleteDialog.close();
  }
});
recordDeleteDialog.addEventListener("close", () => {
  pendingRecordDeletion = null;
  recordDeleteConfirm.disabled = false;
});

recordDeleteConfirm.addEventListener("click", async () => {
  if (!pendingRecordDeletion) return;
  const pending = pendingRecordDeletion;
  recordDeleteConfirm.disabled = true;
  recordDeleteCancel.disabled = true;
  try {
    const endpoint = pending.kind === "paused" ? "/api/paused-workouts" : "/api/history";
    await requestJson(endpoint, {
      method: "DELETE",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_ids: pending.ids }),
    });
    pendingRecordDeletion = null;
    recordDeleteDialog.close();
    if (pending.kind === "paused") {
      pausedSelected.clear();
      await Promise.all([loadPausedWorkouts(), loadStats()]);
    } else {
      historySelected.clear();
      await Promise.all([loadHistory(), loadStats()]);
    }
  } catch (error) {
    recordDeleteDescription.textContent = error.message;
  } finally {
    recordDeleteConfirm.disabled = false;
    recordDeleteCancel.disabled = false;
  }
});

function updateHistorySelection() {
  const count = historySelected.size;
  el("history-selected-count").textContent = `${count} selected`;
  el("history-delete-selected").disabled = count === 0;
  el("history-select-all").textContent =
    historySelected.size > 0 && [...historyList.querySelectorAll(".record-selection input")].every((input) => input.checked)
      ? "Deselect all"
      : "Select all";
}

function updatePausedSelection() {
  const count = pausedSelected.size;
  el("paused-selected-count").textContent = `${count} selected`;
  el("paused-delete-selected").disabled = count === 0;
  el("paused-select-all").textContent =
    pausedSelected.size > 0 && [...pausedWorkoutList.querySelectorAll(".record-selection input")].every((input) => input.checked)
      ? "Deselect all"
      : "Select all";
}

function renderHistory(history) {
  if (history.length === 0) {
    historySelectionMode = false;
    el("history-enter-selection").hidden = false;
    el("history-selection-controls").hidden = true;
    const create = makeElement("button", "button button-primary", "Create Your First Workout");
    create.type = "button";
    create.onclick = () => showPage("build");
    historyList.replaceChildren(makeElement("p", "history-empty", "Your saved workouts will show up here."), create);
    historySelected.clear();
    updateHistorySelection();
    return;
  }

  historyList.replaceChildren(...history.map((workout) => {
    const card = makeElement("article", "history-card");
    card.dataset.reviewSession = workout.session_id;
    if (historySelectionMode) {
      const selection = makeElement("label", "record-selection");
      const checkbox = makeElement("input", "");
      checkbox.type = "checkbox";
      checkbox.checked = historySelected.has(workout.session_id);
      checkbox.setAttribute("aria-label", "Select workout");
      checkbox.addEventListener("change", () => {
        if (checkbox.checked) historySelected.add(workout.session_id);
        else historySelected.delete(workout.session_id);
        updateHistorySelection();
      });
      selection.append(checkbox);
      card.append(selection);
    }
    const main = makeElement("div", "history-main");
    const summary = makeElement("div");
    const date = new Date(workout.date);
    summary.append(makeElement("p", "history-date", Number.isNaN(date.getTime()) ? workout.date : date.toLocaleString()));
    summary.append(makeElement(
      "p",
      "history-detail",
      `${workout.total_exercises} exercises · ${workout.total_sets} sets · ${Number(workout.total_duration.toFixed(2))} min estimated`
        + (workout.elapsed_seconds == null ? "" : ` / ${formatDuration(workout.elapsed_seconds)} — Total time`)
    ));
    const goalLabel = prettyLabel(workout.goal || "workout");
    main.append(summary, makeElement("span", "history-goal", workout.is_demo_sample ? "Demo sample ? " + goalLabel : goalLabel));
    card.append(main);

    const button = makeElement("button", "history-expand", "View exercises +");
    button.type = "button";
    button.setAttribute("aria-expanded", "false");
    button.addEventListener("click", async () => {
      const existing = card.querySelector(".history-exercises");
      if (existing) {
        existing.remove();
        button.textContent = "View exercises +";
        button.setAttribute("aria-expanded", "false");
        return;
      }

      button.disabled = true;
      try {
        const detail = await requestJson(`/api/history/${encodeURIComponent(workout.session_id)}`);
        const list = makeElement("ul", "history-exercises");
        if (detail.notes) list.append(makeElement("li", "", "Notes · " + detail.notes));
        if (detail.elapsed_seconds != null) list.append(makeElement("li", "", "Actual duration · " + formatDuration(detail.elapsed_seconds)));
        detail.exercises.forEach((exercise) => {
          const reps = exercise.reps_completed === null ? "" : ` × ${exercise.reps_completed} reps`;
          list.append(makeElement(
            "li",
            "",
            `${exercise.name} · ${exercise.sets_completed} sets${reps}`
          ));
        });
        card.append(list);
        button.textContent = "Hide exercises −";
        button.setAttribute("aria-expanded", "true");
      } catch (error) {
        historyMessage.textContent = error.message;
      } finally {
        button.disabled = false;
      }
    });
    


    const redoButton = makeElement("button", "history-redo", "Redo workout");
    redoButton.type = "button";

    redoButton.addEventListener("click", async () => {
      redoButton.disabled = true;
      redoButton.textContent = "Preparing workout...";

      try {
        const [active, paused] = await Promise.all([
          requestJson("/api/active-workout"),
          requestJson("/api/paused-workouts"),
        ]);
        if (active.active_workout || paused.paused_workouts.length > 0) {
          promptToReplaceWorkout("redo", active.active_workout, workout.session_id);
        } else {
          await redoSavedWorkout(workout.session_id);
        }

      } catch (error) {
        historyMessage.textContent = error.message;
      } finally {
        redoButton.disabled = false;
        redoButton.textContent = "Redo workout";
      }
    });

    const historyActions = makeElement("div", "history-actions");
    const deleteButton = makeRecordDeleteButton(
      "Delete workout",
      () => deleteWorkouts(["record", workout.session_id])
    );
    const tools = makeElement("div", "history-tools");
    tools.append(redoButton, deleteButton);
    historyActions.append(button, tools);
    card.append(historyActions);

    return card;
  }));
}

async function loadHistory() {
  try {
    latestHistory = await requestJson("/api/history");
    renderHistory(latestHistory);
  } catch (error) {
    historyList.replaceChildren();
    historyMessage.textContent = error.message;
  }
}

function renderPausedWorkouts(workouts) {
  latestPausedWorkouts = workouts;
  latestPausedId = workouts[0]?.session_id ?? null;
  LockInHome.refresh(currentWorkoutSessionId, latestPausedId);
  pausedWorkoutMessage.textContent = "";
  pausedWorkoutList.replaceChildren();
  pausedWorkoutSection.hidden = workouts.length === 0;
  if (workouts.length === 0) {
    pausedSelectionMode = false;
    pausedSelected.clear();
    el("paused-enter-selection").hidden = false;
    el("paused-selection-controls").hidden = true;
    return;
  }

  pausedWorkoutList.replaceChildren(...workouts.map((workout) => {
    const card = makeElement("article", "history-card");
    if (pausedSelectionMode) {
      const selection = makeElement("label", "record-selection");
      const checkbox = makeElement("input", "");
      checkbox.type = "checkbox";
      checkbox.checked = pausedSelected.has(workout.session_id);
      checkbox.setAttribute("aria-label", "Select unfinished workout");
      checkbox.addEventListener("change", () => {
        if (checkbox.checked) pausedSelected.add(workout.session_id);
        else pausedSelected.delete(workout.session_id);
        updatePausedSelection();
      });
      selection.append(checkbox);
      card.append(selection);
    }
    const main = makeElement("div", "history-main");
    const summary = makeElement("div");
    const totalSets = workout.exercises.reduce(
      (total, exercise) => total + exercise.sets,
      0
    );
    summary.append(makeElement(
      "p",
      "history-date",
      `${prettyLabel(workout.goal)} workout`
    ));
    summary.append(makeElement(
      "p",
      "history-detail",
      `${workout.completed_set_keys.length} of ${totalSets} sets saved · ${workout.duration} min`
    ));
    main.append(summary, makeElement("span", "history-goal", "Unfinished"));
    card.append(main);

    const resumeButton = makeElement("button", "button button-secondary resume-session", "Resume workout");
    resumeButton.type = "button";
    resumeButton.addEventListener("click", async () => {
      resumeButton.disabled = true;
      resumeButton.textContent = "Resuming...";
      pausedWorkoutMessage.textContent = "";
      try {
        const active = await requestJson("/api/active-workout");
        if (active.active_workout) {
          promptToReplaceWorkout("resume", active.active_workout, workout.session_id);
        } else {
          await resumeSavedWorkout(workout.session_id);
        }
      } catch (error) {
        pausedWorkoutMessage.textContent = error.message;
      } finally {
        resumeButton.disabled = false;
        resumeButton.textContent = "Resume workout";
      }
    });

    const actions = makeElement("div", "history-actions paused-workout-actions");
    const deleteButton = makeRecordDeleteButton(
      "Delete unfinished workout",
      () => deleteWorkouts(["paused", workout.session_id])
    );
    actions.append(resumeButton, deleteButton);
    card.append(actions);
    return card;
  }));
}

async function loadPausedWorkouts() {
  const owner = accountIdentity;
  try {
    const data = await requestJson("/api/paused-workouts");
    if (accountIdentity !== owner) return;
    renderPausedWorkouts(data.paused_workouts);
  } catch (error) {
    if (accountIdentity !== owner) return;
    latestPausedId = null;
    LockInHome.refresh(currentWorkoutSessionId, null);
    pausedWorkoutList.replaceChildren();
    pausedWorkoutSection.hidden = false;
    pausedWorkoutMessage.textContent = error.message;
  }
}

function enterSelection(kind) {
  if (kind === "history") {
    historySelectionMode = true;
    historySelected.clear();
    el("history-enter-selection").hidden = true;
    el("history-selection-controls").hidden = false;
    renderHistory(latestHistory);
    updateHistorySelection();
  } else {
    pausedSelectionMode = true;
    pausedSelected.clear();
    el("paused-enter-selection").hidden = true;
    el("paused-selection-controls").hidden = false;
    renderPausedWorkouts(latestPausedWorkouts);
    updatePausedSelection();
  }
}

function exitSelection(kind) {
  if (kind === "history") {
    historySelectionMode = false;
    historySelected.clear();
    el("history-enter-selection").hidden = false;
    el("history-selection-controls").hidden = true;
    renderHistory(latestHistory);
  } else {
    pausedSelectionMode = false;
    pausedSelected.clear();
    el("paused-enter-selection").hidden = false;
    el("paused-selection-controls").hidden = true;
    renderPausedWorkouts(latestPausedWorkouts);
  }
}

el("history-enter-selection").addEventListener("click", () => enterSelection("history"));
el("paused-enter-selection").addEventListener("click", () => enterSelection("paused"));
el("history-cancel-selection").addEventListener("click", () => exitSelection("history"));
el("paused-cancel-selection").addEventListener("click", () => exitSelection("paused"));

el("history-select-all").addEventListener("click", () => {
  if (historySelected.size === latestHistory.length) historySelected.clear();
  else latestHistory.forEach((workout) => historySelected.add(workout.session_id));
  renderHistory(latestHistory);
  updateHistorySelection();
});
el("paused-select-all").addEventListener("click", () => {
  if (pausedSelected.size === latestPausedWorkouts.length) pausedSelected.clear();
  else latestPausedWorkouts.forEach((workout) => pausedSelected.add(workout.session_id));
  renderPausedWorkouts(latestPausedWorkouts);
  updatePausedSelection();
});
el("history-delete-selected").addEventListener("click", () => {
  deleteWorkouts(["record", ...historySelected]);
});
el("paused-delete-selected").addEventListener("click", () => {
  deleteWorkouts(["paused", ...pausedSelected]);
});

async function resumeSavedWorkout(sessionId) {
  const result = await requestJson(
    `/api/paused-workouts/${encodeURIComponent(sessionId)}/resume`,
    { method: "POST" }
  );
  showPage("build");
  renderActiveWorkout(result.active_workout);
  openWorkoutSheet();
  await loadPausedWorkouts();
}

async function redoSavedWorkout(sessionId) {
  const result = await requestJson(
    `/api/history/${encodeURIComponent(sessionId)}/redo`,
    { method: "POST" }
  );
  showPage("build");
  renderActiveWorkout(result.active_workout);
  openWorkoutSheet();
  await loadPausedWorkouts();
}

const statsPeriod = document.querySelector("#stats-period");
const statsChart = document.querySelector("#stats-chart");
const statsMessage = document.querySelector("#stats-message");
const statsRows = document.querySelector("#stats-breakdown");
let latestStatsRequest = 0;

function statsDate(value) {
  const [year, month, day] = value.split("-").map(Number);
  return new Date(year, month - 1, day);
}

function renderStatsChart(activity, period) {
  const peak = Math.max(...activity.map(bucket => bucket.sessions + bucket.unfinished_sessions));
  const sessionsPerBlock = Math.max(1, Math.ceil(peak / 10));
  const rows = Math.max(5, Math.ceil(peak / sessionsPerBlock));
  const daily = period === "week" || period === "month";
  const shortDate = new Intl.DateTimeFormat(undefined, {
    week: { weekday: "short" }, month: { day: "numeric" }, year: { month: "short" }, all: {year:"numeric"}
  }[period]);
  const fullDate = new Intl.DateTimeFormat(undefined, daily
    ? { weekday: "long", month: "long", day: "numeric" }
    : period === "year" ? { month: "long", year: "numeric" } : {year:"numeric"});

  const rowDate = daily ? new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric" }) : shortDate;
  statsRows.replaceChildren(...activity.map(bucket => {
    const row = document.createElement("tr");
    const heading = document.createElement("th");
    heading.scope = "row";
    heading.textContent = rowDate.format(statsDate(bucket.date));
    row.append(heading);
    row.insertCell().textContent = bucket.sessions.toLocaleString();
    row.insertCell().textContent = bucket.unfinished_sessions.toLocaleString();
    return row;
  }));
  statsChart.style.setProperty("--stats-columns", activity.length);
  statsChart.style.setProperty("--stats-blocks", rows);
  statsChart.setAttribute("aria-label", daily ? "Workouts by day" : period === "year" ? "Workouts by month" : "Workouts by year");
  statsChart.replaceChildren(...activity.map((bucket, index) => {
    const day = statsDate(bucket.date);
    const total = bucket.sessions + bucket.unfinished_sessions;
    const description = `${fullDate.format(day)}. ${bucket.sessions} finished, ${bucket.unfinished_sessions} unfinished.`;
    const column = makeElement("div", "stats-column");
    column.setAttribute("role", "listitem");
    column.tabIndex = 0;
    column.style.setProperty("--column", index);

    const count = makeElement("span", "stats-column-count", total ? total.toLocaleString() : "–");
    const label = makeElement("span", "stats-column-label", shortDate.format(day));
    const track = makeElement("div", "stats-block-track");
    // Each cell spans a range of sessions, including a possible split between states.
    for (let row = 0; row < rows; row++) {
      const start = row * sessionsPerBlock;
      const filled = Math.min(sessionsPerBlock, Math.max(0, total - start));
      const finished = Math.min(filled, Math.max(0, bucket.sessions - start));
      const cell = makeElement("span", "stats-block");
      for (const [state, amount] of [["finished", finished], ["unfinished", filled - finished]]) {
        if (!amount) continue;
        const fill = makeElement("span", `stats-blocks is-${state}`);
        fill.style.height = `${amount / sessionsPerBlock * 100}%`;
        cell.append(fill);
      }
      track.prepend(cell);
    }
    for (const element of [count, track, label]) element.setAttribute("aria-hidden", "true");
    column.append(count, track, label, makeElement("span", "stats-column-description", description));
    return column;
  }));
}

async function loadStats() {
  const period = statsPeriod.value;
  const request = ++latestStatsRequest;
  const user = accountIdentity;
  statsChart.setAttribute("aria-busy", "true");

  try {
    const stats = await requestJson(`/api/stats?period=${period}&analytics=1`);
    if (request !== latestStatsRequest || user !== accountIdentity) return;
    const dates = new Intl.DateTimeFormat(undefined, {
      month: "short", day: "numeric", year: "numeric",
    });
    document.querySelector("#stats-period-label").textContent =
      dates.formatRange(statsDate(stats.start_date), statsDate(stats.end_date));
    const unfinished = stats.unfinished_sessions;
    document.querySelector("#stat-sessions").textContent = stats.total_sessions.toLocaleString();
    document.querySelector("#stat-unfinished").textContent = unfinished.toLocaleString();
    document.querySelector("#stat-days").textContent = stats.workout_days.toLocaleString();
    LockInAnalytics.render(stats);
    document.querySelector("#stat-sets").textContent = stats.total_sets.toLocaleString();
    renderStatsChart(stats.activity, period);
    statsMessage.textContent = stats.total_sessions || unfinished || stats.seconds || stats.total_sets
      ? "" : "No workouts in this period yet.";
  } catch (error) {
    if (request !== latestStatsRequest || user !== accountIdentity) return;
    statsChart.replaceChildren();
    statsRows.replaceChildren();
    LockInAnalytics.clear();
    document.querySelector("#stats-period-label").textContent = "";
    statsChart.closest(".stats-section").querySelectorAll(".stat-card strong").forEach(label => { label.textContent = "—"; });
    statsMessage.textContent = "Could not load statistics: " + error.message;
  } finally {
    if (request === latestStatsRequest) statsChart.removeAttribute("aria-busy");
  }
}

statsPeriod.addEventListener("change", loadStats);

async function loadOptions() {
  try {
    const options = await requestJson("/api/options");
    goalOptions.replaceChildren(...options.goals.map(renderGoalCard));
    goalTrigger.disabled = options.goals.length === 0;
    equipmentLabels = options.equipment_labels;
    equipmentOptions.replaceChildren(...options.equipment.map(renderEquipmentOption));
  } catch (error) {
    plannerMessage.textContent = error.message;
  }
}

function renderLibraryFilterOptions(container, options, selectedValues) {
  container.replaceChildren(...options.map((option) => {
    const button = makeElement("button", "library-filter-chip", option.label);
    button.type = "button";
    button.setAttribute("aria-pressed", String(selectedValues.has(option.value)));
    button.classList.toggle("is-selected", selectedValues.has(option.value));
    button.addEventListener("click", () => {
      if (selectedValues.has(option.value)) selectedValues.delete(option.value);
      else selectedValues.add(option.value);
      button.classList.toggle("is-selected", selectedValues.has(option.value));
      button.setAttribute("aria-pressed", String(selectedValues.has(option.value)));
      filterLibraryExercises();
    });
    return button;
  }));
}

function renderLibraryExercise(exercise) {
  const card = makeElement("article", "library-exercise-card");
  card.dataset.exerciseId = String(exercise.id);
  card.append(createExerciseThumbnail(
    exercise,
    "library-exercise-media"
  ));
  card.append(makeElement("h3", "library-exercise-title", exercise.name));
  const requiredEquipment = exercise.equipment.length
    ? exercise.equipment.map(prettyLabel).join(", ")
    : "No equipment";
  card.append(makeElement("p", "library-exercise-equipment", requiredEquipment));
  attachExercisePreview(card, exercise);
  return card;
}

function matchesLibraryEquipment(exercise) {
  if (selectedLibraryEquipment.size === 0) return true;

  return (exercise.equipment.length === 0 && selectedLibraryEquipment.has("__no_equipment__"))
    || exercise.equipment.some((item) => selectedLibraryEquipment.has(item));
}

function filterLibraryExercises() {
  const query = librarySearchInput.value.trim().toLowerCase();
  const level = el("library-level").value;
  const goal = el("library-goal").value;
  el("library-clear").disabled = !(librarySearchInput.value || level || goal
    || selectedLibraryEquipment.size || selectedLibraryTargets.size);
  const filteredExercises = libraryExercises.filter((exercise) => {
    const matchesName = exercise.name.toLowerCase().includes(query);
    const matchesEquipment = matchesLibraryEquipment(exercise);
    const matchesTarget = selectedLibraryTargets.size === 0
      || [...selectedLibraryTargets].some((target) => (
        target === "cardio"
          ? exercise.type === "cardio"
          : exercise.body_area.includes(target)
      ));
    return matchesName && matchesEquipment && matchesTarget
      && (!level || exercise.level === level) && (!goal || exercise.goals.includes(goal));
  });

  libraryResultCount.textContent = `${filteredExercises.length} ${
    filteredExercises.length === 1 ? "exercise" : "exercises"
  }`;
  closeExerciseHoverPreview();
  libraryExerciseGrid.replaceChildren(...filteredExercises.map(renderLibraryExercise));
  libraryEmpty.hidden = filteredExercises.length > 0;
}

async function loadLibrary() {
  if (libraryLoaded || libraryLoading) return;
  libraryLoading = true;
  libraryStatus.textContent = "Loading exercises…";
  try {
    const data = await requestJson("/api/library");
    libraryExercises = data.exercises;
    for (const [select, values] of [["library-level", data.levels], ["library-goal", data.goals]]) {
      el(select).append(...values.map(value => new Option(prettyLabel(value), value)));
    }
    equipmentLabels = data.equipment_labels;
    const equipmentOptions = data.equipment.map((item) => ({ value: item, label: prettyLabel(item) }));
    equipmentOptions.push({ value: "__no_equipment__", label: "No equipment" });
    renderLibraryFilterOptions(
      libraryEquipmentFilters,
      equipmentOptions,
      selectedLibraryEquipment
    );
    renderLibraryFilterOptions(
      libraryTargetFilters,
      data.targets.map((target) => ({
        value: target,
        label: target === "core" ? "Abs / Core" : prettyLabel(target),
      })),
      selectedLibraryTargets
    );
    libraryLoaded = true;
    libraryStatus.textContent = "";
    filterLibraryExercises();
  } catch (error) {
    libraryStatus.textContent = error.message;
  } finally {
    libraryLoading = false;
  }
}

async function loadActiveWorkout() {
  try {
    const data = await requestJson("/api/active-workout");
    if (data.active_workout) {
      renderActiveWorkout(data.active_workout);
    }
  } catch (error) {
    plannerMessage.textContent = error.message;
  }
}

goalTrigger.addEventListener("click", () => {
  setGoalPickerOpen(goalPopover.hidden);
});

document.addEventListener("click", (event) => {
  if (!goalPicker.contains(event.target)) setGoalPickerOpen(false);
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !goalPopover.hidden) {
    setGoalPickerOpen(false);
    goalTrigger.focus();
  }
});

let coachStats;
async function openCoachStats() {
  const owner = accountIdentity;
  try {
    coachStats ??= await import("/static/coach/stats.mjs");
    if (owner === accountIdentity && !el("page-tracker").hidden)
      await coachStats.load(owner, requestJson);
  } catch {
    el("coach-stats-status").textContent = "Could not load Coach stats. Reopen the tracker to try again.";
  }
}
window.addEventListener("pageshow", event => {
  if (event.persisted && accountIdentity && !el("page-tracker").hidden) openCoachStats();
});

el("home-build").onclick = () => {
  showPage("build");
  el("goal-trigger").focus({preventScroll:true});
};
el("home-tracker").onclick = () => showPage("tracker");
el("empty-clear").onclick = () => el("library-clear").click();

function syncEquipment() {
  el("no-equipment").setAttribute("aria-pressed", String(!equipmentOptions.querySelector(":checked")));
}
equipmentOptions.addEventListener("change", syncEquipment);
el("no-equipment").onclick = () => {
  equipmentOptions.querySelectorAll("input").forEach(input => { input.checked = false; });
  equipmentOptions.dispatchEvent(new Event("change", {bubbles:true}));
};

el("home-library").onclick = () => showPage("library");
el("home-resume").onclick = async event => {
  if (currentWorkoutSessionId) {
    showPage("build");
    openWorkoutSheet();
    return;
  }
  if (!latestPausedId) return;
  const button = event.currentTarget;
  button.disabled = true;
  try {
    await resumeSavedWorkout(latestPausedId);
  } catch (error) {
    el("resume-status").textContent = error.message;
    await loadPausedWorkouts();
  } finally {
    button.disabled = false;
  }
};

function showPage(pageName) {
  const page = document.querySelector(`#page-${pageName}`);
  if (!page) return;

  closeExerciseHoverPreview();
  document.querySelectorAll(".app-page").forEach((section) => {
    section.hidden = section !== page;
  });
  appNav.querySelectorAll("[data-page-target]").forEach((link) => {
    const active = link.dataset.pageTarget === pageName;
    link.classList.toggle("is-active", active);
    if (active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  if (pageName === "home") {
    el("resume-status").textContent = "";
    LockInHome.refresh(currentWorkoutSessionId, latestPausedId);
  }
  if (pageName === "tracker") {
    loadHistory();
    loadStats();
    openCoachStats();
    loadPausedWorkouts();
  }
  if (pageName === "library") loadLibrary();
  if (window.Motion && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
    window.Motion.animate(page, {
      opacity: [0, 1],
      transform: ["translateY(14px)", "translateY(0)"],
    }, { duration: .48, ease: [.2, .8, .2, 1] });
  }
  window.scrollTo({ top: 0, behavior: "instant" });
}

function setAuthMode(mode) {
  authMode = mode;
  const registering = mode === "register";
  signupNameFields.hidden = !registering;
  authFirstName.required = registering;
  authLastName.required = registering;
  if (registering) {
    authPassword.minLength = 8;
  } else {
    authPassword.removeAttribute("minlength");
  }
  document.querySelector("#signup-welcome").hidden = !registering;
  document.querySelector("#auth-title").textContent = registering ? "Sign up" : "Log in";
  authSubmit.innerHTML = registering
    ? 'Sign up <span aria-hidden="true">→</span>'
    : 'Log in <span aria-hidden="true">→</span>';
  authSwitchCopy.textContent = registering
    ? "Already have an account?"
    : "Don't have an account yet?";
  authSwitchLink.href = registering ? "#login" : "#signup";
  authSwitchLink.innerHTML = registering
    ? 'Log in <span aria-hidden="true">→</span>'
    : 'Sign up now <span aria-hidden="true">→</span>';
  authPassword.autocomplete = registering ? "new-password" : "current-password";
  passwordHint.hidden = !registering;
  authMessage.textContent = "";
}

function syncProfileAudio() {
  if (!accountPreferences) return;
  const p = playerAudio.preferences;
  accountPreferences.audio = {...p, track:playerAudio.trackIndex};
  el("profile-voice").value = p.voice;
  el("profile-voice").disabled = !playerAudio.voiceSupported;
  el("profile-music").checked = p.music;
  el("profile-track").value = String(playerAudio.trackIndex);
  el("profile-volume").value = Math.round(p.volume * 100);
  el("profile-shuffle").checked = p.shuffle;
}

function saveProfile() {
  if (!accountPreferences || !accountIdentity || !profileAvailable) return Promise.resolve(false);
  clearTimeout(profileTimer);
  const identity = accountIdentity, snapshot = JSON.stringify(accountPreferences);
  profileWrites = profileWrites.catch(() => {}).then(async () => {
    if (identity !== accountIdentity) return false;
    await requestJson("/api/profile/preferences", {method:"PUT", keepalive:true, headers:{"Content-Type":"application/json"}, body:snapshot});
    if (identity === accountIdentity) el("profile-status").textContent = "Preferences saved.";
    return true;
  }).catch(error => { if (identity === accountIdentity) el("profile-status").textContent = "Preferences could not be saved: " + error.message; return false; });
  return profileWrites;
}
function scheduleProfileSave() {
  if (!accountPreferences || profileHydrating || !profileAvailable) return;
  clearTimeout(profileTimer);
  profileTimer = setTimeout(saveProfile, 400);
}
async function loadProfile() {
  const goal = goalOptions.querySelector("[data-goal]")?.dataset.goal;
  if (!goal) return;
  el("profile-goal").replaceChildren(new Option("Choose a goal", ""), ...[...goalOptions.querySelectorAll("[data-goal]")].map(node => new Option(prettyLabel(node.dataset.goal),node.dataset.goal)));
  el("profile-duration").replaceChildren(...[...durationSelect.options].map(option => option.cloneNode(true)));
  el("profile-track").replaceChildren(...workoutTracks.map(([name], index) => new Option(name,String(index))));
  el("profile-equipment").replaceChildren(...[...equipmentOptions.querySelectorAll("input")].map(input => {
    const chip = renderEquipmentOption(input.value); chip.querySelector("input").name = "profile-equipment"; return chip;
  }));
  const defaults = {goal:"", level:"beginner", duration:30, structure_mode:"stagger", continue_mode:"auto", equipment:[],
    theme:document.documentElement.dataset.theme,
    audio:{voice:"guided", effects:false, music:true, volume:.65, shuffle:false, loop:false, track:0}};
  try {
    const result = await requestJson("/api/profile/preferences");
    accountPreferences = {...defaults, ...result.preferences, audio:{...defaults.audio, ...result.preferences.audio}};
    profileAvailable = true;
    const date = result.member_since && new Date(result.member_since);
    el("profile-member").textContent = date && Number.isFinite(date.getTime()) ? "Member since " + date.toLocaleDateString(undefined,{year:"numeric",month:"long"}) : "Member since unavailable";
  } catch (error) { accountPreferences = defaults; profileAvailable = false; el("profile-status").textContent = "Could not load preferences; changes cannot be saved: " + error.message; }
  profileHydrating = true;
  const p = accountPreferences;
  el("profile-goal").value = p.goal; el("profile-level").value = p.level; el("profile-duration").value = String(p.duration);
  el("profile-style").value = p.structure_mode; el("profile-continue").value = p.continue_mode;
  el("profile-equipment").querySelectorAll("input").forEach(input => { input.checked = p.equipment.includes(input.value); });
  Object.entries(p.audio).filter(([key]) => key !== "track").forEach(([key,value]) => playerAudio.configure(key,value));
  playerAudio.selectTrack(p.audio.track); syncProfileAudio();
  loadPythonMusicPlaylist();
  document.documentElement.dataset.theme = p.theme; el("profile-theme").value = p.theme;
  try { localStorage.setItem("lockin-theme", p.theme); } catch {}
  updateThemeButton();
  applyPlannerDefaults(p);
  profileHydrating = false;
}
function applyPlannerDefaults(p) {
  if (p.goal) selectGoal(p.goal);
  else { goalSelect.value = ""; goalSelected.textContent = "Choose a fitness goal"; goalOptions.querySelectorAll(".goal-card").forEach(card => { card.classList.remove("is-selected"); card.setAttribute("aria-pressed", "false"); }); }
  durationSelect.value = String(p.duration);
  document.querySelectorAll('input[name="level"]').forEach(input => { input.checked = input.value === p.level; });
  equipmentOptions.querySelectorAll("input").forEach(input => { input.checked = p.equipment.includes(input.value); });
  syncEquipment();
  el("structure-mode").value = p.structure_mode; el("structure-mode").onchange();
  el("continue-mode").value = p.continue_mode; el("continue-mode").onchange();
}
el("profile-form").onsubmit = async event => {
  event.preventDefault();
  if (!accountPreferences) return;
  const button = event.submitter || el("profile-form").querySelector('button[type="submit"]');
  if (button.disabled) return;
  button.disabled = true;
  button.textContent = "Saving…";
  Object.assign(accountPreferences,{goal:el("profile-goal").value,level:el("profile-level").value,duration:Number(el("profile-duration").value),
    structure_mode:el("profile-style").value,continue_mode:el("profile-continue").value,
    equipment:[...el("profile-equipment").querySelectorAll("input:checked")].map(input => input.value)});
  try {
    const saved = await saveProfile();
    if (saved && !currentWorkoutSessionId && !currentExercises.length) applyPlannerDefaults(accountPreferences);
  } finally {
    button.disabled = false;
    button.textContent = "Save workout defaults";
  }
};
for (const [id,key,convert] of [["profile-voice","voice",e=>e.target.value],["profile-music","music",e=>e.target.checked],
  ["profile-volume","volume",e=>Number(e.target.value)/100],["profile-shuffle","shuffle",e=>e.target.checked]]) {
  el(id).addEventListener(id === "profile-volume" ? "input" : "change", event => playerAudio.configure(key,convert(event)));
}
el("profile-shuffle").addEventListener("change", () => loadPythonMusicPlaylist());
el("profile-track").onchange = event => playerAudio.selectTrack(Number(event.target.value));
el("profile-theme").onchange = event => { document.documentElement.dataset.theme = event.target.value; try { localStorage.setItem("lockin-theme", event.target.value); } catch {} updateThemeButton(); accountPreferences.theme = event.target.value; scheduleProfileSave(); };
el("profile-logout").onclick = () => logoutButton.click();

async function showApp(user, mode) {
  document.getElementById("access-dialog").close();
  window.LockInLanding?.stop();
  authSection.hidden = true;
  document.getElementById("public-experience").hidden = true;
  document.body.classList.add("signed-in");
  try {
    document.documentElement.dataset.theme = localStorage.getItem("lockin-theme") === "light" ? "light" : "dark";
  } catch { /* The account preference is applied by loadProfile. */ }
  themeToggle.hidden = false;
  updateThemeButton();
  clearLandingMotion();
  appContent.hidden = false;
  appNav.hidden = false;
  logoutButton.hidden = false;
  accountIdentity = user.id;
  document.querySelector("#profile-details").textContent = [user.first_name, user.last_name, "(" + user.username + ")"].filter(Boolean).join(" ");
  window.LockInPhoto.setUser(user);
  LockInHome.personalize(user, mode);
  document.querySelector("#footer-user").firstElementChild.textContent = `Signed in as ${user.username}`;
  const coachLink = location.hash === "#coach-stats";
  showPage("home");
  try {
    await Promise.all([
    loadOptions(),
    loadHistory(),
    loadStats(),
    loadPausedWorkouts(),
    ]);
    await loadProfile();
  } finally {
    // Resolve the account palette before revealing a restored session.
    if (document.documentElement.classList.contains("checking-session")) {
      document.body.getBoundingClientRect();
      document.documentElement.classList.remove("checking-session");
    }
  }
  await loadActiveWorkout();
  await restoreDraftPreview(user.id);
  LockInHome.refresh(currentWorkoutSessionId, latestPausedId);
  if (coachLink) {
    showPage("tracker");
    el("coach-stats").scrollIntoView();
    history.replaceState(null, "", location.pathname + location.search);
  }
}

async function checkSession() {
  try {
    const data = await requestJson("/api/auth/me");
    if (data.user) await showApp(data.user);
  } catch (error) {
    authMessage.textContent = error.message;
  }
  if (!document.body.classList.contains("signed-in")) {
    document.documentElement.dataset.theme = "dark";
    document.documentElement.classList.remove("checking-session");
    window.LockInLanding?.start();
  }
}

authSwitchLink.addEventListener("click", (event) => {
  event.preventDefault();
  const previous=accessDialog.offsetHeight;
  const registering=authMode === "login";
  setAuthMode(registering ? "register" : "login");
  authSection.scrollTop=0;
  if (!reducedMotion.matches && accessDialog.animate) {
    const next=accessDialog.offsetHeight;
    accessDialog.animate([{height:previous+"px"},{height:next+"px"}],{duration:260,easing:"ease-out"});
    for (const node of [authSection,el("auth-title")]) {
      node.animate([{opacity:.25,transform:"translateX("+(registering ? 12 : -12)+"px)"},{opacity:1,transform:"none"}],
        {duration:260,easing:"ease-out"});
    }
  }
  (registering ? authFirstName : el("auth-username")).focus({preventScroll:true});
});

appNav.addEventListener("click", (event) => {
  const link = event.target.closest("[data-page-target]");
  if (link) showPage(link.dataset.pageTarget);
});

librarySearchInput.addEventListener("input", filterLibraryExercises);
for (const id of ["library-level", "library-goal"]) el(id).onchange = filterLibraryExercises;
el("library-clear").onclick = () => {
  librarySearchInput.value = el("library-level").value = el("library-goal").value = "";
  selectedLibraryEquipment.clear();
  selectedLibraryTargets.clear();
  for (const container of [libraryEquipmentFilters, libraryTargetFilters]) {
    for (const chip of container.querySelectorAll('[aria-pressed="true"]')) {
      chip.setAttribute("aria-pressed", "false");
      chip.classList.remove("is-selected");
    }
  }
  filterLibraryExercises();
  librarySearchInput.focus();
};

authForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const submittedMode = authMode;
  authSubmit.disabled = true;
  authMessage.textContent = "";
  try {
    const data = await requestJson(`/api/auth/${submittedMode}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username: document.querySelector("#auth-username").value,
        password: authPassword.value,
        first_name: authFirstName.value,
        last_name: authLastName.value,
      }),
    });
    authForm.reset();
    await showApp(data.user, submittedMode);
  } catch (error) {
    authMessage.textContent = error.message;
  } finally {
    authSubmit.disabled = false;
  }
});

logoutButton.addEventListener("click", async () => {
  logoutButton.disabled = true;
  try {
    clearTimeout(profileTimer);
    await saveProfile();
    await requestJson("/api/auth/logout", { method: "POST" });
    if (window.BroadcastChannel) { const channel = new BroadcastChannel("lockin-auth"); channel.postMessage("logout"); channel.close(); }
    coachStats?.reset();
    latestStatsRequest++;
    LockInAnalytics.clear();
    statsChart.replaceChildren();
    statsRows.replaceChildren();
    statsPeriod.value = "week";
    window.LockInPhoto.setUser(null);
    accountPreferences = null; accountIdentity = null; profileAvailable = false;
    latestPausedId = null;
    LockInHome.clearGoal();
    appContent.hidden = true;
    appNav.hidden = true;
    authSection.hidden = false;
    document.getElementById("public-experience").hidden = false;
    document.body.classList.remove("signed-in");
    themeToggle.hidden = true;
    document.documentElement.dataset.theme = "dark";
    initLandingMotion();
    window.LockInLanding?.start();
    logoutButton.hidden = true;
    currentWorkoutSessionId = null;
    clearInterval(stepTimer);
    currentGoal = "";
    currentLevel = "";
    currentEquipment = [];
    currentExercises = [];
    currentDuration = 0;
    currentRecommendationSeed = null;
    workoutSteps = [];
    currentWorkoutStepIndex = 0;
    currentWorkoutSessionId = null;
    completedWorkoutSteps.clear();
    closeWorkoutSheet();
    finishWorkoutButton.hidden = true;
    workoutCompletionOverlay.hidden = true;
    workoutSheetPanel.classList.remove("workout-complete");
    setEmptyState(null);
    renderPlanFeedback(null);
    workoutSection.hidden = true;
    workoutActions.hidden = true;
    startButton.hidden = true;
    saveAndClearButton.hidden = true;
    continueWorkoutButton.hidden = true;
    closeExerciseHoverPreview();
    exerciseList.replaceChildren();
    activeWorkoutMessage.textContent = "";
    historyList.replaceChildren(makeElement("p", "field-hint", "Log in to see your saved workouts."));
    pausedWorkoutList.replaceChildren();
    pausedWorkoutSection.hidden = true;
    pausedWorkoutMessage.textContent = "";
    setAuthMode("login");
  } catch (error) {
    historyMessage.textContent = error.message;
  } finally {
    logoutButton.disabled = false;
  }
});

function renderDemo(report) {
  const output = el("sample-results");
  const {summary, muscles, history} = report.periods[el("sample-period").value];
  output.replaceChildren(
    makeElement("h3", "", summary.total_sessions + " completed workouts"),
    makeElement("p", "", [formatDuration(summary.seconds) + " active", summary.total_reps + " reps",
      summary.current + "-day streak"].join(" · ")),
    makeElement("h3", "", "Muscle groups")
  );
  for (const group of muscles.filter(group => group.sets)) {
    const row = makeElement("label", "", group.name + " · " + group.percent + "%");
    const bar = document.createElement("progress");
    bar.max = 100;
    bar.value = group.percent;
    row.append(bar);
    output.append(row);
  }
  output.append(makeElement("h3", "", "Achievements · All time"),
    makeElement("p", "", report.achievements.join(" · ")), makeElement("h3", "", "Workout history"));
  for (const workout of history) {
    const entry = document.createElement("details");
    entry.append(makeElement("summary", "", workout.date + " · Full body"));
    for (const move of workout.moves) {
      entry.append(makeElement("p", "", move.name + " · " + move.sets + " sets · " +
        (move.reps == null ? formatDuration(move.seconds) : move.reps + " reps")));
    }
    output.append(entry);
  }
}

for (const button of document.querySelectorAll("[data-demo]")) {
  button.onclick = async () => {
    const dialog = el("sample-report");
    const period = el("sample-period");
    dialog.showModal();
    period.disabled = true;
    el("sample-results").textContent = "Loading demo…";
    try {
      const report = await requestJson("/api/demo", {credentials:"omit"});
      period.onchange = () => renderDemo(report);
      renderDemo(report);
      period.disabled = false;
    } catch {
      el("sample-results").textContent = "Demo unavailable. Close and try again.";
    }
  };
}

function busyButton(button, label) {
  const content = [...button.childNodes];
  button.disabled = true;
  button.setAttribute("aria-busy", "true");
  button.replaceChildren(makeElement("span", "busy-wheel"), label);
  return () => {
    button.replaceChildren(...content);
    button.removeAttribute("aria-busy");
    button.disabled = false;
  };
}

plannerForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (generatingPreview || swappingPreview) return;
  plannerMessage.textContent = "";
  if (!goalSelect.value) {
    plannerMessage.textContent = "Choose a fitness goal to build your workout.";
    goalTrigger.focus();
    return;
  }
  generatingPreview = true;
  const restoreButton = busyButton(recommendButton, "Creating workout…");
  const preferences = plannerPreferences();
  try {
    if (!skipWorkoutConflictCheck) {
      if (currentWorkoutSessionId) {
        promptToReplaceWorkout("create", {
          session_id: currentWorkoutSessionId,
          revision: currentRevision,
          current_key: workoutSteps[currentWorkoutStepIndex]?.key,
          structure_mode: currentWorkoutStructureMode,
          completed_set_keys: [...completedWorkoutSteps],
          notes: currentWorkoutNotes,
        });
        return;
      }
      const [active, paused] = await Promise.all([
        requestJson("/api/active-workout"), requestJson("/api/paused-workouts")
      ]);
      if (active.active_workout) {
        promptToReplaceWorkout("create", active.active_workout);
        return;
      }
      if (paused.paused_workouts.length > 0) {
        promptToReplaceWorkout("create", null);
        return;
      }
    }
    skipWorkoutConflictCheck = false;

    const data = await requestJson("/api/recommendations", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        ...preferences, structure_mode: el("structure-mode").value, continue_mode: el("continue-mode").value,
      }),
    });
    validatePreview(data);
    showWorkoutPreview(data, preferences);
    workoutSection.scrollIntoView({ behavior: reducedMotion.matches ? "instant" : "smooth", block: "start" });
  } catch (error) {
    if (error.feedback?.status === "no_valid_plan") {
      renderEmptyWorkout(preferences, error.feedback);
    } else {
      plannerMessage.textContent = error.feedback?.message || (error.status ? error.message : "Couldn't load your workout. Please try again.");
    }
  } finally {
    skipWorkoutConflictCheck = false;
    generatingPreview = false;
    restoreButton();
  }
});

function storeDraftPreview(seed) {
  if (!accountIdentity) return;
  const key = "lockin-preview:" + accountIdentity;
  try {
    if (seed === null) sessionStorage.removeItem(key);
    else sessionStorage.setItem(key, String(seed));
  } catch { /* The preview still works without browser storage. */ }
}

async function restoreDraftPreview(owner) {
  let seed;
  try { seed = sessionStorage.getItem("lockin-preview:" + owner); }
  catch { return; }
  if (!seed || currentWorkoutSessionId || currentRecommendationSeed !== null) return;
  try {
    const draft = await requestJson("/api/recommendations/" + seed);
    if (owner !== accountIdentity || currentWorkoutSessionId || currentRecommendationSeed !== null
        || !draft.exercises.length || !draft.preferences) return;
    validatePreview(draft, Number(seed));
    const {goal, level, equipment, duration} = draft.preferences;
    selectGoal(goal);
    const radio = document.querySelector(`#level-options input[value="${level}"]`);
    if (radio) radio.checked = true;
    durationSelect.value = String(duration);
    for (const input of equipmentOptions.querySelectorAll("input")) input.checked = equipment.includes(input.value);
    syncEquipment();
    showWorkoutPreview(draft, draft.preferences);
  } catch (error) {
    if (owner === accountIdentity && error.status === 404) storeDraftPreview(null);
  }
}

function showWorkoutPreview(data, preferences) {
  currentGoal = preferences.goal;
  currentLevel = preferences.level;
  currentEquipment = preferences.equipment;
  loadPreviewTiming(data);
  currentExercises = data.exercises;
  currentDuration = preferences.duration;
  currentRecommendationSeed = data.recommendation_seed;
  storeDraftPreview(currentRecommendationSeed);
  workoutSteps = [];
  currentWorkoutStepIndex = 0;
  completedWorkoutSteps.clear();
  document.querySelector("#workout-focus").textContent = prettyLabel(currentGoal);
  document.querySelector("#workout-level").textContent = prettyLabel(currentLevel);
  document.querySelector("#workout-duration").textContent = `Estimated duration ${Math.ceil(data.estimated_seconds / 60)} min`;
  const unusedMinutes = currentDuration - Math.ceil(data.estimated_seconds / 60);
  const timeNote = unusedMinutes > 0 ? `${unusedMinutes} min left in your budget after the planned sets and recovery.` : "";
  renderPlanFeedback(data.feedback ?? null);
  plannerMessage.textContent = data.feedback?.message ? "" : [data.plan_note, timeNote].filter(Boolean).join(" ");
  workoutActions.hidden = false;
  startButton.hidden = false;
  startButton.disabled = false;
  saveAndClearButton.hidden = true;
  continueWorkoutButton.hidden = true;
  setEmptyState(null);
  workoutSection.hidden = false;
  activeWorkoutMessage.textContent = "";
  renderExercises();
}

async function startActiveWorkoutFromPlan() {
  const data = await requestJson("/api/active-workout", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      goal: currentGoal,
      level: currentLevel,
      equipment: currentEquipment,
      duration: currentDuration,
      recommendation_seed: currentRecommendationSeed, preview_revision: currentPreviewRevision, continue_mode: el("continue-mode").value,
      structure_mode: document.querySelector("#structure-mode").value,
    }),
  });
  if (!data.active_workout) {
    plannerMessage.textContent = data.empty_message;
    return;
  }
  storeDraftPreview(null);
  renderActiveWorkout(data.active_workout);
  LockInHome.clearGoal();
  openWorkoutSheet();
  playerAudio.start();
  if (continuation === "auto") runClock();
}

cancelNewWorkoutButton.addEventListener("click", () => {
  newWorkoutConfirmDialog.close();
});

newWorkoutConfirmDialog.addEventListener("close", () => {
  if (newWorkoutConfirmDialog.open) return;
  pendingNewWorkoutAction = null;
  pendingWorkoutToPause = null;
  newWorkoutConfirmTitle.textContent = "Start a new workout?";
  confirmNewWorkoutButton.textContent = "Yes, save and create new";
});

newWorkoutConfirmDialog.addEventListener("click", (event) => {
  if (event.target === newWorkoutConfirmDialog && !confirmNewWorkoutButton.disabled) {
    newWorkoutConfirmDialog.close();
  }
});

newWorkoutConfirmDialog.addEventListener("cancel", (event) => {
  if (confirmNewWorkoutButton.disabled) event.preventDefault();
});

confirmNewWorkoutButton.addEventListener("click", async () => {
  confirmNewWorkoutButton.disabled = true;
  cancelNewWorkoutButton.disabled = true;
  const pendingAction = pendingNewWorkoutAction;
  const workout = pendingWorkoutToPause;
  newWorkoutConfirmMessage.textContent = workout ? "Saving your current workout..." : "";
  try {
    if (!pendingAction) throw new Error("The requested workout action is unavailable.");
    if (workout) {
      await pauseWorkout(workout);
      if (workout.session_id === currentWorkoutSessionId) hideGeneratedWorkout();
    }
  } catch (error) {
    newWorkoutConfirmMessage.textContent = error.message;
    confirmNewWorkoutButton.disabled = false;
    cancelNewWorkoutButton.disabled = false;
    return;
  }

  await loadPausedWorkouts();
  newWorkoutConfirmDialog.close();
  confirmNewWorkoutButton.disabled = false;
  cancelNewWorkoutButton.disabled = false;
  if (pendingAction.action === "create") {
    hideGeneratedWorkout();
    skipWorkoutConflictCheck = true;
    plannerForm.requestSubmit();
  } else if (pendingAction.action === "start") {
    startButton.disabled = true;
    try {
      await startActiveWorkoutFromPlan();
    } catch (error) {
      plannerMessage.textContent = error.message;
    } finally {
      startButton.disabled = false;
    }
  } else if (pendingAction.action === "resume") {
    try {
      await resumeSavedWorkout(pendingAction.sessionId);
    } catch (error) {
      pausedWorkoutMessage.textContent = error.message;
    }
  } else if (pendingAction.action === "redo") {
    try {
      await redoSavedWorkout(pendingAction.sessionId);
    } catch (error) {
      historyMessage.textContent = error.message;
    }
  }
});

startButton.addEventListener("click", async () => {
  startButton.disabled = true;
  plannerMessage.textContent = "";
  try {
    const active = await requestJson("/api/active-workout");
    if (active.active_workout) {
      promptToReplaceWorkout("start", active.active_workout);
      return;
    }
    await startActiveWorkoutFromPlan();
  } catch (error) {
    if (error.status === 409) {
      try {
        const active = await requestJson("/api/active-workout");
        if (active.active_workout) {
          promptToReplaceWorkout("start", active.active_workout);
          return;
        }
      } catch (activeWorkoutError) {
        plannerMessage.textContent = activeWorkoutError.message;
        return;
      }
    }
    plannerMessage.textContent = error.message;
  } finally {
    startButton.disabled = false;
  }
});

continueWorkoutButton.addEventListener("click", openWorkoutSheet);

saveAndClearButton.addEventListener("click", async () => {
  if (!currentWorkoutSessionId) {
    plannerMessage.textContent = "There is no active workout to save.";
    return;
  }

  saveAndClearButton.disabled = true;
  saveAndClearButton.textContent = "Saving...";
  plannerMessage.textContent = "";
  try {
    await pauseWorkout({
      session_id: currentWorkoutSessionId,
      revision: currentRevision,
      current_key: workoutSteps[currentWorkoutStepIndex]?.key,
      structure_mode: currentWorkoutStructureMode,
      completed_set_keys: [...completedWorkoutSteps],
      notes: currentWorkoutNotes,
    });
    hideGeneratedWorkout();
    document.querySelector("#planner-title").focus();
    await loadPausedWorkouts();
  } catch (error) {
    plannerMessage.textContent = error.message;
  } finally {
    saveAndClearButton.disabled = false;
    saveAndClearButton.textContent = "Save and clear";
  }
});

checkSession();

el("structure-mode").onchange = () => {
  if (!currentWorkoutSessionId && currentExercises.length && previewEstimates[el("structure-mode").value]) {
    renderPreviewSchedule();
    plannerMessage.textContent = "";
    renderJourney();
  }
  el("style-tip").textContent = el("structure-mode").value === "block" ? "Finish one exercise before moving on." : "Switch between different exercises.";
};
el("continue-mode").onchange = () => {
  el("mode-tip").textContent = el("continue-mode").value === "auto"
    ? "Start once. Get Ready begins automatically."
    : "Start each set when ready. Select Finish Set after your reps.";
  if (!workoutSection.hidden && !currentWorkoutSessionId) renderPreviewSchedule();
};

for (const [id, page] of [["recap-home","build"],["recap-history","tracker"]]) {
  el(id).onclick = () => { closeWorkoutSheet(); showPage(page); };
}

function saveLeavingCheckpoint() {
  if (!currentWorkoutSessionId || workoutProgressSaving || clockSaving) return;
  if (!deadline) return;
  freezeClock();
  clockSaving = true;
  paintClock();
  saveProgress(workoutSteps[currentWorkoutStepIndex].key, true)
    .catch(() => {})
    .finally(() => { clockSaving = false; paintClock(); });
}
window.addEventListener("pagehide", () => { saveLeavingCheckpoint(); playerAudio.pause(); });
document.addEventListener("visibilitychange", () => {
  if (document.hidden) saveLeavingCheckpoint();
});

let screenLock = null;
let requestingLock = false;
function wantsWakeLock() {
  return el("wake").checked && !workoutSheet.hidden && currentWorkoutSessionId && workoutCompletionOverlay.hidden && !document.hidden;
}
async function updateWakeLock() {
  if (!navigator.wakeLock) { el("wake").disabled = true; return; }
  if (!wantsWakeLock()) { if (screenLock) await screenLock.release().catch(() => {}); return; }
  if (screenLock || requestingLock) return;
  requestingLock = true;
  try {
    const lock = await navigator.wakeLock.request("screen");
    screenLock = lock;
    lock.addEventListener("release", () => { if (screenLock === lock) screenLock = null; });
    if (!wantsWakeLock()) await lock.release();
  } catch { el("audio-status").textContent = "Screen wake lock is unavailable."; }
  finally { requestingLock = false; }
}
el("wake").disabled = !navigator.wakeLock;
el("wake").onchange = updateWakeLock;
document.addEventListener("visibilitychange", updateWakeLock);
el("fullscreen").hidden = !document.fullscreenEnabled;
el("fullscreen").onclick = async () => {
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await document.documentElement.requestFullscreen();
  } catch { activeStepMessage.textContent = "Fullscreen is unavailable."; }
};
document.addEventListener("fullscreenchange", () => {
  el("fullscreen").textContent = document.fullscreenElement ? "Exit fullscreen" : "Fullscreen";
});
document.addEventListener("keydown", event => {
  if (workoutSheet.hidden || !currentWorkoutSessionId || !workoutCompletionOverlay.hidden ||
      document.querySelector("dialog[open]") || event.repeat || event.altKey || event.ctrlKey || event.metaKey ||
      event.target.closest("input,select,textarea,[contenteditable=true]")) return;
  let action;
  switch (event.key.toLowerCase()) {
    case " ":
      if (event.target.closest("button,summary,a")) return;
      action = el("clock-toggle");
      break;
    case "enter":
      if (event.target.closest("button,summary,a")) return;
      action = el("clock-toggle").hidden ? completeStepButton : el("clock-toggle");
      break;
    case "m": action = el("music-on"); break;
    case "r": action = el("replay"); break;
    default: return;
  }
  event.preventDefault();
  if (!action.hidden && !action.disabled) action.click();
});


const themeToggle = document.getElementById("theme-toggle");
function updateThemeButton() {
  const dark = document.documentElement.dataset.theme === "dark";
  themeToggle.textContent = dark ? "Light theme" : "Dark theme";
  themeToggle.setAttribute("aria-label", dark ? "Switch to light theme" : "Switch to dark theme");
}
themeToggle.addEventListener("click", () => {
  if (!document.body.classList.contains("signed-in")) return;
  const theme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = theme;
  try { localStorage.setItem("lockin-theme", theme); } catch {}
  updateThemeButton();
  if (accountPreferences) { accountPreferences.theme = theme; el("profile-theme").value = theme; saveProfile(); }
});
updateThemeButton();


document.getElementById("password-visibility").addEventListener("click", event => {
  const visible = authPassword.type === "password";
  authPassword.type = visible ? "text" : "password";
  event.currentTarget.setAttribute("aria-label", visible ? "Hide password" : "Show password");
  event.currentTarget.setAttribute("aria-pressed", String(visible));
});
const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
let landingAnimations = [];
function clearLandingMotion() {
  landingAnimations.forEach(animation => {
    animation.scrollTrigger?.kill();
    animation.kill();
  });
  landingAnimations = [];
  if (window.gsap) gsap.set("#landing .reveal", {clearProps:"opacity,transform"});
}
function initLandingMotion() {
  if (landingAnimations.length || reducedMotion.matches || !window.gsap || !window.ScrollTrigger) return;
  gsap.registerPlugin(ScrollTrigger);
  landingAnimations = [...document.querySelectorAll("#landing .reveal")].map(section =>
    gsap.from(section, {
      opacity: 0, y: 28, duration: .65, ease: "power2.out", clearProps: "opacity,transform",
      delay: section.matches(".lens") ? (section.offsetLeft / innerWidth) * .36 : 0,
      scrollTrigger: {trigger: section, start: "top 96%", once: true},
    })
  );
}
initLandingMotion();
reducedMotion.addEventListener("change", () => {
  if (reducedMotion.matches) {
    clearLandingMotion();
  } else if (!document.body.classList.contains("signed-in")) {
    initLandingMotion();
  }
});

document.getElementById("open-tracker").addEventListener("click", () => showPage("tracker"));
document.getElementById("player-theme").addEventListener("click", () => themeToggle.click());


const accessDialog = document.getElementById("access-dialog");
let closeTimer, accessTrigger, accessScroll;
function fitAccess() {
  const view=window.visualViewport;
  if (!view || !accessDialog.open) return;
  accessDialog.style.setProperty("--visible-height",view.height+"px");
  accessDialog.style.setProperty("--keyboard-top",view.offsetTop+"px");
  accessDialog.style.setProperty("--keyboard-bottom",Math.max(0,innerHeight-view.height-view.offsetTop)+"px");
  if (authSection.contains(document.activeElement)) document.activeElement.scrollIntoView({block:"nearest"});
}
function openAccess(mode, trigger) {
  clearTimeout(closeTimer);
  accessDialog.classList.remove("closing");
  setAuthMode(mode);
  if (!accessDialog.open) {
    accessScroll=scrollY;
    accessTrigger=trigger;
    accessDialog.showModal();
    window.visualViewport?.addEventListener("resize",fitAccess);
    window.visualViewport?.addEventListener("scroll",fitAccess);
    fitAccess();
  }
  authSection.scrollTop=0;
  (mode === "register" ? authFirstName : el("auth-username")).focus({preventScroll:true});
}
function closeAccess() {
  if (accessDialog.classList.contains("closing")) return;
  if (reducedMotion.matches) return accessDialog.close();
  accessDialog.classList.add("closing");
  closeTimer=setTimeout(()=>accessDialog.close(),220);
}
accessDialog.addEventListener("close",()=>{
  if (accessDialog.open) return;
  clearTimeout(closeTimer);
  accessDialog.classList.remove("closing");
  window.visualViewport?.removeEventListener("resize",fitAccess);
  window.visualViewport?.removeEventListener("scroll",fitAccess);
  if (authPassword.type === "text") el("password-visibility").click();
  if (!document.body.classList.contains("signed-in")) {
    accessTrigger?.focus({preventScroll:true});
    window.scrollTo({top:accessScroll,behavior:"instant"});
  }
});
document.querySelectorAll("[data-auth-mode]").forEach(link => {
  link.addEventListener("click", event => {
    event.preventDefault();
    openAccess(link.dataset.authMode,link);
  });
});
accessDialog.querySelector(".dismiss-access").onclick=closeAccess;
accessDialog.addEventListener("cancel",event=>{
  event.preventDefault();
  closeAccess();
});
accessDialog.addEventListener("click",event=>{
  if (event.target !== accessDialog) return;
  const rect=accessDialog.getBoundingClientRect();
  if (event.clientX<rect.left || event.clientX>rect.right || event.clientY<rect.top || event.clientY>rect.bottom) closeAccess();
});
if (["#login", "#signup", "#auth-section"].includes(location.hash)) {
  openAccess(location.hash === "#signup" ? "register" : "login");
}

// Keep literal search and its filters available before and during related search.
(() => {
  let related = [], query = "", owner = null, timer, active;
  function renderRelated() {
    if (query !== librarySearchInput.value.trim() || owner !== accountIdentity) return;
    const cards = Array.from(libraryExerciseGrid.children);
    const extras = cards.filter(card => card.hasAttribute("data-library-related"));
    const direct = new Set(cards.filter(card => !card.hasAttribute("data-library-related"))
      .map(card => Number(card.dataset.exerciseId)));
    const level = el("library-level").value;
    const goal = el("library-goal").value;
    const byId = new Map(libraryExercises.map(exercise => [exercise.id, exercise]));
    const visible = direct.size ? [] : related.filter(match => {
      const exercise = byId.get(match.id);
      return exercise && !direct.has(exercise.id) && matchesLibraryEquipment(exercise)
        && (!level || exercise.level === level) && (!goal || exercise.goals.includes(goal))
        && (!selectedLibraryTargets.size || [...selectedLibraryTargets].some(target =>
          target === "cardio" ? exercise.type === target : exercise.body_area.includes(target)));
    });
    if (extras.length === visible.length && visible.every((entry, i) =>
      String(entry.id) === extras[i].dataset.exerciseId)) return;
    extras.forEach(card => card.remove());
    for (const entry of visible) {
      const card = renderLibraryExercise(byId.get(entry.id));
      card.setAttribute("data-library-related", "");
      const label = entry.reason === "spelling" ? "Spelling match" : "Related match";
      card.append(makeElement("p", "field-hint", label));
      libraryExerciseGrid.append(card);
    }
    const count = direct.size + visible.length;
    libraryResultCount.textContent = count + (count === 1 ? " exercise" : " exercises");
    libraryEmpty.hidden = count > 0;
  }

  new MutationObserver(renderRelated).observe(libraryExerciseGrid, {childList:true});
  librarySearchInput.addEventListener("input", () => {
    clearTimeout(timer);
    active?.abort();
    related = [];
    query = librarySearchInput.value.trim();
    owner = accountIdentity;
    if (query.length < 2 || query.length > 96 || !owner) return;
    timer = setTimeout(async () => {
      if (el("page-library").hidden || owner !== accountIdentity || query !== librarySearchInput.value.trim()) return;
      const requested = query;
      const controller = new AbortController();
      active = controller;
      try {
        const data = await requestJson("/api/library/search?" + new URLSearchParams({q:requested}),
          {signal:controller.signal});
        if (controller.signal.aborted || requested !== query || owner !== accountIdentity
          || !Array.isArray(data.matches)) return;
        related = data.matches.filter(match => Number.isInteger(match?.id) && match.reason !== "literal");
        renderRelated();
      } catch {
        // The Library's existing literal results are already visible.
      }
    }, 180);
  });
})();

(() => {
  const panel = el("history-review");
  const form = el("history-review-form");
  const status = el("history-review-status");
  const result = el("history-review-result");
  let request;
  function reset() {
    request?.abort();
    request = null;
    result.replaceChildren();
    result.hidden = true;
    status.textContent = "";
    form.querySelector("button").disabled = false;
  }
  panel.addEventListener("toggle", () => { if (!panel.open) reset(); });
  new MutationObserver(() => {
    if (!accountIdentity) {
      reset();
      panel.open = false;
      form.reset();
    }
  }).observe(document.body, {attributes:true, attributeFilter:["class"]});
  form.addEventListener("submit", async event => {
    event.preventDefault();
    reset();
    const owner = accountIdentity;
    if (!owner) return;
    const controller = new AbortController();
    request = controller;
    form.querySelector("button").disabled = true;
    status.textContent = "Reviewing saved workouts…";
    try {
      const data = await requestJson("/api/history/review/windows?" + new URLSearchParams(new FormData(form)),
        {signal:controller.signal});
      if (request !== controller || owner !== accountIdentity || !panel.open) return;
      const list = makeElement("dl", "history-review-periods");
      for (const [label, period] of [["Chosen dates",data.current],["Previous period",data.previous]]) {
        const entry = makeElement("div");
        const dates = period.start + " to " + period.end;
        const sessions = period.sessions + (period.sessions === 1 ? " workout" : " workouts")
          + " · " + period.completed_sets + " completed sets";
        entry.append(makeElement("dt","",label),makeElement("dd","field-hint",dates),makeElement("dd","",sessions));
        if (period.comparable_sets.target > 0) entry.append(makeElement("dd","field-hint",
          period.comparable_sets.actual + " of " + period.comparable_sets.target + " sets from comparable plans"));
        if (period.sample_sessions) entry.append(makeElement("dd","field-hint",
          period.sample_sessions + " demo samples included"));
        list.append(entry);
      }
      result.append(list);
      const changes = data.exercises.filter(row => row.completed_delta).slice(0,5);
      if (changes.length) {
        const movements = makeElement("ul","history-review-changes");
        for (const row of changes) movements.append(makeElement("li","",row.title + " · "
          + (row.completed_delta > 0 ? "+" : "") + row.completed_delta + " sets"));
        result.append(movements);
      }
      result.hidden = false;
      status.textContent = "";
    } catch (error) {
      if (request === controller && owner === accountIdentity && !controller.signal.aborted)
        status.textContent = error.message || "Workout history review is unavailable.";
    } finally {
      if (request === controller) {
        form.querySelector("button").disabled = false;
        request = null;
      }
    }
  });
})();

(() => {
  const ordinalLabel = value => value && value !== "workout" ? prettyLabel(value) : "Workout";
  function attach(card, list) {
    const id = card.dataset.reviewSession;
    const owner = accountIdentity;
    const choices = latestHistory.filter(workout => workout.session_id !== id);
    if (!owner || !choices.length) return;
    const details = makeElement("details", "history-review history-card-comparison");
    details.append(makeElement("summary", "", "Compare with another workout"));
    const form = makeElement("form", "history-review-fields");
    const label = makeElement("label", "", "Saved workout");
    const select = makeElement("select");
    select.required = true;
    select.append(new Option("Choose a workout",""));
    for (const workout of choices) {
      const date = new Date(workout.date);
      const when = Number.isNaN(date.getTime()) ? workout.date : date.toLocaleDateString();
      select.append(new Option(ordinalLabel(workout.goal) + " · " + when, workout.session_id));
    }
    label.append(select);
    const button = makeElement("button","history-expand","Compare");
    button.type = "submit";
    form.append(label,button);
    const status = makeElement("p","status-message");
    status.setAttribute("role","status");
    const output = makeElement("div");
    details.append(form,status,output);
    list.after(details);
    let pending;
    const clear = () => {
      pending?.abort();
      pending = null;
      output.replaceChildren();
      status.textContent = "";
      button.disabled = false;
    };
    details.addEventListener("toggle",() => { if (!details.open) clear(); });
    form.addEventListener("submit",async event => {
      event.preventDefault();
      clear();
      if (!select.value || owner !== accountIdentity) return;
      const controller = new AbortController();
      pending = controller;
      button.disabled = true;
      status.textContent = "Comparing saved workouts…";
      try {
        const data = await requestJson("/api/history/review/compare?" +
          new URLSearchParams({before:id,after:select.value}), {signal:controller.signal});
        if (pending !== controller || !card.isConnected || owner !== accountIdentity || !details.open) return;
        const shared = data.overlap.shared;
        const basis = data.overlap.basis === "planned" ? "planned" : "recorded";
        output.append(makeElement("p","",shared + " shared " + basis
          + (shared === 1 ? " exercise" : " exercises") + " · " + data.overlap.added
          + " added · " + data.overlap.removed + " removed"));
        if (data.structure.changed) output.append(makeElement("p","field-hint",
          prettyLabel(data.structure.before) + " → " + prettyLabel(data.structure.after)));
        if (data.durations.delta.elapsed_seconds !== null) output.append(makeElement("p","field-hint",
          "Recorded time · " + formatDuration(data.durations.before.elapsed_seconds) + " → "
          + formatDuration(data.durations.after.elapsed_seconds)));
        if (data.equipment.complete && (data.equipment.added.length || data.equipment.removed.length)) {
          const kit = items => items.length ? items.map(prettyLabel).join(", ") : "No equipment";
          output.append(makeElement("p","field-hint","Equipment · " +
            kit(data.equipment.before) + " → " + kit(data.equipment.after)));
        }
        const changes = data.exercises.filter(row => row.status !== "shared").slice(0,5);
        if (changes.length) {
          const items = makeElement("ul","history-review-changes");
          for (const row of changes) items.append(makeElement("li","",row.title + " · " + row.status));
          output.append(items);
        }
        status.textContent = "";
      } catch (error) {
        if (pending === controller && owner === accountIdentity && !controller.signal.aborted)
          status.textContent = error.message || "Workout comparison is unavailable.";
      } finally {
        if (pending === controller) {
          button.disabled = false;
          pending = null;
        }
      }
    });
  }

  new MutationObserver(() => {
    for (const card of historyList.querySelectorAll("[data-review-session]")) {
      const list = card.querySelector(".history-exercises");
      const existing = card.querySelector(".history-card-comparison");
      if (!list) {
        existing?.remove();
      } else if (!existing) {
        attach(card,list);
      }
    }
  }).observe(historyList,{childList:true,subtree:true});
})();
