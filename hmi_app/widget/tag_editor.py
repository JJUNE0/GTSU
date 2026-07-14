import os
import json

from .pyqt_importer import *

CONFIG_FILE = 'config.json'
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
                with open(CONFIG_FILE, 'r', encoding='utf-8') as f: 
                    data = json.load(f)
                    # 파일에 태그 정보가 있으면 사용
                    if 'plc_to_pc_tags' in data: return data
            except: pass
        
        # 기본값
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
        
        # lbl = QLabel("통신 태그 맵 확인 (config.json)")
        # lbl.setStyleSheet("font-weight: bold; font-size: 12pt;")
        # layout.addWidget(lbl)

        splitter = QSplitter(Qt.Horizontal)
        
        grp1 = QGroupBox("PLC -> PC (상태)")
        l1 = QVBoxLayout()
        self.tbl_plc = self.create_table(self.tag_maps.get('plc_to_pc_tags', []))
        l1.addWidget(self.tbl_plc)
        grp1.setLayout(l1)
        
        grp2 = QGroupBox("PC -> PLC (지령)")
        l2 = QVBoxLayout()
        self.tbl_pc = self.create_table(self.tag_maps.get('pc_to_plc_tags', []))
        l2.addWidget(self.tbl_pc)
        grp2.setLayout(l2)
        
        splitter.addWidget(grp1)
        splitter.addWidget(grp2)
        layout.addWidget(splitter)
        
        btn_layout = QHBoxLayout()
        btn_save = QPushButton("설정 저장")
        btn_save.clicked.connect(self.save_config)
        btn_start = QPushButton("HMI 시작")
        btn_start.setStyleSheet("background-color: #0078d7; color: white; padding: 10px; font-weight: bold;")
        btn_start.clicked.connect(self.on_start)
        
        btn_layout.addWidget(btn_save)
        btn_layout.addStretch()
        btn_layout.addWidget(btn_start)
        layout.addLayout(btn_layout)
        
        self.setLayout(layout)

    def create_table(self, tags):
        table = QTableWidget()
        cols = ['Name', 'Format', 'Offset', 'Size']
        table.setColumnCount(len(cols))
        table.setHorizontalHeaderLabels(cols)
        table.setRowCount(len(tags))
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        
        for i, tag in enumerate(tags):
            table.setItem(i, 0, QTableWidgetItem(str(tag['name'])))
            table.setItem(i, 1, QTableWidgetItem(str(tag['format'])))
            table.setItem(i, 2, QTableWidgetItem(str(tag['offset'])))
            table.setItem(i, 3, QTableWidgetItem(str(tag['size'])))
        return table

    def save_config(self):
        # 현재 UI 테이블 내용은 읽지 않고, 로드된 내용을 IP 정보와 합쳐서 저장
        full_config = self.ip_config.copy()
        full_config.update(self.tag_maps)
        try:
            with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(full_config, f, indent=4)
            QMessageBox.information(self, "저장", "설정이 저장되었습니다.")
        except Exception as e:
            QMessageBox.critical(self, "오류", str(e))

    def on_start(self):
        # HMI 시작 콜백 호출
        full_config = self.ip_config.copy()
        full_config.update(self.tag_maps)
        self.start_callback(full_config)