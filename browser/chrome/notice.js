document.documentElement.lang = chrome.i18n.getUILanguage();
document.querySelector("p").textContent = chrome.i18n.getMessage(location.hash.slice(1));
const closeButton = document.querySelector("button");
closeButton.textContent = chrome.i18n.getMessage("close");
closeButton.addEventListener("click", () => window.close());
