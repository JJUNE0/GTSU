import sys
import socket
import struct
import threading
import time
import json
import queue
import os
import csv
from collections import deque
import numpy as np

# --- PyQt5 임포트 ---
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QGridLayout, QLabel, QLineEdit, 
                             QPushButton, QCheckBox, QRadioButton, QGroupBox, 
                             QTabWidget, QTextEdit, QTableWidget, QTableWidgetItem,
                             QHeaderView, QSplitter, QComboBox, QSlider, QMessageBox)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QObject
from PyQt5.QtGui import QIntValidator

# --- Agent 모듈 임포트 시도 ---
try:
    from agent import AgentController
    AGENT_AVAILABLE = True
except ImportError:
    print("경고: agent.py 파일을 찾을 수 없습니다. AI 에이전트 탭이 비활성화됩니다.")
    AGENT_AVAILABLE = False

# --- Matplotlib 임포트 (Qt 백엔드) ---
try:
    import matplotlib
    matplotlib.use("Qt5Agg")
    from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
    from matplotlib.figure import Figure
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False
    print("경고: matplotlib 라이브러리를 찾을 수 없습니다.")

# --- 0. 상수 정의 ---
CONFIG_FILE = 'config.json'

# --- 1. 헬퍼 함수 ---
def recv_all(sock, n):
    data = b''
    while len(data) < n:
        packet = sock.recv(n - len(data))
        if not packet:
            return None
        data += packet
    return data

