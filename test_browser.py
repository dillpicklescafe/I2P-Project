"""Optional local Chrome smoke test. Set CHROME_BIN to the Chrome executable."""
import os
from pathlib import Path
import subprocess
import tempfile
from threading import Event, Thread
from unittest.mock import patch

from flask import request
from werkzeug.serving import make_server

from app import create_app
from exercise_media import EXERCISE_MEDIA


# Inject only into the temporary test server's index page.
HARNESS = """
(async () => {
  const find = selector => document.querySelector(selector);
  async function until(check) {
    const end = Date.now() + 12000;
    while (!check()) {
      if (Date.now() > end) throw Error("Timed out waiting for " + check);
      await new Promise(resolve => setTimeout(resolve, 40));
    }
  }
  async function checkWelcome(kind, first) {
    await until(() => find("#account-welcome").open);
    const greeting = kind === "WELCOME" ? "Welcome" : "Welcome back";
    if (find("#welcome-line").textContent !== greeting + ", " + first + "!")
      throw Error("Unexpected account welcome");
    await until(() => !find("#account-welcome").open);
    if (find("#page-home").hidden || !find("#page-build").hidden ||
        find("#app-nav [aria-current=page]").dataset.pageTarget !== "home" ||
        !find("#home-title").textContent.includes(first)) throw Error("Home was not personalized");
  }
  async function checkTracker(finished, unfinished) {
    const period = find("#stats-period");
    for (const [value, size] of [["year", 12], ["month", null], ["all", 1], ["week", 7]]) {
      period.value = value;
      period.dispatchEvent(new Event("change"));
      await until(() => !find("#stats-chart").hasAttribute("aria-busy"));
      if (find("#stat-sessions").textContent !== String(finished) ||
          find("#stat-unfinished").textContent !== String(unfinished) ||
          (size && document.querySelectorAll("#stats-breakdown tr").length !== size) ||
          (value === "month" && document.querySelectorAll("#stats-breakdown tr").length < 28) ||
          document.querySelectorAll(".stats-blocks.is-finished").length !== finished ||
          document.querySelectorAll(".stats-blocks.is-unfinished").length !== unfinished)
        throw Error("Incorrect tracker totals or blocks for " + value);
      const details = find(".stats-details");
      find(".activity-counts").open = true;
      details.open = true;
      if (details.scrollWidth > details.clientWidth + 1 ||
          find(".stats-section").getBoundingClientRect().right > innerWidth + 1)
        throw Error("Tracker overflow at " + innerWidth);
      details.open = false;
      find(".activity-counts").open = false;
    }
    if (!finished) return;
    // The player keeps the underlying page inert until its closing transition ends.
    await until(() => find("#workout-sheet").hidden && !find("#page-tracker").closest("[inert]"));
    const region = find("#muscle-map .trained");
    if (!region || !find("#progress-plot .plot-dot") || !find("#badge-list .unlocked"))
      throw Error("Missing workout analytics");
    region.dispatchEvent(new MouseEvent("click"));
    if (find("#muscle-bars .selected").dataset.region !== region.dataset.region ||
        !find("#muscle-tip").textContent.includes(region.dataset.region))
      throw Error("Muscle selection did not update the breakdown");
    const bar = find("#muscle-bars button:last-child");
    bar.focus({preventScroll:true});
    if (find("#muscle-map .selected").dataset.region !== bar.dataset.region)
      throw Error("Keyboard selection did not update the body");
    find("#progress-plot .plot-dot").dispatchEvent(new MouseEvent("click"));
    if (find("#progress-plot .plot-tooltip").hidden || !find("#progress-plot .plot-tooltip").textContent.includes(find("#progress-unit").value))
      throw Error("Missing performance tooltip");
    const metric = find("#activity-metric");
    if (metric.value !== "minutes") throw Error("Wrong initial metric");
    for (const option of metric.options) {
      metric.value = option.value;
      metric.dispatchEvent(new Event("change"));
      const dot = find("#activity-plot .plot-dot");
      if (!dot || !find("#activity-unit").textContent.includes(option.text)) throw Error("Activity metric " + option.value);
      dot.dispatchEvent(new PointerEvent("pointerenter"));
      if (find("#activity-plot .plot-tooltip").hidden) throw Error("Missing activity tooltip");
      dot.dispatchEvent(new KeyboardEvent("keydown",{key:"Escape"}));
      if (!find("#activity-plot .plot-tooltip").hidden) throw Error("Tooltip still open");
      dot.dispatchEvent(new MouseEvent("click"));
      if (find("#activity-plot .plot-tooltip").hidden) throw Error("Activity tap failed");
    }
    metric.value = "minutes";
    metric.dispatchEvent(new Event("change"));
    for (const selector of ["#progress-exercise","#progress-unit","#session-picker","#badge-filter"]) {
      const select = find(selector);
      for (const option of Array.from(select.options)) {
        select.value = option.value;
        select.dispatchEvent(new Event("change"));
        if (select.value !== option.value) throw Error("Selection lost " + selector);
      }
    }
    if (!find("#execution-items details") || !find("#execution-summary").textContent.includes("100%"))
      throw Error("Missing completed targets");
    const badges = find("#badge-filter");
    badges.value = "locked";
    badges.dispatchEvent(new Event("change"));
    if (find("#badge-list .unlocked")) throw Error("Achievement filter failed");
    badges.value = "all";
    badges.dispatchEvent(new Event("change"));
  }
  async function autoJourney(style) {
    const exerciseControls = style === "controls";
    const homogeneous = style === "timed" || style === "reps";
    const refreshReady = style === "refresh-ready";
    const realTime = style.startsWith("realtime");
    const waitFor = async (check, limit = 12000) => {
      const start = performance.now();
      while (!check()) {
        if (performance.now() - start > limit) throw Error("Auto wait expired: " + check + " " + find("#active-step-message")?.textContent);
        await new Promise(resolve => setTimeout(resolve, 50));
      }
    };
    const registration = await fetch("/api/auth/register", {
      method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({username:"auto_fixture",password:"local-test-only",first_name:"Auto",last_name:"Fixture"})
    });
    if (!registration.ok) throw Error("Auto fixture signup " + registration.status);
    await checkSession();
    await waitFor(() => find('#level-options input[value="beginner"]'));
    if (find("#music-track").options.length !== workoutTracks.length) {
      throw Error("Expanded music track selector is incomplete");
    }
    find("#music-track").value = "3";
    find("#music-track").dispatchEvent(new Event("change"));
    if (playerAudio.trackIndex !== 3) throw Error("Music track selection did not change");
    find("#shuffle").checked = true;
    find("#shuffle").dispatchEvent(new Event("change"));
    await until(() => playerAudio.preferences.shuffle);
    find("#home-build").click();
    find("#goal-trigger").click();
    find('[data-goal="overall_fitness"]').click();
    find('#level-options input[value="beginner"]').checked = true;
    find("#duration").value = "30";
    find("#recommend-button").click();
    await waitFor(() => !find("#workout-section").hidden && !find("#start-button").hidden);
    find("#structure-mode").value = style === "realtime-block" ? "block"
      : exerciseControls || homogeneous || refreshReady || realTime ? "stagger" : style;
    find("#structure-mode").dispatchEvent(new Event("change"));
    find("#continue-mode").value = "auto";
    find("#continue-mode").dispatchEvent(new Event("change"));
    const preview = [...find("#preview-timeline").children].map(row => row.textContent);
    const estimated = find("#workout-duration").textContent;
    if (preview[0] !== "Get Ready · 0:05") throw Error("Preview omitted opening Get Ready");
    playerAudio.configure("voice", "guided");
    playerAudio.configure("music", true);
    if (window.speechSynthesis && !exerciseControls) {
      // Simulate spoken audio that never fires an end event.
      window.speechSynthesis.speak = utterance => utterance.onstart?.();
    }
    const clickCounts = {start:0, intermediate:0, final:0};
    for (const [selector, kind] of [["#start-button","start"],["#complete-step-button","intermediate"],["#clock-toggle","intermediate"],["#finish-workout-button","final"]])
      find(selector).addEventListener("click", () => clickCounts[kind]++);
    const seen = new Set(), openingTicks = new Set();
    const timer = setInterval(() => {
      if (deadline && clockState?.phase === "Get Ready" && !clockState.after && currentWorkoutStepIndex === 0)
        openingTicks.add(clockState.remaining);
      if (deadline && clockState && workoutSteps[currentWorkoutStepIndex]) seen.add(clockState.phase + "/" + workoutSteps[currentWorkoutStepIndex].key);
    }, 25);
    const now = Date.now.bind(Date);
    const request = window.fetch;
    let lostProgress = false, lostFinish = false;
    if (!exerciseControls && !homogeneous && !refreshReady) {
      window.fetch = async (url, options) => {
        const response = await request(url, options);
        if (response.ok && !lostProgress && url === "/api/active-workout" && options?.method === "PUT") {
          lostProgress = true;
          throw Error("Fixture dropped the progress response");
        }
        if (response.ok && !lostFinish && url === "/api/workouts" && options?.method === "POST") {
          lostFinish = true;
          throw Error("Fixture dropped the final response");
        }
        return response;
      };
    }
    try {
      find("#start-button").click();
      await waitFor(() => currentWorkoutSessionId && deadline);
      const openingStarted = performance.now();
      if (clockState.phase !== "Get Ready" || clockState.total !== 5 || clockState.remaining !== 5 ||
          find("#clock-time").textContent !== "00:05" || find("#clock-toggle").textContent !== "Pause Workout")
        throw Error("Start did not immediately begin the five-second countdown");
      if (find("#active-step-animation").getClientRects().length || find("#how-to").getClientRects().length ||
          find("#start-now").hidden) throw Error("Preparation layout incorrect");
      if (find("#workout-duration").textContent !== estimated ||
          find("#workout-step-carousel").firstElementChild.textContent !== preview[0])
        throw Error("Preview and active schedule disagree");
      const id = currentWorkoutSessionId;
      const expected = workoutSteps.map(s=>s.key);
      const expectedReady = workoutSteps.some(s=>s.transition_seconds===5);
      const hasReps = workoutSteps.some(s=>s.exercise.reps != null);
      const hasTimed = workoutSteps.some(s=>s.exercise.reps == null);
      const restRows = preview.filter(row => /^(Rest|Recovery) ·/.test(row));
      if (restRows.length !== workoutSteps.filter(step => step.recovery_seconds).length ||
          preview.filter(row => row === "Get Ready · 0:05").length !== expected.length)
        throw Error("Schedule rows do not match the backend intervals");
      if (realTime && (expected.length < 6 || !workoutSteps[2].recovery_seconds || workoutSteps[0].recovery_seconds || workoutSteps[1].recovery_seconds))
        throw Error("Continuous fixture must first rest after the third set");
      if (!expectedReady || hasReps !== (style !== "timed") || hasTimed !== (style !== "reps"))
        throw Error("Wrong exercise types or transition in Auto fixture");
      if (refreshReady) {
        const base = now(), start = performance.now();
        Date.now = () => base + (performance.now() - start) * 18;
        await waitFor(() => clockState.phase === "Get Ready" && deadline && !clockSaving && !workoutProgressSaving, 20000);
        sessionStorage.setItem("ready-reload-check", JSON.stringify({
          id, key: workoutSteps[currentWorkoutStepIndex].key, count: completedWorkoutSteps.size,
        }));
        location.reload();
        return;
      }
      if (realTime) await matrix("ready");
      await waitFor(() => clockState.phase === "Workout" && deadline);
      if (![5,4,3,2,1].every(n => openingTicks.has(n)) || performance.now() - openingStarted < 4700)
        throw Error("Opening countdown did not show all five seconds");
      if (exerciseControls) {
        find("#clock-toggle").click();
        await waitFor(() => !deadline && !clockSaving);
        const interrupted = clockState.remaining;
        find("#clock-extra").click();
        await waitFor(() => deadline && !clockSaving && clockState.resume?.remaining === interrupted);
        const current = await (await fetch("/api/active-workout")).json();
        if (current.active_workout.clock.resume.remaining !== interrupted) throw Error("Added rest checkpoint lost work");
        await matrix("rest");
        if (clockState.total !== 15) throw Error("Incorrect extra rest duration");
        find("#clock-toggle").click();
        await waitFor(() => !deadline && !clockSaving);
        const pausedRest = clockState.remaining;
        await new Promise(resolve => setTimeout(resolve, 1100));
        if (clockState.remaining !== pausedRest || deadline) throw Error("Paused rest advanced");
        const resumedAt = performance.now();
        find("#clock-toggle").click();
        await waitFor(() => clockState.phase === "Workout" && deadline, 20000);
        if (performance.now() - resumedAt < (pausedRest - 1) * 1000) throw Error("Rest ended early");
        if (completedWorkoutSteps.size || clockState.total !== workoutSteps[0].work_seconds) throw Error("Added rest changed the work set");
        find("#work-skip").click();
        await waitFor(() => currentWorkoutStepIndex !== 0 && !clockSaving);
        if (completedWorkoutSteps.size || !Object.hasOwn(skippedWork, expected[0])) throw Error("Skip credited work");
      } else if (!homogeneous) {
        // Let the first interval run in real time, then accelerate the clock.
        await waitFor(() => completedWorkoutSteps.size === 1, 90000);
      }
      const real = performance.now(), base = now();
      if (!realTime) Date.now = () => base + (performance.now() - real) * 26;
      const expectedRest = workoutSteps.some(s=>s.recovery_seconds);
      await waitFor(() => !currentWorkoutSessionId && !find("#recap-history").hidden, realTime ? 125000 : 65000);
      if (expectedRest && ![...seen].some(key=>key.startsWith("Rest/"))) throw Error("Scheduled rest did not run");
      if (expected.some(key=>!seen.has("Workout/" + key)) || ![...seen].some(key=>key.startsWith("Get Ready/"))) throw Error("Missing scheduled work or transition");
      const history = await (await fetch("/api/history")).json();
      const detail = await (await fetch("/api/history/" + encodeURIComponent(id))).json();
      if (!Array.isArray(history) || history.length !== 1) throw Error("Duplicate Auto history");
      if (!exerciseControls && !homogeneous && (!lostProgress || !lostFinish))
        throw Error("Lost response recovery was not exercised");
      const performed = expected.length - Number(exerciseControls);
      if (detail.plan.timed_set_keys.length !== performed || detail.exercises.some(e=>e.reps_completed !== null)) throw Error("Auto recorded unverified reps");
      if (history[0].total_sets !== performed) throw Error("Skipped set counted in history");
      if (exerciseControls) await matrix("recap");
      if (exerciseControls) {
        if (!Object.hasOwn(detail.plan.skipped_work, expected[0]) || detail.plan.added_rest[expected[0]] !== 15)
          throw Error("Saved recap lost added rest or skip");
      } else if (JSON.stringify(clickCounts) !== JSON.stringify({start:1,intermediate:0,final:0})) {
        throw Error("Unexpected Auto clicks");
      }
      if (find("#feel-label").hidden) throw Error("Auto recap hid optional feedback");
      find("#feel").value = "Comfortable";
      find("#feel").dispatchEvent(new Event("change"));
      await waitFor(() => find("#feedback-save-status").textContent === "Feedback saved.");
      const withFeedback = await (await fetch("/api/history/" + encodeURIComponent(id))).json();
      if (withFeedback.plan.feedback !== "Comfortable") throw Error("Optional recap feedback was not stored");
      await fetch("/browser-result", {method:"POST",body:"PASS Auto " + style + " " + expected.length + " sets " + JSON.stringify(clickCounts)});
    } finally {
      Date.now = now;
      window.fetch = request;
      clearInterval(timer);
    }
  }
  async function audioChecks() {
    let fakeMedia, clock = 0, fade, watchdog, speaking, saved, cancelCount = 0;
    class Media {
      constructor() { fakeMedia = this; this.paused = true; }
      getAttribute() { return this.src; }
      removeAttribute() { delete this.src; }
      play() { this.paused = false; return Promise.resolve(); }
      pause() { this.paused = true; }
    }
    const host = {
      Audio: Media, SpeechSynthesisUtterance: class { constructor(text) { this.text = text; } },
      speechSynthesis: {speak: item => { speaking = item; }, cancel: () => { cancelCount++; }},
      localStorage: {getItem: () => saved, setItem: (_, value) => { saved = value; }},
      performance: {now: () => clock}, requestAnimationFrame: fn => {fade = fn;},
      cancelAnimationFrame: () => {fade = null;}, setTimeout: fn => {watchdog = fn;}, clearTimeout: () => {}
    };
    function frame(delta) { clock += delta; const tick = fade; fade = null; tick?.(clock); return fakeMedia.volume; }
    function close(actual, expected) { if (Math.abs(actual - expected) > 0.001) throw Error("Music volume " + actual + " expected " + expected); }
    const audio = createWorkoutAudio([["One","1"],["Two","2"],["Three","3"]],host);
    audio.start();
    close(frame(1000),.65);
    audio.say(["First","Second"]);
    if (speaking.text !== "First") throw Error("Speech queue");
    close(frame(150),.43875);
    close(frame(150),.2275);
    const first = speaking;
    first.onend();
    if (speaking.text !== "Second") throw Error("Consecutive sentence missing");
    close(frame(300),.2275);
    const priorTrack = audio.title;
    audio.changeTrack(1,true);
    if (audio.title === priorTrack || !audio.musicPlaying) throw Error("Shuffle did not play a different track");
    close(frame(300),.2275);
    audio.configure("volume",.4);
    close(frame(300),.14);
    let finished = false;
    audio.afterSentence(() => {finished = true;});
    speaking.onerror();
    if (!finished) throw Error("Speech error did not release speaker");
    close(frame(500),.27);
    close(frame(500),.4);
    audio.say(["Missing event"]);
    watchdog();
    if (audio.speaking || cancelCount !== 1) throw Error("Speech watchdog stuck");
    close(frame(1000),.4);
    audio.say(["Active"]);
    audio.configure("voice","off");
    if (audio.speaking) throw Error("Voice off failed");
    audio.configure("music",false);
    close(frame(300),0);
    if (audio.musicPlaying) throw Error("Mute failed");
    audio.configure("music",true);
    audio.toggleMusic();
    if (audio.musicPlaying) throw Error("Transport pause failed");
    audio.toggleMusic();
    audio.configure("loop",true);
    const track = audio.title;
    fakeMedia.onended();
    if (audio.title !== track || fakeMedia.currentTime !== 0) throw Error("Track loop");
    audio.configure("loop",false);
    fakeMedia.onended();
    if (audio.title === track) throw Error("Automatic track continuation");
    audio.pause();
    if (audio.musicPlaying) throw Error("Exit did not stop music");
    const empty = createWorkoutAudio([],host);
    if (empty.preferences.volume !== .4) throw Error("Music preferences not restored");
    empty.start();
    if (empty.musicPlaying || empty.title !== "No tracks") throw Error("Empty library");
    const missing = createWorkoutAudio([["Missing","missing"]],host);
    missing.start();
    fakeMedia.onerror();
    if (missing.musicPlaying || !missing.status) throw Error("Missing track handling");
    const blocked = createWorkoutAudio([["Blocked","blocked"]],host);
    fakeMedia.play = () => Promise.reject(new Error("Autoplay denied"));
    blocked.start();
    await Promise.resolve();
    if (!blocked.status) throw Error("Playback failure hidden");
  }
  function contrast(foreground, background) {
    const parse = color => color.match(/[0-9.]+/g).slice(0,3).map(Number).map(value => {
      const channel = value / 255;
      return channel <= .04045 ? channel / 12.92 : ((channel + .055) / 1.055) ** 2.4;
    }).reduce((sum, value, index) => sum + value * [.2126,.7152,.0722][index], 0);
    const a = parse(foreground), b = parse(background);
    return (Math.max(a,b) + .05) / (Math.min(a,b) + .05);
  }
  function checkAuthContrast() {
    const field = find("#auth-username");
    field.focus();
    const style = getComputedStyle(field);
    const placeholder = getComputedStyle(field,"::placeholder");
    if (contrast(style.webkitTextFillColor || style.color, style.backgroundColor) < 4.5 || contrast(placeholder.color, style.backgroundColor) < 4.5)
      throw Error("Authentication input contrast");
    if (!field.labels.length || !find("#auth-password").labels.length) throw Error("Input label missing");
    field.focus();
    if (document.activeElement !== field || getComputedStyle(field).outlineStyle === "none") throw Error("Input focus indicator missing");
    find("#password-visibility").click();
    if (find("#auth-password").type !== "text") throw Error("Password visibility");
    find("#password-visibility").click();
  }
  async function matrix(name) {
    if (!window.matrixEnabled || window.matrixOnly && !window.matrixOnly.includes(name)) return;
    const response = await fetch("/matrix/" + name, {method:"POST"});
    const result = await response.text();
    if (!response.ok) throw Error(result);
  }
  const captured = new Set();
  async function capture(name) {
    if (!window.captureEnabled || captured.has(name)) return;
    captured.add(name);
    await new Promise(resolve => setTimeout(resolve, 430));
    if (!(await fetch("/capture/" + name, {method:"POST"})).ok) throw Error("Capture " + name);
  }
  try {
    const readyReload = sessionStorage.getItem("ready-reload-check");
    if (readyReload) {
      sessionStorage.removeItem("ready-reload-check");
      const expected = JSON.parse(readyReload);
      await until(() => currentWorkoutSessionId === expected.id && clockState?.phase === "Get Ready");
      if (deadline || continuation !== "auto" || clockState.remaining > 5 ||
          workoutSteps[currentWorkoutStepIndex].key !== expected.key || completedWorkoutSteps.size !== expected.count)
        throw Error("Get Ready refresh lost the paused checkpoint");
      find("#continue-workout-button").click();
      find("#clock-toggle").click();
      await until(() => clockState.phase === "Workout" && deadline);
      if (workoutSteps[currentWorkoutStepIndex].key !== expected.key || completedWorkoutSteps.size !== expected.count)
        throw Error("Get Ready resume skipped or repeated a set");
      await fetch("/browser-result", {method:"POST",body:"PASS Get Ready refresh and resume"});
      return;
    }
    const restReload = sessionStorage.getItem("rest-reload-check");
    if (restReload) {
      sessionStorage.removeItem("rest-reload-check");
      const expected = JSON.parse(restReload);
      await until(() => currentWorkoutSessionId === expected.session && clockState?.phase === "Rest");
      if (clockState.total !== expected.total || restEvents[expected.key]?.added_seconds !== 15) throw Error("Extended rest did not survive browser refresh");
      find("#continue-workout-button").click();
      await until(() => !find("#workout-sheet").hidden && !find("#clock-skip").hidden);
      const revision = currentRevision;
      find("#clock-skip").click(); find("#clock-skip").click();
      await until(() => currentRevision > revision && !clockSaving);
      if (currentRevision !== revision + 1 || restEvents[expected.key]?.status !== "skipped") throw Error("Duplicate skip or refresh restoration failure");
      const restored = await (await fetch("/api/active-workout")).json();
      if (restored.active_workout.rest_events[expected.key]?.status !== "skipped") throw Error("Skipped rest was not persisted");
      await fetch("/browser-result", {method:"POST",body:"PASS extended rest refresh and duplicate skip"});
      return;
    }
    const autoStyle = new URLSearchParams(location.search).get("autoStyle");
    if (autoStyle) { await autoJourney(autoStyle); return; }
    const resumedId = new URLSearchParams(location.search).get("resume");
    if (resumedId) {
      await until(() => !find("#auth-section").hidden);
      await capture("mobile-auth");
      find("#auth-username").value = "browser_test";
      find("#auth-password").value = "incorrect-password";
      find("#auth-submit").click();
      await until(() => find("#auth-message").textContent.length > 0);
      if (find("#account-welcome").open) throw Error("Failed login opened welcome");
      await capture("login-error");
      find("#auth-password").value = "local-test-only";
      find("#auth-submit").click();
      await checkWelcome("WELCOME BACK", "Demo");
    } else if (!sessionStorage.getItem("resume")) {
      await audioChecks();
      if (window.testReducedMotion && (!matchMedia("(prefers-reduced-motion: reduce)").matches || landingAnimations.length || window.lockinLenis)) throw Error("Reduced motion fallback unavailable");
      if (!window.testReducedMotion && (!window.gsap || !window.Motion || !landingAnimations.length)) throw Error("Motion integration missing");
      if (find("#public-experience").hidden) throw Error("Landing hidden");
      let pageAnimations = 0;
      if (!window.testReducedMotion) {
        const originalAnimate = Motion.animate;
        Motion.animate = (...args) => { pageAnimations++; return originalAnimate(...args); };
      }
      await capture("landing");
      await matrix("landing");
      if (find("#motto").textContent !== "Your best self starts when you lock in.") throw Error("Landing motto");
      if (find(".drop-message").textContent.replaceAll("\u00a0"," ") !== "EVERY DROP COUNTS." ||
          find(".rep-message").textContent.replaceAll("\u00a0"," ") !== "Every rep. Every heartbeat." ||
          find(".brand-flash").textContent !== "LOCKIN" || document.querySelector("#landing video"))
        throw Error("Unexpected opening content");
      if (window.testReducedMotion && !find("#skip-intro").hidden) throw Error("Opening should be skipped");
      for (const link of document.querySelectorAll(".site-nav a")) {
        if (!document.querySelector(link.hash)) throw Error("Landing link has no target");
      }
      if (document.querySelectorAll("#landing .previews article").length !== 6) throw Error("Missing preview");
      find("#sample-graph button").click();
      if (find("#point-label").value !== "Mon · 8 min") throw Error("Chart preview");
      find("[data-part=Core]").click();
      if (!find(".muscles-demo [data-region=Core]").classList.contains("lit")) throw Error("Muscle preview");
      find(".voice-choices button:last-child").click();
      if (find(".voice-choices button:last-child").getAttribute("aria-pressed") !== "true") throw Error("Silent audio preview");
      find(".badges-demo button").click();
      if (!find(".badges-demo output").value.startsWith("First Lock")) throw Error("Badge preview");
      find("#next-cue").click();
      if (!find("#cue").textContent.includes("knees")) throw Error("Coaching preview");
      find(".log-demo details:last-child summary").click();
      if (!find(".log-demo details:last-child").open) throw Error("History preview");
      find('[data-auth-mode="register"]').click();
      if (!find("#access-dialog").open || find("#signup-name-fields").hidden) throw Error("Register did not open sign up");
      find(".dismiss-access").click();
      await until(() => !find("#access-dialog").open && document.activeElement === find('[data-auth-mode="register"]'));
      find('[data-auth-mode="login"]').click();
      if (!find("#access-dialog").open || !find("#signup-name-fields").hidden) throw Error("Login link did not open login");
      await capture("story");
      const savedTheme = localStorage.getItem("lockin-theme");
      find("#theme-toggle").click();
      if (document.documentElement.dataset.theme !== "dark" || find("#theme-toggle").getClientRects().length ||
          localStorage.getItem("lockin-theme") !== savedTheme) throw Error("Public theme changed the account preference");
      checkAuthContrast();
      await capture("login");
      await matrix("login");
      find("#auth-username").value = "Example";
      await capture("login-typed");
      find("#auth-username").value = "";
      for (const [name, path] of workoutTracks) {
        const track = new Audio();
        await new Promise((resolve,reject) => {
          track.onloadedmetadata = () => track.duration > 0 ? resolve() : reject(Error(name));
          track.onerror = () => reject(Error("Could not load " + name));
          track.src = path;
        });
      }
      await until(() => !find("#auth-section").hidden);
      find("#auth-switch-link").click();
      checkAuthContrast();
      await capture("signup");
      await matrix("signup");
      for (const [field, value] of Object.entries({
        "first-name":"Demo", "last-name":"Test", username:"browser_test", password:"local-test-only"
      })) find("#auth-" + field).value = value;
      find("#auth-submit").click();
      await checkWelcome("WELCOME", "Demo");
      await until(() => find('[data-goal="cardio"]') && accountPreferences);
      const slider = find("#movement-range");
      if (!find("#home-resume").hidden || slider.value !== "0") throw Error("New account has prior session data");
      find('[aria-label="300 kcal"]').click();
      if (slider.value !== "300" || find("#movement-value").value !== "300" ||
          document.querySelectorAll("#movement-marks .lit").length !== 3) throw Error("Flames are not synchronized");
      slider.value = "225";
      slider.dispatchEvent(new Event("input"));
      find("#home-build").click();
      if (find("#page-build").hidden || find("#planner-movement").hidden || find("#planner-kcal").value !== "225")
        throw Error("Goal transfer failed");
      find("#planner-kcal").value = "150";
      find("#planner-kcal").dispatchEvent(new Event("change"));
      find('[data-page-target="home"]').click();
      if (slider.value !== "150" || find("#account-welcome").open) throw Error("Home navigation reset");
      find("#movement-clear").click();
      find("#home-build").click();
      if (!find("#planner-movement").hidden || slider.value !== "0") throw Error("Goal removal failed");
      if (CSS.supports("backdrop-filter", "blur(17px)")) {
        const material = getComputedStyle(find(".planner.panel"));
        if (!material.backdropFilter.includes("blur(17px)") || !material.backgroundImage.includes("linear-gradient")) throw Error("Approved liquid material missing from planner");
      }
      const themeForGoal = document.documentElement.dataset.theme;
      for (const theme of ["light","dark"]) {
        document.documentElement.dataset.theme = theme;
        const trigger = find("#goal-trigger"), icon = trigger.querySelector("svg");
        for (const disabled of [false,true]) {
          trigger.disabled = disabled;
          if (contrast(getComputedStyle(icon).stroke,getComputedStyle(trigger).backgroundColor) < 3) throw Error("Goal selector icon contrast " + theme + " disabled=" + disabled);
        }
        trigger.disabled = false;
        const close = find("#exercise-preview-close");
        if (contrast(getComputedStyle(close.querySelector("svg")).stroke,getComputedStyle(close).backgroundColor) < 3) throw Error("Exercise close icon contrast " + theme);
      }
      document.documentElement.dataset.theme = themeForGoal;
      if (!window.testReducedMotion && (!pageAnimations || landingAnimations.length || window.lockinLenis))
        throw Error("Motion transition or cleanup missing");
      if (find(".planner-form").scrollWidth > find(".planner-form").clientWidth + 1)
        throw Error("Planner overflow at " + innerWidth);
      find("#open-tracker").click();
      await checkTracker(0, 0);
      if (!find("#stats-message").textContent.includes("No workouts")) throw Error("Empty tracker missing");
      find('[data-page-target="build"]').click();
      await capture("dashboard");
      await matrix("dashboard");
      const firstTheme = document.documentElement.dataset.theme;
      if (find("#theme-toggle").hidden) throw Error("Missing dashboard theme switch");
      find("#theme-toggle").click();
      if (document.documentElement.dataset.theme === firstTheme || localStorage.getItem("lockin-theme") !== document.documentElement.dataset.theme) throw Error("Dashboard theme did not persist");
      await capture("dashboard-light");
      const images = [...document.querySelectorAll(".goal-card img")];
      if (images.length !== 14) throw Error("Missing focus images");
      await Promise.all(images.map(async img => {
        img.loading = "eager";
        await img.decode();
        if (!img.naturalWidth) throw Error(img.src);
      }));
      find("#goal-trigger").click();
      find('[data-goal="accessibility"]').click();
      find('#level-options input[value="beginner"]').checked = true;
      find("#duration").value = "15";
      for (const input of find("#equipment-options").querySelectorAll("input")) {
        input.checked = input.value === "bar";
      }
      find("#recommend-button").click();
      await until(() => !find("#workout-section").hidden && find(".swap-action"));
      const accessibilityBefore = [...currentExercises].map(exercise => ({...exercise}));
      for (const exercise of accessibilityBefore) {
        const cardButton = [...find("#exercise-list").querySelectorAll(".swap-action")]
          .find(button => button.closest(".exercise-card")?.textContent.includes(exercise.name));
        if (!cardButton) continue;
        const beforeIds = [...currentExercises].map(item => item.id);
        const oldIndex = currentExercises.findIndex(item => item.id === exercise.id);
        cardButton.click();
        await until(() => {
          const afterIds = [...currentExercises].map(item => item.id);
          return afterIds.join(",") !== beforeIds.join(",") ||
            find("#planner-message").textContent === "No suitable alternative available.";
        });
        const afterIds = [...currentExercises].map(item => item.id);
        if (afterIds.length !== beforeIds.length ||
            new Set(afterIds).size !== afterIds.length) {
          throw Error("Accessibility swap changed card count or introduced duplicates");
        }
        if (afterIds.join(",") !== beforeIds.join(",")) {
          if (afterIds[oldIndex] === exercise.id) throw Error("Accessibility swap did not replace the selected card");
        }
        for (let index = 0; index < beforeIds.length; index++) {
          if (index !== oldIndex && afterIds[index] !== beforeIds[index]) {
            throw Error("Accessibility swap changed another exercise card");
          }
        }
      }
      const repeatedCard = [...find("#exercise-list").querySelectorAll(".swap-action")]
        .find(button => button.closest(".exercise-card")?.textContent.includes(
          "Weight Shift Side-to-Side",
        ) || button.closest(".exercise-card")?.textContent.includes(
          "Tandem Stance",
        ) || button.closest(".exercise-card")?.textContent.includes(
          "Low-impact Squat and Reach",
        ) || button.closest(".exercise-card")?.textContent.includes(
          "Bodyweight Squat",
        ));
      if (repeatedCard) {
        const before = [...currentExercises].map(exercise => exercise.id);
        repeatedCard.click();
        await until(() => [...currentExercises].map(exercise => exercise.id).join(",") !== before.join(","));
        const repeatedIds = [...currentExercises].map(exercise => exercise.id);
        if (new Set(repeatedIds).size !== repeatedIds.length) {
          throw Error("Repeated accessibility swap introduced duplicates");
        }
      }
      find('[data-goal="cardio"]').click();
      find("#duration").value = "15";
      find("#recommend-button").click();
      await until(() => !find("#workout-section").hidden && !find("#start-button").hidden);
      await capture("plan");
      await matrix("plan");
      if (!find("#journey").children.length || !find("#why").textContent.includes("Equipment") && !find("#why").textContent.includes("equipment")) throw Error("Plan explanation missing");
      await capture("setup");
      const oldId = currentExercises[0].id;
      find(".swap-action").click();
      await until(() => currentExercises[0].id !== oldId);
      find("#continue-mode").value = "manual";
      find("#start-button").click();
      await until(() => !find("#continue-workout-button").hidden && workoutSteps.length);
      find("#player-settings").click();
      find("#session-mode").dispatchEvent(new PointerEvent("pointerdown",{bubbles:true}));
      find("#player-panel").dispatchEvent(new PointerEvent("pointerup",{bubbles:true}));
      if (!find("#player-panel").open) throw Error("Drag out closed player settings");
      find("#player-panel").dispatchEvent(new PointerEvent("pointerdown",{bubbles:true}));
      find("#player-panel").dispatchEvent(new PointerEvent("pointerup",{bubbles:true}));
      if (find("#player-panel").open) throw Error("Player backdrop did not dismiss");
      await until(() => document.activeElement === find("#player-settings"));
      find("#player-settings").click();
      if (find("#player-panel").scrollWidth > find("#player-panel").clientWidth) throw Error("Desktop player settings overflow");
      await capture("settings-desktop");
      await matrix("player-settings");
      find("#close-player").click();
      await matrix("after-settings");
      document.querySelector("#workout-sheet [data-audio]").click();
      find("#audio-panel").dispatchEvent(new PointerEvent("pointerdown",{bubbles:true}));
      find("#audio-panel").dispatchEvent(new PointerEvent("pointerup",{bubbles:true}));
      if (find("#audio-panel").open) throw Error("Audio backdrop did not dismiss");
      await until(() => document.activeElement === document.querySelector("#workout-sheet [data-audio]"));
      document.querySelector("#workout-sheet [data-audio]").click();
      if (find("#audio-panel").scrollWidth > find("#audio-panel").clientWidth) throw Error("Desktop audio overflow");
      if (CSS.supports("backdrop-filter", "blur(17px)") && !getComputedStyle(find("#audio-panel")).backdropFilter.includes("blur(17px)")) throw Error("Audio liquid material missing");
      const originalTheme = document.documentElement.dataset.theme;
      for (const theme of ["light","dark"]) {
        document.documentElement.dataset.theme = theme;
        for (const button of [find("#previous-track"),find("#next-track")]) {
          if (contrast(getComputedStyle(button.querySelector("svg")).stroke,getComputedStyle(button).backgroundColor) < 3) throw Error("Audio icon contrast " + theme);
        }
      }
      document.documentElement.dataset.theme = originalTheme;
      await matrix("audio");
      find("#close-audio").click();
      await matrix("after-audio");
      await matrix("focus");
      await matrix("player");
      const activeId = currentWorkoutSessionId;
      const activeRevision = currentRevision;
      const activeClock = clockState;
      const beforeTheme = document.documentElement.dataset.theme;
      find("#player-theme").click();
      if (currentWorkoutSessionId !== activeId || currentRevision !== activeRevision || clockState !== activeClock || document.documentElement.dataset.theme === beforeTheme) throw Error("Theme changed the workout");
      for (const [input, output] of [[0,"0:00"],[45,"0:45"],[60,"1:00"],[273,"4:33"],[3665,"1:01:05"],[-1,"—"],[null,"—"]]) {
        if (formatDuration(input) !== output) throw Error("Duration format " + input);
      }
      if (!find("#instruction-timeline").children.length || find("#instruction-timeline").getBoundingClientRect().bottom > find("#clock-card").getBoundingClientRect().top) throw Error("Instruction timeline missing or misplaced");
      const instructions = find("#instruction-timeline");
      if (instructions.scrollHeight > instructions.clientHeight + 1) throw Error("Exercise instructions clipped");
      const expectedRest = workoutSteps.filter(step => step.recovery_seconds).length;
      const expectedReady = workoutSteps.filter(step => step.transition_seconds).length;
      if ([...find("#workout-step-carousel").children].filter(row => /^(Recovery|Optional rest) ·/.test(row.textContent)).length !== expectedRest ||
          [...find("#workout-step-carousel").children].filter(row => row.textContent.startsWith("Get Ready ·")).length !== expectedReady) throw Error("Scheduled timeline mismatch");
      find(".player-details").open = true;
      await capture("setlist");
      find(".player-details").open = false;
      const checkpoint = {...clockState};
      for (const [remaining, total, formatted, elapsed] of [[0,5,"00:00","100%"],[1,5,"00:01","80%"],[5,5,"00:05","0%"],[601,1202,"10:01","50%"]]) {
        Object.assign(clockState,{remaining,total});
        paintClock();
        if (find("#clock-time").textContent !== formatted || find("#clock-card").style.getPropertyValue("--remaining") !== (100-parseInt(elapsed))+"%") throw Error("Countdown display");
        if (find("#clock-card").innerText.includes("%")) throw Error("Redundant clock percentage");
      }
      Object.assign(clockState,checkpoint);
      paintClock();
      const synth = window.speechSynthesis;
      const originalSpeak = synth.speak, originalCancel = synth.cancel;
      const spoken = [];
      let cancellations = 0;
      try {
        find("#session-mode").value = "manual";
        find("#session-mode").dispatchEvent(new Event("change"));
        await until(() => continuation === "manual" && !clockSaving);
        synth.speak = utterance => spoken.push(utterance);
        synth.cancel = () => cancellations++;
        playerAudio.configure("voice","guided");
        const step = workoutSteps[currentWorkoutStepIndex];
        playerAudio.configure("voice","minimal");
        if (exerciseGuidance(step).length > 2) throw Error("Minimal coach repeated the instructions");
        playerAudio.configure("voice","guided");
        find("#preview-voice").click();
        if (!spoken[0]?.text.includes("LockIn") || deadline) throw Error("Preview voice advanced workout");
        spoken.shift().onend();
        find("#clock-toggle").click();
        if (!deadline) throw Error("Workout timer depends on speech completion");
        if (!spoken[0].text.includes(step.exercise.instructions[0])) throw Error("Missing setup");
        if (find("#instruction-timeline .speaking")) throw Error("Instruction highlighted before speech start");
        spoken[0].onstart();
        if (!find("#instruction-timeline [data-index='0']").classList.contains("speaking")) throw Error("Speech start not highlighted");
        await capture("speech");
        spoken[0].onend();
        if (!find("#instruction-timeline [data-index='0']").classList.contains("spoken")) throw Error("Speech completion not recorded");
        if (getComputedStyle(find("#instruction-timeline .spoken"), "::marker").content !== "normal") throw Error("Speech replaced the step number");
        if (!deadline || !step.exercise.instructions.includes(spoken.at(-1).text)) throw Error("Movement guidance did not start with timer");
        paintClock();
        if (spoken.length !== 2) throw Error("Duplicate speech");
        await capture("player");
        await capture("timer");
        const expiryRevision = currentRevision;
        const liveSentence = spoken.at(-1);
        const priorCancel = cancellations;
        deadline = Date.now() - 10;
        await until(() => currentRevision > expiryRevision && !clockSaving);
        if (clockState.remaining || completedWorkoutSteps.size || !playerAudio.speaking || cancellations !== priorCancel) throw Error("Repetition expiry: " + [clockState.remaining, completedWorkoutSteps.size, playerAudio.speaking, cancellations, priorCancel]);
        liveSentence.onend();
        const firstStep = workoutSteps[currentWorkoutStepIndex];
        clockState = newClock("Workout", firstStep.work_seconds);
        runClock();
        document.body.dispatchEvent(new KeyboardEvent("keydown",{key:" ",bubbles:true}));
        await until(() => !deadline && !clockSaving);
        if (!cancellations) throw Error("Pause did not cancel speech");
        find("#replay").click();
        if (!spoken.at(-1).text.includes(step.exercise.name)) throw Error("Replay missing");
        const replayIntro = spoken.at(-1);
        replayIntro.onstart(); replayIntro.onend();
        const replayInstruction = spoken.at(-1);
        replayInstruction.onstart();
        if (!find("#instruction-timeline [data-index='0']").classList.contains("speaking")) throw Error("Replay highlight missing");
        replayInstruction.onerror();
        if (find("#instruction-timeline [data-index='0']").classList.contains("speaking") ||
            find("#instruction-timeline [data-index='0']").classList.contains("spoken")) throw Error("Speech error marked instruction complete");
        replayInstruction.onstart();
        if (find("#instruction-timeline .speaking")) throw Error("Stale speech callback highlighted instruction");
        playerAudio.configure("voice","off");
        const count = spoken.length;
        playerAudio.say(["Muted"]);
        if (spoken.length !== count) throw Error("Muted voice dispatched");
      } finally {
        synth.speak = originalSpeak;
        synth.cancel = originalCancel;
        playerAudio.configure("voice","off");
      }
      find("#session-mode").value = "manual";
      find("#session-mode").dispatchEvent(new Event("change"));
      await until(() => continuation === "manual" && !clockSaving);
      find("#clock-toggle").click();
      await until(() => deadline);
      find("#clock-toggle").click();
      await until(() => !deadline && !clockSaving);
      const revision = currentRevision;
      const pausedRemaining = clockState.remaining;
      const realFetch = window.fetch;
      let rejectSet, setRequests = 0;
      try {
        window.fetch = (url, opts) => {
          if (url !== "/api/active-workout" || opts?.method !== "PUT") return realFetch(url, opts);
          setRequests++;
          return new Promise(resolve => {
            rejectSet = () => resolve(Response.json({error:"Test set failure"}, {status:409}));
          });
        };
        const finish = find("#complete-step-button");
        finish.click();
        finish.click();
        if (!finish.disabled || !finish.querySelector(".busy-wheel") || setRequests !== 1)
          throw Error("Set feedback or duplicate guard missing");
        rejectSet();
        await until(() => !workoutProgressSaving);
        if (finish.disabled || finish.hasAttribute("aria-busy") || currentRevision !== revision ||
            !find("#active-step-message").textContent.includes("Test set failure"))
          throw Error("Set failure did not restore the previous step");
      } finally {
        window.fetch = realFetch;
      }
      await new Promise(r => setTimeout(r, 200));
      if (deadline || clockState.remaining !== pausedRemaining) throw Error("Paused timer moved");
      find("#clock-toggle").click();
      await until(() => playerAudio.musicPlaying);
      find("#complete-step-button").click();
      await until(() => !find("#set-saved").hidden);
      if (find("#clock-card").inert) throw Error("Set feedback blocked the next interval");
      await until(() => currentRevision === revision + 1 && !workoutProgressSaving);
      if (clockState.phase === "Rest") {
        await capture("rest");
        deadline = Date.now() - 10;
        await until(() => !deadline && !clockSaving && clockState.phase !== "Rest");
      }
      if (!playerAudio.musicPlaying || deadline) throw Error("Manual waiting interrupted music or started the next step");

      const savePoint = currentRevision;
      if (clockState.phase === "Get Ready") {
        find("#clock-toggle").click();
        deadline = Date.now() - 10;
        await until(() => clockState.phase === "Workout" && deadline && currentRevision > savePoint);
      } else find("#clock-toggle").click();
      const timed = workoutSteps[currentWorkoutStepIndex];
      if (timed.exercise.reps !== null) throw Error("Expected timed second set");
      try {
        let movement;
        let cut = false;
        synth.speak = utterance => {movement = utterance;};
        synth.cancel = () => {cut = true;};
        playerAudio.configure("voice","guided");
        find("#replay").click();
        cut = false;
        deadline = Date.now() - 10;
        await until(() => timedSets.has(timed.key) && !workoutProgressSaving);
        if (cut || !playerAudio.speaking || !playerAudio.musicPlaying) throw Error("Timed expiry interrupted speech or music");
        if (clockState.phase === "Rest" && !deadline) throw Error("Speech delayed scheduled rest");
        movement.onend();
      } finally {
        synth.speak = originalSpeak;
        synth.cancel = originalCancel;
        playerAudio.configure("voice","off");
      }
      const savedCount = completedWorkoutSteps.size;
      if (savedCount !== 2) throw Error("Timed progress missing");
      await checkpointClock();
      if (window.harnessErrors.length) throw Error(window.harnessErrors.join(" / "));
      sessionStorage.setItem("resume", currentWorkoutSessionId);
      location.reload();
      return;
    }
    await until(() => currentWorkoutSessionId === (resumedId || sessionStorage.getItem("resume")));
    if (find("#account-welcome").open || find("#home-resume").hidden) throw Error("Session restoration on Home");
    if (!resumedId) {
      await fetch("/browser-checkpoint", {method:"POST", body:currentWorkoutSessionId});
      return;
    }
    if (!find("#coach").disabled || !find("#chime").disabled) throw Error("Unavailable audio controls enabled");
    if (deadline || continuation !== "manual" || completedWorkoutSteps.size !== 2) throw Error("Saved progress or waiting mode missing");
    find("#home-resume").click();
    find("#discard-workout").click();
    await capture("end-confirm");
    await matrix("end-confirm");
    if (!find("#end-dialog").open || document.activeElement !== find("#keep")) throw Error("End dialog focus missing");
    find("#keep").click();
    if (find("#end-dialog").open || currentWorkoutSessionId !== resumedId) throw Error("Keep workout failed");
    const stale = await fetch("/api/active-workout", {method:"DELETE",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({session_id:resumedId,revision:currentRevision - 1})});
    if (stale.status !== 409) throw Error("Stale browser deletion accepted");
    if (Number(find("#workout-progress").getAttribute("aria-valuenow")) !== 2) throw Error("Active progress missing");
    find("#discard-workout").click();
    find("#save-exit").click();
    await until(() => !currentWorkoutSessionId && find("#paused-workout-list button"));
    find('[data-page-target="tracker"]').click();
    await checkTracker(0, 1);
    if (!find("#activity-plot svg") || !parseInt(find("#stat-minutes").textContent, 10) ||
        find("#stat-sets").textContent !== "2")
      throw Error("Missing saved workout activity before resume");
    find("#paused-workout-list button").click();
    await until(() => currentWorkoutSessionId === resumedId && !find("#workout-sheet").hidden);
    find("#workout-sheet").classList.remove("is-open");
    find("#workout-sheet-panel").dispatchEvent(new TransitionEvent("transitionend",{propertyName:"transform"}));
    if (find("#workout-sheet").hidden) throw Error("Stale closing transition hid reopened workout");
    find("#workout-sheet").classList.add("is-open");
    if (completedWorkoutSteps.size !== 2 || timedSets.size !== 1) throw Error("Pause lost saved progress");
    const realNow = Date.now;
    let offset = 0;
    Date.now = () => realNow() + offset;
    async function finishPeriod() {
      if (clockState.phase === "Get Ready" && clockState.total !== 5) throw Error("Incorrect preparation duration");
      const revision = currentRevision;
      if (!deadline) find("#clock-toggle").click();
      offset += (clockState.remaining + 1) * 1000;
      await until(() => currentRevision > revision && !workoutProgressSaving && !clockSaving);
    }
    await capture("mobile");
    if (clockState.phase === "Rest") {
      await capture("rest");
      await matrix("rest");
      const before = clockState.remaining;
      find("#clock-extra").click();
      await until(() => !clockSaving && clockState.remaining === before + 15 && !deadline);
    }
    const count = workoutSteps.length;
    for (let i = 2; i < count; i++) {
      if (workoutSteps[currentWorkoutStepIndex].key !== workoutSteps[i].key) throw Error("Unexpected set order");
      while (clockState.phase !== "Workout") {
        if (clockState.phase === "Get Ready") { await capture("ready"); await matrix("ready"); }
        await finishPeriod();
      }
      const revision = currentRevision;
      find("#complete-step-button").click();
      await until(() => currentRevision > revision && !workoutProgressSaving);

    }
    if (find("#workout-completion-overlay").hidden) throw Error("Completion guide missing");
    find("#feel").value = "Comfortable";
    find("#finish-workout-button").click();
    await until(() => !currentWorkoutSessionId && find("#history-list").textContent.includes(count + " sets"));
    if (!find("#workout-completion-message").textContent.includes("Saved")) throw Error("Recap missing");
    await capture("recap");
    await matrix("recap");
    await matrix("recap");
    const savedDetail = await (await fetch("/api/history/" + resumedId)).json();
    if (savedDetail.plan.feedback !== "Comfortable" || savedDetail.plan.timed_set_keys.length !== 1) throw Error("Feedback missing");
    find("#recap-history").click();
    await checkTracker(1, 0);
    await capture("tracker");
    await capture("history");
    await matrix("tracker");
    find('[data-page-target="profile"]').click();
    if (!find("#profile-details").textContent.includes("Demo Test")) throw Error("Profile missing");
    if (CSS.supports("backdrop-filter", "blur(17px)") && !getComputedStyle(find(".profile-panel")).backdropFilter.includes("blur(17px)")) throw Error("Profile liquid material missing");
    find("#profile-goal").value = "cardio";
    find("#profile-level").value = "intermediate";
    find("#profile-duration").value = "45";
    const equipment = find('#profile-equipment input');
    if (equipment) equipment.checked = true;
    clearTimeout(profileTimer);
    await profileWrites;
    const originalProfileFetch = window.fetch;
    let releaseProfileError;
    window.fetch = (url, options) => url === "/api/profile/preferences" && options?.method === "PUT"
      ? new Promise(resolve => { releaseProfileError = () => resolve(new Response(JSON.stringify({error:"Test save failure"}),{status:503,headers:{"Content-Type":"application/json"}})); })
      : originalProfileFetch(url,options);
    const plannerBeforeError = find("#duration").value;
    const profileSaveButton = find('#profile-form button[type="submit"]');
    find("#profile-status").textContent = "";
    find("#profile-form").requestSubmit();
    await until(() => releaseProfileError);
    if (!profileSaveButton.disabled || profileSaveButton.textContent !== "Saving…") throw Error("Profile saving state missing");
    releaseProfileError();
    await until(() => !profileSaveButton.disabled && find("#profile-status").textContent.includes("Test save failure"));
    if (find("#duration").value !== plannerBeforeError) throw Error("Failed profile save changed planner defaults");
    window.fetch = originalProfileFetch;
    find("#profile-status").textContent = "";
    find("#profile-form").requestSubmit();
    await until(() => find("#profile-status").textContent === "Preferences saved.");
    let profile = await (await fetch("/api/profile/preferences")).json();
    if (profile.preferences.level !== "intermediate" || profile.preferences.duration !== 45 || (equipment && !profile.preferences.equipment.includes(equipment.value))) throw Error("Profile defaults were not saved");
    if (find("#duration").value !== "45" || !find('#level-options input[value="intermediate"]').checked) throw Error("Saved defaults did not prefill planner");
    find("#duration").value = "60";
    profile = await (await fetch("/api/profile/preferences")).json();
    if (profile.preferences.duration !== 45) throw Error("Temporary planner change overwrote defaults");
    find("#profile-music").checked = false;
    find("#profile-music").dispatchEvent(new Event("change"));
    if (find("#music-on").checked) throw Error("Profile audio is not synchronized");
    await new Promise(resolve => setTimeout(resolve,500));
    await profileWrites;
    profile = await (await fetch("/api/profile/preferences")).json();
    if (profile.preferences.audio.music !== false) throw Error("Profile audio did not persist");
    await capture("profile");
    find('[data-page-target="library"]').click();
    await until(() => find("#library-exercise-grid").children.length > 0);
    const libraryCards = [...find("#library-exercise-grid").children];
    for (const card of libraryCards) {
      const cover = card.querySelector(".exercise-cover img");
      if (!cover || !cover.src.endsWith("/exercise-" + card.dataset.exerciseId + ".webp"))
        throw Error("Wrong library cover for " + card.dataset.exerciseId);
    }
    await capture("library");
    const originalTheme = document.documentElement.dataset.theme;
    for (const theme of ["light","dark"]) {
      document.documentElement.dataset.theme = theme;
      const input = find("#library-search"), bg = getComputedStyle(input).backgroundColor;
      if (contrast(getComputedStyle(input).color,bg) < 4.5 || contrast(getComputedStyle(find(".library-search-box svg")).stroke,bg) < 3) throw Error("Library search contrast " + theme);
    }
    document.documentElement.dataset.theme = originalTheme;
    await matrix("library");
    const libraryData = await (await fetch("/api/library")).json();
    const chips = [...find("#library-equipment-filters").querySelectorAll("button")];
    for (let i = 0; i < chips.length; i++) {
      chips[i].click();
      const selected = i < libraryData.equipment.length ? libraryData.equipment[i] : null;
      const expected = libraryData.exercises.filter(e => selected
        ? e.equipment.includes(selected) : e.equipment.length === 0).map(e => e.id).sort((a,b) => a-b);
      const shown = [...find("#library-exercise-grid").children].map(e => Number(e.dataset.exerciseId)).sort((a,b) => a-b);
      if (JSON.stringify(expected) !== JSON.stringify(shown)) throw Error("Equipment filter mismatch: " + selected);
      if (find("#library-result-count").textContent !== expected.length + (expected.length === 1 ? " exercise" : " exercises")) throw Error("Equipment result count mismatch");
      chips[i].click();
    }
    const barIndex = libraryData.equipment.indexOf("bar");
    const barMatches = libraryData.exercises.filter(e => e.equipment.includes("bar"));
    if (!barMatches.some(e => e.name === "Inverted Row") || !chips[barIndex].textContent.includes("Low Bar")) throw Error("Low bar filter mismatch");
    const dumbbellIndex = libraryData.equipment.indexOf("dumbbells");
    chips[barIndex].click();
    chips[dumbbellIndex].click();
    const combined = libraryData.exercises.filter(e => e.equipment.some(x => x === "bar" || x === "dumbbells")).map(e => e.id).sort((a,b) => a-b);
    const actual = [...find("#library-exercise-grid").children].map(e => Number(e.dataset.exerciseId)).sort((a,b) => a-b);
    if (JSON.stringify(combined) !== JSON.stringify(actual)) throw Error("Combined equipment filter mismatch");
    find("#library-search").value = "Inverted Row";
    find("#library-search").dispatchEvent(new Event("input"));
    if (find("#library-exercise-grid").children.length !== 1 || !find(".library-exercise-equipment").textContent.includes("Low Bar")) throw Error("Search and equipment filter mismatch");
    const example = barMatches.find(e => e.name === "Inverted Row");
    find("#library-level").value = example.level;
    find("#library-level").dispatchEvent(new Event("change"));
    find("#library-goal").value = example.goals[0];
    find("#library-goal").dispatchEvent(new Event("change"));
    if (find("#library-exercise-grid").children.length !== 1) throw Error("Goal and difficulty should keep the matching Low Bar exercise");
    find("#library-exercise-grid article").click();
    await until(() => find(".exercise-preview-dialog").open);
    if (find(".exercise-preview-dialog .exercise-cover"))
      throw Error("Instructions must use the original demonstration");
    if (!find(".exercise-preview-dialog").textContent.includes("Inverted Row") ||
        !find(".exercise-preview-dialog img, .exercise-preview-dialog video"))
      throw Error("Filtered exercise lost its preview or demo");
    const details = find(".exercise-preview-dialog");
    if (details.querySelectorAll("ol li").length !== example.instructions.length)
      throw Error("Full preview lost exercise instructions");
    for (const theme of ["light","dark"]) {
      document.documentElement.dataset.theme = theme;
      const surface = getComputedStyle(details).backgroundColor;
      for (const item of details.querySelectorAll("h2, h3, li, dt, dd")) {
        const chip = item.closest(".exercise-preview-stat");
        const background = chip ? getComputedStyle(chip).backgroundColor : surface;
        if (contrast(getComputedStyle(item).color, background) < 4.5)
          throw Error("Exercise details contrast " + theme + " " + item.textContent);
      }
    }
    document.documentElement.dataset.theme = originalTheme;
    find(".exercise-preview-dialog").close();
    find("#library-search").value = "no-matching-fixture-name";
    find("#library-search").dispatchEvent(new Event("input"));
    if (find("#library-empty").hidden || find("#library-result-count").textContent !== "0 exercises") throw Error("Empty Library filter state missing");
    find("#library-clear").click();
    if (find("#library-exercise-grid").children.length !== libraryData.exercises.length) throw Error("Clear filters did not restore the catalog");
    find("#library-search").value = "Wall Push-up";
    find("#library-search").dispatchEvent(new Event("input"));
    await until(() => find("#library-exercise-grid").children.length === 1);
    find('[data-page-target="tracker"]').click();
    await until(() => Number(find("#stat-sets").textContent) === count);
    find(".history-redo").click();
    await until(() => currentWorkoutSessionId && currentWorkoutSessionId !== resumedId);
    const redoId = currentWorkoutSessionId;
    find("#close-workout-sheet").click();
    await until(() => !currentWorkoutSessionId && find("#paused-workout-list button"));
    find("#recommend-button").click();
    await until(() => find("#new-workout-confirm-dialog").open);
    find("#cancel-new-workout-button").click();
    await until(() => !find("#new-workout-confirm-dialog").open);
    find("#recommend-button").click();
    await until(() => find("#new-workout-confirm-dialog").open);
    find("#confirm-new-workout-button").click();
    await until(() => !find("#workout-section").hidden && !find("#start-button").hidden);
    find("#structure-mode").value = "block";
    find("#continue-mode").value = "auto";
    find("#start-button").click();
    await until(() => currentWorkoutSessionId && currentWorkoutSessionId !== redoId);
    if (continuation !== "auto") throw Error("Automatic preference lost");
    if (currentWorkoutStructureMode !== "block") throw Error("Lost block choice");
    if (innerWidth >= 600) throw Error("Expected a mobile-sized viewport");
    if (document.documentElement.scrollWidth > innerWidth) throw Error("Horizontal overflow");
    find("#player-settings").click();
    if (find("#player-panel").scrollWidth > find("#player-panel").clientWidth) throw Error("Mobile settings overflow");
    await capture("settings-mobile");
    if (!find("#player-panel").open || !find("#wake").disabled) throw Error("Player settings or wake fallback");
    for (const mode of ["manual","auto"]) {
      find("#session-mode").value = mode;
      find("#session-mode").dispatchEvent(new Event("change"));
      await until(() => !clockSaving && continuation === mode);
      if (deadline) throw Error("Mode change unexpectedly started clock");
    }
    find("#close-player").click();
    document.querySelector("#workout-sheet [data-audio]").click();
    if (find("#audio-panel").scrollWidth > find("#audio-panel").clientWidth) throw Error("Mobile audio overflow");
    await capture("audio");
    find("#close-audio").click();
    find("#session-mode").value = "manual";
    await find("#session-mode").onchange();
    find("#clock-toggle").click();
    await until(() => deadline);
    await finishPeriod();
    if (completedWorkoutSteps.size) throw Error("Timer counted an unconfirmed repetition set");
    const fetchBeforeDelay = window.fetch;
    let releaseSave, delayed = false;
    window.fetch = async (url, options) => {
      const response = await fetchBeforeDelay(url,options);
      if (!delayed && url === "/api/active-workout" && options?.method === "PUT") {
        delayed = true; await new Promise(resolve => { releaseSave = resolve; });
      }
      return response;
    };
    find("#complete-step-button").click();
    await until(() => releaseSave);
    find("#complete-step-button").click();
    await completeSet(false);
    if (completedWorkoutSteps.size !== 1) throw Error("Delayed save allowed duplicate completion");
    releaseSave(); window.fetch = fetchBeforeDelay;
    await until(() => !workoutProgressSaving);
    // Resume automatic transitions for the remaining fixture.
    find("#session-mode").value = "auto";
    await find("#session-mode").onchange();
    if (!deadline) find("#clock-toggle").click();
    await until(() => completedWorkoutSteps.size === 1 && deadline);
    while (clockState.phase !== "Workout") await finishPeriod();
    await until(() => deadline);
    while (workoutSteps[currentWorkoutStepIndex].exercise.reps !== null) {
      await finishPeriod();
      await until(() => deadline);
    }
    const timedKey = workoutSteps[currentWorkoutStepIndex].key;
    if (workoutSteps[currentWorkoutStepIndex].exercise.reps !== null) throw Error("Expected timed cardio set");
    await finishPeriod();
    if (!timedSets.has(timedKey) || completedWorkoutSteps.size !== 2) throw Error("Timed set did not advance");
    await until(() => !clockSaving && !workoutProgressSaving);
    find("#discard-workout").click();
    await until(() => find("#end-dialog").open);
    find("#end-now").click();
    await until(() => currentWorkoutSessionId === null);
    const cardioEquipment = [...find("#equipment-options").querySelectorAll("input:checked")].map(input => input.value);
    for (const [goal, level, structure, equipment] of [
      ["cardio", "advanced", "stagger", cardioEquipment],
      ["upper_body_strength", "intermediate", "block", ["dumbbells"]],
    ]) {
      find('[data-page-target="build"]').click();
      find("#goal-trigger").click();
      find(`[data-goal="${goal}"]`).click();
      find(`#level-options input[value="${level}"]`).checked = true;
      for (const input of find("#equipment-options").querySelectorAll("input"))
        input.checked = equipment.includes(input.value);
      find("#duration").value = "60";
      find("#recommend-button").click();
      await until(() => find("#new-workout-confirm-dialog").open);
      find("#confirm-new-workout-button").click();
      await until(() => !find("#workout-section").hidden && !find("#start-button").hidden);
      find("#structure-mode").value = structure;
      find("#continue-mode").value = "auto";
      find("#start-button").click();
      await until(() => currentWorkoutSessionId && workoutSteps.length);
      if (!workoutSteps.some(s => s.recovery_kind === "optional")) throw Error("Rest test plan has no optional period");
      if (!workoutSteps.some(s => s.recovery_kind === "required")) throw Error("Rest test plan has no required period");
      let seenRequired = false, seenOptional = false;
      // Either type of recovery may appear first in a generated schedule.
      while (!seenOptional || !seenRequired) {
        if (!workoutSteps[currentWorkoutStepIndex]) throw Error("Missing recovery type");
        await until(() => !clockSaving && !workoutProgressSaving);
        if (clockState.phase === "Rest") {
          if (find("#active-step-animation").getClientRects().length || find("#how-to").getClientRects().length)
            throw Error("Rest showed exercise cues");
          if (clockState.remaining > clockState.total || clockState.total <= 0) throw Error("Invalid rest duration");
          const previous = workoutSteps[currentWorkoutStepIndex - 1];
          if (previous.recovery_kind === "optional") {
            if (find("#clock-skip").hidden) throw Error("Optional skip control missing");
            await capture("optional-rest");
            if (window.testRestReload) {
              const revision = currentRevision, total = clockState.total;
              find("#clock-extra").click();
              await until(() => currentRevision > revision && !clockSaving);
              sessionStorage.setItem("rest-reload-check",JSON.stringify({session:currentWorkoutSessionId,key:previous.key,total:total+15}));
              location.reload(); return;
            }
            const revision = currentRevision;
            find("#clock-skip").click(); find("#clock-skip").click();
            await until(() => currentRevision > revision && !clockSaving);
            if (currentRevision !== revision + 1 || clockState.phase === "Rest" || restEvents[previous.key]?.status !== "skipped") throw Error("Optional rest did not skip once");
            seenOptional = true;
          } else {
            if (find("#clock-skip").hidden) throw Error("Required recovery skip control missing");
            const revision = currentRevision;
            find("#clock-skip").click();
            await until(() => currentRevision > revision && !clockSaving);
            if (currentRevision !== revision + 1 || clockState.phase === "Rest" || restEvents[previous.key]?.status !== "skipped") throw Error("Required recovery did not skip");
            seenRequired = true;
          }
        } else if (clockState.phase === "Get Ready") await finishPeriod();
        else if (workoutSteps[currentWorkoutStepIndex].exercise.reps != null) {
          const priorCount = completedWorkoutSteps.size;
          find("#complete-step-button").click();
          await until(() => completedWorkoutSteps.size > priorCount && !workoutProgressSaving);
        } else await finishPeriod();
      }
      await until(() => !clockSaving && !workoutProgressSaving);
      find("#discard-workout").click(); find("#end-now").click();
      await until(() => currentWorkoutSessionId === null);
    }
    find('[data-page-target="tracker"]').click();
    await until(() => find("#paused-workout-list button"));
    find("#paused-enter-selection").click();
    find("#paused-select-all").click();
    if (find("#paused-selected-count").textContent !== "1 selected") throw Error("Paused select-all failed");
    find("#paused-select-all").click();
    if (find("#paused-selected-count").textContent !== "0 selected") throw Error("Paused deselect-all failed");
    find("#paused-cancel-selection").click();
    find("#paused-workout-list .record-delete-button").click();
    if (!find("#record-delete-dialog").open) throw Error("Individual paused deletion dialog missing");
    find("#record-delete-cancel").click();
    if (find("#record-delete-dialog").open) throw Error("Paused deletion cancellation failed");
    find("#paused-workout-list button").click();
    await until(() => currentWorkoutSessionId === redoId);
    if (completedWorkoutSteps.size !== 0) throw Error("Redo retained completed sets");
    if (document.querySelectorAll(".history-redo").length !== 1) throw Error("Duplicate history");
    find("#history-list .record-delete-button").click();
    if (!find("#record-delete-dialog").open) throw Error("Individual history deletion dialog missing");
    find("#record-delete-cancel").click();
    if (document.querySelectorAll("#history-list .history-card").length !== 1) throw Error("History canceled deletion changed the list");
    find("#history-list .record-delete-button").click();
    find("#record-delete-confirm").click();
    await until(() => document.querySelectorAll("#history-list .history-card").length === 0);
    if (find("#record-delete-dialog").open) throw Error("History deletion dialog did not close");
    const deletedHistory = await (await fetch("/api/history/" + resumedId)).status;
    if (deletedHistory !== 404) throw Error("Deleted history reappeared from the API");

    find("#close-workout-sheet").click();
    await until(() => find("#paused-workout-list button"));
    find('[data-page-target="tracker"]').click();
    await until(() => find("#paused-workout-list button"));
    find("#paused-enter-selection").click();
    find("#paused-select-all").click();
    find("#paused-delete-selected").click();
    if (!find("#record-delete-dialog").open) throw Error("Bulk paused deletion dialog missing");
    find("#record-delete-confirm").click();
    await until(() => find("#paused-workouts-section").hidden);
    if (find("#record-delete-dialog").open) throw Error("Bulk paused deletion dialog did not close");
    const pausedAfterDelete = await (await fetch("/api/paused-workouts")).json();
    if (pausedAfterDelete.paused_workouts.length !== 0) throw Error("Bulk paused deletion did not persist");
    const videos = await (await fetch("/browser-videos")).json();
    for (const src of videos) {
      await new Promise((resolve, reject) => {
        const video = document.createElement("video");
        video.preload = "auto";
        video.onloadeddata = () => video.videoWidth && video.duration > 0 ? resolve() : reject(Error(src));
        video.onerror = () => reject(Error("Unreadable video " + src));
        video.src = src;
      });
    }
    // Switch accounts in the browser and verify that settings don't leak.
    await saveProfile();
    const firstPrefs = (await (await fetch("/api/profile/preferences")).json()).preferences;
    find("#logout-button").click();
    await until(() => !find("#auth-section").hidden && accountIdentity === null);
    if (document.documentElement.dataset.theme !== "dark" || !find("#theme-toggle").hidden ||
        localStorage.getItem("lockin-theme") !== firstPrefs.theme) throw Error("Logout theme isolation");
    find('.site-access [data-auth-mode="register"]').click();
    for (const [field,value] of Object.entries({"first-name":"Second","last-name":"User",username:"browser_second",password:"local-test-only"})) find("#auth-"+field).value=value;
    find("#auth-submit").click();
    await until(() => accountIdentity && accountPreferences && find("#profile-details").textContent.includes("browser_second"));
    await until(() => !find("#account-welcome").open);
    if (accountPreferences.goal || accountPreferences.equipment.length || accountPreferences.audio.music !== true) throw Error("Preferences leaked to another account");
    find('[data-page-target="profile"]').click();
    find("#profile-goal").value="mobility";
    find("#profile-duration").value="15";
    find("#profile-status").textContent="";
    find("#profile-form").requestSubmit();
    await until(() => find("#profile-status").textContent === "Preferences saved.");
    find("#logout-button").click();
    await until(() => !find("#auth-section").hidden && accountIdentity === null);
    find('.site-access [data-auth-mode="login"]').click();
    find("#auth-username").value="browser_test"; find("#auth-password").value="local-test-only";
    find("#auth-submit").click();
    await until(() => accountIdentity && accountPreferences && find("#profile-details").textContent.includes("browser_test"));
    await until(() => !find("#account-welcome").open);
    const same = (a,b) => a && b && typeof a === "object" && typeof b === "object" ?
      Object.keys(a).length === Object.keys(b).length && Object.keys(a).every(key => same(a[key],b[key])) : a === b;
    if (!same(accountPreferences,firstPrefs)) throw Error("Original account preferences did not return: " + JSON.stringify({expected:firstPrefs,actual:accountPreferences}));
    if (window.matrixOnly?.includes("advanced-plan")) {
      find('[data-page-target="build"]').click();
      find("#goal-trigger").click();
      find('[data-goal="upper_body_strength"]').click();
      find('#level-options input[value="advanced"]').checked = true;
      find("#duration").value = "60";
      for (const input of find("#equipment-options").querySelectorAll("input"))
        input.checked = input.value === "dumbbells";
      find("#recommend-button").click();
      await until(() => find("#new-workout-confirm-dialog").open || currentLevel === "advanced");
      if (find("#new-workout-confirm-dialog").open) find("#confirm-new-workout-button").click();
      await until(() => currentLevel === "advanced" && !find("#start-button").hidden);
      await matrix("advanced-plan");
    }
    if (window.harnessErrors.length) throw Error(window.harnessErrors.join(" / "));
    await fetch("/browser-result", {method:"POST",body:"PASS " + count + " scheduled sets, timer, reload and history"});
  } catch (err) {
    await fetch("/browser-result", {method:"POST",body:String(err)});
  }
})();
"""


