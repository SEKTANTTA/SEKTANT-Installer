import sys
from PySide6.QtCore import QThread, Signal, QUrl, QPropertyAnimation, QEasingCurve, QAbstractAnimation, Qt, QSettings
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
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
            self.log.emit(f"\\n[{index}/{total}] {app['name']}")
            package = app.get("package")
            if not package:
                self.log.emit("Автоматический пакет не подтверждён. Открываю официальный сайт для ручной установки.")
                self.open_requested.emit(app["url"])
                manual += 1
            else:
                try:
                    install_package(package, self.log.emit)
                    self.log.emit("Установка завершена.")
                    installed += 1
                except Exception as exc:
                    self.log.emit(f"Ошибка установки: {exc}")
                    self.log.emit("Если официальный источник недоступен, подключите VPN и повторите попытку.")
                    failed += 1
            self.progress.emit(int(index * 100 / total))
        try:
            path = create_ggsel_shortcut()
            self.log.emit(f"Ярлык GGsel создан: {path}")
        except Exception as exc:
            self.log.emit(f"Не удалось создать ярлык GGsel: {exc}")
        self.finished_summary.emit(installed, manual, failed)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SEKTANT Installer")
        self.setMinimumSize(900, 650)
        self.resize(1180, 800)
        self.checkboxes = []
        self.app_cards = []
        self.category_buttons = {}
        self.category_counts = {}
        self.current_category = "Все приложения"
        self._animations = []
        self.settings = QSettings('SEKTANT', 'SEKTANT Installer')
        self.theme = self.settings.value('theme', 'light')

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(26, 22, 26, 20)
        outer.setSpacing(16)

        top = QHBoxLayout()
        brand = QVBoxLayout()
        title = QLabel("SEKTANT")
        title.setObjectName("brand")
        subtitle = QLabel("INSTALLER  /  WINDOWS")
        subtitle.setObjectName("brandSub")
        brand.addWidget(title)
        brand.addWidget(subtitle)
        top.addLayout(brand)
        top.addStretch()
        self.version_label = QLabel(f"VERSION  {__version__}")
        self.version_label.setObjectName("version")
        top.addWidget(self.version_label)
        self.theme_light = QPushButton("☀ Светлая")
        self.theme_dark = QPushButton("☾ Тёмная")
        for theme_button in (self.theme_light, self.theme_dark):
            theme_button.setCheckable(True)
            theme_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_light.clicked.connect(lambda: self.set_theme("light"))
        self.theme_dark.clicked.connect(lambda: self.set_theme("dark"))
        top.addWidget(self.theme_light)
        top.addWidget(self.theme_dark)
        outer.addLayout(top)

        hero = QFrame()
        hero.setObjectName("hero")
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(22, 18, 22, 18)
        hero_text = QVBoxLayout()
        hero_title = QLabel("Всё необходимое — в одном месте")
        hero_title.setObjectName("heroTitle")
        hero_desc = QLabel("Выберите приложения, а SEKTANT поможет установить их на ваш компьютер.")
        hero_desc.setObjectName("muted")
        hero_text.addWidget(hero_title)
        hero_text.addWidget(hero_desc)
        hero_layout.addLayout(hero_text, 1)
        self.selected_label = QLabel("Выбрано: 0")
        self.selected_label.setObjectName("selectedPill")
        hero_layout.addWidget(self.selected_label)
        outer.addWidget(hero)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(9)
        self.all_button = QPushButton("Выбрать всё")
        self.all_button.clicked.connect(lambda: self.set_all(True))
        self.none_button = QPushButton("Снять выбор")
        self.none_button.clicked.connect(lambda: self.set_all(False))
        defaults = QPushButton("Приложения по умолчанию")
        defaults.clicked.connect(self.open_default_apps)
        update_button = QPushButton("Проверить обновления")
        update_button.clicked.connect(self.check_updates)
        for button in (self.all_button, self.none_button, defaults, update_button):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            toolbar.addWidget(button)
        toolbar.addStretch()
        outer.addLayout(toolbar)

        content = QHBoxLayout()
        content.setSpacing(16)
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(205)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(10, 14, 10, 14)
        side_layout.setSpacing(6)
        side_caption = QLabel("КАТЕГОРИИ")
        side_caption.setObjectName("sideCaption")
        side_layout.addWidget(side_caption)
        self.category_scroll = QScrollArea()
        self.category_scroll.setWidgetResizable(True)
        self.category_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.category_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        category_host = QWidget()
        self.category_layout = QVBoxLayout(category_host)
        self.category_layout.setContentsMargins(0, 0, 0, 0)
        self.category_layout.setSpacing(5)
        categories = ["Все приложения"] + list(dict.fromkeys(app["category"] for app in APPS))
        self.category_counts["Все приложения"] = len(APPS)
        for app in APPS:
            self.category_counts[app["category"]] = self.category_counts.get(app["category"], 0) + 1
        for category in categories:
            button = QPushButton(f"{category}   ·   {self.category_counts[category]}")
            button.setObjectName("categoryButton")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setMinimumHeight(38)
            button.clicked.connect(lambda checked=False, name=category: self.show_category(name))
            self.category_buttons[category] = button
            self.category_layout.addWidget(button)
        self.category_layout.addStretch()
        self.category_scroll.setWidget(category_host)
        side_layout.addWidget(self.category_scroll, 1)
        side_note = QLabel("ОФИЦИАЛЬНЫЕ ИСТОЧНИКИ\nWindows 10 / 11")
        side_note.setObjectName("sideNote")
        side_layout.addWidget(side_note)
        content.addWidget(sidebar)

        catalog_panel = QFrame()
        catalog_panel.setObjectName("panel")
        panel_layout = QVBoxLayout(catalog_panel)
        panel_layout.setContentsMargins(18, 16, 18, 16)
        panel_layout.setSpacing(10)
        panel_header = QHBoxLayout()
        self.category_title = QLabel("Все приложения")
        self.category_title.setObjectName("sectionTitle")
        panel_hint = QLabel("ОТМЕТЬТЕ НУЖНЫЕ")
        panel_hint.setObjectName("sideCaption")
        panel_header.addWidget(self.category_title)
        panel_header.addStretch()
        panel_header.addWidget(panel_hint)
        panel_layout.addLayout(panel_header)
        category_actions = QHBoxLayout()
        self.category_select_button = QPushButton("Выбрать в категории")
        self.category_select_button.clicked.connect(lambda: self.set_category_selection(True))
        self.category_clear_button = QPushButton("Снять выбор в категории")
        self.category_clear_button.clicked.connect(lambda: self.set_category_selection(False))
        category_actions.addWidget(self.category_select_button)
        category_actions.addWidget(self.category_clear_button)
        category_actions.addStretch()
        panel_layout.addLayout(category_actions)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.catalog = QWidget()
        self.catalog_layout = QVBoxLayout(self.catalog)
        self.catalog_layout.setContentsMargins(2, 4, 8, 4)
        self.catalog_layout.setSpacing(8)
        for app in APPS:
            card = QFrame()
            card.setObjectName("appCard")
            row = QHBoxLayout(card)
            row.setContentsMargins(14, 10, 14, 10)
            cb = QCheckBox(app["name"])
            cb.setObjectName("appCheck")
            cb.setProperty("app_data", app)
            cb.stateChanged.connect(self.update_selected_count)
            self.checkboxes.append(cb)
            self.app_cards.append(card)
            row.addWidget(cb)
            row.addStretch()
            category_tag = QLabel(app["category"])
            category_tag.setObjectName("tag")
            row.addWidget(category_tag)
            card.setProperty("category", app["category"])
            self.catalog_layout.addWidget(card)
        self.catalog_layout.addStretch()
        self.scroll.setWidget(self.catalog)
        panel_layout.addWidget(self.scroll, 1)
        content.addWidget(catalog_panel, 1)
        outer.addLayout(content, 1)

        status = QFrame()
        status.setObjectName("statusPanel")
        status_layout = QVBoxLayout(status)
        status_layout.setContentsMargins(16, 12, 16, 12)
        status_layout.setSpacing(8)
        status_head = QHBoxLayout()
        status_title = QLabel("УСТАНОВКА")
        status_title.setObjectName("sideCaption")
        self.progress_text = QLabel("Готов к работе")
        self.progress_text.setObjectName("muted")
        status_head.addWidget(status_title)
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
        self.log.setMaximumHeight(90)
        status_layout.addWidget(self.log)
        outer.addWidget(status)

        bottom = QHBoxLayout()
        self.install_button = QPushButton("УСТАНОВИТЬ ВЫБРАННОЕ  →")
        self.install_button.setObjectName("primary")
        self.install_button.setMinimumHeight(44)
        self.install_button.clicked.connect(self.start_install)
        bottom.addWidget(self.install_button)
        bottom.addStretch()
        footer = QLabel("SEKTANT INSTALLER  •  БЕЗ РЕКЛАМЫ В ИНТЕРФЕЙСЕ")
        footer.setObjectName("footer")
        bottom.addWidget(footer)
        outer.addLayout(bottom)

        self.set_theme(self.theme, save=False)
        self.show_category("Все приложения")
        self.update_selected_count()
        self.fade_in(root)

    def set_theme(self, theme, save=True):
        self.theme = theme
        self.theme_light.setChecked(theme == "light")
        self.theme_dark.setChecked(theme == "dark")
        if save:
            self.settings.setValue("theme", theme)
        if theme == "dark":
            colors = {
                "window": "#171a21", "surface": "#202630", "surface2": "#252e3a",
                "text": "#edf2fa", "muted": "#a0adbf", "border": "#303b4b",
                "accent": "#72aaff", "accent_bg": "#263d5e", "hover": "#2a394d",
                "input": "#1b222d", "tag": "#303b4b", "progress": "#303b4b"
            }
        else:
            colors = {
                "window": "#f3f6fb", "surface": "#ffffff", "surface2": "#f8fafd",
                "text": "#202a38", "muted": "#738096", "border": "#e2e8f0",
                "accent": "#1768d2", "accent_bg": "#e8f1ff", "hover": "#f0f6ff",
                "input": "#f8fafd", "tag": "#edf1f7", "progress": "#e8edf4"
            }
        c = colors
        self.setStyleSheet(f"""
            QWidget#root, QWidget {{ background: {c['window']}; color: {c['text']}; font-family: "Segoe UI"; font-size: 10pt; }}
            QLabel#brand {{ color: {c['accent']}; font-size: 25pt; font-weight: 800; letter-spacing: 2px; }}
            QLabel#brandSub, QLabel#sideCaption {{ color: {c['muted']}; font-size: 8pt; font-weight: 700; letter-spacing: 1px; }}
            QLabel#version, QLabel#selectedPill {{ background: {c['accent_bg']}; color: {c['accent']}; border-radius: 12px; padding: 8px 13px; font-weight: 700; }}
            QFrame#hero {{ background: {c['accent_bg']}; border: 1px solid {c['border']}; border-radius: 18px; }}
            QLabel#heroTitle {{ color: {c['text']}; font-size: 18pt; font-weight: 750; }}
            QLabel#muted {{ color: {c['muted']}; }}
            QFrame#sidebar, QFrame#panel, QFrame#statusPanel {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 16px; }}
            QLabel#sideNote {{ color: {c['muted']}; font-size: 8pt; padding: 8px; }}
            QPushButton {{ background: {c['surface']}; color: {c['text']}; border: 1px solid {c['border']}; border-radius: 10px; padding: 9px 13px; font-weight: 600; }}
            QPushButton:hover {{ background: {c['hover']}; border-color: {c['accent']}; }}
            QPushButton:checked {{ background: {c['accent_bg']}; color: {c['accent']}; border-color: {c['accent']}; }}
            QPushButton#categoryButton {{ text-align: left; border: 0; background: transparent; padding: 9px 10px; color: {c['muted']}; }}
            QPushButton#categoryButton:hover {{ background: {c['hover']}; color: {c['accent']}; }}
            QPushButton#categoryButton:checked {{ background: {c['accent_bg']}; color: {c['accent']}; font-weight: 700; }}
            QPushButton#primary {{ background: {c['accent']}; color: white; border: 0; border-radius: 12px; padding: 12px 22px; font-weight: 800; }}
            QPushButton#primary:hover {{ background: #347fe0; }}
            QPushButton:disabled {{ background: {c['progress']}; color: {c['muted']}; }}
            QLabel#sectionTitle {{ color: {c['text']}; font-size: 16pt; font-weight: 750; }}
            QFrame#appCard {{ background: {c['surface2']}; border: 1px solid {c['border']}; border-radius: 12px; }}
            QFrame#appCard:hover {{ background: {c['hover']}; border: 1px solid {c['accent']}; }}
            QCheckBox#appCheck {{ spacing: 10px; font-weight: 600; padding: 5px; }}
            QCheckBox::indicator {{ width: 19px; height: 19px; }}
            QCheckBox::indicator:unchecked {{ background: {c['surface']}; border: 1px solid {c['muted']}; border-radius: 5px; }}
            QCheckBox::indicator:checked {{ background: {c['accent']}; border: 1px solid {c['accent']}; border-radius: 5px; }}
            QLabel#tag {{ background: {c['tag']}; color: {c['muted']}; border-radius: 8px; padding: 4px 8px; font-size: 8pt; }}
            QProgressBar {{ background: {c['progress']}; border: 0; border-radius: 5px; height: 9px; }}
            QProgressBar::chunk {{ background: {c['accent']}; border-radius: 5px; }}
            QTextEdit {{ background: {c['input']}; border: 1px solid {c['border']}; border-radius: 10px; padding: 7px; color: {c['text']}; }}
            QScrollArea {{ background: transparent; border: 0; }}
            QLabel#footer {{ color: {c['muted']}; font-size: 8pt; letter-spacing: .5px; }}
        """)

    def fade_in(self, widget):
        effect = QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(effect)
        animation = QPropertyAnimation(effect, b"opacity", self)
        animation.setDuration(360)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)
        self._animations.append(animation)

    def show_category(self, category):
        """Переключает категорию синхронно, без конкурирующих анимаций."""
        self.current_category = category
        self.category_title.setText(category)
        for name, button in self.category_buttons.items():
            button.setChecked(name == category)
        for card in self.app_cards:
            visible = category == "Все приложения" or card.property("category") == category
            card.setVisible(visible)
        self.scroll.verticalScrollBar().setValue(0)
        self.category_select_button.setEnabled(category != "Все приложения")
        self.category_clear_button.setEnabled(category != "Все приложения")

    def set_category_selection(self, checked):
        """Меняет выбор только у приложений открытой категории."""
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
        self.log.append(f"\\nГотово. Установлено: {installed}. Открыто официальных страниц: {manual}. Ошибок: {failed}.")
        QMessageBox.information(
            self, "SEKTANT Installer",
            f"Обработка завершена.\\nУстановлено автоматически: {installed}\\nОткрыто официальных страниц: {manual}\\nОшибок: {failed}\\n\\nПри желании настройте приложения по умолчанию."
        )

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