# --- 2. 메인 컨트롤러 클래스 (로직 유지, UI 연결부 변경) ---
class AppController(QObject):
    """
    HMI 애플리케이션의 모든 로직을 총괄합니다.
    PyQt의 시그널/슬롯 시스템과 통합하기 위해 QObject를 상속받을 수도 있으나,
    기존 로직 유지를 위해 Queue+Timer 방식을 사용합니다.
    """
    def __init__(self):
        super().__init__()
        self.config = {}
        self.g_ui_queue = queue.Queue()
        self.g_data_lock = threading.Lock()
        
        self.g_log_queue = queue.Queue()
        self.log_thread = None
        self.is_logging = False
        
        self.g_latest_plc_status = {} 
        self.g_latest_pc_command = {}

        self.agent_instance = None
        
        # GUI 참조 (나중에 설정됨)
        self.main_window = None

    def set_window(self, window):
        self.main_window = window

    def start_system(self, full_config):
        """설정값으로 시스템 시작"""
        self.config = full_config
        
        # 초기 커맨드 설정
        self.g_latest_pc_command = {
            tag['name']: tag.get('default', 0) 
            for tag in self.config.get('pc_to_plc_tags', [])
        }
        
        self.start_tcp_threads()
        
        # 타이머로 큐 폴링 시작 (UI 스레드에서 실행됨)
        self.poll_timer = QTimer()
        self.poll_timer.timeout.connect(self.poll_queue)
        self.poll_timer.start(100) # 100ms 간격

    def start_tcp_threads(self):
        plc_to_pc_tags = self.config.get('plc_to_pc_tags', [])
        pc_to_plc_tags = self.config.get('pc_to_plc_tags', [])
        
        t_recv = threading.Thread(target=self.thread_status_receiver, args=(plc_to_pc_tags,), daemon=True)
        t_send = threading.Thread(target=self.thread_command_sender, args=(pc_to_plc_tags,), daemon=True)
        t_recv.start()
        t_send.start()
        
    def poll_queue(self):
        """큐를 확인하여 UI 업데이트 시그널을 보냄"""
        try:
            while True:
                msg = self.g_ui_queue.get_nowait()
                if msg.get("type") == "error":
                    if self.main_window:
                        QMessageBox.critical(self.main_window, "치명적 오류", msg.get("data"))
                    self.on_closing()
                    return
                
                if self.main_window:
                    self.main_window.handle_queue_msg(msg)
        except queue.Empty:
            pass

    def send_command_to_plc(self, command_dict, log_source="Manual UI"):
        with self.g_data_lock:
            self.g_latest_pc_command.update(command_dict)
        
        log_msg = f"지령 전송 ({log_source}) -> {command_dict}"
        self.g_ui_queue.put({"type": "log", "data": log_msg})

    # --- CSV 로깅 ---
    def start_logging(self, filename):
        if self.is_logging: return
        self.is_logging = True
        pc_tags = self.config.get('pc_to_plc_tags', [])
        plc_tags = self.config.get('plc_to_pc_tags', [])
        self.log_thread = threading.Thread(target=self.thread_data_logger, args=(filename, pc_tags, plc_tags), daemon=True)
        self.log_thread.start()
        self.g_ui_queue.put({"type": "log", "data": f"CSV 로깅 시작: {filename}"})

    def stop_logging(self):
        if not self.is_logging: return
        self.is_logging = False
        self.g_log_queue.put(None)
        self.log_thread = None
        self.g_ui_queue.put({"type": "log", "data": "CSV 로깅 중지됨."})

    def thread_data_logger(self, filename, pc_tags, plc_tags):
        plc_headers = [tag['name'] for tag in plc_tags]
        pc_headers = [tag['name'] for tag in pc_tags]
        headers = ['timestamp'] + plc_headers + pc_headers
        
        try:
            with open(filename, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(headers)
                while True:
                    log_data = self.g_log_queue.get()
                    if log_data is None: break
                    (timestamp, s_t, a_t) = log_data
                    s_values = [s_t.get(tag, None) for tag in plc_headers]
                    a_values = [a_t.get(tag, None) for tag in pc_headers]
                    writer.writerow([timestamp] + s_values + a_values)
        except Exception as e:
            self.g_ui_queue.put({"type": "log", "data": f"로깅 오류: {e}"})

    # --- TCP 스레드 (기존 로직 유지) ---
    def thread_status_receiver(self, plc_to_pc_tags):
        host_ip = self.config.get('pc_ip', '127.0.0.1')
        host_port = self.config.get('status_port', 2450)
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host_ip, host_port))
        except Exception as e:
            self.g_ui_queue.put({"type": "error", "data": f"Bind Fail: {e}"})
            return
        s.listen(1)
        self.g_ui_queue.put({"type": "log", "data": f"PLC 접속 대기 중... (@ {host_port})"})

        while True:
            try:
                conn, addr = s.accept()
                self.g_ui_queue.put({"type": "log", "data": f"PLC ({addr}) 연결됨."})
                self.g_ui_queue.put({"type": "connection", "port": host_port, "status": True})
                with conn:
                    while True:
                        data = recv_all(conn, 100)
                        if not data:
                            self.g_ui_queue.put({"type": "connection", "port": host_port, "status": False})
                            break
                        parsed = {}
                        try:
                            for tag in plc_to_pc_tags:
                                val = struct.unpack_from(tag['format'], data, tag['offset'])[0]
                                parsed[tag['name']] = val
                        except: continue
                        with self.g_data_lock:
                            self.g_latest_plc_status = parsed.copy()
                        self.g_ui_queue.put({"type": "plc_status", "data": parsed})
            except:
                time.sleep(1)

    def thread_command_sender(self, pc_to_plc_tags):
        plc_ip = self.config.get('plc_ip', '127.0.0.1')
        plc_port = self.config.get('command_port', 2452)
        packet_buffer = bytearray(100)
        
        current_cmd = {}
        for tag in pc_to_plc_tags:
            val = tag.get('default', 0)
            current_cmd[tag['name']] = val
            try: struct.pack_into(tag['format'], packet_buffer, tag['offset'], val)
            except: pass
            
        last_sent = current_cmd.copy()
        with self.g_data_lock:
            self.g_latest_pc_command = current_cmd.copy()

        while True:
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.connect((plc_ip, plc_port))
                self.g_ui_queue.put({"type": "connection", "port": plc_port, "status": True})
                with s:
                    while True:
                        new_data = False
                        with self.g_data_lock:
                            if self.g_latest_pc_command != last_sent:
                                current_cmd = self.g_latest_pc_command.copy()
                                last_sent = current_cmd.copy()
                                new_data = True
                        if new_data:
                            for tag in pc_to_plc_tags:
                                name = tag['name']
                                if name in current_cmd:
                                    struct.pack_into(tag['format'], packet_buffer, tag['offset'], current_cmd[name])
                            s.sendall(packet_buffer)
                        time.sleep(0.01)
            except:
                self.g_ui_queue.put({"type": "connection", "port": plc_port, "status": False})
                time.sleep(5)

    def on_closing(self):
        if self.agent_instance:
            self.agent_instance.stop()
        self.stop_logging()
        print("HMI 종료")

