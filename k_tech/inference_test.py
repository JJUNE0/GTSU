# agent.py
import socket
import struct
import threading
import time
import json
import os
import sys
import argparse
import joblib
import numpy as np
import pandas as pd # [수정] pandas 임포트 추가

# --- 1. (필수) 상수 정의 (train_bc.py, data_processing.py와 동일) ---

# 모델 입력을 구성하기 위한 State 리스트
STATES = [
    'plc_trolley_dir', 'plc_hoist_dir', 'plc_gantry_dir',
    'plc_trolley_pos', 'plc_hoist_pos', 'plc_gantry_pos',
    'plc_trolley_speed', 'plc_hoist_speed', 'plc_gantry_speed'
]

# 모델 출력을 해석하기 위한 Action 리스트
# (중요) 이 이름들은 config.json의 'pc_to_plc_tags'에 정의된 'name'과 일치해야 합니다!
ACTIONS = [
    'joistick_trolley', 'joistick_hoist'
]

# (모델/스케일러 경로) 훈련 스C
MODEL_PREFIX = "model/bc_model_"
SCALER_PREFIX = "model/scaler_"
AUG_MODEL_PREFIX = "model/bc_model_aug_"
AUG_SCALER_PREFIX = "model/scaler_aug_"
FORMAT = ".joblib"

CONFIG_FILE = 'config.json'
PACKET_SIZE = 100 # (가정) HMI 앱과 동일하게 100바이트 사용

# --- 2. 헬퍼 함수 (plc_hmi_app.py와 동일) ---
def recv_all(sock, n):
    """정확히 n 바이트를 수신 보장"""
    data = b''
    while len(data) < n:
        packet = sock.recv(n - len(data))
        if not packet:
            return None
        data += packet
    return data

