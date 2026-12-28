# MaskGrove · Chrome per Mac

**Prototipo locale · Mac Apple Silicon · Italiano / English**

Usa dati di fantasia per la prova. Tieni insieme l’app, la cartella `Chrome` e gli script. La firma è locale. Il pacchetto è destinato allo sviluppo.

## Prova in un profilo separato

1. Apri **Prova.command**. Si avvia una finestra di Google Chrome con un profilo dedicato e la sincronizzazione disattivata. Puoi usarlo senza accedere a un account.
2. Nella stessa finestra apri `chrome://extensions`. Se vedi già **MaskGrove** attiva, salta questo passaggio. Altrimenti abilita **Modalità sviluppatore**, scegli **Carica estensione non pacchettizzata** e seleziona la cartella **Chrome** accanto a MaskGrove.app.
3. Apri una pagina HTTP o HTTPS, per esempio [l’esercizio su Orbita DC](https://orbitadc.it/diario/maskgrove/). Porta il ticket in vista. Dal menu **Estensioni** scegli **MaskGrove**, oppure premi **⌘⇧Y**. Puoi fissare il pulsante sulla barra. Se la scorciatoia è occupata, controlla `chrome://extensions/shortcuts`.
4. Nella finestra **MaskGrove · Chrome** verifica le aree proposte e aggiungi a mano quelle mancanti. Per il ticket di esempio copri anche il codice cliente e lascia leggibile la versione. Controlla l’anteprima, confermala ed esporta una nuova copia. Nessun allegato parte automaticamente.

Se l’editor ha modifiche in sospeso, **Annulla** conserva il lavoro e scarta la nuova cattura. **Abbandona** sostituisce il documento. Se il collegamento si interrompe durante la domanda, il lavoro rimane aperto. Il programma di collegamento attende la risposta per circa 90 secondi.

**Rimozione della prova.** Nella finestra dedicata rimuovi MaskGrove da `chrome://extensions`, poi esegui **Rimuovi-prova.command** prima di spostare il pacchetto. Il profilo rimane in `~/Library/Application Support/MaskGrove/ChromePrototype`. Gli script conservano i dati di navigazione. **Prova.command** riattiva il collegamento ogni volta che lo avvii.

### Uso facoltativo nel Chrome abituale

**Install.command** registra il collegamento nel Chrome abituale dell’utente Mac. Carica quindi l’estensione nella finestra abituale come indicato al punto 2. Per scollegarla rimuovi l’estensione ed esegui **Uninstall.command** prima di spostare la cartella. Questo passaggio è facoltativo e separato dalla prova.

### Cosa viene acquisito

Un clic acquisisce la parte visibile di una singola scheda web. Tutto ciò che compare nella pagina può entrare nel PNG. Sono esclusi navigazione in incognito, file locali, pagine interne, Chrome Web Store e cattura a scorrimento. Se cambia la scheda durante la cattura, riprova dopo il caricamento.

L’estensione controlla temporaneamente l’indirizzo della scheda e passa all’app soltanto il PNG. L’app restituisce un esito. MaskGrove non legge il codice HTML, non usa gli appunti, non apre un server HTTP e non salva la cattura originale. Chrome e macOS gestiscono autonomamente cronologia, cache e memoria virtuale. L’OCR può commettere errori. Controlla tutte le aree prima di condividere una copia.

## English · Try the prototype

1. Keep the app, Chrome folder and scripts together. Open **Prova.command** to start a separate Google Chrome profile with sync disabled. No sign-in is necessary.
2. Open `chrome://extensions` in that window. If MaskGrove is missing, enable **Developer mode**, choose **Load unpacked** and select the **Chrome** folder beside the app.
3. Open an HTTP or HTTPS page with fictional data. Choose **MaskGrove** in Extensions or press **⌘⇧Y**. Check `chrome://extensions/shortcuts` for conflicts. The editor receives the visible area once. Incognito, local files, internal pages and the Chrome Web Store are excluded.
4. Review the suggestions, draw any missing covers, then check the preview and export a new PNG. **Cancel** retains pending work. **Discard** replaces it. Losing the connection during confirmation retains the previous document. The host waits about 90 seconds.
5. Before moving the kit, remove the extension in the trial window and run **Rimuovi-prova.command**. It preserves browsing data in `~/Library/Application Support/MaskGrove/ChromePrototype`. **Prova.command** reconnects the app when launched again.

For optional use in your normal Chrome profile, run **Install.command** and repeat step 2 there. Remove the extension and run **Uninstall.command** before moving that copy. Neither installer enables Chrome's Developer mode by itself.

## Developer notes

The unpacked extension uses only `activeTab` and `nativeMessaging`. Its development ID is `dgnmjoeplpggokenmkieohkcdmkkdbpb`. The ID and local ad hoc signatures are development controls. They cannot protect against someone able to replace installed software or modify your profile.

Chrome launches the bundled Swift host for each request. The [native message](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging) contains a version and Base64 PNG, with a 64 MiB total limit including JSON. A private UNIX socket transfers a four-byte big-endian size followed by raw PNG bytes. Both peers check the other executable path. The app validates the PNG, including CRCs and the 25 million pixel and 32,768 pixel edge limits. The return message contains only a status. No page HTML, URL, title or OCR text is sent as a separate field. The system and browser may maintain their own caches.

The scripts take an optional absolute Chrome user data root, one level above Default. Pair `./Install.command --user-data-dir "/absolute/test root"` with `./Uninstall.command --user-data-dir "/absolute/test root"`. Re-register after moving the kit. Unknown host manifests are left untouched.
