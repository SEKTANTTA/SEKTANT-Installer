import sys
import os
import subprocess
from PySide6.QtCore import QThread, Signal, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QCheckBox, QGroupBox, QScrollArea, QTextEdit,
    QMessageBox, QProgressBar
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
                self.log.emit("Автоматический пакет пока не подтверждён. Открываю официальный сайт для ручной установки.")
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
        self.resize(960, 720)
        self.checkboxes = []
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        header = QLabel("SEKTANT  /  INSTALLER")
        header.setObjectName("header")
        layout.addWidget(header)
        subtitle = QLabel("Портативный установщик программ для Windows 10 и 11")
        subtitle.setObjectName("subtitle")
        layout.addWidget(subtitle)

        actions = QHBoxLayout()
        self.all_button = QPushButton("Выбрать всё")
        self.all_button.clicked.connect(lambda: self.set_all(True))
        self.none_button = QPushButton("Снять выбор")
        self.none_button.clicked.connect(lambda: self.set_all(False))
        actions.addWidget(self.all_button)
        actions.addWidget(self.none_button)
        actions.addStretch()
        defaults = QPushButton("Приложения по умолчанию")
        defaults.clicked.connect(self.open_default_apps)
        actions.addWidget(defaults)
        activation = QPushButton("Активация Windows")
        activation.clicked.connect(self.open_activation)
        actions.addWidget(activation)
        layout.addLayout(actions)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        catalog = QWidget()
        catalog_layout = QVBoxLayout(catalog)
        categories = []
        for app in APPS:
            if app["category"] not in categories:
                categories.append(app["category"])
        for category in categories:
            group = QGroupBox(category)
            group_layout = QVBoxLayout(group)
            for app in [item for item in APPS if item["category"] == category]:
                cb = QCheckBox(app["name"])
                cb.setProperty("app_data", app)
                self.checkboxes.append(cb)
                group_layout.addWidget(cb)
            catalog_layout.addWidget(group)
        catalog_layout.addStretch()
        scroll.setWidget(catalog)
        layout.addWidget(scroll, 1)

        self.progress = QProgressBar()
        self.progress.setValue(0)
        layout.addWidget(self.progress)
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setPlaceholderText("Здесь появится журнал установки…")
        self.log.setMaximumHeight(150)
        layout.addWidget(self.log)
        bottom = QHBoxLayout()
        self.install_button = QPushButton("УСТАНОВИТЬ ВЫБРАННОЕ")
        self.install_button.setObjectName("primary")
        self.install_button.clicked.connect(self.start_install)
        bottom.addWidget(self.install_button)
        update_button = QPushButton("Проверить обновления")
        update_button.clicked.connect(self.check_updates)
        bottom.addWidget(update_button)
        layout.addLayout(bottom)
        footer = QLabel(f"SEKTANT Installer v{__version__}  •  Только проверенные источники  •  Без рекламы")
        footer.setObjectName("footer")
        layout.addWidget(footer)
        self.setStyleSheet("""
            QWidget { background:#111318; color:#e8eaf0; font-family:Segoe UI; font-size:10pt; }
            QLabel#header { color:#54d6ff; font-size:23pt; font-weight:800; letter-spacing:2px; }
            QLabel#subtitle, QLabel#footer { color:#9299a8; }
            QGroupBox { border:1px solid #303642; border-radius:9px; margin-top:12px; padding:12px; font-weight:700; color:#64d9ff; }
            QGroupBox::title { subcontrol-origin:margin; left:12px; padding:0 6px; }
            QCheckBox { padding:5px; spacing:9px; }
            QCheckBox::indicator { width:17px; height:17px; }
            QPushButton { background:#252b36; border:1px solid #3a4352; border-radius:7px; padding:10px 14px; }
            QPushButton:hover { border-color:#53cfff; background:#303949; }
            QPushButton#primary { background:#087fa8; border:0; color:white; font-weight:800; }
            QPushButton#primary:hover { background:#079acb; }
            QPushButton:disabled { color:#687080; background:#1b1e25; }
            QTextEdit { background:#0b0d11; border:1px solid #303642; border-radius:7px; }
            QProgressBar { background:#202530; border:0; border-radius:5px; height:12px; text-align:center; }
            QProgressBar::chunk { background:#20bde9; border-radius:5px; }
            QScrollArea { border:0; }
        """)

    def set_all(self, checked):
        for checkbox in self.checkboxes:
            checkbox.setChecked(checked)

    def open_default_apps(self):
        QDesktopServices.openUrl(QUrl("ms-settings:defaultapps"))

    def open_activation(self):
        # Штатная диагностика Microsoft: slmgr.vbs /xpr только показывает срок/состояние активации.
        try:
            system_root = os.environ.get("SystemRoot", r"C:\\Windows")
            script = os.path.join(system_root, "System32", "slmgr.vbs")
            result = subprocess.run(
                ["cscript.exe", "//Nologo", script, "/xpr"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=20,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            details = (result.stdout or result.stderr or "").strip()
            if not details:
                details = "Windows не вернула сведения о состоянии лицензии."
        except Exception as exc:
            details = f"Не удалось получить состояние активации: {exc}"

        QMessageBox.information(
            self,
            "Состояние активации Windows",
            f"{details}\n\n"
            "Для активации используйте действующий ключ продукта или цифровую лицензию. "
            "В настройках можно изменить ключ продукта или запустить устранение неполадок.\n\n"
            "SEKTANT Installer использует только штатные средства Windows и не запускает сторонние активаторы."
        )
        QDesktopServices.openUrl(QUrl("ms-settings:activation"))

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
        self.worker = InstallWorker(selected)
        self.worker.log.connect(self.log.append)
        self.worker.progress.connect(self.progress.setValue)
        self.worker.open_requested.connect(lambda url: QDesktopServices.openUrl(QUrl(url)))
        self.worker.finished_summary.connect(self.install_finished)
        self.worker.start()

    def install_finished(self, installed, manual, failed):
        self.install_button.setEnabled(True)
        self.log.append(f"\nГотово. Установлено: {installed}. Открыто официальных страниц: {manual}. Ошибок: {failed}.")
        QMessageBox.information(
            self, "SEKTANT Installer",
            f"Обработка завершена.\nУстановлено автоматически: {installed}\nОткрыто официальных страниц: {manual}\nОшибок: {failed}\n\nПри желании настройте приложения по умолчанию."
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
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
