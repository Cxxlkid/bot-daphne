"""Onglet « Réglages » (étape G3 de docs/INTERFACE.md) : tous les réglages de
config.json, en clair, rangés par thème, avec une ligne d'aide chacun.

Les champs bornent déjà les valeurs (impossible de taper un cœur de 150) ;
les règles qui lient deux champs (cœur de reprise ≥ cœur minimal, au moins
un ouvreur…) sont vérifiées à chaque modification : message rouge sous le
champ, « Enregistrer » grisé tant qu'une erreur reste. `Config.validate()`
repasse derrière avant l'écriture. Modifiable seulement bot arrêté : le bot
lit ses réglages au démarrage.
"""
from __future__ import annotations

from dataclasses import asdict, replace
from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QGridLayout, QHBoxLayout,
                               QLabel, QLineEdit, QMessageBox, QPushButton, QScrollArea, QSlider,
                               QSpinBox, QVBoxLayout, QWidget)

from app.bot import config as config_mod
from app.bot.config import Config
from app.bot.profiles import PROFILES
from app.gui.i18n import tr
from app.gui.widgets import Section, SlotGrid

KEYS = [f"F{i}" for i in range(1, 13)]

# Icône de chaque section (app/gui/icons.py).
SECTION_ICONS = {
    "sec_farm": "stairs", "sec_openers": "key", "sec_poison": "poison",
    "sec_revive": "revives", "sec_defeat": "flame", "sec_autostop": "hourglass",
    "sec_keys": "keyboard", "sec_interface": "monitor", "sec_advanced": "sliders",
}


class Row:
    """Un réglage : son widget, sa lecture (→ champs de Config), son
    affichage (Config → widget) et son message d'erreur."""

    def __init__(self, key: str, widget: QWidget, get: Callable[[], dict],
                 put: Callable[[Config], None], signal):
        self.key, self.widget, self.get, self.put = key, widget, get, put
        self.signal = signal
        self.error = QLabel()
        self.error.setObjectName("fieldError")
        self.error.setWordWrap(True)
        self.error.hide()


KEY_ACTIONS = ("start_pause", "stop", "stop_after_run")


def check(cfg: Config) -> dict[str, str]:
    """Erreurs qui lient plusieurs champs, par réglage (texte traduit)."""
    errors: dict[str, str] = {}
    if not cfg.chest_opener_slots:
        errors["chest_opener_slots"] = tr("err_openers_empty")
    if cfg.cure_poison and not cfg.healer_slots:
        errors["healer_slots"] = tr("err_healers_empty")
    if cfg.opener_min_heart and cfg.opener_resume_heart < cfg.opener_min_heart:
        errors["opener_resume_heart"] = tr("err_resume_below_min", n=cfg.opener_min_heart)
    seen: set[str] = set()
    for action in KEY_ACTIONS:
        if cfg.hotkeys[action] in seen:
            errors[f"key_{action}"] = tr("err_keys_same")
        seen.add(cfg.hotkeys[action])
    if not cfg.game_window_title.strip():
        errors["game_window_title"] = tr("err_title_empty")
    return errors


