"""Small reusable widgets and the review/preview panel."""

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from . import art


def layout(parent, horizontal=False, padding=0, spacing=8):
    box = (QHBoxLayout if horizontal else QVBoxLayout)(parent)
    if isinstance(padding, int):
        padding = (padding,) * 4
    box.setContentsMargins(*padding)
    box.setSpacing(spacing)
    return box


def label(text, role="", wrap=False):
    lbl = QLabel(text)
    lbl.setTextFormat(Qt.TextFormat.PlainText)
    lbl.setProperty("role", role)
    lbl.setWordWrap(wrap)
    return lbl


def rule():
    line = QFrame()
    line.setObjectName("rule")
    line.setFixedHeight(1)
    return line


def button(name, title, callback, glyph="", text=True, role="", tip=""):
    b = QPushButton(title if text else "")
    b.setObjectName(name)
    b.setAccessibleName(title)
    b.setToolTip(tip or title)
    b.setProperty("role", role or ("" if text else "icon"))
    if glyph:
        b.setProperty("glyph", glyph)
        b.setIconSize(QSize(18, 18))
    b.clicked.connect(lambda: callback())
    return b


def tint(parent, dark):
    palette = art.colors(dark)
    for b in parent.findChildren(QPushButton):
        glyph = b.property("glyph")
        if glyph:
            color = (
                "#FFFFFF" if b.property("role") == "primary" and b.isEnabled() else palette["text"]
            )
            if b.property("role") == "text" or b.isChecked():
                color = palette["accent"]
            if not b.isEnabled():
                color = palette["muted"]
            b.setIcon(art.icon(glyph, color))


