
from .pyqt_importer import *

class LoginWidget(QWidget):
    def __init__(self, connect_callback):
        super().__init__()
        self.connect_callback = connect_callback
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        
        title = QLabel("PLC HMI 연결 설정")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 16pt; font-weight: bold; margin-bottom: 20px;")
        layout.addWidget(title)
        
        form_layout = QGridLayout()
        self.entries = {}
        
        # 기본값 설정
        defaults = {
            'plc_ip': '192.168.1.101', 'pc_ip': '192.168.1.127',
            'status_port': '2450', 'ack_port': '2451', 'command_port': '2452'
        }
        
        row = 0
        for key, val in defaults.items():
            form_layout.addWidget(QLabel(key.upper().replace('_', ' ') + ":"), row, 0)
            entry = QLineEdit(val)
            self.entries[key] = entry
            form_layout.addWidget(entry, row, 1)
            row += 1
            
        layout.addLayout(form_layout)
        
        self.chk_test_mode = QCheckBox("테스트 모드 (Localhost / 127.0.0.1)")
        self.chk_test_mode.setChecked(True)
        self.chk_test_mode.stateChanged.connect(self.on_toggle_test)
        layout.addWidget(self.chk_test_mode)
        
        self.on_toggle_test(Qt.Checked) # 초기값 적용
        
        btn_next = QPushButton("다음 (태그 편집)")
        btn_next.setStyleSheet("background-color: #0078d7; color: white; font-weight: bold; padding: 12px;")
        btn_next.clicked.connect(self.on_connect)
        layout.addWidget(btn_next)
        
        self.setLayout(layout)

    def on_toggle_test(self, state):
        if state == Qt.Checked:
            self.entries['plc_ip'].setText('127.0.0.1')
            self.entries['pc_ip'].setText('127.0.0.1') # 혹은 0.0.0.0
        else:
            self.entries['plc_ip'].setText('192.168.1.101')
            self.entries['pc_ip'].setText('192.168.1.127')

    def on_connect(self):
        try:
            config = {k: v.text() for k, v in self.entries.items()}
            for p in ['status_port', 'ack_port', 'command_port']:
                config[p] = int(config[p])
            self.connect_callback(config)
        except ValueError:
            QMessageBox.warning(self, "입력 오류", "포트 번호는 숫자여야 합니다.")
