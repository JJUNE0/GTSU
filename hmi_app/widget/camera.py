
from .pyqt_importer import *

# [신규] 별도의 카메라 팝업 창
class CameraWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Real-time Camera View")
        self.resize(640, 480)
        
        # 영상 표시용 라벨
        self.label = QLabel("Waiting for Camera...")
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setStyleSheet("background-color: black; color: white; font-size: 20px;")
        
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0) # 여백 제거
        layout.addWidget(self.label)
        self.setLayout(layout)

    def update_image(self, qt_image):
        """메인 윈도우로부터 이미지를 받아 표시"""
        if not self.isVisible():
            return # 창이 닫혀있으면 업데이트 안 함
            
        pixmap = QPixmap.fromImage(qt_image)
        # 창 크기에 맞춰 리사이즈 (비율 유지)
        self.label.setPixmap(pixmap.scaled(self.label.size(), Qt.KeepAspectRatio))