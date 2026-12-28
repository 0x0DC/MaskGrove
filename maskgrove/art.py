"""Small, self-contained vector assets. No font or network dependencies."""

from string import Template

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

LOGO = """<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
<defs><linearGradient id="a" x2="0.9" y2="1"><stop stop-color="#148D8D"/><stop offset="1" stop-color="#073345"/></linearGradient></defs>
<rect width="128" height="128" rx="31" fill="url(#a)"/>
<path d="M66 21L31 75h70z" fill="#aaeed3"/>
<path d="M44 39L18 79h52z" fill="#fff"/><path d="M91 46L69 79h44z" fill="#59cebb"/>
<rect x="17" y="71" width="95" height="20" rx="6" fill="#082c39"/>
<path d="M32 100h64" stroke="#a9ead2" stroke-width="6" stroke-linecap="round"/>
</svg>"""
ICONS = {
    "open": "M3 19V5h7l3 3h8v3 M3 19l3-8h16l-3 8H3",
    "draw": "M4 9V4h5 M15 4h5v5 M20 15v5h-5 M9 20H4v-5 M4 12h.2 M20 12h.2 M12 4h.2 M12 20h.2",
    "pointer": "M5 3l14 10-6 1-3 6Z",
    "pan": "M12 3v18 M3 12h18 M9 6l3-3 3 3 M9 18l3 3 3-3 M6 9l-3 3 3 3 M18 9l3 3-3 3",
    "fit": "M3 8V4h5 M16 4h5v4 M21 16v4h-5 M8 20H3v-4 M7 9h10v6H7Z",
    "export": "M12 3v12 M7 10l5 5 5-5 M4 15v5h16v-5",
    "undo": "M8 5L3 10l5 5 M4 10h10q6 0 6 6v3",
    "redo": "M16 5l5 5-5 5 M20 10H10q-6 0-6 6v3",
    "eye": "M2 12Q12 -3 22 12Q12 27 2 12Z M15 12a3 3 0 1 1-6 0a3 3 0 1 1 6 0",
    "hide": "M3 3l18 18 M4 8l-2 4q6 8 13 6 M8 6q8-2 14 6l-2 4",
    "scan": "M3 9V5h5 M16 5h5v4 M21 15v4h-5 M8 19H3v-4 M3 12h18",
    "stop": "M6 6h12v12H6z",
    "lock": "M5 10h14v11H5z M8 10V7a4 4 0 0 1 8 0v3 M12 14v3",
    "checked": "M4 13l5 5L20 6",
    "close": "M6 6l12 12M6 18L18 6",
    "plus": "M5 12h14 M12 5v14",
    "minus": "M5 12h14",
    "back": "M10 5l-7 7 7 7M4 12h17",
    "sample": "M3 5h18v14H3z M3 16l5-5 5 5 3-3 5 5 M15 9h.3",
    "sun": "M17 12a5 5 0 1 1-10 0a5 5 0 1 1 10 0 M12 2v2 M12 20v2 M2 12h2 M20 12h2 M5 5l1.5 1.5 M17.5 17.5L19 19 M5 19l1.5-1.5 M17.5 6.5L19 5",
    "moon": "M21 14A9 9 0 0 1 10 3a9 9 0 1 0 11 11Z",
    "compare": "M3 4h18v6H3z M3 14h18v6H3z M7 7h3 M7 17h3 M14 7h3 M14 17h3",
    "trash": "M3 6h18 M9 6V3h6v3 M6 6l1 15h10l1-15 M10 10v7 M14 10v7",
    "help": "M22 12A10 10 0 1 0 2 12a10 10 0 1 0 20 0 M9 9a3 3 0 1 1 4 3l-1 1v1 M12 17v.3",
    "globe": "M22 12A10 10 0 1 0 2 12a10 10 0 1 0 20 0 M2 12h20 M12 2q-9 10 0 20q9-10 0-20",
    "shield": "M12 2l8 3v6q0 7-8 11Q4 18 4 11V5z M8 12l3 3 5-6",
}


def render(svg, w, h=None, ratio=2):
    h = h or w
    pix = QPixmap(w * ratio, h * ratio)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    QSvgRenderer(QByteArray(svg.encode())).render(painter, QRectF(0, 0, w * ratio, h * ratio))
    painter.end()
    pix.setDevicePixelRatio(ratio)
    return pix


def icon(key, color):
    paths = ICONS[key]
    return QIcon(
        render(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{paths}" fill="none" stroke="{color}" stroke-width="1.85" stroke-linejoin="round" stroke-linecap="round"/></svg>',
            20,
        )
    )


