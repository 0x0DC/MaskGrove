"""Desktop workflow. A preview is tied to one in-memory document revision."""

from pathlib import Path

from PySide6.QtCore import QLocale, QSettings, Qt, QTimer, Signal
from PySide6.QtGui import QImage, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFrame,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
    QWidget,
)
from shiboken6 import isValid

from . import art, chooser, imaging
from .canvas import Canvas
from .ocr import OcrRunner
from .samples import SAMPLE_FILES, sample_path
from .session import Session
from .widgets import ReviewPanel, button, label, layout, tint

ALIGN = Qt.AlignmentFlag.AlignCenter


def interface_language(settings=None):
    """Prefer a saved choice, then the first supported UI language of the Mac."""
    saved = settings.value("language") if settings is not None else None
    if saved in ("it", "en"):
        return saved
    preferred = QLocale.system().uiLanguages()
    # A Finder launch can expose only the C locale to Qt. Native QSettings
    # also sees the ordered AppleLanguages preference without changing it.
    if settings is not None and (not preferred or preferred == ["C"]):
        preferred = settings.value("AppleLanguages", [])
    if isinstance(preferred, str):
        preferred = [preferred]
    for tag in preferred or ():
        if not isinstance(tag, str):
            continue
        language = tag.lower().replace("_", "-").split("-", 1)[0]
        if language in ("it", "en"):
            return language
    return "en"


