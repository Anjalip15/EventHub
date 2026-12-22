"use strict";

const notice = document.querySelector("#notice");
function announce(message, failure = false) {
    notice.textContent = message;
    notice.hidden = false;
    notice.classList.toggle("error", failure);
    window.scrollTo({top: 0, behavior: "smooth"});
}
async function api(path, method = "GET", data) {
    const options = {method, credentials: "same-origin", headers: {"Accept": "application/json"}};
    if (method !== "GET") {
        options.headers["X-CSRFToken"] = document.querySelector("[name=csrfmiddlewaretoken]").value;
    }
    if (data !== undefined) {
        options.headers["Content-Type"] = "application/json";
        options.body = JSON.stringify(data);
    }
    const response = await fetch(path, options);
    let result;
    try { result = await response.json(); }
    catch { throw new Error("The server could not process your request. Refresh and try again."); }
    if (!response.ok) throw new Error(result.message || "Request failed.");
    return result;
}
async function busy(button, action) {
    if (button.disabled) return;
    button.disabled = true;
    try { await action(); }
    catch (error) { announce(error.message || "Something went wrong.", true); }
    finally { if (button.dataset.completed !== "yes") button.disabled = false; }
}
function remember(message) {
    sessionStorage.setItem("eventhub-notice", message);
}
const savedNotice = sessionStorage.getItem("eventhub-notice");
if (savedNotice) { sessionStorage.removeItem("eventhub-notice"); announce(savedNotice); }

const logoutButton = document.querySelector("#logout");
logoutButton?.addEventListener("click", () => busy(logoutButton, async () => {
    await api("/api/auth/logout/", "POST");
    window.location.assign("/");
}));

const authForm = document.querySelector("#auth-form");
authForm?.addEventListener("submit", (event) => {
    event.preventDefault();
    busy(authForm.querySelector("button"), async () => {
        const signingUp = authForm.dataset.mode === "register";
        const data = Object.fromEntries(new FormData(authForm));
        const result = await api(signingUp ? "/api/auth/register/" : "/api/auth/login/", "POST", data);
        remember(result.message);
        window.location.assign(result.is_staff ? "/dashboard/" : "/events/");
    });
});

document.querySelectorAll("[data-register]").forEach(button => button.addEventListener("click", () => busy(button, async () => {
    const result = await api("/api/registrations/", "POST", {event_id: Number(button.dataset.register)});
    button.textContent = "Registered ✓";
    button.dataset.completed = "yes";
    const messages = {previewed: " Confirmation email was printed in the server console.", unavailable: " Email notification is unavailable; your registration is saved."};
    announce(result.message + (messages[result.notification] || ""));
})));

document.querySelectorAll("[data-cancel]").forEach(button => button.addEventListener("click", () => {
    if (!window.confirm("Cancel your registration?")) return;
    busy(button, async () => {
        const result = await api("/api/registrations/" + button.dataset.cancel + "/", "DELETE");
        remember(result.message);
        window.location.reload();
    });
}));

const eventForm = document.querySelector("#event-form");
if (eventForm) {
    let editing = null;
    const cancelEdit = document.querySelector("#cancel-edit");
    const save = document.querySelector("#save-event");
    const dateField = eventForm.elements.date;
    const minDate = dateField.min;
    cancelEdit.addEventListener("click", () => {
        editing = null;
        eventForm.reset();
        dateField.min = minDate;
        document.querySelector("#editor-title").textContent = "Create event";
        save.textContent = "Create event";
        cancelEdit.hidden = true;
    });
    eventForm.addEventListener("submit", event => {
        event.preventDefault();
        busy(save, async () => {
            const data = Object.fromEntries(new FormData(eventForm));
            const result = await api(editing ? "/api/events/" + editing + "/" : "/api/events/", editing ? "PUT" : "POST", data);
            remember(result.message);
            window.location.reload();
        });
    });
    document.querySelectorAll("[data-edit]").forEach(button => button.addEventListener("click", () => busy(button, async () => {
        const event = await api("/api/events/" + button.dataset.edit + "/");
        editing = event.id;
        dateField.min = event.date < minDate ? event.date : minDate;
        ["name", "date", "venue", "description"].forEach(key => {eventForm.elements[key].value = event[key];});
        document.querySelector("#editor-title").textContent = "Edit event";
        cancelEdit.hidden = false;
        save.textContent = "Save changes";
        eventForm.scrollIntoView({behavior: "smooth", block: "center"});
        eventForm.elements.name.focus();
    })));
    document.querySelectorAll("[data-delete]").forEach(button => button.addEventListener("click", () => {
        if (!window.confirm("Delete this event and all its registrations?")) return;
        busy(button, async () => {
            const result = await api("/api/events/" + button.dataset.delete + "/", "DELETE");
            remember(result.message);
            window.location.reload();
        });
    }));
}