class ReviewPanel(QFrame):
    choose = Signal(int)
    decide = Signal(int, str)
    filter_changed = Signal(str, bool)
    remove = Signal(int)
    manual = Signal()
    confirm = Signal(bool)

    def __init__(self, translate):
        super().__init__()
        self.setObjectName("side")
        self.setFixedWidth(318)
        self.t = translate
        self.content = layout(self, padding=(0, 14, 0, 12), spacing=10)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.content.addWidget(self.scroll, 1)
        self.rows = {}
        self.open_text = None

    def clear_document(self):
        self.hide_value()
        old = self.scroll.takeWidget()
        if old is not None:
            old.hide()
            old.deleteLater()
        self.rows = {}
        self.open_text = None

    def _new(self):
        self.clear_document()
        host = QWidget()
        self.scroll.setWidget(host)
        box = layout(host, padding=(17, 6, 17, 5), spacing=10)
        return box

    def highlight(self, selected, focus=False):
        for key, row in self.rows.items():
            active = key == selected
            if row.property("selected") != active:
                row.setProperty("selected", active)
                row.style().unpolish(row)
                row.style().polish(row)
                row.update()
            if active and focus:
                self.scroll.ensureWidgetVisible(row, 0, 12)
        if self.open_text and self.open_text[0] != selected:
            self.hide_value()

    def hide_value(self):
        if self.open_text:
            self.open_text[1].clear()
            self.open_text[1].hide()
            self.open_text = None

    def _row(self, region, state, status):
        t = self.t
        key = region.key
        r = QFrame()
        r.setObjectName("row")
        column = layout(r, padding=(8, 7, 8, 7), spacing=2)
        top = QWidget()
        horizontal = layout(top, True, spacing=2)
        kind = {
            "manual": t("Area manuale", "Manual area"),
            "email": "Email",
            "ipv4": t("Indirizzo IPv4", "IPv4 address"),
        }[region.kind]
        name = f"{kind}  ·  {key}"
        select = button(f"select{key}", name, lambda: self.choose.emit(key), role="rowlabel")
        horizontal.addWidget(select, 1)
        column.addWidget(top)
        if region.kind == "manual":
            horizontal.addWidget(
                button(
                    f"delete{key}",
                    t("Rimuovi", "Remove") + " " + name,
                    lambda: self.remove.emit(key),
                    "trash",
                    False,
                )
            )
        else:
            info = label("", "muted", True)
            info.hide()

            def toggle():
                visible = not info.isHidden()
                self.choose.emit(key)
                info.setText("" if visible else region.text)
                info.setVisible(not visible)
                self.scroll.ensureWidgetVisible(r, 0, 12)
                self.open_text = None if visible else (key, info)

            horizontal.addWidget(
                button(
                    f"reveal{key}",
                    t("Mostra o nascondi valore", "Show or hide value") + " · " + name,
                    toggle,
                    "eye",
                    False,
                )
            )
            if region.kind not in state.disabled and status != "review":
                include = status == "exclude"
                action = "cover" if include else "exclude"
                description = t("Includi", "Include") if include else t("Escludi", "Exclude")
                horizontal.addWidget(
                    button(
                        f"toggle{key}",
                        description + " " + name,
                        lambda: self.decide.emit(key, action),
                        "plus" if include else "close",
                        False,
                    )
                )
            reason = {
                "version": t("Potrebbe essere una versione", "Could be a version number"),
                "ipv4": t("Quattro gruppi numerici", "Four numeric groups"),
                "email": t("Formato di un indirizzo email", "Email address pattern"),
                "previous": t("Da una scansione precedente", "From a previous scan"),
            }.get(region.reason, t("Controlla il testo", "Check the text"))
            column.addWidget(label(reason, "muted", True))
            column.addWidget(info)
            if status == "review":
                actions = QWidget()
                buttons = layout(actions, True, spacing=4)
                buttons.addWidget(
                    button(
                        f"accept{key}",
                        t("Copri", "Cover"),
                        lambda: self.decide.emit(key, "cover"),
                        role="primary",
                    )
                )
                buttons.addWidget(
                    button(
                        f"reject{key}",
                        t("Escludi", "Exclude"),
                        lambda: self.decide.emit(key, "exclude"),
                        role="outline",
                    )
                )
                for control in actions.findChildren(QPushButton):
                    control.setAccessibleName(control.text() + " " + name)
                column.addWidget(actions)
        self.rows[key] = r
        return r

    def explain_delay(self):
        message = self.scroll.widget().findChild(QLabel, "analysis")
        if message:
            message.setText(
                self.t(
                    "Al primo avvio, il Mac può impiegare alcuni secondi per preparare il riconoscimento. Puoi già disegnare o interrompere l’analisi.",
                    "On first use your Mac may take a little time to prepare text recognition. You can draw or stop the analysis now.",
                )
            )

    def review(self, state, status, selected, manual_approved, dark):
        t = self.t
        pos = self.scroll.verticalScrollBar().value()
        box = self._new()
        box.addWidget(label(t("Revisione", "Review"), "title"))
        message = {
            "busy": t(
                "Analisi locale in corso… Puoi già disegnare le aree.",
                "Analyzing locally… You can already draw areas.",
            ),
            "ok": t("Analisi completata sul Mac", "Local analysis complete"),
            "none": t("Testo letto, nessuna corrispondenza.", "Text detected, no matches."),
            "error": t(
                "Analisi non riuscita. Riprova o controlla a mano.",
                "Analysis failed. Retry or review manually.",
            ),
            "no_text": t("Nessun testo leggibile.", "No readable text."),
            "cancelled": t("Analisi interrotta.", "Analysis canceled."),
        }[status]
        banner = label(message, "info" if status in ("busy", "ok") else "warn", True)
        banner.setObjectName("analysis")
        box.addWidget(banner)
        if status not in ("busy", "ok"):
            if not manual_approved:
                box.addWidget(
                    button(
                        "manual",
                        t("Passa al controllo manuale", "Review manually"),
                        self.manual.emit,
                        role="outline",
                    )
                )
            else:
                box.addWidget(label(t("Controllo manuale attivo", "Manual review active"), "tag"))
        if any(r.kind != "manual" for r in state.regions):
            filters = QWidget()
            row = layout(filters, True, spacing=10)
            for k, title in (("email", "Email"), ("ipv4", "IPv4")):
                check = QCheckBox(title)
                check.setObjectName("category_" + k)
                check.setChecked(k not in state.disabled)
                check.setEnabled(status != "busy")
                check.clicked.connect(
                    lambda enabled, category=k: self.filter_changed.emit(category, enabled)
                )
                row.addWidget(check)
            row.addStretch()
            box.addWidget(filters)
        box.addWidget(rule())
        for s, heading in [
            ("review", t("Da verificare", "Needs review")),
            ("cover", t("Da coprire", "To cover")),
            ("exclude", t("Escluse", "Excluded")),
        ]:
            group = state.group(s)
            if not group:
                continue
            box.addWidget(label(f"{heading.upper()}   {len(group)}", "section"))
            for region in group:
                box.addWidget(self._row(region, state, s))
        if not state.regions:
            box.addWidget(
                label(
                    t(
                        "Seleziona Rettangolo e trascina sull’immagine per coprire un dato.",
                        "Choose Rectangle and drag over the image to cover a detail.",
                    ),
                    "muted",
                    True,
                )
            )
        box.addStretch()
        if state.group("review"):
            box.addWidget(
                label(
                    t(
                        "Decidi se coprire o escludere ogni dubbio prima dell’anteprima.",
                        "Resolve each uncertain match before previewing.",
                    ),
                    "warn",
                    True,
                )
            )
        else:
            box.addWidget(
                label(
                    t(
                        "Controlla anche le zone senza suggerimenti.",
                        "Also check areas without suggestions.",
                    ),
                    "muted",
                    True,
                )
            )
        self.scroll.widget().adjustSize()
        self.scroll.verticalScrollBar().setValue(pos)
        self.highlight(selected)
        tint(self, dark)

    def preview(self, state, image, dark):
        t = self.t
        box = self._new()
        box.addWidget(label(t("Anteprima", "Preview"), "title"))
        box.addWidget(label(t("PNG verificato in memoria", "PNG verified in memory"), "info", True))
        box.addWidget(label(t("Aree coperte", "Areas covered"), "muted"))
        box.addWidget(label(str(len(state.group("cover"))), "title"))
        box.addWidget(label(t("Aree escluse", "Areas excluded"), "muted"))
        box.addWidget(label(str(len(state.group("exclude"))), "heading"))
        box.addWidget(rule())
        box.addWidget(label(f"{image.width()} × {image.height()} px   ·   RGB", "heading"))
        box.addWidget(
            label(
                t(
                    "Risoluzione conservata. Nessun metadato originale.",
                    "Resolution preserved. No original metadata.",
                ),
                "muted",
                True,
            )
        )
        box.addStretch()
        if not state.group("cover"):
            box.addWidget(
                label(
                    t(
                        "Nessuna copertura. Tutto il contenuto visibile rimarrà nel file.",
                        "No covers. All visible content will remain in the file.",
                    ),
                    "warn",
                    True,
                )
            )
        box.addWidget(
            label(
                t(
                    "Controlla l’intera immagine prima di esportare. La verifica riguarda solo le aree scelte.",
                    "Check the entire image before saving. Verification only covers the selected areas.",
                ),
                "muted",
                True,
            )
        )
        check = QCheckBox(t("Ho controllato l’anteprima", "I checked the preview"))
        check.setObjectName("confirm")
        check.toggled.connect(self.confirm.emit)
        box.addWidget(check)
        self.scroll.widget().adjustSize()
        self.scroll.verticalScrollBar().setValue(0)
        tint(self, dark)