class Window(QMainWindow):
    analyzed = Signal(str)
    exported = Signal()

    def __init__(self, runner=None, persist=False):
        super().__init__()
        self.settings = QSettings("MaskGrove", "MaskGrove") if persist else None
        self.language = interface_language(self.settings)
        self.setWindowTitle("MaskGrove")
        self.setMinimumSize(1010, 600)
        available = self.screen().availableGeometry()
        self.resize(min(1260, available.width() - 40), min(800, available.height() - 40))
        self.setAcceptDrops(True)
        self.slow_start = QTimer(self, singleShot=True, interval=3500)
        self.slow_start.timeout.connect(self.explain_delay)
        self.job = 0
        self.runner = runner or OcrRunner(self)
        self.runner.finished.connect(self.finished)
        self.image = QImage()
        self.session = Session()
        self.status = "none"
        self.manual_approved = False
        self.selected = None
        self.proof = None
        self.confirmed = False
        self.preview_revision = None
        self.dark = False
        self.mode = "select"
        self._build()
        self._shortcuts()
        self.retranslate()
        app = QApplication.instance()
        app.styleHints().colorSchemeChanged.connect(self.theme)
        self.theme()

    def t(self, it, en):
        return it if self.language == "it" else en

    def _build(self):
        self.root = QWidget()
        self.root.setObjectName("root")
        self.setCentralWidget(self.root)
        outer = layout(self.root, spacing=0)
        top = QFrame()
        top.setObjectName("top")
        header = layout(top, True, (20, 12, 16, 12), 6)
        logo = label("")
        logo.setPixmap(art.render(art.LOGO, 35))
        header.addWidget(logo)
        header.addWidget(label("MaskGrove", "title"))
        header.addSpacing(10)
        self.input_tools = QWidget()
        tools = layout(self.input_tools, True, spacing=4)
        self.controls = {}

        def add(container, name, callback, glyph, text=True, role=""):
            btn = button(name, "", callback, glyph, text, role)
            self.controls[name] = btn
            container.addWidget(btn)
            return btn

        add(tools, "open", self.pick, "open", role="outline")
        add(tools, "samples", lambda: self.choose_sample("samples"), "sample")
        add(tools, "scan", self.analyze, "scan")
        add(tools, "undo", self.undo, "undo", False)
        add(tools, "redo", self.redo, "redo", False)
        header.addWidget(self.input_tools)
        header.addStretch()
        self.local = label("", "tag")
        header.addWidget(self.local)
        self.outputs = QWidget()
        output = layout(self.outputs, True, spacing=8)
        add(output, "preview", self.preview, "eye", role="outline")
        add(output, "export", self.save, "export", role="primary")
        header.addWidget(self.outputs)
        add(header, "help", self.help, "help", False)
        add(header, "language", self.switch_language, "globe", role="outline")
        outer.addWidget(top)
        self.stack = QStackedWidget()
        outer.addWidget(self.stack, 1)
        home = QFrame()
        home.setObjectName("splash")
        self.stack.addWidget(home)
        area = layout(home, padding=24)
        card = QFrame()
        card.setObjectName("drop")
        card.setFixedWidth(650)
        interior = layout(card, padding=(40, 25, 40, 31), spacing=10)
        art_label = label("")
        art_label.setPixmap(art.illustration())
        interior.addWidget(art_label, 0, ALIGN)
        self.hero = label("", "hero")
        self.intro = label("", "muted")
        self.intro.setAlignment(ALIGN)
        interior.addWidget(self.hero, 0, ALIGN)
        interior.addWidget(self.intro, 0, ALIGN)
        interior.addSpacing(10)
        choices = QWidget()
        buttons = layout(choices, True, spacing=12)
        add(buttons, "choose", self.pick, "open", role="primary").setMinimumHeight(43)
        add(buttons, "example", self.example, "sample", role="outline").setMinimumHeight(43)
        add(
            buttons, "all_samples", lambda: self.choose_sample("all_samples"), "", role="text"
        ).setMinimumHeight(43)
        interior.addWidget(choices, 0, ALIGN)
        interior.addSpacing(4)
        self.private = label("", "tag")
        interior.addWidget(self.private, 0, ALIGN)
        area.addWidget(card, 1, ALIGN)

        body = QWidget()
        self.stack.addWidget(body)
        work = layout(body, True, spacing=0)
        left = QWidget()
        center = layout(left, spacing=0)
        self.canvas = Canvas()
        self.canvas.drawn.connect(self.add)
        self.canvas.changed.connect(self.modify)
        self.canvas.chosen.connect(self.select)
        self.canvas.removed.connect(self.remove)
        self.canvas.zoomed.connect(self.zoom_text)
        self.canvas.canceled.connect(self.escape)
        center.addWidget(self.canvas, 1)
        strip = QFrame()
        strip.setObjectName("strip")
        bottom = layout(strip, True, (13, 10, 13, 10), 4)
        for key in ["select", "draw", "pan"]:
            add(
                bottom,
                key,
                lambda k=key: self.set_mode(k),
                {"select": "pointer"}.get(key, key),
                key == "draw",
            ).setCheckable(True)
        bottom.addStretch()
        self.dimensions = label("", "muted")
        bottom.addWidget(self.dimensions)
        bottom.addStretch()
        add(bottom, "minus", lambda: self.step_zoom(0.8), "minus", False)
        add(bottom, "percent", lambda: self.canvas.zoom(1), "")
        add(bottom, "plus", lambda: self.step_zoom(1.25), "plus", False)
        add(bottom, "fit", self.canvas.fit, "fit", False)
        center.addWidget(strip)
        work.addWidget(left, 1)
        self.panel = ReviewPanel(self.t)
        self.panel.choose.connect(lambda key: self.select(key, True))
        self.panel.decide.connect(self.decide)
        self.panel.filter_changed.connect(self.category)
        self.panel.remove.connect(self.remove)
        self.panel.manual.connect(self.manual)
        self.panel.confirm.connect(self.confirm)
        work.addWidget(self.panel)
        self.message = label("", "info")
        self.message.setObjectName("success")
        self.message.setAlignment(ALIGN)
        self.message.hide()
        outer.addWidget(self.message)
        self.msg_timer = QTimer(self, singleShot=True, interval=6500)
        self.msg_timer.timeout.connect(self.message.hide)

    def theme(self, *_):
        self.dark = QApplication.instance().styleHints().colorScheme() == Qt.ColorScheme.Dark
        self.canvas.dark = self.dark
        self.setStyleSheet(art.style(self.dark))
        tint(self.root, self.dark)
        self.canvas.update()

    def retranslate(self):
        t = self.t
        self.local.setText(t("Solo sul dispositivo", "On this Mac only"))
        self.hero.setText(t("Prepara uno screenshot", "Prepare a screenshot"))
        self.intro.setText(
            t(
                "Trascina qui un PNG o JPEG per trovare email e indirizzi IPv4.\nScegli cosa coprire e salva una nuova copia.",
                "Drop a PNG or JPEG here to find email and IPv4 addresses.\nChoose what to cover and save a new copy.",
            )
        )
        self.private.setText(
            t("Analisi offline   ·   Nessuna cronologia", "Offline analysis   ·   No history")
        )
        self.canvas.setAccessibleName(t("Immagine e aree di copertura", "Image and cover regions"))
        self.canvas.setAccessibleDescription(
            t(
                "N aggiunge un’area. Frecce per spostare, Alt e frecce per ridimensionare.",
                "Press N to add a region. Use the arrow keys to move it and Option + arrows to resize it.",
            )
        )
        prompts = {
            "open": t("Apri", "Open"),
            "choose": t("Apri immagine", "Open image"),
            "example": t("Prova un esempio", "Try a sample"),
            "all_samples": t("Tutti gli esempi", "All samples"),
            "samples": t("Esempi", "Samples"),
            "help": t("Guida e comandi", "Help and shortcuts"),
            "language": t("English", "Italiano"),
            "undo": t("Annulla", "Undo"),
            "redo": t("Ripristina", "Redo"),
            "export": t("Esporta PNG", "Export PNG"),
            "fit": t("Adatta", "Fit image"),
            "pan": t("Sposta vista", "Pan"),
            "draw": t("Rettangolo", "Rectangle"),
            "select": t("Seleziona", "Select"),
            "minus": t("Riduci", "Zoom out"),
            "plus": t("Ingrandisci", "Zoom in"),
        }
        for name, caption in prompts.items():
            tooltip = caption
            if name == "example":
                tooltip = t("Prova un esempio · Ticket chiaro", "Try a sample · Light ticket")
            self.caption(name, caption, tooltip)
        language = self.controls["language"]
        language.setToolTip(t("Passa all’inglese", "Switch to Italian"))
        language.setAccessibleDescription(language.toolTip())
        self.zoom_text(self.canvas.scale)
        self.refresh()

    def caption(self, name, caption, tip=None):
        b = self.controls[name]
        if b.property("role") != "icon":
            b.setText(caption)
        b.setToolTip(tip or caption)
        b.setAccessibleName(tip or caption)

    def switch_language(self):
        self.language = self.t("en", "it")
        if self.settings is not None:
            self.settings.setValue("language", self.language)
        self.message.hide()
        self.confirmed = False
        self.retranslate()

    def _shortcuts(self):
        def shortcut(sequence, callback):
            QShortcut(QKeySequence(sequence), self, activated=callback)

        for key, callback in [
            ("Ctrl+O", self.pick),
            ("Ctrl+Shift+O", self.choose_sample),
            ("Ctrl+Z", self.undo),
            ("Ctrl+Shift+Z", self.redo),
            ("Ctrl+S", self.save),
            ("Ctrl+0", self.canvas.fit),
            ("Ctrl+1", lambda: self.canvas.zoom(1)),
            ("Ctrl++", lambda: self.step_zoom(1.25)),
            ("Ctrl+=", lambda: self.step_zoom(1.25)),
            ("Ctrl+-", lambda: self.step_zoom(0.8)),
            ("R", lambda: self.set_mode("draw")),
            ("V", lambda: self.set_mode("select")),
            ("N", self.add_center),
            ("P", self.preview),
            ("Ctrl+Return", self.analyze),
            ("F1", self.help),
        ]:
            shortcut(key, callback)

    def help(self):
        self.notify(
            self.t("Comandi e privacy", "Controls and privacy"),
            self.t(
                "⌘ ⇧ O  Scegli un esempio\nR  Disegna un rettangolo     V  Seleziona\nN  Aggiungi un’area al centro\nFrecce  Sposta     Opzione + frecce  Ridimensiona\nMaiusc  Passi di 10 pixel     Canc  Elimina o escludi\nSpazio + trascinamento  Sposta vista\nFrecce in anteprima  Sposta vista\n⌘ 0  Adatta     ⌘ 1  Scala 100%     P  Anteprima\n\nPer vedere un esempio nella nuova lingua, riaprilo da Esempi.\n\nLa lista nasconde i valori, ma l’originale li mostra. L’analisi può perdere dati. Controlla tutta l’immagine. Le cartelle sincronizzate possono condividere le copie salvate.",
                "⌘ ⇧ O  Choose a sample\nR  Draw a rectangle     V  Select\nN  Add a centered area\nArrows  Move     Option + arrows  Resize\nShift  10-pixel steps     Delete  Remove or exclude\nSpace + drag  Pan\nArrows in preview  Pan\n⌘ 0  Fit     ⌘ 1  Actual size     P  Preview\n\nTo see a sample in the new language, reopen it from Samples.\n\nValues are hidden in the list but visible in the original. Detection can miss data. Review the entire image. Synced folders may share saved copies.",
            ),
        )

    def notify(self, title, message):
        QMessageBox.information(self, title, message)

    def ask(self, question, action, still_valid=None):
        box = QMessageBox(QMessageBox.Icon.Question, "MaskGrove", question, parent=self)
        yes = box.addButton(action, QMessageBox.ButtonRole.AcceptRole)
        no = box.addButton(self.t("Annulla", "Cancel"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(no)
        box.setEscapeButton(no)
        if still_valid:
            watch = QTimer(interval=250)
            watch.timeout.connect(lambda: None if still_valid() else box.reject())
            watch.start()
        try:
            box.exec()
            return box.clickedButton() is yes
        finally:
            if still_valid:
                watch.stop()
            box.deleteLater()

    def error(self, code):
        t = self.t
        messages = {
            "read": t("Impossibile leggere il file.", "Could not read the file."),
            "format": t("Apri una singola immagine PNG o JPEG.", "Open a single PNG or JPEG."),
            "animated": t(
                "Le immagini animate non sono supportate.", "Animated images are not supported."
            ),
            "invalid": t(
                "L’immagine è danneggiata o non valida.", "The image is damaged or invalid."
            ),
            "too_large": t(
                "Immagine troppo grande. Limiti di 64 MiB e 25 megapixel.",
                "Image too large. Limits are 64 MiB and 25 megapixels.",
            ),
            "verification": t(
                "Verifica del PNG non riuscita. Esportazione bloccata.",
                "PNG verification failed. Export blocked.",
            ),
            "extension": t("Scegli un nome con estensione .png.", "Choose a name ending in .png."),
            "exists": t(
                "Il file esiste già. Scegli un nuovo nome.",
                "File already exists. Choose a new name.",
            ),
            "write": t(
                "Scrittura o verifica non riuscita. Controlla lo spazio disponibile.",
                "Write or verification failed. Check free space.",
            ),
            "residue": t(
                "Verifica non riuscita. Potrebbe restare una copia incompleta. Non condividerla.",
                "Verification failed. A partial copy may remain. Do not share it.",
            ),
        }
        self.notify("MaskGrove", messages.get(code, messages["verification"]))

    def can_discard(self, still_valid=None):
        return not self.session.dirty or self.ask(
            self.t(
                "Abbandonare le modifiche non esportate?",
                "Discard the changes that have not been exported?",
            ),
            self.t("Abbandona", "Discard"),
            still_valid,
        )

    def pick(self):
        path = chooser.choose(self)
        if path is not None:
            self.open_path(path)

    def example(self, name=SAMPLE_FILES[0]):
        return self.open_path(sample_path(name, self.language))

    def choose_sample(self, opener=None):
        # A macOS accessibility press can activate a button without focusing it.
        previous = self.controls[opener] if opener else self.focusWidget()
        name = chooser.choose_sample(self)
        if name is not None and self.example(name):
            return
        # A scan can finish and rebuild the review panel while the dialog is open.
        if (
            previous is not None
            and isValid(previous)
            and previous.isVisible()
            and previous.isEnabled()
        ):
            previous.setFocus()
        else:
            self.controls["all_samples" if self.image.isNull() else "samples"].setFocus()

    def dragEnterEvent(self, event):
        urls = event.mimeData().urls()
        if len(urls) == 1 and urls[0].isLocalFile() and not urls[0].host():
            event.acceptProposedAction()

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        if len(urls) == 1 and urls[0].isLocalFile() and not urls[0].host():
            event.acceptProposedAction()
            self.open_path(Path(urls[0].toLocalFile()))

    def open_path(self, path):
        try:
            img = imaging.load_image(path)
        except imaging.ImageError as err:
            self.error(err.code)
            return False
        if not self.can_discard():
            return False
        self.install_image(img)
        return True

    def install_image(self, img):
        """Replace the document after validation and discard approval."""
        self.job += 1
        self.runner.cancel()
        self.message.hide()
        self.proof = None
        self.confirmed = False
        self.image = img
        self.session = Session()
        self.selected = None
        self.mode = "select"
        self.stack.setCurrentIndex(1)
        self.canvas.set_image(img, reset=True)
        self.dimensions.setText(f"{img.width()} × {img.height()} px")
        self.status = "none"
        self.preview_revision = None
        self.analyze()
        self.canvas.setFocus()

    def analyze(self):
        if self.image.isNull() or self.proof:
            return
        if self.status == "busy":
            self.runner.cancel()
            return
        self.job += 1
        self.manual_approved = False
        self.status = "busy"
        self.refresh()
        self.slow_start.start()
        self.runner.start(self.image, self.job)

    def explain_delay(self):
        if self.status == "busy":
            self.panel.explain_delay()

    def finished(self, job, status, hits):
        if self.job != job or self.status != "busy":
            return
        self.slow_start.stop()
        if status == "ok":
            self.session.merge(hits)
            if not hits:
                status = "none"
        self.status = status
        self.refresh()
        self.analyzed.emit(status)

    def manual(self):
        if self.status not in ("busy", "ok"):
            self.manual_approved = True
            self.refresh()

    def set_mode(self, mode):
        if self.image.isNull() or self.proof:
            return
        self.mode = mode
        self.canvas.set_mode(mode)
        self.canvas.setFocus()
        self.buttons()

    def zoom_text(self, value):
        self.caption("percent", f"{value:.0%}", self.t("Ripristina 100%", "Reset to 100%"))

    def step_zoom(self, factor):
        self.canvas.zoom(self.canvas.scale * factor)

    def escape(self):
        if self.proof:
            self.preview()
        else:
            self.set_mode("select")
            self.select(None)

    def select(self, key, reveal=False):
        if self.proof:
            return
        self.selected = key
        self.canvas.sync(self.session.state, key)
        self.panel.highlight(key, not reveal)
        if reveal and (region := self.session.state.get(key)):
            self.canvas.reveal(region.rect)
            self.canvas.setFocus()

    def add_center(self):
        if self.image.isNull() or self.proof:
            return
        width, height = self.canvas.size_px()
        point = self.canvas.source(self.canvas.center())
        w, h = (
            min(width, max(1, round(138 / self.canvas.scale))),
            min(height, max(1, round(32 / self.canvas.scale))),
        )
        x = max(0, min(width - w, round(point.x() - w / 2)))
        y = max(0, min(height - h, round(point.y() - h / 2)))
        self.add((x, y, w, h))
        self.canvas.reveal((x, y, w, h))

    def add(self, rect):
        if self.proof:
            return
        self.selected = self.session.add(rect)
        self.mode = "select"
        self.canvas.setFocus()
        self.refresh()

    def modify(self, key, rect):
        if self.proof:
            return
        self.session.edit(key, rect=rect)
        self.refresh()

    def decide(self, key, status):
        if self.proof:
            return
        self.selected = key
        self.session.edit(key, decision=status)
        self.refresh()
        self.canvas.setFocus()

    def remove(self, key):
        if self.proof:
            return
        self.session.remove(key)
        self.selected = None
        self.refresh()
        self.canvas.setFocus()

    def category(self, kind, enabled):
        if self.proof or self.status == "busy":
            return
        session, revision = self.session, self.session.revision
        affected = [r for r in session.state.regions if r.kind == kind and r.decision != "exclude"]
        count = len(affected)
        question = self.t(
            "Escludere 1 area della categoria?"
            if count == 1
            else f"Escludere {count} aree della categoria?",
            "Exclude 1 region in this category?"
            if count == 1
            else f"Exclude {count} regions in this category?",
        )
        if any(r.decision == "review" for r in affected):
            question += self.t(
                "\nAlmeno un’area è ancora da verificare.",
                "\nAt least one region still needs review.",
            )
        if enabled or not count or self.ask(question, self.t("Escludi", "Exclude")):
            if session is not self.session or revision != session.revision:
                return
            self.session.enable(kind, enabled)
        self.refresh()
        control = self.panel.scroll.widget().findChild(QCheckBox, "category_" + kind)
        if control:
            control.setFocus()

    def undo(self):
        if self.proof or not self.session.can_undo:
            return
        self.session.undo()
        self.refresh()

    def redo(self):
        if self.proof or not self.session.can_redo:
            return
        self.session.redo()
        self.refresh()

    def may_preview(self):
        return (
            not self.image.isNull()
            and self.status != "busy"
            and (self.status == "ok" or self.manual_approved)
            and not self.session.state.group("review")
        )

    def preview(self):
        if self.proof:
            self.proof = None
            self.confirmed = False
            self.preview_revision = None
            self.canvas.set_image(self.image)
        elif self.may_preview():
            try:
                self.proof = imaging.prepare_export(
                    self.image, [r.rect for r in self.session.state.group("cover")]
                )
            except imaging.ImageError as err:
                self.error(err.code)
                return
            self.preview_revision = self.session.revision
            self.confirmed = False
            self.canvas.set_image(self.proof.image, preview=True)
        else:
            return
        self.refresh()
        self.canvas.setFocus()

    def confirm(self, value):
        self.confirmed = value
        self.buttons()

    def may_export(self):
        return (
            self.proof is not None
            and self.confirmed
            and self.may_preview()
            and self.preview_revision == self.session.revision
        )

    def save(self):
        if not self.may_export():
            return
        snapshot = self.proof
        path = chooser.choose(self, save=True)
        if path is not None and snapshot is self.proof:
            self.save_to(path)

    def save_to(self, path):
        if not self.may_export():
            return False
        self.message.hide()
        if not path.suffix:
            path = path.with_suffix(".png")
        try:
            imaging.save_new(path, self.proof)
        except imaging.ImageError as err:
            self.error(err.code)
            return False
        self.session.saved = self.session.state
        n = len(self.session.state.group("cover"))
        self.message.setText(
            self.t(
                f"Copia salvata e verificata   ·   Aree coperte: {n}",
                f"Copy saved and verified   ·   Covered areas: {n}",
            )
        )
        self.message.show()
        self.msg_timer.start()
        self.exported.emit()
        return True

    def buttons(self):
        t = self.t
        proof = self.proof is not None
        b = self.controls
        self.caption(
            "scan", t("Interrompi", "Stop") if self.status == "busy" else t("Analizza", "Analyze")
        )
        b["scan"].setProperty("glyph", "stop" if self.status == "busy" else "scan")
        b["scan"].setEnabled(not proof)
        b["undo"].setEnabled(not proof and self.session.can_undo)
        b["redo"].setEnabled(not proof and self.session.can_redo)
        self.caption("preview", t("Modifica", "Edit") if proof else t("Anteprima", "Preview"))
        b["preview"].setProperty("glyph", "back" if proof else "eye")
        b["preview"].setEnabled(proof or self.may_preview())
        b["export"].setEnabled(self.may_export())
        if not self.may_export():
            b["export"].setToolTip(t("Conferma prima l’anteprima", "Confirm the preview first"))
        else:
            b["export"].setToolTip(b["export"].text())
        for key in ["select", "draw", "pan"]:
            b[key].setVisible(not proof or key == "pan")
            b[key].setChecked(key == ("pan" if proof else self.mode))
        b["pan"].setEnabled(not proof)
        for group in [self.root.findChild(QFrame, "top"), self.root.findChild(QFrame, "strip")]:
            tint(group, self.dark)

    def refresh(self):
        self.message.hide()
        loaded = not self.image.isNull()
        self.outputs.setVisible(loaded)
        self.input_tools.setVisible(loaded)
        self.local.setVisible(not loaded)
        self.buttons()
        if not loaded:
            return
        state = self.session.state
        if not state.get(self.selected):
            self.selected = None
        self.canvas.sync(state, self.selected)
        self.canvas.set_mode("pan" if self.proof else self.mode)
        if self.proof:
            self.panel.preview(state, self.proof.image, self.dark)
        else:
            self.panel.review(state, self.status, self.selected, self.manual_approved, self.dark)

    def closeEvent(self, event):
        if not self.can_discard():
            event.ignore()
            return
        self.job += 1
        self.runner.cancel()
        self.slow_start.stop()
        self.image = QImage()
        self.session = Session()
        self.proof = self.preview_revision = self.selected = None
        self.confirmed = self.manual_approved = False
        self.status = "none"
        self.canvas.set_image(self.image, reset=True)
        self.canvas.sync(self.session.state, None)
        self.panel.clear_document()
        self.stack.setCurrentIndex(0)
        self.refresh()
        super().closeEvent(event)