def run():
    chrome = os.environ.get("CHROME_BIN", r"C:\Program Files\Google\Chrome\Application\chrome.exe")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory, patch("app.secrets.randbits", return_value=3):
        app = create_app({"DATABASE": str(Path(directory) / "test.db"), "TESTING": True})
        completed = Event()
        results = []
        checkpoints = []
        active_profile = ""
        capture_script = os.environ.get("LOCKIN_CAPTURE_SCRIPT")
        matrix_script = os.environ.get("LOCKIN_MATRIX_SCRIPT")
        reduced = os.environ.get("LOCKIN_REDUCED_MOTION") == "1"

        @app.after_request
        def test_page(response):
            if request.path == "/":
                response.direct_passthrough = False
                response.set_data(response.get_data().replace(b"<head>", b"""<head><script>
                    window.harnessErrors = [];
                    window.addEventListener("error", event => window.harnessErrors.push(event.message));
                    window.addEventListener("unhandledrejection", event => window.harnessErrors.push(String(event.reason)));
                    </script>"""))
                if request.args.get("resume"):
                    response.set_data(response.get_data().replace(b"<head>", b"""<head><script>
                        Object.defineProperty(window,"speechSynthesis",{value:undefined});
                        Object.defineProperty(window,"AudioContext",{value:undefined});
                        Object.defineProperty(navigator,"wakeLock",{value:undefined});
                    </script>"""))
                if reduced:
                    response.set_data(response.get_data().replace(b"</head>", b"<script>window.testReducedMotion=true;</script></head>"))
                if os.environ.get("LOCKIN_REST_RELOAD") == "1":
                    response.set_data(response.get_data().replace(b"</head>", b"<script>window.testRestReload=true;</script></head>"))
                if matrix_script:
                    import json
                    selection = os.environ.get("LOCKIN_MATRIX_ONLY")
                    script = "<script>window.matrixEnabled=true;window.matrixOnly=" + json.dumps(
                        selection.split(",") if selection else None) + ";</script></head>"
                    response.set_data(response.get_data().replace(b"</head>", script.encode()))
                if capture_script:
                    response.set_data(response.get_data().replace(b"</head>", b"<script>window.captureEnabled=true;</script></head>"))
                response.set_data(response.get_data().replace(b"</body>", b'<script defer src="/browser-harness"></script></body>'))
            return response

        @app.post("/capture/<name>")
        def screenshot(name):
            if not capture_script or name not in {"setup","player","timer","rest","ready","audio","recap","mobile","settings-desktop","settings-mobile","landing","login","login-typed","signup","dashboard","dashboard-light","story","mobile-auth","login-error","plan","end-confirm","tracker","history","setlist","speech","profile","optional-rest","library"}:
                return "", 404
            if os.environ.get("LOCKIN_PROFILE_ONLY") and name != "profile":
                return ""
            if os.environ.get("LOCKIN_CAPTURE_ONLY") and name not in os.environ["LOCKIN_CAPTURE_ONLY"].split(","):
                return ""
            port = (Path(directory) / active_profile / "DevToolsActivePort").read_text().splitlines()[0]
            output = Path("screenshots") / (os.environ.get("LOCKIN_SCREENSHOT_PREFIX", "v3-") + name + ".png")
            subprocess.run([str(Path(os.environ["LOCALAPPDATA"]) / "Programs/Microsoft VS Code/Code.exe"),
                            capture_script, port, str(output.resolve()), name],
                           env={**os.environ,"ELECTRON_RUN_AS_NODE":"1"},timeout=15,check=True)
            if name == "profile" and os.environ.get("LOCKIN_PROFILE_SCRIPT"):
                subprocess.run([str(Path(os.environ["LOCALAPPDATA"]) / "Programs/Microsoft VS Code/Code.exe"),
                                os.environ["LOCKIN_PROFILE_SCRIPT"], port],
                               env={**os.environ,"ELECTRON_RUN_AS_NODE":"1"},timeout=45,check=True)
            if name in {"library", "profile"} and os.environ.get("LOCKIN_VISUAL_SCRIPT"):
                subprocess.run([str(Path(os.environ["LOCALAPPDATA"]) / "Programs/Microsoft VS Code/Code.exe"),
                                os.environ["LOCKIN_VISUAL_SCRIPT"], port, name],
                               env={**os.environ,"ELECTRON_RUN_AS_NODE":"1"},timeout=90,check=True)
            return ""

        @app.post("/matrix/<name>")
        def matrix_check(name):
            if not matrix_script or name not in {"landing","login","signup","dashboard","plan","player-settings","audio","player","end-confirm","recap","tracker","library","after-audio","after-settings","focus","rest","ready","advanced-plan"}:
                return "", 404
            port = (Path(directory) / active_profile / "DevToolsActivePort").read_text().splitlines()[0]
            result = subprocess.run([str(Path(os.environ["LOCALAPPDATA"]) / "Programs/Microsoft VS Code/Code.exe"),
                                     matrix_script, port, name],
                                    env={**os.environ,"ELECTRON_RUN_AS_NODE":"1"}, capture_output=True, text=True, timeout=25)
            print(result.stdout or result.stderr, flush=True)
            return result.stdout + result.stderr, 200 if result.returncode == 0 else 500

        @app.get("/browser-videos")
        def videos():
            return ["/static/" + m["media_path"] for m in EXERCISE_MEDIA.values() if m["media_type"] == "mp4"]

        @app.get("/browser-harness")
        def harness():
            return HARNESS, 200, {"Content-Type":"application/javascript"}

        @app.post("/browser-checkpoint")
        def checkpoint():
            checkpoints.append(request.get_data(as_text=True))
            completed.set()
            return ""

        @app.post("/browser-result")
        def result():
            results.append(request.get_data(as_text=True))
            completed.set()
            return ""

        server = make_server("127.0.0.1", 0, app, threaded=True)
        Thread(target=server.serve_forever, daemon=True).start()
        def launch(profile, suffix):
            nonlocal active_profile
            active_profile = profile
            return subprocess.Popen([chrome, *(["--force-prefers-reduced-motion"] if reduced else []), "--remote-debugging-port=0", "--headless", "--window-size=" + ("390,844" if suffix else "1280,900"), "--disable-gpu", "--no-first-run",
                                     "--disable-background-networking", "--disable-sync", "--autoplay-policy=no-user-gesture-required",
                                     "--user-data-dir=" + str(Path(directory) / profile),
                                     f"http://127.0.0.1:{server.server_port}/{suffix}"],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        auto_style = os.environ.get("LOCKIN_AUTO_STYLE")
        if auto_style in ("timed", "reps", "realtime", "realtime-block"):
            from app import build_recommendation
            def select_exercise_type(data, *args, **kwargs):
                plan = build_recommendation(data, *args, **kwargs)
                if auto_style in ("realtime", "realtime-block"):
                    # Keep the real exercise order, set counts, recovery and
                    # Get Ready times. Shorten only the prescribed work.
                    return [{**exercise,
                             "reps": 1 if exercise["reps"] is not None else None,
                             "hold_seconds": 2 if exercise["hold_seconds"] is not None else None,
                             "work_seconds": 2 if exercise["reps"] is None and exercise["hold_seconds"] is None else None}
                            for exercise in plan]
                return [exercise for exercise in plan if (exercise["reps"] is None) == (auto_style == "timed")]
            patcher = patch("app.build_recommendation", side_effect=select_exercise_type)
            patcher.start()
        else:
            patcher = None
        process = launch("first-profile", "?autoStyle=" + auto_style if auto_style else "")
        try:
            if auto_style:
                if not completed.wait(170):
                    raise RuntimeError("Auto browser journey timed out.")
                if not results or not results[0].startswith("PASS"):
                    raise AssertionError(results)
                print(results[0])
                return
            if not completed.wait(180 if capture_script or matrix_script else 45):
                raise RuntimeError("Chrome timed out during registration or reload.")
            if not checkpoints:
                raise AssertionError(results)
            process.terminate()
            process.wait(timeout=10)
            completed.clear()
            process = launch("second-profile", "?resume=" + checkpoints[0])
            if not completed.wait(180 if capture_script or matrix_script else 45):
                raise RuntimeError("Chrome timed out during sign-in or completion.")
            if not results[0].startswith("PASS"):
                raise AssertionError(results[0])
            print(results[0])
        finally:
            process.terminate()
            process.wait(timeout=10)
            server.shutdown()
            if patcher:
                patcher.stop()


if __name__ == "__main__":
    run()
