import sys
from PySide6.QtCore import QThread, Signal, QUrl, QPropertyAnimation, QEasingCurve, QAbstractAnimation, Qt, QSettings
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QCheckBox, QFrame, QScrollArea, QTextEdit,
    QMessageBox, QProgressBar, QGraphicsOpacityEffect, QSizePolicy, QLineEdit
)
from . import __version__
from .catalog import APPS
from .installer import install_package, winget_available
from .shortcuts import create_ggsel_shortcut
from .updater import latest_release, RELEASES_PAGE


class InstallWorker(QThread):
    log = Signal(str)
    progress = Signal(int)
    open_requested = Signal(str)
    finished_summary = Signal(int, int, int)

    def __init__(self, selected):
        super().__init__()
        self.selected = selected

    def run(self):
        installed = manual = failed = 0
        total = len(self.selected)
        for index, app in enumerate(self.selected, 1):
            self.log.emit(f"\n[{index}/{total}] {app['name']}")
            package = app.get("package")
            if not package:
                self.log.emit("Для приложения используется официальный установщик на сайте разработчика.")
                self.open_requested.emit(app["url"])
                manual += 1
            else:
                try:
                    install_package(package, self.log.emit)
                    self.log.emit("Команда установки завершена.")
                    installed += 1
                except Exception as exc:
                    self.log.emit(f"Ошибка установки: {exc}")
                    self.log.emit("Проверьте подключение к интернету и при необходимости повторите попытку.")
                    failed += 1
            self.progress.emit(int(index * 100 / total))
        try:
            path = create_ggsel_shortcut()
            self.log.emit(f"Ярлык создан: {path}")
        except Exception as exc:
            self.log.emit(f"Не удалось создать ярлык: {exc}")
        self.finished_summary.emit(installed, manual, failed)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SEKTANT Installer")
        self.setMinimumSize(1080, 760)
        self.resize(1380, 940)
        self.checkboxes = []
        self.app_cards = []
        self.category_buttons = {}
        self.category_counts = {}
        self.current_category = "Все приложения"
        self._animations = []
        self.settings = QSettings("SEKTANT", "SEKTANT Installer")
        self.theme = self.settings.value("theme", "dark")

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(26, 22, 26, 20)
        outer.setSpacing(14)

        header = QHBoxLayout()
        brand_box = QVBoxLayout()
        brand = QLabel("SEKTANT")
        brand.setObjectName("brand")
        subtitle = QLabel("INSTALLER  /  WINDOWS 10–11")
        subtitle.setObjectName("brandSub")
        brand_box.addWidget(brand)
        brand_box.addWidget(subtitle)
        header.addLayout(brand_box)
        header.addStretch()
        self.version_label = QLabel(f"VERSION  {__version__}")
        self.version_label.setObjectName("version")
        header.addWidget(self.version_label)
        self.theme_light = QPushButton("☀  Светлая")
        self.theme_dark = QPushButton("☾  Тёмная")
        for button in (self.theme_light, self.theme_dark):
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_light.clicked.connect(lambda: self.set_theme("light"))
        self.theme_dark.clicked.connect(lambda: self.set_theme("dark"))
        header.addWidget(self.theme_light)
        header.addWidget(self.theme_dark)
        outer.addLayout(header)

        hero = QFrame()
        hero.setObjectName("hero")
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(22, 17, 22, 17)
        hero_text = QVBoxLayout()
        hero_title = QLabel("Установи всё нужное\nв одном месте")
        hero_title.setObjectName("heroTitle")
        hero_desc = QLabel("Выбери программы, которые хочешь установить,\\nи нажми «Установить выбранное».")
        hero_desc.setObjectName("muted")
        hero_text.addWidget(hero_title)
        hero_text.addWidget(hero_desc)
        hero_layout.addLayout(hero_text, 1)
        self.selected_label = QLabel("Выбрано: 0")
        self.selected_label.setObjectName("selectedPill")
        hero_layout.addWidget(self.selected_label)
        outer.addWidget(hero)

        tools = QHBoxLayout()
        self.all_button = QPushButton("Выбрать всё")
        self.all_button.clicked.connect(lambda: self.set_all(True))
        self.none_button = QPushButton("Снять выбор")
        self.none_button.clicked.connect(lambda: self.set_all(False))
        defaults = QPushButton("Приложения по умолчанию")
        defaults.clicked.connect(self.open_default_apps)
        update_button = QPushButton("Проверить обновления")
        update_button.clicked.connect(self.check_updates)
        mas_button = QPushButton("Активировать Windows")
        mas_button.setToolTip("Открыть сайт Microsoft Activation Scripts")
        mas_button.clicked.connect(self.open_mas_page)
        for button in (self.all_button, self.none_button, defaults, update_button, mas_button):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            tools.addWidget(button)
        tools.addStretch()
        outer.addLayout(tools)

        category_header = QHBoxLayout()
        category_title = QLabel("КАТЕГОРИИ ПРИЛОЖЕНИЙ")
        category_title.setObjectName("sideCaption")
        category_header.addWidget(category_title)
        category_header.addStretch()
        self.category_counter = QLabel("")
        self.category_counter.setObjectName("muted")
        category_header.addWidget(self.category_counter)
        outer.addLayout(category_header)

        self.category_scroll = QScrollArea()
        self.category_scroll.setWidgetResizable(True)
        self.category_scroll.setFixedHeight(54)
        self.category_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.category_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.category_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        category_host = QWidget()
        self.category_layout = QHBoxLayout(category_host)
        self.category_layout.setContentsMargins(1, 2, 1, 5)
        self.category_layout.setSpacing(7)
        categories = ["Все приложения"] + list(dict.fromkeys(app["category"] for app in APPS))
        self.category_counts["Все приложения"] = len(APPS)
        for app in APPS:
            self.category_counts[app["category"]] = self.category_counts.get(app["category"], 0) + 1
        for category in categories:
            button = QPushButton(f"{category}  ·  {self.category_counts[category]}")
            button.setObjectName("categoryButton")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setMinimumHeight(38)
            button.clicked.connect(lambda checked=False, name=category: self.show_category(name))
            self.category_buttons[category] = button
            self.category_layout.addWidget(button)
        self.category_layout.addStretch()
        self.category_scroll.setWidget(category_host)
        outer.addWidget(self.category_scroll)

        panel = QFrame()
        panel.setObjectName("panel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(16, 14, 16, 14)
        panel_layout.setSpacing(10)
        panel_head = QHBoxLayout()
        self.current_title = QLabel("Все приложения")
        self.current_title.setObjectName("sectionTitle")
        panel_head.addWidget(self.current_title)
        self.search_input = QLineEdit()
        self.search_input.setObjectName("searchInput")
        self.search_input.setPlaceholderText("⌕  Поиск приложений…")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setFixedWidth(250)
        self.search_input.textChanged.connect(self.filter_cards)
        panel_head.addStretch()
        panel_head.addWidget(self.search_input)
        self.category_select_button = QPushButton("Выбрать категорию")
        self.category_select_button.clicked.connect(lambda: self.set_category_selection(True))
        self.category_clear_button = QPushButton("Снять выбор")
        self.category_clear_button.clicked.connect(lambda: self.set_category_selection(False))
        panel_head.addWidget(self.category_select_button)
        panel_head.addWidget(self.category_clear_button)
        panel_layout.addLayout(panel_head)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.catalog = QWidget()
        self.catalog_grid = QGridLayout(self.catalog)
        self.catalog_grid.setContentsMargins(2, 3, 5, 5)
        self.catalog_grid.setHorizontalSpacing(14)
        self.catalog_grid.setVerticalSpacing(14)
        for index, app in enumerate(APPS):
            card = QFrame()
            card.setObjectName("appCard")
            card.setMinimumHeight(82)
            card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            row = QHBoxLayout(card)
            row.setContentsMargins(15, 11, 15, 11)
            icon_map = {
                "Google Chrome": "🌐", "Mozilla Firefox": "🦊", "Opera": "🔴", "Opera GX": "🔴",
                "Telegram Desktop": "✈️", "Viber": "📞", "WhatsApp": "🟢", "Discord": "🎮",
                "Яндекс Музыка": "🎵", "Spotify": "🎧", "Happ": "🛡️", "INCY": "🔐",
                "NekoBox": "🐈", "v2rayTun": "🔒", "Media Player Classic (MPC-HC)": "🎬",
                "VLC Media Player": "▶️", "Steam": "🎮", "Epic Games Store": "🕹️",
                "qBittorrent": "⬇️", "LibreOffice": "📄", "7-Zip": "🗜️", "Notepad++": "📝",
                "Visual Studio Code": "💻", "Microsoft PowerToys": "⚙️", "ShareX": "📸",
                "OBS Studio": "🎥", "DaVinci Resolve (бесплатная версия)": "🎞️"
            }
            app_icon = QLabel(icon_map.get(app["name"], "📦"))
            app_icon.setObjectName("appIcon")
            app_icon.setFixedWidth(36)
            app_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
            row.addWidget(app_icon)
            checkbox = QCheckBox(app["name"])
            checkbox.setObjectName("appCheck")
            checkbox.setProperty("app_data", app)
            checkbox.stateChanged.connect(self.update_selected_count)
            self.checkboxes.append(checkbox)
            row.addWidget(checkbox, 1)
            tag = QLabel(app["category"])
            tag.setObjectName("tag")
            row.addWidget(tag)
            card.setProperty("category", app["category"])
            self.app_cards.append(card)
            self.catalog_grid.addWidget(card, index // 2, index % 2)
        self.catalog_grid.setRowStretch((len(APPS) + 1) // 2, 1)
        self.scroll.setWidget(self.catalog)
        panel_layout.addWidget(self.scroll, 1)
        outer.addWidget(panel, 1)

        status = QFrame()
        status.setObjectName("statusPanel")
        status_layout = QVBoxLayout(status)
        status_layout.setContentsMargins(14, 10, 14, 10)
        status_layout.setSpacing(7)
        status_head = QHBoxLayout()
        status_label = QLabel("УСТАНОВКА")
        status_label.setObjectName("sideCaption")
        self.progress_text = QLabel("Готов к работе")
        self.progress_text.setObjectName("muted")
        status_head.addWidget(status_label)
        status_head.addStretch()
        status_head.addWidget(self.progress_text)
        status_layout.addLayout(status_head)
        self.progress = QProgressBar()
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        status_layout.addWidget(self.progress)
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setPlaceholderText("Здесь появится журнал установки…")
        self.log.setMaximumHeight(76)
        status_layout.addWidget(self.log)
        outer.addWidget(status)

        footer = QHBoxLayout()
        self.install_button = QPushButton("УСТАНОВИТЬ ВЫБРАННОЕ  →")
        self.install_button.setObjectName("primary")
        self.install_button.setMinimumHeight(44)
        self.install_button.clicked.connect(self.start_install)
        footer.addWidget(self.install_button)
        footer.addStretch()
        footnote = QLabel("SEKTANT INSTALLER  •  WINDOWS 10 / 11")
        footnote.setObjectName("footer")
        footer.addWidget(footnote)
        outer.addLayout(footer)

        self.set_theme(self.theme, save=False)
        self.show_category("Все приложения", animate=False)
        self.update_selected_count()
        self.fade_in(root)

    def set_theme(self, theme, save=True):
        self.theme = theme
        self.theme_light.setChecked(theme == "light")
        self.theme_dark.setChecked(theme == "dark")
        if save:
            self.settings.setValue("theme", theme)
        if theme == "dark":
            c = dict(window="#171a21", surface="#202630", surface2="#252e3a", text="#edf2fa",
                     muted="#a0adbf", border="#303b4b", accent="#72aaff", accent_bg="#263d5e",
                     hover="#2a394d", input="#1b222d", tag="#303b4b", progress="#303b4b")
        else:
            c = dict(window="#f3f6fb", surface="#ffffff", surface2="#f8fafd", text="#202a38",
                     muted="#738096", border="#e2e8f0", accent="#1768d2", accent_bg="#e8f1ff",
                     hover="#f0f6ff", input="#f8fafd", tag="#edf1f7", progress="#e8edf4")
        self.setStyleSheet(f"""
            QWidget#root, QWidget {{ background: {c['window']}; color: {c['text']}; font-family: "Segoe UI"; font-size: 10pt; }}
            QLabel#brand {{ color: {c['accent']}; font-size: 25pt; font-weight: 800; letter-spacing: 2px; }}
            QLabel#brandSub, QLabel#sideCaption {{ color: {c['muted']}; font-size: 8pt; font-weight: 700; letter-spacing: 1px; }}
            QLabel#version, QLabel#selectedPill {{ background: {c['accent_bg']}; color: {c['accent']}; border-radius: 12px; padding: 8px 13px; font-weight: 700; }}
            QFrame#hero {{ background: {c['accent_bg']}; border: 1px solid {c['border']}; border-radius: 18px; }}
            QLabel#heroTitle {{ color: {c['text']}; font-size: 18pt; font-weight: 750; }}
            QLabel#muted {{ color: {c['muted']}; }}
            QFrame#panel, QFrame#statusPanel {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 16px; }}
            QPushButton {{ background: {c['surface']}; color: {c['text']}; border: 1px solid {c['border']}; border-radius: 10px; padding: 8px 12px; font-weight: 600; }}
            QPushButton:hover {{ background: {c['hover']}; border-color: {c['accent']}; }}
            QPushButton:checked {{ background: {c['accent_bg']}; color: {c['accent']}; border-color: {c['accent']}; }}
            QPushButton#categoryButton {{ border-radius: 18px; padding: 8px 14px; }}
            QPushButton#primary {{ background: {c['accent']}; color: white; border: 0; border-radius: 12px; padding: 12px 22px; font-weight: 800; }}
            QPushButton#primary:hover {{ background: #347fe0; }}
            QPushButton:disabled {{ background: {c['progress']}; color: {c['muted']}; }}
            QLabel#sectionTitle {{ color: {c['text']}; font-size: 16pt; font-weight: 750; }}
            QLineEdit#searchInput {{ background: {c['input']}; color: {c['text']}; border: 1px solid {c['border']}; border-radius: 18px; padding: 9px 13px; }}
            QFrame#appCard {{ background: {c['surface2']}; border: 1px solid {c['border']}; border-radius: 12px; }}
            QFrame#appCard:hover {{ background: {c['hover']}; border: 1px solid {c['accent']}; }}
            QLabel#appIcon {{ font-size: 17pt; }}
            QCheckBox#appCheck {{ spacing: 9px; font-weight: 600; padding: 5px; }}
            QCheckBox::indicator {{ width: 19px; height: 19px; }}
            QCheckBox::indicator:unchecked {{ background: {c['surface']}; border: 1px solid {c['muted']}; border-radius: 5px; }}
            QCheckBox::indicator:checked {{ background: {c['accent']}; border: 1px solid {c['accent']}; border-radius: 5px; }}
            QLabel#tag {{ background: {c['tag']}; color: {c['muted']}; border-radius: 8px; padding: 4px 7px; font-size: 8pt; }}
            QProgressBar {{ background: {c['progress']}; border: 0; border-radius: 5px; height: 8px; }}
            QProgressBar::chunk {{ background: {c['accent']}; border-radius: 5px; }}
            QTextEdit {{ background: {c['input']}; border: 1px solid {c['border']}; border-radius: 10px; padding: 7px; color: {c['text']}; }}
            QScrollArea {{ background: transparent; border: 0; }}
            QScrollBar:horizontal {{ height: 7px; background: transparent; }}
            QScrollBar::handle:horizontal {{ background: {c['border']}; border-radius: 3px; min-width: 30px; }}
            QLabel#footer {{ color: {c['muted']}; font-size: 8pt; letter-spacing: .5px; }}
        """)

    def fade_in(self, widget):
        effect = QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(effect)
        animation = QPropertyAnimation(effect, b"opacity", self)
        animation.setDuration(420)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)
        self._animations.append(animation)

    def show_category(self, category, animate=True):
        self.current_category = category
        self.current_title.setText(category)
        for name, button in self.category_buttons.items():
            button.setChecked(name == category)
        self.filter_cards()
        visible_count = sum(1 for card in self.app_cards if card.isVisible())
        self.category_counter.setText(f"{visible_count} приложений")
        self.scroll.verticalScrollBar().setValue(0)
        self.category_select_button.setEnabled(category != "Все приложения")
        self.category_clear_button.setEnabled(category != "Все приложения")
        if animate:
            self.fade_in(self.catalog)

    def filter_cards(self, *_):
        query = self.search_input.text().strip().casefold() if hasattr(self, "search_input") else ""
        visible_cards = []
        for card, checkbox in zip(self.app_cards, self.checkboxes):
            app = checkbox.property("app_data") or {}
            category_match = (
                self.current_category == "Все приложения"
                or app.get("category") == self.current_category
            )
            text_match = (
                query in app.get("name", "").casefold()
                or query in app.get("category", "").casefold()
            )
            if category_match and text_match:
                visible_cards.append(card)

        # Rebuild from filter results, never from QWidget visibility state.
        while self.catalog_grid.count():
            self.catalog_grid.takeAt(0)

        for row_index in range(len(self.app_cards) + 2):
            self.catalog_grid.setRowStretch(row_index, 0)

        for card in self.app_cards:
            card.setVisible(card in visible_cards)

        for index, card in enumerate(visible_cards):
            card.setParent(self.catalog)
            self.catalog_grid.addWidget(card, index // 2, index % 2)

        if visible_cards:
            self.catalog_grid.setRowStretch((len(visible_cards) - 1) // 2 + 1, 1)

        self.catalog_grid.invalidate()
        self.catalog.updateGeometry()
        if hasattr(self, "category_counter"):
            self.category_counter.setText(f"{len(visible_cards)} приложений")

    def set_category_selection(self, checked):
        if self.current_category == "Все приложения":
            return
        for checkbox in self.checkboxes:
            app = checkbox.property("app_data")
            if app and app.get("category") == self.current_category:
                checkbox.setChecked(checked)
        self.update_selected_count()

    def update_selected_count(self, *_):
        count = sum(cb.isChecked() for cb in self.checkboxes)
        self.selected_label.setText(f"Выбрано: {count}")

    def set_all(self, checked):
        for checkbox in self.checkboxes:
            checkbox.setChecked(checked)
        self.update_selected_count()

    def open_default_apps(self):
        QDesktopServices.openUrl(QUrl("ms-settings:defaultapps"))

    def open_mas_page(self):
        answer = QMessageBox.warning(
            self,
            "Microsoft Activation Scripts (MAS)",
            "Сейчас откроется massgrave.dev — сторонний проект, не продукт Microsoft. "
            "Перед запуском любых скриптов проверьте источник и ознакомьтесь с документацией. "
            "SEKTANT Installer не скачивает и не запускает скрипты MAS автоматически.",
            QMessageBox.StandardButton.Open | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if answer == QMessageBox.StandardButton.Open:
            QDesktopServices.openUrl(QUrl("https://massgrave.dev/"))

    def start_install(self):
        selected = [cb.property("app_data") for cb in self.checkboxes if cb.isChecked()]
        if not selected:
            QMessageBox.information(self, "SEKTANT Installer", "Сначала выберите приложения.")
            return
        if not winget_available() and any(app.get("package") for app in selected):
            QMessageBox.warning(self, "Не найден winget", "Для автоматической установки нужен Windows Package Manager (winget). Установите App Installer из Microsoft Store.")
            return
        self.install_button.setEnabled(False)
        self.progress.setValue(0)
        self.progress_text.setText("Выполняется установка…")
        self.worker = InstallWorker(selected)
        self.worker.log.connect(self.log.append)
        self.worker.progress.connect(self.progress.setValue)
        self.worker.open_requested.connect(lambda url: QDesktopServices.openUrl(QUrl(url)))
        self.worker.finished_summary.connect(self.install_finished)
        self.worker.start()

    def install_finished(self, installed, manual, failed):
        self.install_button.setEnabled(True)
        self.progress_text.setText("Завершено")
        self.log.append(f"\nГотово. Установлено автоматически: {installed}. Открыто официальных страниц: {manual}. Ошибок: {failed}.")
        QMessageBox.information(self, "SEKTANT Installer",
            f"Обработка завершена.\nАвтоматически установлено: {installed}\nОткрыто официальных страниц: {manual}\nОшибок: {failed}\n\nПри желании настройте приложения по умолчанию.")

    def check_updates(self):
        try:
            info = latest_release(__version__)
            if info["available"]:
                answer = QMessageBox.question(self, "Доступно обновление", f"Найдена версия {info['version']}. Открыть страницу релиза?")
                if answer == QMessageBox.StandardButton.Yes:
                    QDesktopServices.openUrl(QUrl(info["url"]))
            else:
                QMessageBox.information(self, "Обновления", "Установлена последняя опубликованная версия.")
        except Exception:
            QMessageBox.information(self, "Обновления", f"Не удалось проверить обновления. Страница релизов: {RELEASES_PAGE}")


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