# --- 3. GUI 클래스들 (PyQt) ---

class LoginWidget(QWidget):
    def __init__(self, connect_callback):
        super().__init__()
        self.connect_callback = connect_callback
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        
        title = QLabel("PLC HMI 연결 설정")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 16pt; font-weight: bold;")
        layout.addWidget(title)
        
        form_layout = QGridLayout()
        self.entries = {}
        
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
        
        self.chk_test_mode = QCheckBox("테스트 모드 (localhost / 127.0.0.1)")
        self.chk_test_mode.setChecked(True)
        self.chk_test_mode.stateChanged.connect(self.on_toggle_test)
        layout.addWidget(self.chk_test_mode)
        self.on_toggle_test(Qt.Checked) # 초기 적용
        
        btn_next = QPushButton("다음 (태그 편집)")
        btn_next.setStyleSheet("background-color: #0078d7; color: white; font-weight: bold; padding: 10px;")
        btn_next.clicked.connect(self.on_connect)
        layout.addWidget(btn_next)
        
        self.setLayout(layout)

    def on_toggle_test(self, state):
        if state == Qt.Checked:
            self.entries['plc_ip'].setText('127.0.0.1')
            self.entries['pc_ip'].setText('127.0.0.1')
        else:
            self.entries['plc_ip'].setText('192.168.1.101')
            self.entries['pc_ip'].setText('192.168.1.127')

    def on_connect(self):
        try:
            config = {k: v.text() for k, v in self.entries.items()}
            # 포트 숫자로 변환
            for p in ['status_port', 'ack_port', 'command_port']:
                config[p] = int(config[p])
            self.connect_callback(config)
        except ValueError:
            QMessageBox.warning(self, "오류", "포트 번호는 숫자여야 합니다.")

