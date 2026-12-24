(() => {
  const avatars = [...document.querySelectorAll("[data-account-avatar]")];
  const get = id => document.getElementById(id);
  const dialog = get("photo-dialog");
  const input = get("photo-file");
  const preview = get("photo-preview");
  const save = get("save-photo");
  const change = get("change-photo");
  const remove = get("remove-photo");
  const result = get("photo-result");
  const error = get("photo-error");
  const cancel = get("cancel-photo");
  const channel = typeof BroadcastChannel === "function" ? new BroadcastChannel("lockin-profile-photo") : null;
  let user = null;
  let version = 0;
  let selected = null;
  let previewUrl = null;
  let busy = false;

  function clearPreview() {
    selected = null;
    save.disabled = true;
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = null;
    preview.hidden = true;
    preview.removeAttribute("src");
  }

  function setUser(next) {
    const changedAccount = user?.id !== next?.id;
    version++;
    user = next;
    if (dialog && changedAccount) {
      if (dialog.open) dialog.close();
      clearPreview();
      input.value = "";
      result.textContent = "";
      setBusy(false);
    }
    const name = [user?.first_name, user?.last_name].filter(Boolean).join(" ") || user?.username || "";
    const words = name.trim().split(/\s+/);
    const initials = words.length > 1 ? words.slice(0, 2).map(word => Array.from(word)[0]).join("") :
      Array.from(words[0] || "?").slice(0, 2).join("");
    for (const avatar of avatars) {
      const image = avatar.querySelector("img");
      const fallback = avatar.querySelector("span");
      avatar.hidden = !user;
      fallback.textContent = initials.toLocaleUpperCase();
      const source = user?.photo_url;
      if (source && image.getAttribute("src") === source) continue;
      image.hidden = true;
      fallback.hidden = false;
      image.onload = () => { image.hidden = false; fallback.hidden = true; };
      image.onerror = () => { image.hidden = true; fallback.hidden = false; };
      if (source) image.src = source;
      else image.removeAttribute("src");
    }
    if (remove) remove.hidden = !user?.photo_url;
  }

  async function refresh() {
    const started = version;
    try {
      const response = await fetch("/api/auth/me", {cache:"no-store"});
      if (!response.ok) return;
      const data = await response.json();
      if (started === version && !busy && (document.body.classList.contains("coach-page") || user?.id === data.user?.id))
        setUser(data.user);
    } catch {
      // Keep the last displayed avatar while offline.
    }
  }

  window.LockInPhoto = {setUser};
  if (channel) channel.onmessage = () => refresh();
  window.addEventListener("pageshow", event => { if (event.persisted) refresh(); });
  window.addEventListener("focus", () => { if (user) refresh(); });
  if (!dialog) {
    refresh();
    return;
  }

  change.onclick = () => {
    error.textContent = "";
    dialog.showModal();
  };
  cancel.onclick = () => dialog.close();
  dialog.oncancel = event => { if (busy) event.preventDefault(); };
  dialog.onclose = () => {
    if (dialog.open) return;
    clearPreview();
    input.value = "";
  };
  input.onchange = () => {
    clearPreview();
    error.textContent = "";
    const file = input.files[0];
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) {
      error.textContent = "Choose a photo that is 5 MB or smaller.";
    } else if (!/\.(jpe?g|png|webp)$/i.test(file.name) &&
               !["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
      error.textContent = "Choose a JPG, PNG, or WebP image.";
    }
    if (error.textContent) {
      input.value = "";
      return;
    }
    const url = URL.createObjectURL(file);
    previewUrl = url;
    preview.onload = () => {
      if (previewUrl !== url) return;
      selected = file;
      preview.hidden = false;
      save.disabled = false;
    };
    preview.onerror = () => {
      if (previewUrl !== url) return;
      clearPreview();
      input.value = "";
      error.textContent = "This photo could not be opened. Try another image.";
    };
    preview.src = url;
  };

  function setBusy(active) {
    busy = active;
    change.disabled = remove.disabled = input.disabled = cancel.disabled = active;
    save.disabled = active || !selected;
    save.textContent = active ? "Saving…" : "Save Photo";
    remove.textContent = active && !dialog.open ? "Removing…" : "Remove Photo";
  }

  async function update(file) {
    if (busy || !user) return;
    const owner = user.id;
    setBusy(true);
    const notice = file ? error : result;
    notice.textContent = file ? "Saving your photo…" : "Removing your photo…";
    const body = file ? new FormData() : null;
    if (body) body.append("photo", file);
    try {
      const response = await fetch("/api/profile/photo", {
        method: file ? "PUT" : "DELETE", body, headers: {"X-LockIn-Profile":String(owner)},
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error);
      if (user?.id !== owner) return;
      setUser({...user, photo_url:data.photo_url});
      if (file) dialog.close();
      result.textContent = file ? "Profile photo updated." : "Profile photo removed.";
      channel?.postMessage("updated");
    } catch (err) {
      if (user?.id === owner)
        notice.textContent = err instanceof TypeError || err instanceof SyntaxError ? "Could not connect. Try again." :
          err.message || "Could not update your photo. Try again.";
    } finally {
      if (user?.id === owner) {
        setBusy(false);
        if (!dialog.open && (file || remove.hidden)) change.focus();
      }
    }
  }
  get("photo-form").onsubmit = event => {
    event.preventDefault();
    if (selected) update(selected);
  };
  remove.onclick = () => update(null);
})();