# --- 3. 메인 컨트롤러 클래스 (HMI 앱에서 UI 제거 및 AI 로직 추가) ---
class AgentController:
    """
    PLC와 통신하며 BC 모델을 실행하는 헤드리스 에이전트
    """
    def __init__(self, args):
        print("--- BC 에이전트 컨트롤러 시작 ---")
        self.args = args
        self.config = {}
        self.model = None
        self.scaler = None
        
        self.g_data_lock = threading.Lock()
        self.g_latest_plc_status = {} # PLC -> PC (최신 상태)
        self.g_latest_pc_command = {} # PC -> PLC (모델이 예측한 최신 지령)

        # 1. 설정 파일 (config.json 및 IP) 로드
        if not self.load_config_and_tags():
            print("설정 로드 실패. 프로그램을 종료합니다.")
            sys.exit(1)
            
        # 2. BC 모델 및 스케일러 로드
        if not self.load_model_and_scaler():
            print("모델 로드 실패. 프로그램을 종료합니다.")
            sys.exit(1)

        # 3. PLC로 보낼 지령(Action)의 초기값 설정 (config.json 기반)
        self.g_latest_pc_command = {
            tag['name']: tag.get('default', 0) 
            for tag in self.config.get('pc_to_plc_tags', [])
        }
        print(f"초기 지령값 설정 완료: {len(self.g_latest_pc_command)}개 태그")

        # 4. TCP 통신 스레드 시작
        self.start_tcp_threads()

    def load_config_and_tags(self):
        """ 
        1. config.json에서 태그 맵을 로드합니다.
        2. 사용자에게 모드를 물어 IP/Port를 설정합니다.
        """
        print("\n--- 1. 설정 로드 ---")
        if not os.path.exists(CONFIG_FILE):
            print(f"오류: '{CONFIG_FILE}'을(를) 찾을 수 없습니다.")
            print("HMI 앱(plc_hmi_app.py)을 한 번 실행하여 생성해야 합니다.")
            return False
        
        try:
            # 1. 태그 맵 로드
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                tag_maps = json.load(f)
            
            # 2. IP/Port 설정 (HMI의 LoginFrame 대체)
            mode = input("테스트 모드(localhost)로 실행하시겠습니까? (y/n) [y]: ").lower().strip()
            if mode == "" or mode == "y":
                print("테스트 모드 (127.0.0.1)로 실행합니다.")
                ip_config = {
                    'plc_ip': '127.0.0.1',
                    'pc_ip': '127.0.0.1',
                    'status_port': 2450,
                    'command_port': 2452,
                }
            else:
                print("실제 모드 (192.168.1.x)로 실행합니다.")
                ip_config = {
                    'plc_ip': '192.168.1.101', # (실제 환경에 맞게 수정 필요)
                    'pc_ip': '192.168.1.127', # (실제 환경에 맞게 수정 필요)
                    'status_port': 2450,
                    'command_port': 2452,
                }
            
            # 3. 설정 병합
            self.config.update(ip_config)
            self.config.update(tag_maps)
            
            # 4. 필수 태그 유무 확인
            if 'plc_to_pc_tags' not in self.config or 'pc_to_plc_tags' not in self.config:
                print(f"오류: {CONFIG_FILE}에 'plc_to_pc_tags' 또는 'pc_to_plc_tags'가 없습니다.")
                return False
                
            print(f"'{CONFIG_FILE}' 로드 및 IP 설정 완료.")
            return True
            
        except Exception as e:
            print(f"오류: {CONFIG_FILE} 로드 중 예외 발생: {e}")
            return False

    def load_model_and_scaler(self):
        """(train_bc.py와 동일한 로직) argparse에 따라 모델/스케일러 로드"""
        print("\n--- 2. 모델 및 스케일러 로드 ---")
        print(f"모델 타입: {self.args.model}")
        print(f"증강 데이터 모델 사용: {self.args.data_augmentation}")
        
        if self.args.data_augmentation:
            model_path = AUG_MODEL_PREFIX + self.args.model + FORMAT
            scaler_path = AUG_SCALER_PREFIX + self.args.model + FORMAT
        else:
            model_path = MODEL_PREFIX + self.args.model + FORMAT
            scaler_path = SCALER_PREFIX + self.args.model + FORMAT
        
        try:
            self.model = joblib.load(model_path)
            self.scaler = joblib.load(scaler_path)
            print(f"모델 로드 성공: '{model_path}'")
            print(f"스케일러 로드 성공: '{scaler_path}'")
            return True
        except FileNotFoundError as e:
            print(f"오류: 필수 파일({e.filename})을 찾을 수 없습니다.")
            print("train_bc.py를 먼저 실행하여 모델을 생성해야 합니다.")
            return False
        except Exception as e:
            print(f"오류: 모델/스케일러 로드 중 알 수 없는 오류: {e}")
            return False

    def start_tcp_threads(self):
        """(HMI 앱과 동일) 통신 스레드 2개 시작"""
        print("\n--- 3. TCP 통신 스레드 시작 ---")
        plc_to_pc_tags = self.config.get('plc_to_pc_tags', [])
        pc_to_plc_tags = self.config.get('pc_to_plc_tags', [])
        
        # (스레드 1) PLC 상태 수신 및 AI 추론
        t_recv = threading.Thread(target=self.thread_receiver_and_predictor, args=(plc_to_pc_tags,), daemon=True)
        # (스레드 2) AI가 예측한 지령 송신
        t_send = threading.Thread(target=self.thread_command_sender, args=(pc_to_plc_tags,), daemon=True)
        
        t_recv.start()
        t_send.start()
    
    # --- [핵심 수정] 수신 스레드 + AI 추론 ---
    def thread_receiver_and_predictor(self, plc_to_pc_tags):
        """
        (스레드 1) PLC 상태(s_t)를 수신하고,
        즉시 BC 모델을 통해 행동(a_t)을 추론하여
        [⭐️ 수정] (Dir, Speed) 포맷으로 변환 후 g_latest_pc_command를 업데이트합니다.
        """
        host_ip = self.config.get('pc_ip')
        host_port = self.config.get('status_port')
        
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.bind((host_ip, host_port))
        except socket.error as e:
            print(f"[수신 오류] IP {host_ip} : Port {host_port} 바인드 실패.\n{e}")
            return # 스레드 종료

        s.listen(1)
        print(f"[수신 스레드] PLC 접속 대기 중... (@ {host_port})")

        while True:
            try:
                conn, addr = s.accept()
                print(f"[수신 스레드] PLC ({addr}) 연결됨. AI 추론 시작.")
                
                with conn:
                    print(f"[수신 스레드] {PACKET_SIZE}바이트 데이터 수신 대기 중... (recv_all 블로킹 시작)")
                    
                    while True:
                        data = recv_all(conn, PACKET_SIZE) 
                        
                        if data:
                            print(f"\n[수신 스레드] {len(data)}바이트 수신 성공. AI 추론 실행...")
                        
                        if not data:
                            print("[수신 스레드] PLC 연결 끊어짐 (recv_all이 0 또는 None 반환).")
                            with self.g_data_lock:
                                self.g_latest_plc_status = {}
                            break
                        
                        # 2. State 동적 파싱
                        parsed_data = {}
                        try:
                            for tag in plc_to_pc_tags:
                                value = struct.unpack_from(tag['format'], data, tag['offset'])[0]
                                parsed_data[tag['name']] = value
                        except struct.error as e:
                            print(f"[파싱 오류] PLC->PC 태그 맵 불일치: {e}")
                            continue 

                        with self.g_data_lock:
                            self.g_latest_plc_status = parsed_data.copy()
                        
                        # --- 🤖 [핵심] BC 모델 추론 및 변환 🤖 ---
                        try:
                            # 3. 모델 입력(X) 생성
                            input_data_dict = {
                                state_name: [parsed_data.get(state_name, 0)] 
                                for state_name in STATES
                            }
                            X_input_df = pd.DataFrame(input_data_dict)
                            
                            # 4. 스케일링
                            X_scaled = self.scaler.transform(X_input_df)
                            
                            # 5. Action 예측 (Joistick 값)
                            y_pred_array = self.model.predict(X_scaled)
                            y_pred = y_pred_array[0] 
                            
                            # 6. Action 딕셔너리 생성 (Joistick 값)
                            joystick_dict = dict(zip(ACTIONS, y_pred))
                            print(f"[AI 예측값 (Raw)] {joystick_dict}")
                            
                            joystick_trolley = joystick_dict.get('joistick_trolley', 0.0)
                            joystick_hoist = joystick_dict.get('joistick_hoist', 0.0)

                            # --- [⭐️ 7. (신규) PLC 지령 포맷으로 변환 ⭐️] ---
                            
                            # (1) PLC로 보낼 최종 딕셔너리 생성
                            plc_command_dict = {}

                            # (2) Gantry 규칙: 항상 0
                            plc_command_dict['gantryDir'] = 0
                            plc_command_dict['gantrySpeed'] = 0

                            # (3) Trolley 규칙: (음수/양수/0) -> (Dir, Speed)
                            speed_trolley = int(round(abs(joystick_trolley)))
                            if speed_trolley == 0:
                                plc_command_dict['trolleyDir'] = 0
                                plc_command_dict['trolleySpeed'] = 0
                            elif joystick_trolley > 0: # 양수 -> Dir: 1
                                plc_command_dict['trolleyDir'] = 1
                                plc_command_dict['trolleySpeed'] = speed_trolley
                            else: # 음수 -> Dir: 2
                                plc_command_dict['trolleyDir'] = 2
                                plc_command_dict['trolleySpeed'] = speed_trolley

                            # (4) Hoist 규칙: (음수/양수/0) -> (Dir, Speed)
                            speed_hoist = int(round(abs(joystick_hoist)))
                            if speed_hoist == 0:
                                plc_command_dict['hoistDir'] = 0
                                plc_command_dict['hoistSpeed'] = 0
                            elif joystick_hoist > 0: # 양수 -> Dir: 1 (UP)
                                plc_command_dict['hoistDir'] = 1
                                plc_command_dict['hoistSpeed'] = speed_hoist
                            else: # 음수 -> Dir: 2 (DOWN)
                                plc_command_dict['hoistDir'] = 2
                                plc_command_dict['hoistSpeed'] = speed_hoist
                            
                            print(f"[PLC 전송값 (변환됨)] {plc_command_dict}")
                            
                            # --- [⭐️ 8. (수정) 전역 지령 변수 업데이트 ⭐️] ---
                            # (joystick_dict 대신 변환된 plc_command_dict를 전송 스레드로 넘김)
                            with self.g_data_lock:
                                self.g_latest_pc_command.update(plc_command_dict)
                            
                        except KeyError as e:
                            print(f"[AI 오류] '{STATES}'에 정의된 '{e}' 태그가 PLC 수신 데이터에 없습니다.")
                        except Exception as e:
                            print(f"[AI 추론 오류] {e}")
                        # --- 🤖 [핵심] 끝 🤖 ---
                        
                        print(f"[수신 스레드] {PACKET_SIZE}바이트 데이터 수신 대기 중... (recv_all 블로킹 시작)")
                                
            except socket.error as e:
                print(f"[수신 스레드] 소켓 오류: {e}. 재연결 대기...")
                with self.g_data_lock:
                    self.g_latest_plc_status = {}
                time.sleep(1)

    def thread_command_sender(self, pc_to_plc_tags):
        """
        (스레드 2) g_latest_pc_command 값을 100Hz로 폴링하여
        [수정] 값이 변경되지 않았더라도 "무조건" 송신합니다.
        (HMI 앱과 거의 동일, print로 로깅)
        """
        plc_ip = self.config.get('plc_ip')
        plc_port = self.config.get('command_port')
        
        packet_buffer = bytearray(PACKET_SIZE)
        
        # 1. 기본값으로 버퍼 초기화
        current_command_dict = {}
        for tag in pc_to_plc_tags:
            default_val = tag.get('default', 0)
            current_command_dict[tag['name']] = default_val
            try:
                struct.pack_into(tag['format'], packet_buffer, tag['offset'], default_val)
            except struct.error as e:
                print(f"[송신 오류] 기본값 패킹 오류 [태그: {tag['name']}]: {e}")
                return # 스레드 종료
        
        # [수정] last_sent_command_dict는 더 이상 비교용으로 쓰지 않음
        # last_sent_command_dict = current_command_dict.copy()
        
        while True:
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                print(f"[송신 스레드] PLC 지령 포트 연결 시도... (@ {plc_port})")
                s.connect((plc_ip, plc_port))
                print(f"[송신 스레드] PLC 지령 포트 연결 성공.")

                with s:
                    while True:
                        # new_command = False # [수정] 주석 처리
                        
                        # 2. AI 스레드가 업데이트한 최신 지령 확인
                        with self.g_data_lock:
                            # [수정] last_sent와 비교하지 않고, 현재 지령을 바로 가져옴
                            # if self.g_latest_pc_command != last_sent_command_dict:
                            current_command_dict = self.g_latest_pc_command.copy()
                            # last_sent_command_dict = current_command_dict.copy()
                            # new_command = True
                        
                        # 3. [수정] 변경 여부(if new_command)를 묻지 않고 "항상" 패킹 및 전송
                        # if new_command:
                        try:
                            for tag in pc_to_plc_tags:
                                tag_name = tag['name']
                                if tag_name in current_command_dict:
                                    value = current_command_dict[tag_name]
                                    struct.pack_into(tag['format'], packet_buffer, tag['offset'], value)
                            
                            s.sendall(packet_buffer)
                            # print(f"[송신] {current_command_dict}") # (너무 빠르면 주석 처리)
                            
                        except socket.error as e:
                            print(f"[송신 오류] 지령 Send 오류: {e}")
                            break # 내부 루프 탈출 -> 재연결 시도
                        except struct.error as e:
                            print(f"[패킹 오류] PC->PLC 태그 맵 불일치: {e}")
                                
                        time.sleep(0.01) # 100Hz 폴링

            except socket.error as e:
                print(f"[송신 스레드] 지령 포트 연결 실패: {e}. 5초 후 재시도.")
                time.sleep(5)

# --- 4. 메인 실행 ---
if __name__ == "__main__":
    
    parser = argparse.ArgumentParser(description="BC 모델 실행 에이전트 스크립트")
    
    # (train_bc.py, play_bc.py와 동일한 인수)
    parser.add_argument(
        '-m', '--model', 
        type=str, 
        default="random_forest",
        help="사용할 모델 (mlp, random_forest 등)"
    )
    parser.add_argument(
        '-d', '--data_augmentation', 
        action='store_true',
        help="증강 데이터로 학습된 모델인지 여부 (플래그 사용 시 True)"
    )
    args = parser.parse_args()

    # 1. 컨트롤러 시작 (설정/모델 로드, 스레드 실행)
    controller = AgentController(args)
    
    print("\n--- 에이전트 실행 중 ---")
    print("PLC로부터 상태(State)를 수신하면, 모델이 행동(Action)을 예측하여 전송합니다.")
    print("종료하려면 (Ctrl+C)를 누르세요.")
    
    # 2. 메인 스레드는 대기 (데몬 스레드들이 본체)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n사용자 요청으로 에이전트를 종료합니다.")