class TagEditorWidget(QWidget):
    def __init__(self, config_data, start_callback):
        super().__init__()
        self.ip_config = config_data
        self.start_callback = start_callback
        self.tag_maps = self.load_config()
        self.init_ui()

    def load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r') as f: return json.load(f)
            except: pass
        # 기본값 리턴
        return {
            "plc_to_pc_tags": [
                {"name": "trolleyDir", "type": "INT", "format": "<h", "offset": 0, "size": 2, "default": 1},
                {"name": "hoistDir", "type": "INT", "format": "<h", "offset": 2, "size": 2, "default": 1},
                {"name": "gantryDir", "type": "INT", "format": "<h", "offset": 4, "size": 2, "default": 1},
                {"name": "trolleyPos", "type": "REAL", "format": "<f", "offset": 20, "size": 4, "default": 0.0},
                {"name": "hoistPos", "type": "REAL", "format": "<f", "offset": 24, "size": 4, "default": 0.0},
                {"name": "trolleySpeed", "type": "INT", "format": "<h", "offset": 32, "size": 2, "default": 0},
                {"name": "hoistSpeed", "type": "INT", "format": "<h", "offset": 34, "size": 2, "default": 0}
            ],
            "pc_to_plc_tags": [
                {"name": "trolleyDir", "type": "INT", "format": "<h", "offset": 0, "size": 2, "default": 1},
                {"name": "trolleySpeed", "type": "INT", "format": "<h", "offset": 4, "size": 2, "default": 0},
                {"name": "hoistDir", "type": "INT", "format": "<h", "offset": 6, "size": 2, "default": 1},
                {"name": "hoistSpeed", "type": "INT", "format": "<h", "offset": 10, "size": 2, "default": 0}
            ]
        }

    def init_ui(self):
        layout = QVBoxLayout()
        
        splitter = QSplitter(Qt.Horizontal)
        
        # PLC -> PC Table
        grp1 = QGroupBox("PLC -> PC (상태 수신)")
        l1 = QVBoxLayout()
        self.tbl_plc = self.create_table(self.tag_maps['plc_to_pc_tags'])
        l1.addWidget(self.tbl_plc)
        grp1.setLayout(l1)
        
        # PC -> PLC Table
        grp2 = QGroupBox("PC -> PLC (지령 송신)")
        l2 = QVBoxLayout()
        self.tbl_pc = self.create_table(self.tag_maps['pc_to_plc_tags'])
        l2.addWidget(self.tbl_pc)
        grp2.setLayout(l2)
        
        splitter.addWidget(grp1)
        splitter.addWidget(grp2)
        layout.addWidget(splitter)
        
        # Buttons
        btn_layout = QHBoxLayout()
        btn_save = QPushButton("설정 저장 (JSON)")
        btn_save.clicked.connect(self.save_config)
        btn_reset = QPushButton("기본값 복원")
        btn_reset.clicked.connect(self.reset_config)
        btn_start = QPushButton("HMI 시작")
        btn_start.setStyleSheet("background-color: #0078d7; color: white; padding: 8px;")
        btn_start.clicked.connect(self.on_start)
        
        btn_layout.addWidget(btn_save)
        btn_layout.addWidget(btn_reset)
        btn_layout.addStretch()
        btn_layout.addWidget(btn_start)
        layout.addLayout(btn_layout)
        
        self.setLayout(layout)

    def create_table(self, tags):
        table = QTableWidget()
        cols = ['Name', 'Type', 'Format', 'Offset', 'Size', 'Default']
        table.setColumnCount(len(cols))
        table.setHorizontalHeaderLabels(cols)
        table.setRowCount(len(tags))
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        
        for i, tag in enumerate(tags):
            table.setItem(i, 0, QTableWidgetItem(str(tag['name'])))
            table.setItem(i, 1, QTableWidgetItem(str(tag['type'])))
            table.setItem(i, 2, QTableWidgetItem(str(tag['format'])))
            table.setItem(i, 3, QTableWidgetItem(str(tag['offset'])))
            table.setItem(i, 4, QTableWidgetItem(str(tag['size'])))
            table.setItem(i, 5, QTableWidgetItem(str(tag.get('default', ''))))
        return table

    def save_config(self):
        try:
            with open(CONFIG_FILE, 'w') as f:
                json.dump(self.tag_maps, f, indent=2)
            QMessageBox.information(self, "성공", "저장되었습니다.")
        except Exception as e:
            QMessageBox.critical(self, "오류", str(e))

    def reset_config(self):
        if os.path.exists(CONFIG_FILE):
            os.remove(CONFIG_FILE)
        self.tag_maps = self.load_config()
        # UI Refresh would go here (skipped for brevity, just restart recommended)
        QMessageBox.information(self, "알림", "초기화되었습니다. 재시작하면 적용됩니다.")

    def on_start(self):
        self.ip_config.update(self.tag_maps)
        self.start_callback(self.ip_config)

