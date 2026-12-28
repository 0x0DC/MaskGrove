import test from "node:test";
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {capture, checkImage} from "../chrome/capture.js";

const read = file => readFileSync(new URL("../chrome/" + file, import.meta.url));
const png = read("icons/16.png").toString("base64");
const prefix = "data:image/png;base64,";
const tab = {
  id: 8, windowId: 2, active: true, incognito: false, status: "complete",
  url: "https://example.test/private?key=123", title: "Test ticket",
};

function event() {
  const handlers = new Set();
  return {
    addListener: fn => handlers.add(fn),
    removeListener: fn => handlers.delete(fn),
    fire: (...args) => handlers.forEach(fn => fn(...args)),
    handlers,
  };
}

function browser(t) {
  const tabs = {
    onUpdated: event(), onActivated: event(), onRemoved: event(),
    onDetached: event(), onReplaced: event(),
    query: t.mock.fn(async () => [tab]),
    captureVisibleTab: t.mock.fn(async () => prefix + png),
  };
  t.after(() => {
    for (const key of Object.keys(tabs).filter(key => key.startsWith("on"))) {
      assert.equal(tabs[key].handlers.size, 0, key + " leaked");
    }
  });
  const runtime = {sendNativeMessage: t.mock.fn(async () => ({status: "opened"}))};
  return {tabs, runtime};
}

test("fixed extension identity, minimal permissions and both locales", () => {
  const m = JSON.parse(read("manifest.json"));
  const id = createHash("sha256").update(Buffer.from(m.key, "base64")).digest("hex")
    .slice(0, 32).replace(/./g, c => "abcdefghijklmnop"[parseInt(c, 16)]);
  assert.equal(id, "dgnmjoeplpggokenmkieohkcdmkkdbpb");
  assert.equal(m.manifest_version, 3);
  assert.deepEqual(m.permissions, ["activeTab", "nativeMessaging"]);
  assert.equal(m.incognito, "not_allowed");
  assert.equal(m.action.default_popup, undefined);
  for (const key of ["host_permissions", "content_scripts", "optional_permissions", "externally_connectable"]) {
    assert.equal(m[key], undefined);
  }
  for (const [size, file] of Object.entries(m.icons)) {
    assert.equal(read(file).readUInt32BE(16), Number(size));
    assert.equal(read(file).readUInt32BE(20), Number(size));
  }
  const en = JSON.parse(read("_locales/en/messages.json"));
  const it = JSON.parse(read("_locales/it/messages.json"));
  assert.deepEqual(Object.keys(en).sort(), Object.keys(it).sort());
  assert.equal(it.actionTitle.message, "Apri in MaskGrove");
  for (const lang of [en, it]) assert.ok(lang.description.message.length <= 132);
});

test("capture the clicked window once and deliver only the raw PNG and version", async t => {
  const api = browser(t);
  assert.equal(await capture(api, tab), "opened");
  assert.equal(api.tabs.query.mock.callCount(), 2);
  assert.deepEqual(api.tabs.captureVisibleTab.mock.calls.map(c => c.arguments), [[2, {format: "png"}]]);
  assert.deepEqual(api.runtime.sendNativeMessage.mock.calls.map(c => c.arguments), [
    ["io.github.0x0dc.maskgrove.chrome", {v: 1, png}],
  ]);
});

test("restricted targets and pending navigations never start a capture", async t => {
  const api = browser(t);
  for (const changes of [
    {url: "chrome://settings/"}, {url: "file:///test"}, {url: "chrome-extension://id/a"},
    {url: "https://chromewebstore.google.com/detail"}, {url: "https://chrome.google.com/webstore/"},
    {url: undefined}, {active: false}, {windowId: -1}, {incognito: true},
    {status: "loading"}, {pendingUrl: "https://other.example/"},
  ]) {
    assert.ok(["restricted", "changed"].includes(await capture(api, {...tab, ...changes})));
  }
  api.tabs.query.mock.mockImplementation(async () => []);
  assert.equal(await capture(api, tab), "changed");
  assert.equal(api.tabs.captureVisibleTab.mock.callCount(), 0);
  assert.equal(api.runtime.sendNativeMessage.mock.callCount(), 0);
});

