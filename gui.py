import sys
import requests
from PyQt5.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout,
                             QLineEdit, QPushButton, QLabel, QListWidget,
                             QMessageBox, QFrame, QListWidgetItem)
from PyQt5.QtGui import QFont, QColor
from PyQt5.QtCore import Qt


class PhotoCenterClientApp(QWidget):
    def __init__(self):
        super().__init__()
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle('Личный кабинет ИСФ')
        self.setMinimumSize(500, 450)
        self.setStyleSheet("background-color: #f5f5f5;")

        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(20, 20, 20, 20)

        # Блок авторизации
        auth_frame = QFrame()
        auth_frame.setStyleSheet("background-color: white; border-radius: 8px; padding: 10px;")
        auth_layout = QHBoxLayout(auth_frame)

        self.lbl_phone = QLabel('Номер телефона:')
        self.lbl_phone.setFont(QFont('Arial', 10))

        self.phone_input = QLineEdit()
        self.phone_input.setPlaceholderText('+79001234567')
        self.phone_input.setStyleSheet("padding: 6px; border: 1px solid #ccc; border-radius: 4px;")

        self.btn_login = QPushButton('Найти профиль')
        self.btn_login.setStyleSheet("""
            QPushButton { background-color: #007bff; color: white; padding: 6px 12px; border-radius: 4px; font-weight: bold; }
            QPushButton:hover { background-color: #0056b3; }
        """)
        self.btn_login.clicked.connect(self.fetch_profile_data)

        auth_layout.addWidget(self.lbl_phone)
        auth_layout.addWidget(self.phone_input)
        auth_layout.addWidget(self.btn_login)
        main_layout.addWidget(auth_frame)

        main_layout.addSpacing(15)

        #блок информации о клиенте
        self.info_card = QFrame()
        self.info_card.setStyleSheet("background-color: #e9ecef; border-radius: 8px; padding: 15px;")
        info_layout = QVBoxLayout(self.info_card)

        self.lbl_client_name = QLabel('Пожалуйста, авторизуйтесь для просмотра профиля.')
        self.lbl_client_name.setFont(QFont('Arial', 11, QFont.Bold))
        self.lbl_client_name.setWordWrap(True)
        info_layout.addWidget(self.lbl_client_name)

        main_layout.addWidget(self.info_card)
        main_layout.addSpacing(15)

        #список заказов
        self.lbl_orders_title = QLabel('История и статусы заказов:')
        self.lbl_orders_title.setFont(QFont('Arial', 10, QFont.Bold))
        main_layout.addWidget(self.lbl_orders_title)

        self.orders_list = QListWidget()
        self.orders_list.setStyleSheet(
            "background-color: white; border: 1px solid #ccc; border-radius: 6px; padding: 5px;")
        main_layout.addWidget(self.orders_list)

        self.setLayout(main_layout)

    def fetch_profile_data(self):
        phone = self.phone_input.text().strip()
        if not phone:
            QMessageBox.warning(self, 'Внимание', 'Поле ввода телефона не может быть пустым!')
            return

        try:
            response = requests.get(f"http://127.0.0.1:8000/api/clients/profile/{phone}", timeout=5)

            if response.status_code == 404:
                QMessageBox.critical(self, 'Ошибка сервера', 'Клиент с таким номером не зарегистрирован в ИСФ.')
                return

            if response.status_code != 200:
                QMessageBox.critical(self, 'Ошибка', 'Не удалось получить данные с сервера.')
                return

            data = response.json()
            profile = data["profile"]
            orders = data["orders"]

            #отображение карточки клиента
            self.lbl_client_name.setText(
                f"ФИО: {profile['last_name']} {profile['first_name']}\n"
                f"Статус аккаунта: {profile['type']} (Ваша скидка: {profile['discount']}%)"
            )

            #рендеринг списка заказов
            self.orders_list.clear()
            if not orders:
                self.orders_list.addItem("У данного клиента пока нет оформленных заказов.")
                return

            for order in orders:
                urgency_marker = "[СРОЧНО] " if order["urgency"] else ""
                item_text = f"{urgency_marker}Заказ #{order['id']} от {order['date']} | Статус: {order['status'].upper()}"

                list_item = QListWidgetItem(item_text)

                #визуально выделяем срочные заказы цветом текста
                if order["urgency"]:
                    list_item.setForeground(QColor("#d9534f"))
                else:
                    list_item.setForeground(QColor("#333333"))

                self.orders_list.addItem(list_item)

        except requests.exceptions.ConnectionError:
            QMessageBox.critical(self, 'Сбой сети',
                                 'Не удалось связаться с сервером ИСФ.\nЗапустите main.py перед открытием GUI.')


if __name__ == '__main__':
    app = QApplication(sys.argv)
    client_window = PhotoCenterClientApp()
    client_window.show()
    sys.exit(app.exec_())