class SettingsTab(QWidget):
    saved = Signal(object)          # Config enregistrée

    def __init__(self, load: Callable[[], Config] = config_mod.load,
                 save: Callable[[Config], None] = config_mod.save):
        super().__init__()
        self._save_fn = save
        self.rows: dict[str, Row] = {}
        self.locked = False
        self._loading = False
        load_error = ""
        try:
            self.saved_cfg = load()
        except ValueError as e:
            self.saved_cfg, load_error = Config(), str(e)
        self._build()
        self.set_form(self.saved_cfg)
        if load_error:
            self.status.setText(tr("load_error", e=load_error))
            self.status.setProperty("kind", "error")

    # ------------------------------------------------------------ construction
    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.lock_banner = QLabel(tr("locked"))
        self.lock_banner.setObjectName("lockBanner")
        self.lock_banner.hide()
        outer.addWidget(self.lock_banner)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        inner = QWidget()
        inner.setObjectName("settingsInner")
        self.content = QVBoxLayout(inner)
        self.content.setContentsMargins(16, 14, 16, 14)
        self.content.setSpacing(14)
        scroll.setWidget(inner)
        outer.addWidget(scroll, 1)

        self._section_farm()
        self._section_openers()
        self._section_poison()
        self._section_revive()
        self._section_defeat()
        self._section_autostop()
        self._section_keys()
        self._section_interface()
        self._section_advanced()
        self.content.addStretch(1)

        bar = QHBoxLayout()
        bar.setContentsMargins(16, 10, 16, 12)
        self.status = QLabel()
        self.status.setObjectName("settingsStatus")
        bar.addWidget(self.status, 1)
        self.btn_defaults = QPushButton(tr("btn_defaults"))
        self.btn_revert = QPushButton(tr("btn_revert"))
        self.btn_save = QPushButton(tr("btn_save"))
        self.btn_save.setObjectName("primary")
        self.btn_defaults.clicked.connect(self.defaults)
        self.btn_revert.clicked.connect(lambda: self.set_form(self.saved_cfg))
        self.btn_save.clicked.connect(self.save)
        for b in (self.btn_defaults, self.btn_revert, self.btn_save):
            b.setCursor(Qt.PointingHandCursor)
            bar.addWidget(b)
        foot = QWidget()
        foot.setObjectName("settingsBar")
        foot.setLayout(bar)
        outer.addWidget(foot)

        for row in self.rows.values():
            row.signal.connect(self.refresh)

    def _add(self, section: Section, row: Row) -> None:
        self.rows[row.key] = row
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(2)
        label = QLabel(tr(f"f_{row.key}"))
        label.setObjectName("fieldLabel")
        label.setFixedWidth(230)
        label.setWordWrap(True)
        grid.addWidget(label, 0, 0, Qt.AlignTop)
        box = QVBoxLayout()
        box.setSpacing(3)
        line = QHBoxLayout()
        line.addWidget(row.widget)
        line.addStretch(1)
        box.addLayout(line)
        help_ = QLabel(tr(f"h_{row.key}"))
        help_.setObjectName("fieldHelp")
        help_.setWordWrap(True)
        box.addWidget(help_)
        box.addWidget(row.error)
        grid.addLayout(box, 0, 1)
        grid.setColumnStretch(1, 1)
        section.form.addLayout(grid)

    def _section(self, key: str, **kw) -> Section:
        s = Section(tr(key), icon=SECTION_ICONS.get(key), **kw)
        self.content.addWidget(s)
        return s

    # Fabriques de champs --------------------------------------------------
    def _spin(self, key, lo, hi, step=1, suffix="") -> Row:
        w = QSpinBox()
        w.setRange(lo, hi)
        w.setSingleStep(step)
        if suffix:
            w.setSuffix(f" {suffix}")
        w.setMinimumWidth(110)
        return Row(key, w, lambda: {key: w.value()},
                   lambda c: w.setValue(int(getattr(c, key))), w.valueChanged)

    def _dspin(self, key, lo, hi, step, suffix="", decimals=1, scale=1.0) -> Row:
        w = QDoubleSpinBox()
        w.setRange(lo, hi)
        w.setSingleStep(step)
        w.setDecimals(decimals)
        if suffix:
            w.setSuffix(f" {suffix}")
        w.setMinimumWidth(110)
        return Row(key, w, lambda: {key: w.value() * scale},
                   lambda c: w.setValue(getattr(c, key) / scale), w.valueChanged)

    def _check(self, key) -> Row:
        w = QCheckBox()
        return Row(key, w, lambda: {key: w.isChecked()},
                   lambda c: w.setChecked(bool(getattr(c, key))), w.toggled)

    def _combo(self, key, choices: list[tuple[object, str]]) -> Row:
        w = QComboBox()
        for value, text_key in choices:
            w.addItem(tr(text_key), value)
        w.setMinimumWidth(240)
        return Row(key, w, lambda: {key: w.currentData()},
                   lambda c: w.setCurrentIndex(max(0, w.findData(getattr(c, key)))),
                   w.currentIndexChanged)

    def _slots(self, key) -> Row:
        w = SlotGrid()
        return Row(key, w, lambda: {key: list(w.order)},
                   lambda c: w.set_order(getattr(c, key)), w.changed)

    def _heart(self, key, lo) -> Row:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        slider = QSlider(Qt.Horizontal)
        slider.setRange(lo, 100)
        slider.setFixedWidth(220)
        spin = QSpinBox()
        spin.setRange(lo, 100)
        spin.setPrefix("♥ ")
        spin.setMinimumWidth(90)
        slider.valueChanged.connect(spin.setValue)
        spin.valueChanged.connect(slider.setValue)
        lay.addWidget(slider)
        lay.addWidget(spin)
        w.spin = spin
        return Row(key, w, lambda: {key: spin.value()},
                   lambda c: spin.setValue(int(getattr(c, key))), spin.valueChanged)

    # Sections -------------------------------------------------------------
    def _section_farm(self) -> None:
        s = self._section("sec_farm")
        w = QComboBox()
        for p in PROFILES.values():
            w.addItem(p.name, p.id)
        w.setMinimumWidth(360)
        self._add(s, Row("profile", w, lambda: {"profile": w.currentData()},
                         lambda c: w.setCurrentIndex(max(0, w.findData(c.profile))),
                         w.currentIndexChanged))

    def _section_openers(self) -> None:
        s = self._section("sec_openers")
        self._add(s, self._slots("chest_opener_slots"))
        self._add(s, self._heart("opener_min_heart", 0))
        self._add(s, self._heart("opener_resume_heart", 1))
        self._add(s, self._combo("when_no_opener", [("wait", "no_opener_wait"),
                                                    ("stop", "no_opener_stop")]))
        self._add(s, self._dspin("opener_refused_cooldown_min", 0, 600, 5, tr("u_min"), 0))

    def _section_poison(self) -> None:
        s = self._section("sec_poison")
        self._add(s, self._check("cure_poison"))
        self._add(s, self._slots("healer_slots"))

    def _section_revive(self) -> None:
        s = self._section("sec_revive")
        self._add(s, self._combo("revive", [("auto", "revive_auto"), ("observe", "revive_observe"),
                                            ("off", "revive_off")]))
        self._add(s, self._dspin("revive_min_hp", 10, 100, 5, "%", 0, scale=0.01))
        self._add(s, self._spin("revive_max_attempts", 1, 5))
        self._add(s, self._check("revive_pause_if_dead"))
        self._add(s, self._check("revive_even_if_mc_dies"))

    def _section_defeat(self) -> None:
        s = self._section("sec_defeat")
        self._add(s, self._dspin("flame_recharge_h", 0.5, 24, 0.5, tr("u_h")))
        m = QComboBox()
        for n in (3, 4):
            m.addItem(str(n), n)
        m.setMinimumWidth(240)
        self._add(s, Row("flames_max", m, lambda: {"flames_max": m.currentData()},
                         lambda c: m.setCurrentIndex(max(0, m.findData(c.flames_max))),
                         m.currentIndexChanged))
        w = QComboBox()
        for n in (1, 2, 3):
            w.addItem(tr("flames_n", n=n), n)
        w.setMinimumWidth(240)
        self._add(s, Row("flames_before_wait", w, lambda: {"flames_before_wait": w.currentData()},
                         lambda c: w.setCurrentIndex(max(0, w.findData(c.flames_before_wait))),
                         w.currentIndexChanged))
        self._add(s, self._check("defeat_never_stop"))

    def _section_autostop(self) -> None:
        s = self._section("sec_autostop")
        self._add(s, self._spin("stop_after_runs", 0, 9999, 1, tr("u_runs")))
        self._add(s, self._dspin("stop_after_minutes", 0, 1440, 15, tr("u_min"), 0))
        self._add(s, self._check("auto_resume"))

    def _section_keys(self) -> None:
        s = self._section("sec_keys")
        combos = {}
        for action in KEY_ACTIONS:
            w = QComboBox()
            w.addItems(KEYS)
            w.setMinimumWidth(110)
            combos[action] = w
        rows = []
        for action, w in combos.items():
            def put(c: Config, w=w, action=action):
                key = c.hotkeys.get(action, "").upper()
                w.setCurrentIndex(KEYS.index(key) if key in KEYS else 0)
            get = (lambda: {"hotkeys": {a: cb.currentText() for a, cb in combos.items()}})
            rows.append(Row(f"key_{action}", w, get, put, w.currentIndexChanged))
        for r in rows:
            self._add(s, r)

    def _section_interface(self) -> None:
        s = self._section("sec_interface")
        self._add(s, self._combo("language", [("fr", "lang_fr"), ("en", "lang_en")]))
        self._add(s, self._combo("theme", [(n, f"theme_{n}") for n in config_mod.THEMES]))
        self._add(s, self._check("notify_involuntary_pause"))
        self._add(s, self._check("check_updates"))

    def _section_advanced(self) -> None:
        s = self._section("sec_advanced", collapsible=True, collapsed=True)
        self.advanced = s
        self._add(s, self._check("debug_save_screens"))
        self._add(s, self._check("disarm_training"))
        self._add(s, self._dspin("disarm_bet_after_s", 0.5, 30, 0.5, tr("u_s")))
        self._add(s, self._dspin("disarm_retry_bet_after_s", 0.5, 30, 0.5, tr("u_s")))
        self._add(s, self._dspin("reward_click_interval_s", 0.1, 5, 0.1, tr("u_s")))
        self._add(s, self._dspin("idle_detect_s", 0.5, 30, 0.5, tr("u_s")))
        self._add(s, self._dspin("max_battle_duration_s", 30, 3600, 30, tr("u_s"), 0))
        self._add(s, self._check("pause_on_mouse_move"))
        w = QLineEdit()
        w.setMinimumWidth(240)
        self._add(s, Row("game_window_title", w, lambda: {"game_window_title": w.text()},
                         lambda c: w.setText(c.game_window_title), w.textChanged))

    # ------------------------------------------------------------- données
    def from_form(self) -> Config:
        values: dict = {}
        for row in self.rows.values():
            values.update(row.get())
        return replace(self.saved_cfg, **values)

    def set_form(self, cfg: Config) -> None:
        self._loading = True
        for row in self.rows.values():
            row.put(cfg)
        self._loading = False
        self.refresh()

    def errors(self) -> tuple[dict[str, str], list[str]]:
        """(erreurs par réglage, autres erreurs de Config.validate())."""
        cfg = self.from_form()
        by_field = check(cfg)
        rest = [] if by_field else cfg.validate()
        return by_field, rest

    def dirty(self) -> bool:
        return asdict(self.from_form()) != asdict(self.saved_cfg)

    def refresh(self, *_) -> None:
        if self._loading:
            return
        by_field, rest = self.errors()
        for key, row in self.rows.items():
            msg = by_field.get(key, "")
            row.error.setText(msg)
            row.error.setVisible(bool(msg))
        dirty = self.dirty()
        ok = not by_field and not rest
        self.btn_save.setEnabled(ok and dirty and not self.locked)
        self.btn_revert.setEnabled(dirty and not self.locked)
        self.btn_defaults.setEnabled(not self.locked)
        if rest:
            self._status(" ; ".join(rest), "error")
        elif dirty:
            self._status(tr("unsaved"), "warn")
        elif self.status.property("kind") != "error":
            self._status("", "")

    def _status(self, text: str, kind: str) -> None:
        self.status.setText(text)
        self.status.setProperty("kind", kind)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)

    def save(self) -> bool:
        by_field, rest = self.errors()
        if by_field or rest or self.locked:
            return False
        cfg = self.from_form()
        self._save_fn(cfg)
        self.saved_cfg = cfg
        self._status(tr("saved"), "ok")
        self.refresh()
        self.saved.emit(cfg)
        return True

    def save_profile(self, profile: str) -> bool:
        """Change seulement le profil enregistré (choix sur le tableau de
        bord). Les autres modifications en cours du formulaire restent en
        attente, ni enregistrées ni perdues."""
        if self.locked or profile == self.saved_cfg.profile:
            return False
        cfg = replace(self.saved_cfg, profile=profile)
        if cfg.validate():
            return False
        self._save_fn(cfg)
        self.saved_cfg = cfg
        self._loading = True
        self.rows["profile"].put(cfg)
        self._loading = False
        self.refresh()
        self.saved.emit(cfg)
        return True

    def defaults(self) -> None:
        ans = QMessageBox.question(self, tr("btn_defaults"), tr("defaults_confirm"))
        if ans == QMessageBox.Yes:
            self.set_form(Config())

    def set_locked(self, locked: bool) -> None:
        if locked == self.locked:
            return
        self.locked = locked
        self.lock_banner.setVisible(locked)
        for row in self.rows.values():
            row.widget.setEnabled(not locked)
        self.refresh()
