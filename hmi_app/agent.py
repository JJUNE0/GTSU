import socket
import struct
import time
import threading
import queue
import joblib
import pandas as pd
import os
import numpy as np
import csv

# --- 상수 정의 ---
PLC_TO_PC_PACKET_SIZE = 100
PC_TO_PLC_PACKET_SIZE = 100

from mdp import STATES, ACTIONS


class AgentController:
    def __init__(self, config_data, ui_queue=None):
        self.config = config_data
        self.ui_queue = ui_queue
        
        self.running = False
        self.mode = "IDLE" # 기본값 IDLE (안전)
        
        self.lock = threading.Lock()
        self.new_state_event = threading.Event()
        self.latest_state = {}
        
        # 수동 제어용 명령 버퍼
        self.manual_cmd_buffer = {}
        
        # AI 모델 객체
        self.model = None
        self.scaler = None
        
        # --- [로깅 관련 변수] ---
        self.is_logging = False
        self.log_file = None
        self.csv_writer = None
        self.log_headers = []
        self.log_count = 0  # [추가됨] 카운터 변수
        
        self.t_recv = None
        self.t_send = None

        self.camera_source = None 
        self.camera_headers = ['grab_angle']

    def log(self, msg):
        if self.ui_queue:
            self.ui_queue.put({"type": "log", "data": msg})
        else:
            print(f"[Agent] {msg}")

    # --- 데이터 로깅 시작 ---
    def start_logging(self, filename):
        if self.is_logging:
            self.log("이미 로깅 중입니다.")
            return

        try:
            tags = self.config.get('plc_to_pc_tags', [])
            self.log_headers = ['timestamp'] + [tag['name'] for tag in tags]

            if self.camera_source:
                self.log_headers += self.camera_headers
                self.log(f"카메라 데이터 포함됨: {self.camera_headers}")
                
            data_dir = "data"
            if not os.path.exists(data_dir):
                os.makedirs(data_dir)

            filename = os.path.join(data_dir, filename)

            self.log_file = open(filename, 'w', newline='', encoding='utf-8')
            self.csv_writer = csv.writer(self.log_file)
            self.csv_writer.writerow(self.log_headers) # 헤더 쓰기
            
            self.is_logging = True
            self.log_count = 0 # [추가됨] 카운트 0으로 초기화
            
            self.log(f"데이터 로깅 시작: {filename}")
            
            # 시작하자마자 0개라고 UI에 알림
            if self.ui_queue:
                self.ui_queue.put({"type": "log_count", "count": 0})
            
        except Exception as e:
            self.log(f"로깅 시작 실패: {e}")
            self.stop_logging()

    def set_camera_source(self, source_obj):
        """
        MainHMI에서 CameraWorker 객체를 넘겨주면 저장함.
        source_obj는 .get_latest_data() 메서드를 가지고 있어야 함.
        """
        self.camera_source = source_obj
    
    # --- 데이터 로깅 중지 ---
    def stop_logging(self):
        if not self.is_logging:
            return

        self.is_logging = False
        if self.log_file:
            self.log_file.close()
            self.log_file = None
        self.csv_writer = None
        self.log(f"데이터 로깅 종료. (총 {self.log_count}개 수집됨)")

    def load_model(self, model_path, scaler_path):
        self.log(f"모델 로드 시도: {model_path} (Scaler: {scaler_path})")
        
        try:
            # 1. 전달받은 전체 경로를 그대로 사용하여 joblib.load 호출
            self.model = joblib.load(model_path)
            self.scaler = joblib.load(scaler_path)
            
            # 2. 로드 성공 시 로그 출력
            self.log("모델 로드 성공.")
            return True
            
        except FileNotFoundError:
            self.log("❌ 모델 로드 실패: 파일 경로에 모델 또는 스케일러 파일이 존재하지 않습니다.")
            self.model = None
            self.scaler = None
            return False
            
        except Exception as e:
            # 호환성 문제, 형식 오류 등 기타 로드 오류 처리
            self.log(f"❌ 모델 로드 실패: 예상치 못한 오류 발생 ({e})")
            self.model = None
            self.scaler = None
            return False

    def set_mode(self, mode):
        self.mode = mode
        self.log(f"제어 모드 변경: {self.mode}")

    def set_manual_command(self, cmd_dict):
        with self.lock:
            self.manual_cmd_buffer = cmd_dict.copy()

    def parse_state(self, data):
        parsed = {}
        tags = self.config.get('plc_to_pc_tags', [])
        try:
            for tag in tags:
                val = struct.unpack_from(tag['format'], data, tag['offset'])[0]
                parsed[tag['name']] = val
            return parsed
        except:
            return None

    def pack_command(self, cmd_dict):
        tags = self.config.get('pc_to_plc_tags', [])
        buf = bytearray(PC_TO_PLC_PACKET_SIZE)
        try:
            for tag in tags:
                name = tag['name']
                val = cmd_dict.get(name, tag.get('default', 0))
                fmt = tag['format']
                if any(c in fmt for c in 'hibq'): val = int(round(val))
                elif any(c in fmt for c in 'fd'): val = float(val)
                struct.pack_into(fmt, buf, tag['offset'], val)
            return buf
        except:
            return None

    def get_ai_command(self, state):
        if not self.model or not self.scaler:
            return {}
        try:
            input_dict = {k: [state.get(k, 0)] for k in STATES}
            df = pd.DataFrame(input_dict)
            X_scaled = self.scaler.transform(df)
            y_pred = self.model.predict(X_scaled)[0]
            joystick = dict(zip(ACTIONS, y_pred))
            
            tgt_t = joystick.get('target_trolley_speed', 0.0)
            tgt_h = joystick.get('target_hoist_speed', 0.0)
            
            cmd = {'gantryDir': 0, 'gantrySpeed': 0}
            
            spd_t = int(round(abs(tgt_t)))
            if spd_t == 0:
                cmd['trolleyDir'] = 0; cmd['trolleySpeed'] = 0
            elif tgt_t > 0:
                cmd['trolleyDir'] = 1; cmd['trolleySpeed'] = spd_t
            else:
                cmd['trolleyDir'] = 2; cmd['trolleySpeed'] = spd_t
                
            spd_h = int(round(abs(tgt_h)))
            if spd_h == 0:
                cmd['hoistDir'] = 0; cmd['hoistSpeed'] = 0
            elif tgt_h > 0:
                cmd['hoistDir'] = 2; cmd['hoistSpeed'] = spd_h
            else:
                cmd['hoistDir'] = 1; cmd['hoistSpeed'] = spd_h
                
            return cmd
        except Exception as e:
            self.log(f"AI 추론 오류: {e}")
            return {}

    def start(self):
        if self.running: return
        self.running = True
        self.new_state_event.clear()
        
        self.t_recv = threading.Thread(target=self.thread_recv, daemon=True)
        self.t_send = threading.Thread(target=self.thread_send, daemon=True)
        
        self.t_recv.start()
        time.sleep(0.1)
        self.t_send.start()
        self.log("통신 스레드 시작됨.")

    def stop(self):
        self.running = False
        self.stop_logging()
        self.new_state_event.set()
        self.log("통신 스레드 종료 요청.")

    def thread_recv(self):
        host = self.config.get('pc_ip', '0.0.0.0')
        port = self.config.get('status_port', 2450)
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        
        try:
            s.bind((host, port))
            s.listen(1)
            
            while self.running:
                s.settimeout(1.0)
                try:
                    conn, addr = s.accept()
                except socket.timeout:
                    continue
                except:
                    break
                
                with conn:
                    while self.running:
                        data = b''
                        try:
                            while len(data) < PLC_TO_PC_PACKET_SIZE:
                                pkt = conn.recv(PLC_TO_PC_PACKET_SIZE - len(data))
                                if not pkt: break
                                data += pkt
                        except: break
                            
                        if not data: break
                        
                        parsed = self.parse_state(data)
                        if parsed:
                            # [추가됨] 로깅 활성화 시 파일 기록 및 카운트 전송
                            current_angle = 0.0
                            if self.camera_source:
                                cam_data = self.camera_source.get_latest_data()
                                current_angle = cam_data.get('grab_angle', 0.0)
                            
                            # parsed 딕셔너리에 'grab_angle'을 추가해야 AI가 볼 수 있습니다!
                            parsed['grab_angle'] = current_angle
                            
                            if self.is_logging and self.csv_writer:
                                try:
                                    tags = self.config.get('plc_to_pc_tags', [])
                                    row = [time.time()] + [parsed.get(tag['name'], 0) for tag in tags]
                                    
                                    row.append(current_angle)
                                    
                                    self.csv_writer.writerow(row)
                                    self.log_file.flush()
                                    
                                    # 카운트 증가 및 UI로 전송
                                    self.log_count += 1
                                    if self.ui_queue:
                                        self.ui_queue.put({"type": "log_count", "count": self.log_count})
                                        
                                except Exception as e:
                                    self.log(f"CSV 기록 오류: {e}")

                            with self.lock:
                                self.latest_state = parsed
                            self.new_state_event.set()
                            
                            if self.ui_queue:
                                self.ui_queue.put({"type": "plc_status", "data": parsed})
                time.sleep(0.5)
        except Exception as e:
            self.log(f"수신 스레드 오류: {e}")
        finally:
            s.close()

    def thread_send(self):
        plc_ip = self.config.get('plc_ip', '192.168.1.101')
        plc_port = self.config.get('command_port', 2452)
        
        while self.running:
            if not self.new_state_event.wait(timeout=1.0):
                continue
            if not self.running: break
            self.new_state_event.clear()
            
            state = {}
            with self.lock:
                state = self.latest_state.copy()
            
            cmd = {}
            if self.mode == "AUTO":
                cmd = self.get_ai_command(state)
            elif self.mode == "MANUAL":
                with self.lock:
                    cmd = self.manual_cmd_buffer.copy()
            else: 
                # IDLE 상태 등
                time.sleep(0.1)
                continue
            
            if not cmd and self.mode == "AUTO": continue
            
            packet = self.pack_command(cmd)
            if not packet: continue
            
            s_cmd = None
            try:
                s_cmd = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                linger_struct = struct.pack('ii', 1, 1)
                s_cmd.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, linger_struct)
                s_cmd.settimeout(1.0)
                
                s_cmd.connect((plc_ip, plc_port))
                s_cmd.sendall(packet)

                try: s_cmd.shutdown(socket.SHUT_WR)
                except: pass
                
                if self.ui_queue:
                    self.ui_queue.put({"type": "comm_success"})
                
                if self.ui_queue and self.mode == "AUTO":
                    self.ui_queue.put({"type": "ai_tick", "state": state, "command": cmd})
                    
            except Exception as e:
                pass
            finally:
                if s_cmd: s_cmd.close()
            
            time.sleep(0.1)