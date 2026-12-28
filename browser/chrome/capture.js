const HOST = "io.github.0x0dc.maskgrove.chrome";
const REPLIES = new Set(["opened", "cancelled", "invalid", "busy", "unavailable", "too_large"]);
const PREFIX = "data:image/png;base64,";
const MAX_BASE64 = 64 * 1024 * 1024 - JSON.stringify({v: 1, png: ""}).length;

// Chrome supplies a data URL. Check its envelope and IHDR without decoding a
// second copy of the screenshot. The native host validates the complete PNG.
export function checkImage(data) {
  if (typeof data !== "string" || !data.startsWith(PREFIX)) return "invalid";
  const png = data.slice(PREFIX.length);
  if (png.length > MAX_BASE64) return "too_large";
  if (png.length < 60 || png.length % 4 !== 0 || /[^A-Za-z0-9+/=]/.test(png)) return "invalid";
  const pad = png.endsWith("==") ? 2 : png.endsWith("=") ? 1 : 0;
  if (png.indexOf("=") !== (pad ? png.length - pad : -1)) return "invalid";
  if (pad && btoa(atob(png.slice(-4))) !== png.slice(-4)) return "invalid";

  const header = atob(png.slice(0, 32));
  if (!header.startsWith("\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR")) return "invalid";
  const bytes = Uint8Array.from(header, char => char.charCodeAt(0));
  const view = new DataView(bytes.buffer);
  const width = view.getUint32(16);
  const height = view.getUint32(20);
  if (!width || !height) return "invalid";
  if (width > 32768 || height > 32768 || width * height > 25_000_000) return "too_large";
  return {v: 1, png};
}

function permitted(tab) {
  if (tab.incognito !== false || tab.active !== true) return false;
  if (![tab.id, tab.windowId].every(id => Number.isInteger(id) && id >= 0)) return false;
  try {
    const url = new URL(tab.url);
    const host = url.hostname.replace(/\.$/, "");
    return ["http:", "https:"].includes(url.protocol)
      && host !== "chromewebstore.google.com"
      && !(host === "chrome.google.com" && url.pathname.startsWith("/webstore"));
  } catch {
    return false;
  }
}

function deliver(runtime, message) {
  return runtime.sendNativeMessage(HOST, message).then(reply =>
    reply && Object.keys(reply).length === 1 && REPLIES.has(reply.status)
      ? reply.status : "unavailable"
  ).catch(() => "unavailable");
}

export async function capture(api, tab) {
  if (!permitted(tab)) return "restricted";
  if (tab.pendingUrl || tab.status !== "complete") return "changed";

  // captureVisibleTab targets a window, not a tab. Also remember transient
  // switches away and back, and same-URL reloads, between the two checks.
  const {tabs} = api;
  let changed = false;
  const watches = [
    [tabs.onActivated, info => { if (info.windowId === tab.windowId) changed = true; }],
    [tabs.onUpdated, (id, info) => {
      if (id === tab.id && ("url" in info || info.status === "loading")) changed = true;
    }],
    [tabs.onDetached, id => { if (id === tab.id) changed = true; }],
    [tabs.onRemoved, id => { if (id === tab.id) changed = true; }],
    [tabs.onReplaced, (_, id) => { if (id === tab.id) changed = true; }],
  ];
  async function stillActive() {
    const [active] = await tabs.query({active: true, windowId: tab.windowId});
    return !changed && active && active.id === tab.id && active.windowId === tab.windowId
      && active.url === tab.url && permitted(active) && !active.pendingUrl && active.status === "complete";
  }

  for (const [event, listener] of watches) event.addListener(listener);
  try {
    if (!await stillActive()) return "changed";
    const data = await tabs.captureVisibleTab(tab.windowId, {format: "png"});
    if (!await stillActive()) return "changed";
    const message = checkImage(data);
    if (typeof message === "string") return message;
    return deliver(api.runtime, message);
  } catch {
    return "captureFailed";
  } finally {
    for (const [event, listener] of watches) event.removeListener(listener);
  }
}