# --- 메인 HMI 위젯 ---
class MainHmiWidget(QWidget):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.controller.set_window(self)
        
        self.status_labels = {} # TagName: QLabel
        self.control_vars = {}  # TagName: (QButtonGroup/Value) - simplified
        self.connection_labels = {} # Port: QLabel
        
        # Plotting Data
        self.plot_data = {}
        if MATPLOTLIB_AVAILABLE:
            self.init_plot_data()
            
        self.agent_running = False
        
        self.init_ui()
        self.setup_keyboard()
        
        if MATPLOTLIB_AVAILABLE:
            self.plot_timer = QTimer()
            self.plot_timer.timeout.connect(self.update_plots)
            self.plot_timer.start(250)

    def init_plot_data(self):
        self.plot_start_time = time.time()
        keys = ['time', 'trolleyPos', 'trolleySpeed', 'hoistPos', 'hoistSpeed', 
                'trolleySpeed_target', 'hoistSpeed_target']
        for k in keys:
            self.plot_data[k] = deque(maxlen=100)

    def init_ui(self):
        layout = QVBoxLayout()
        
        # 1. Top Status Bar
        status_bar = QHBoxLayout()
        for port_name, port_num in [('PLC Status', 'status_port'), ('PC Cmd', 'command_port')]:
            port = self.controller.config[port_num]
            status_bar.addWidget(QLabel(f"{port_name}({port}):"))
            lbl = QLabel("끊어짐")
            lbl.setStyleSheet("color: red; font-weight: bold;")
            self.connection_labels[port] = lbl
            status_bar.addWidget(lbl)
        status_bar.addStretch()
        layout.addLayout(status_bar)
        
        # 2. Tabs
        tabs = QTabWidget()
        
        # Tab 1: Control & Status
        tab_ctrl = QWidget()
        ctrl_layout = QGridLayout()
        
        # Left: Control Panel
        box_cmd = QGroupBox("PC -> PLC (수동 지령)")
        v_cmd = QVBoxLayout()
        self.create_manual_controls(v_cmd)
        box_cmd.setLayout(v_cmd)
        ctrl_layout.addWidget(box_cmd, 0, 0)
        
        # Right: Status Panel
        box_stat = QGroupBox("PLC -> PC (상태)")
        v_stat = QGridLayout()
        r = 0
        for tag in self.controller.config['plc_to_pc_tags']:
            v_stat.addWidget(QLabel(tag['name']), r, 0)
            lbl = QLabel("N/A")
            lbl.setStyleSheet("background-color: #eee; border: 1px solid #ccc; padding: 2px;")
            self.status_labels[tag['name']] = lbl
            v_stat.addWidget(lbl, r, 1)
            r += 1
        box_stat.setLayout(v_stat)
        ctrl_layout.addWidget(box_stat, 0, 1)
        
        # Bottom: Log Control & Text
        box_log = QGroupBox("로그 & CSV")
        l_log = QVBoxLayout()
        
        h_csv = QHBoxLayout()
        self.txt_filename = QLineEdit("plc_data.csv")
        self.chk_logging = QCheckBox("로깅 시작")
        self.chk_logging.stateChanged.connect(self.toggle_logging)
        h_csv.addWidget(QLabel("파일명:"))
        h_csv.addWidget(self.txt_filename)
        h_csv.addWidget(self.chk_logging)
        l_log.addLayout(h_csv)
        
        self.txt_log = QTextEdit()
        self.txt_log.setReadOnly(True)
        self.txt_log.setMaximumHeight(150)
        l_log.addWidget(self.txt_log)
        
        box_log.setLayout(l_log)
        ctrl_layout.addWidget(box_log, 1, 0, 1, 2)
        
        tab_ctrl.setLayout(ctrl_layout)
        tabs.addTab(tab_ctrl, "제어 / 상태")
        
        # Tab 2: Plot
        tab_plot = QWidget()
        if MATPLOTLIB_AVAILABLE:
            l_plot = QVBoxLayout()
            self.figure = Figure(figsize=(5, 4), dpi=100)
            self.canvas = FigureCanvas(self.figure)
            l_plot.addWidget(self.canvas)
            
            # Create subplots
            self.axs = {}
            self.lines = {}
            gs = self.figure.add_gridspec(2, 2)
            self.axs['tp'] = self.figure.add_subplot(gs[0, 0])
            self.axs['ts'] = self.figure.add_subplot(gs[0, 1])
            self.axs['hp'] = self.figure.add_subplot(gs[1, 0])
            self.axs['hs'] = self.figure.add_subplot(gs[1, 1])
            
            # Init Lines
            self.lines['tp'], = self.axs['tp'].plot([], [], 'r-')
            self.lines['ts_act'], = self.axs['ts'].plot([], [], 'b-', label='Actual')
            self.lines['ts_tgt'], = self.axs['ts'].plot([], [], 'r--', label='Target')
            self.lines['hp'], = self.axs['hp'].plot([], [], 'g-')
            self.lines['hs_act'], = self.axs['hs'].plot([], [], 'm-', label='Actual')
            self.lines['hs_tgt'], = self.axs['hs'].plot([], [], 'r--', label='Target')
            
            # Titles
            self.axs['tp'].set_title('Trolley Pos')
            self.axs['ts'].set_title('Trolley Speed')
            self.axs['hp'].set_title('Hoist Pos')
            self.axs['hs'].set_title('Hoist Speed')
            self.axs['ts'].legend()
            self.axs['hs'].legend()
            
            self.figure.tight_layout()
            tab_plot.setLayout(l_plot)
        else:
            l_plot = QVBoxLayout()
            l_plot.addWidget(QLabel("Matplotlib not installed"))
            tab_plot.setLayout(l_plot)
        tabs.addTab(tab_plot, "실시간 차트")
        
        # Tab 3: Agent
        tab_agent = QWidget()
        self.setup_agent_tab(tab_agent)
        tabs.addTab(tab_agent, "AI 에이전트")
        
        layout.addWidget(tabs)
        self.setLayout(layout)



    def create_manual_controls(self, parent_layout):
        self.sliders = {} 
        self.radios = {} 
        
        tags = {t['name']: t for t in self.controller.config['pc_to_plc_tags']}
        
        # --- 기존 슬라이더 생성 루프 ---
        for prefix in ['trolley', 'hoist']:
            tag_dir = f"{prefix}Dir"
            tag_spd = f"{prefix}Speed"
            if tag_dir not in tags or tag_spd not in tags: continue
            
            grp = QGroupBox(prefix.title())
            gl = QGridLayout()
            
            max_spd = 523 if prefix == 'trolley' else 314
            label_neg = "BWD" if prefix == 'trolley' else "DOWN"
            label_pos = "FWD" if prefix == 'trolley' else "UP"
            
            slider = QSlider(Qt.Horizontal)
            slider.setRange(-max_spd, max_spd)
            slider.setValue(0)
            slider.setTickInterval(int(max_spd / 5))
            slider.setTickPosition(QSlider.TicksBelow)
            
            lbl_val = QLabel("0 mm/s")
            lbl_val.setAlignment(Qt.AlignCenter)
            lbl_val.setFixedWidth(80)

            gl.addWidget(QLabel(label_neg), 0, 0)
            gl.addWidget(slider, 0, 1)
            gl.addWidget(QLabel(label_pos), 0, 2)
            gl.addWidget(lbl_val, 0, 3)
            
            slider.valueChanged.connect(
                lambda val, l=lbl_val, td=tag_dir, ts=tag_spd: self.send_signed_cmd(val, l, td, ts)
            )
            
            self.sliders[tag_spd] = slider
            
            grp.setLayout(gl)
            parent_layout.addWidget(grp)
            
        # --- [추가됨] RESET (전체 정지) 버튼 ---
        btn_reset = QPushButton("STOP / RESET (전체 정지)")
        # 빨간색 배경으로 눈에 띄게 스타일링
        btn_reset.setStyleSheet("""
            QPushButton {
                background-color: #d9534f; 
                color: white; 
                font-weight: bold; 
                font-size: 14px;
                padding: 10px;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #c9302c;
            }
            QPushButton:pressed {
                background-color: #ac2925;
            }
        """)
        btn_reset.clicked.connect(self.stop_all_controls)
        parent_layout.addWidget(btn_reset)

    def stop_all_controls(self):
        """
        [신규 메서드] 모든 슬라이더를 0으로 설정하여 장비를 정지시킵니다.
        """
        self.log("⚠️ 사용자 요청: 전체 정지 (RESET)")
        
        # 저장해둔 모든 슬라이더를 순회하며 값을 0으로 변경
        for tag_name, slider in self.sliders.items():
            # setValue(0)을 호출하면 연결된 valueChanged 시그널이 발생하여
            # 자동으로 send_signed_cmd(0, ...)이 실행되고 PLC로 속도 0이 전송됩니다.
            slider.setValue(0)

    def send_signed_cmd(self, val, label, tag_dir, tag_spd):
        """
        [신규 메서드] 슬라이더의 부호 있는 값(-500 ~ 500)을 받아서
        PLC가 이해하는 방향(Dir)과 속도(Speed)로 변환하여 전송
        """
        # 1. UI 라벨 업데이트 (예: "-500 mm/s")
        label.setText(f"{val} mm/s")
        
        # 2. 로직 변환
        # 음수면: Dir=2 (BWD/DOWN), 속도=절댓값
        # 양수면: Dir=1 (FWD/UP),   속도=절댓값
        direction = 2 if val < 0 else 1
        speed = abs(val)
        
        # 3. PLC로 두 태그를 묶어서 전송
        command_dict = {
            tag_dir: direction,
            tag_spd: speed
        }
        self.controller.send_command_to_plc(command_dict, "Slider(Signed)")

    def setup_agent_tab(self, tab):
        l = QVBoxLayout()
        
        form = QGridLayout()
        form.addWidget(QLabel("Model:"), 0, 0)
        self.cmb_model = QComboBox()
        self.cmb_model.addItems(["random_forest", "mlp"])
        form.addWidget(self.cmb_model, 0, 1)
        
        self.chk_aug = QCheckBox("Augmented Data")
        form.addWidget(self.chk_aug, 1, 0, 1, 2)
        
        l.addLayout(form)
        
        btn_start = QPushButton("AI 에이전트 시작")
        btn_start.setStyleSheet("color: blue; font-weight: bold; padding: 10px;")
        btn_start.clicked.connect(self.start_agent)
        
        btn_stop = QPushButton("AI 에이전트 중지")
        btn_stop.setStyleSheet("color: red; font-weight: bold; padding: 10px;")
        btn_stop.clicked.connect(self.stop_agent)
        
        l.addWidget(btn_start)
        l.addWidget(btn_stop)
        l.addStretch()
        
        if not AGENT_AVAILABLE:
            btn_start.setEnabled(False)
            l.addWidget(QLabel("Agent module not found"))
            
        tab.setLayout(l)
        
    def start_agent(self):
        if self.agent_running: return
        self.agent_running = True
        self.log("AI 에이전트 시작 요청...")
        
        # Disable Manual Controls
        for s in self.sliders.values(): s.setEnabled(False)
        for r_pair in self.radios.values(): 
            r_pair[0].setEnabled(False)
            r_pair[1].setEnabled(False)
            
        self.controller.agent_instance = AgentController(
            config_data=self.controller.config,
            model_name=self.cmb_model.currentText(),
            use_augmentation=self.chk_aug.isChecked(),
            ui_queue=self.controller.g_ui_queue
        )
        self.controller.agent_instance.start()

    def stop_agent(self):
        if not self.agent_running: return
        self.agent_running = False
        if self.controller.agent_instance:
            self.controller.agent_instance.stop()
            self.controller.agent_instance = None
            
        # Enable Manual Controls
        for s in self.sliders.values(): s.setEnabled(True)
        for r_pair in self.radios.values(): 
            r_pair[0].setEnabled(True)
            r_pair[1].setEnabled(True)
        self.log("AI 에이전트 중지됨.")

    def send_single_cmd(self, tag, value):
        self.controller.send_command_to_plc({tag: value}, "Slider/Radio")
        
    def toggle_logging(self, state):
        if state == Qt.Checked:
            fn = self.txt_filename.text()
            if not fn: 
                QMessageBox.warning(self, "오류", "파일명 입력 필요")
                self.chk_logging.setChecked(False)
                return
            self.controller.start_logging(fn)
        else:
            self.controller.stop_logging()

    def log(self, msg):
        # 너무 빈번한 로그 필터링
        if "Slider" in msg or "Manual" in msg: return
        
        timestamp = time.strftime("%H:%M:%S")
        self.txt_log.append(f"[{timestamp}] {msg}")

    def handle_queue_msg(self, msg):
        mtype = msg['type']
        if mtype == 'plc_status':
            self.update_status(msg['data'])
            if MATPLOTLIB_AVAILABLE: self.add_plot_data(msg['data'], None)
        elif mtype == 'ai_tick':
            self.update_status(msg['state'])
            self.log(f"[AI] Target: {msg['command']}")
            if MATPLOTLIB_AVAILABLE: self.add_plot_data(msg['state'], msg['command'])
        elif mtype == 'log':
            self.log(msg['data'])
        elif mtype == 'connection':
            self.update_connection(msg['port'], msg['status'])

    def update_status(self, data):
        for tag, val in data.items():
            if tag in self.status_labels:
                txt = f"{val:.2f}" if isinstance(val, float) else str(val)
                self.status_labels[tag].setText(txt)

    def update_connection(self, port, status):
        if port in self.connection_labels:
            lbl = self.connection_labels[port]
            lbl.setText("연결됨" if status else "끊어짐")
            lbl.setStyleSheet(f"color: {'green' if status else 'red'}; font-weight: bold;")

    # --- Plotting Logic ---
    def add_plot_data(self, state, command):
        # Extract Data
        t_pos = state.get('plc_trolley_pos', 0)
        t_spd = state.get('plc_trolley_speed', 0)
        if state.get('plc_trolley_dir', 1) == 2: t_spd = -t_spd
        
        h_pos = state.get('plc_hoist_pos', 0)
        h_spd = state.get('plc_hoist_speed', 0)
        if state.get('plc_hoist_dir', 1) == 2: h_spd = -h_spd
        
        t_tgt = np.nan
        h_tgt = np.nan
        if command:
            t_tgt = command.get('trolleySpeed', 0)
            if command.get('trolleyDir', 1) == 2: t_tgt = -t_tgt
            h_tgt = command.get('hoistSpeed', 0)
            if command.get('hoistDir', 1) == 2: h_tgt = -h_tgt
            
        self.plot_data['time'].append(time.time() - self.plot_start_time)
        self.plot_data['trolleyPos'].append(t_pos)
        self.plot_data['trolleySpeed'].append(t_spd)
        self.plot_data['hoistPos'].append(h_pos)
        self.plot_data['hoistSpeed'].append(h_spd)
        self.plot_data['trolleySpeed_target'].append(t_tgt)
        self.plot_data['hoistSpeed_target'].append(h_tgt)

    def update_plots(self):
        if len(self.plot_data['time']) < 2: return
        
        t = list(self.plot_data['time'])
        
        self.lines['tp'].set_data(t, list(self.plot_data['trolleyPos']))
        self.lines['ts_act'].set_data(t, list(self.plot_data['trolleySpeed']))
        self.lines['ts_tgt'].set_data(t, list(self.plot_data['trolleySpeed_target']))
        
        self.lines['hp'].set_data(t, list(self.plot_data['hoistPos']))
        self.lines['hs_act'].set_data(t, list(self.plot_data['hoistSpeed']))
        self.lines['hs_tgt'].set_data(t, list(self.plot_data['hoistSpeed_target']))
        
        for ax in self.axs.values():
            ax.relim()
            ax.autoscale_view()
            
        self.canvas.draw()

    # --- Keyboard Control (Optional) ---
    def setup_keyboard(self):
        # Key state management
        self.keys = {Qt.Key_Left: False, Qt.Key_Right: False, Qt.Key_Up: False, Qt.Key_Down: False}
        self.jog_timer = QTimer()
        self.jog_timer.timeout.connect(self.process_jog)
        self.jog_timer.start(100)

    def keyPressEvent(self, event):
        if event.key() in self.keys:
            self.keys[event.key()] = True

    def keyReleaseEvent(self, event):
        if event.key() in self.keys:
            self.keys[event.key()] = False
            
    def process_jog(self):
        if self.agent_running: return
        
        # Logic similar to original but simplified for PyQt structure
        # Needs to read current slider values, adjust, and set back
        step = 10
        
        # Trolley
        slider_t = self.sliders.get('trolleySpeed')
        if slider_t:
            cur_spd = slider_t.value()
            new_spd = cur_spd
            if self.keys[Qt.Key_Left]:
                self.radios['trolleyDir'][1].setChecked(True) # BWD
                new_spd += step
            elif self.keys[Qt.Key_Right]:
                self.radios['trolleyDir'][0].setChecked(True) # FWD
                new_spd += step
            else:
                # Auto decel if no key press (optional behavior from before)
                pass 
            
            if new_spd != cur_spd:
                new_spd = min(new_spd, slider_t.maximum())
                slider_t.setValue(new_spd)

        # Hoist
        slider_h = self.sliders.get('hoistSpeed')
        if slider_h:
            cur_spd = slider_h.value()
            new_spd = cur_spd
            if self.keys[Qt.Key_Down]:
                self.radios['hoistDir'][1].setChecked(True) # DOWN
                new_spd += step
            elif self.keys[Qt.Key_Up]:
                self.radios['hoistDir'][0].setChecked(True) # UP
                new_spd += step
                
            if new_spd != cur_spd:
                new_spd = min(new_spd, slider_h.maximum())
                slider_h.setValue(new_spd)

# --- 메인 실행 ---
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PLC HMI Controller (PyQt5)")
        self.resize(900, 700)
        
        self.controller = AppController()
        self.show_login()

    def show_login(self):
        self.setCentralWidget(LoginWidget(self.show_tag_editor))

    def show_tag_editor(self, ip_config):
        self.setCentralWidget(TagEditorWidget(ip_config, self.start_main_hmi))

    def start_main_hmi(self, full_config):
        self.controller.start_system(full_config)
        self.hmi_widget = MainHmiWidget(self.controller)
        self.setCentralWidget(self.hmi_widget)
        # 포커스 설정 (키보드 제어용)
        self.hmi_widget.setFocus()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())