def illustration():
    return render(
        """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 158">
<circle cx="120" cy="79" r="76" fill="#159e92" fill-opacity="0.08"/>
<path d="M27 67h12m-6-6v12M198 31h9m-4.5-4v8" stroke="#269f9a" stroke-width="2.6" stroke-linecap="round"/>
<circle cx="49" cy="133" r="3" fill="#4aafa7"/>
<g transform="rotate(-10,110,85)"><rect x="42" y="32" width="141" height="96" rx="11" fill="#92d7ca"/></g>
<rect x="54" y="33" width="144" height="99" rx="11" fill="#153f50" fill-opacity=".09"/>
<rect x="54" y="27" width="144" height="99" rx="11" fill="white" stroke="#bdd5d8" stroke-width="1.5"/>
<path d="M54 48h144" stroke="#d4e4e6" stroke-width="1.6"/>
<path d="M67 38h.01M76 38h.01M85 38h.01" stroke="#479c97" stroke-width="4" stroke-linecap="round"/>
<circle cx="81" cy="79" r="17" fill="#d2eee9"/><circle cx="81" cy="75" r="5.2" fill="#53b4a1"/>
<path d="M72 88q9-14 18 0" fill="#53b4a1"/>
<rect x="108" y="64" width="70" height="10" rx="2.5" fill="#113544"/>
<rect x="108" y="81" width="43" height="9" rx="2.5" fill="#113544"/>
<path d="M69 108h28m11 0h45" stroke="#bed4d8" stroke-width="5.5" stroke-linecap="round"/>
<path d="M182 86l24 8v17q0 19-24 30q-24-11-24-30V94z" fill="#087f7a" stroke="#fff" stroke-width="3"/>
<path d="M172 111l7 7 13-15" stroke="#fff" stroke-width="4" stroke-linecap="round" stroke-linejoin="round" fill="none"/></svg>""",
        236,
        155,
    )


def colors(dark):
    if dark:
        return {
            "panel": "#1A2933",
            "bg": "#101A22",
            "text": "#EFF6F9",
            "muted": "#B2C4CD",
            "accent": "#79DDCD",
            "tint": "#203F46",
            "line": "#324650",
            "hover": "#2C424F",
            "warn": "#FFCA77",
            "warnbg": "#463B29",
            "button": "#087772",
            "soft": "#233741",
        }
    return {
        "panel": "#FFFFFF",
        "bg": "#ECF2F4",
        "text": "#163043",
        "muted": "#526B79",
        "accent": "#006B68",
        "tint": "#E1F4F0",
        "line": "#D6E3E7",
        "hover": "#E8F0F3",
        "warn": "#895002",
        "warnbg": "#FFF2D7",
        "button": "#006F6C",
        "soft": "#F5F8F9",
    }


def style(dark):
    c = colors(dark)
    return Template(
        """
QWidget {color:$text; font-size:14px;}
QMainWindow, QWidget#root, QDialog, QMessageBox {background:$panel;}
QLabel {background:transparent;}
QLabel[role="muted"] {font-size:13px;color:$muted;}
QLabel[role="tag"] {font-size:12px; font-weight:650;color:$accent;}
QLabel[role="title"] {font-weight:680; font-size:20px; letter-spacing:-.3px;}
QLabel[role="hero"] {font-size:28px; font-weight:700; letter-spacing:-.65px;}
QLabel[role="heading"] {font-weight:600;}
QLabel[role="section"] {font-size:12px; font-weight:650; color:$muted; letter-spacing:.4px;}
QLabel[role="info"] {font-size:13px;color:$accent; background:$tint; border-radius:8px; padding:11px;}
QLabel[role="warn"] {font-size:13px; color:$warn; background:$warnbg; border-radius:8px; padding:11px;}
QFrame#top {border-bottom:1px solid $line; background:$panel;}
QFrame#side {border-left:1px solid $line; background:$panel;}
QFrame#strip {border-top:1px solid $line; background:$panel;}
QFrame#splash {background:$bg;}
QFrame#drop {border:1px solid $line; border-radius:20px; background:$panel;}
QFrame#row {background:$soft; border:1px solid transparent; border-radius:10px;}
QFrame#row[selected="true"] {background:$tint; border-color:$accent;}
QFrame#rule {background:$line;}
QAbstractButton {font-weight:520;}
QPushButton {text-align:center; padding:7px 11px; background:transparent; color:$text; border-radius:7px; border:1.5px solid transparent; min-height:19px;}
QPushButton:hover {background:$hover;}
QPushButton:pressed {background:$line;}
QPushButton[role="outline"] {border-color:$line;}
QPushButton[role="icon"] {padding:5px;}
QPushButton[role="text"] {color:$accent;}
QPushButton[role="rowlabel"] {text-align:left; padding:3px; font-size:13px;}
QPushButton:checked {background:$tint; color:$accent; border-color:$accent;}
QPushButton[role="primary"] {font-weight:620; color:white; background:$button;}
QPushButton[role="primary"]:hover {background:#075B5B;}
QPushButton[role="primary"]:pressed {background:#044748;}
QPushButton:disabled {color:$muted; background:transparent;}
QPushButton[role="primary"]:disabled {background:$soft;color:$muted;}
QPushButton:focus, QCheckBox:focus {border:1.5px solid #289FC4;}
QCheckBox {spacing:6px; border:1.5px solid transparent; border-radius:4px;}
QCheckBox::indicator {width:17px;height:17px;}
QScrollArea {border:0; background:transparent;}
QScrollArea > QWidget > QWidget {background:transparent;}
QToolTip {color:$text; background:$panel; border:1px solid $line; padding:6px;}
"""
    ).substitute(c)