test("discard captures on navigation or transient tab switches", async t => {
  const api = browser(t);
  const {tabs} = api;
  for (const change of [
    () => tabs.onActivated.fire({windowId: 2, tabId: 9}),
    () => tabs.onUpdated.fire(8, {status: "loading"}),
    () => tabs.onUpdated.fire(8, {url: tab.url + "#more"}),
    () => tabs.onDetached.fire(8),
    () => tabs.onRemoved.fire(8),
    () => tabs.onReplaced.fire(9, 8),
    () => tabs.query.mock.mockImplementationOnce(async () => [{...tab, id: 9}]),
    () => tabs.query.mock.mockImplementationOnce(async () => [{...tab, url: "https://other.example/"}]),
  ]) {
    tabs.captureVisibleTab.mock.mockImplementationOnce(async () => {
      change();
      return prefix + png;
    });
    assert.equal(await capture(api, tab), "changed");
  }
  assert.equal(api.runtime.sendNativeMessage.mock.callCount(), 0);
});

test("reject non-canonical Base64, wrong MIME, invalid headers, size and pixel overruns", () => {
  for (const data of [
    null, png, prefix.replace("png", "jpeg") + png, prefix + "a".repeat(80),
    prefix + png.slice(0, -1), prefix + png + "A===", prefix + png + "AB==",
    prefix + png + "\nAAA", prefix + png + "AAAA",
  ]) assert.equal(checkImage(data), "invalid");
  const sized = (w, h) => {
    const bytes = Buffer.from(png, "base64");
    bytes.writeUInt32BE(w, 16);
    bytes.writeUInt32BE(h, 20);
    return checkImage(prefix + bytes.toString("base64"));
  };
  assert.equal(sized(0, 1), "invalid");
  assert.equal(sized(32769, 1), "too_large");
  assert.equal(sized(1, 32769), "too_large");
  assert.equal(sized(5000, 5000).v, 1);
  assert.equal(sized(5000, 5001), "too_large");
  assert.equal(checkImage(prefix + "A".repeat(64 * 1024 * 1024 - 12)), "too_large");
});

test("report only fixed status codes, including when a native host fails", async t => {
  const api = browser(t);
  const send = api.runtime.sendNativeMessage.mock;
  for (const status of ["opened", "cancelled", "invalid", "busy", "unavailable", "too_large"]) {
    send.mockImplementationOnce(async () => ({status}));
    assert.equal(await capture(api, tab), status);
  }
  for (const reply of [undefined, {}, {status: "error"}, {status: "opened", text: "private"}]) {
    send.mockImplementationOnce(async () => reply);
    assert.equal(await capture(api, tab), "unavailable");
  }
  send.mockImplementationOnce(async () => { throw new Error("private"); });
  assert.equal(await capture(api, tab), "unavailable");
  api.tabs.captureVisibleTab.mock.mockImplementationOnce(async () => { throw new Error("private"); });
  assert.equal(await capture(api, tab), "captureFailed");
});

test("ignore overlapping clicks and restore one-click capture after a failed popup", async t => {
  const api = browser(t);
  const action = {
    onClicked: event(),
    setTitle: t.mock.fn(async () => {}),
    setBadgeBackgroundColor: async () => {},
    setBadgeText: t.mock.fn(async () => {}),
    setPopup: t.mock.fn(async () => {}),
    openPopup: t.mock.fn(async () => { throw new Error("window lost focus"); }),
  };
  globalThis.chrome = {...api, action, i18n: {getMessage: id => id}};
  t.after(() => { delete globalThis.chrome; });
  const timers = [];
  t.mock.method(globalThis, "setTimeout", fn => timers.push(fn));
  t.mock.method(globalThis, "clearTimeout", id => { if (id) timers[id - 1] = null; });
  await import("../chrome/worker.js");
  const [click] = action.onClicked.handlers;
  api.runtime.sendNativeMessage.mock.mockImplementationOnce(async () => { throw new Error("private"); });
  await Promise.all([click(tab), click(tab)]);
  assert.equal(api.runtime.sendNativeMessage.mock.callCount(), 1);
  assert.deepEqual(action.setPopup.mock.calls.map(c => c.arguments[0].popup), [
    "notice.html#unavailable", "",
  ]);
  assert.equal(action.setTitle.mock.calls.at(-1).arguments[0].title, "unavailable");
  assert.equal(action.setBadgeText.mock.calls.at(-1).arguments[0].text, "!");
  await click(tab);
  assert.equal(api.runtime.sendNativeMessage.mock.callCount(), 2);
  assert.equal(action.openPopup.mock.callCount(), 1);
  assert.equal(action.setBadgeText.mock.calls.at(-1).arguments[0].text, "✓");
  timers.forEach(fn => fn?.());
  assert.equal(action.setBadgeText.mock.calls.at(-1).arguments[0].text, "");
});
