import {capture} from "./capture.js";

const {action, i18n} = chrome;
let pending = false;
const resetTimers = new Map();

async function indicate(tabId, status) {
  const title = i18n.getMessage(status || "actionTitle");
  const text = {pending: "…", opened: "✓", cancelled: "–", "": ""}[status] ?? "!";
  const color = text === "!" ? "#932E1B" : "#07635E";
  await Promise.allSettled([
    action.setBadgeBackgroundColor({tabId, color}),
    action.setBadgeText({tabId, text}),
    action.setTitle({tabId, title}),
  ]);
}

async function explain(tab, status) {
  if (!action.openPopup || ["opened", "cancelled", "changed"].includes(status)) return;
  const tabId = tab.id;
  // Install a popup only while displaying an error. Future clicks must always
  // trigger the action directly, including when Chrome declines the popup.
  try {
    await action.setPopup({tabId, popup: "notice.html#" + status});
    await action.openPopup({windowId: tab.windowId});
  } catch {
    // The title and badge also work if the window lost focus.
  } finally {
    await action.setPopup({tabId, popup: ""}).catch(() => {});
  }
}

action.onClicked.addListener(async tab => {
  const {id} = tab;
  if (pending || !Number.isInteger(id) || id < 0) return;
  pending = true;
  clearTimeout(resetTimers.get(id));
  try {
    void indicate(tab.id, "pending");
    const status = await capture(chrome, tab);
    await indicate(tab.id, status);
    await explain(tab, status);
  } finally {
    pending = false;
    resetTimers.set(id, setTimeout(() => {
      resetTimers.delete(id);
      void indicate(id, "");
    }, 5000));
  }
});
