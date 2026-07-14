import socket
import struct
import time
import threading
import queue
import joblib
import pandas as pd
import os
import sys

# --- 상수 정의 (기존 유지) ---
PLC_TO_PC_PACKET_SIZE = 100
PC_TO_PLC_PACKET_SIZE = 100

STATES = [
    'plc_trolley_dir', 'plc_hoist_dir', 'plc_gantry_dir',
    'plc_trolley_pos', 'plc_hoist_pos', 'plc_gantry_pos',
    'plc_trolley_speed', 'plc_hoist_speed', 'plc_gantry_speed'
]

ACTIONS = ['target_trolley_speed', 'target_hoist_speed']
MODEL_PREFIX = "model/bc_model_"
SCALER_PREFIX = "model/scaler_"
AUG_MODEL_PREFIX = "model/bc_model_aug_"
AUG_SCALER_PREFIX = "model/scaler_aug_"
FORMAT = ".joblib"

class AgentController:
    def __init__(self, config_data, model_name="random_forest", use_augmentation=False, ui_queue=None):
        self.config = config_data
        self.model_name = model_name
        self.use_augmentation = use_augmentation
        self.ui_queue = ui_queue # UI로 메시지를 보낼 큐
        
        self.running = False
        self.lock = threading.Lock()
        self.new_state_event = threading.Event()
        self.latest_state = {}
        
        # 모델 로드
        self.model, self.scaler = self.load_model_and_scaler()
        
        self.t_recv = None
        self.t_send = None

    def log(self, msg):
        """UI 큐로 로그 전송"""
        if self.ui_queue:
            self.ui_queue.put({"type": "log", "data": msg})
        else:
            print(msg)

    def load_model_and_scaler(self):
        self.log(f"AI 모델 로드 중... ({self.model_name}, 증강:{self.use_augmentation})")
        prefix_m = AUG_MODEL_PREFIX if self.use_augmentation else MODEL_PREFIX
        prefix_s = AUG_SCALER_PREFIX if self.use_augmentation else SCALER_PREFIX
        
        m_path = prefix_m + self.model_name + FORMAT
        s_path = prefix_s + self.model_name + FORMAT
        
        try:
            # 파일 존재 여부 확인 (없으면 에러 방지용 더미 처리 가능)
            if not os.path.exists(m_path):
                self.log(f"오류: 모델 파일 없음 {m_path}")
                return None, None

            model = joblib.load(m_path)
            scaler = joblib.load(s_path)
            self.log("모델 로드 완료.")
            return model, scaler
        except Exception as e:
            self.log(f"모델 로드 실패: {e}")
            return None, None

    def parse_state(self, data):
        parsed = {}
        tags = self.config.get('plc_to_pc_tags', [])
        try:
            for tag in tags:
                val = struct.unpack_from(tag['format'], data, tag['offset'])[0]
                parsed[tag['name']] = val
            return parsed
        except Exception as e:
            return None

    def pack_command(self, cmd_dict):
        tags = self.config.get('pc_to_plc_tags', [])
        buf = bytearray(PC_TO_PLC_PACKET_SIZE)
        try:
            for tag in tags:
                name = tag['name']
                val = cmd_dict.get(name, tag.get('default', 0))
                # 타입 보정
                fmt = tag['format']
                if any(c in fmt for c in 'hibq'): val = int(round(val))
                elif any(c in fmt for c in 'fd'): val = float(val)
                struct.pack_into(fmt, buf, tag['offset'], val)
            return buf
        except:
            return None

    # --- AI 추론 로직 (기존 get_human_command / get_ai_command 통합) ---
    def get_command(self, state):
        if not self.model or not self.scaler:
            return {}
        
        try:
            # 1. 입력 데이터 구성
            input_dict = {k: [state.get(k, 0)] for k in STATES}
            df = pd.DataFrame(input_dict)
            
            # 2. 스케일링 및 예측 (기존 코드 로직 사용)
            # 만약 get_human_command 로직(Offline Data replay)이 아니라
            # 실시간 추론을 원하신다면 아래 주석을 해제하고 scaler를 사용하세요.
            
            # [실시간 추론 방식 예시]
            X_scaled = self.scaler.transform(df)
            y_pred = self.model.predict(X_scaled)[0]
            joystick = dict(zip(ACTIONS, y_pred))
            
            tgt_t = joystick.get('target_trolley_speed', 0.0)
            tgt_h = joystick.get('target_hoist_speed', 0.0)
            
            # 3. PLC 지령 변환 (Thresholding 로직)
            cmd = {'gantryDir': 0, 'gantrySpeed': 0}
            
            # Trolley
            spd_t = int(round(abs(tgt_t)))
            if spd_t == 0:
                cmd['trolleyDir'] = 0
                cmd['trolleySpeed'] = 0
            elif tgt_t > 0:
                cmd['trolleyDir'] = 1
                cmd['trolleySpeed'] = spd_t
            else:
                cmd['trolleyDir'] = 2
                cmd['trolleySpeed'] = spd_t
                
            # Hoist
            spd_h = int(round(abs(tgt_h)))
            if spd_h == 0:
                cmd['hoistDir'] = 0
                cmd['hoistSpeed'] = 0
            elif tgt_h > 0:
                cmd['hoistDir'] = 2 # UP/DOWN 방향 정의에 따라 조정
                cmd['hoistSpeed'] = spd_h
            else:
                cmd['hoistDir'] = 1
                cmd['hoistSpeed'] = spd_h
                
            return cmd

        except Exception as e:
            self.log(f"추론 오류: {e}")
            return None

    # --- 스레드 함수들 ---
    def start(self):
        if self.running: return
        self.running = True
        self.new_state_event.clear()
        
        self.t_recv = threading.Thread(target=self.thread_recv, daemon=True)
        self.t_send = threading.Thread(target=self.thread_send, daemon=True)
        
        self.t_recv.start()
        time.sleep(0.1)
        self.t_send.start()
        self.log("AI 에이전트 스레드 시작됨.")

    def stop(self):
        self.running = False
        self.new_state_event.set() # 대기 중인 스레드 깨우기
        # 소켓 닫힘 대기 등은 스레드 내부에서 처리
        self.log("AI 에이전트 종료 요청.")

    def thread_recv(self):
        host = self.config.get('pc_ip', '0.0.0.0') # 현장 코드에 맞춰 0.0.0.0 가능하게
        port = self.config.get('status_port', 2450)
        
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        
        try:
            s.bind((host, port))
            s.listen(1)
            self.log(f"[수신] 포트 {port} 대기 중...")
            
            while self.running:
                # 타임아웃을 주어 running 체크 가능하게 함
                s.settimeout(1.0)
                try:
                    conn, addr = s.accept()
                except socket.timeout:
                    continue
                except:
                    break
                    
                self.log(f"[수신] PLC 연결됨: {addr}")
                
                with conn:
                    while self.running:
                        data = b''
                        try:
                            while len(data) < PLC_TO_PC_PACKET_SIZE:
                                pkt = conn.recv(PLC_TO_PC_PACKET_SIZE - len(data))
                                if not pkt: break
                                data += pkt
                        except:
                            break
                            
                        if not data: 
                            self.log("[수신] 연결 끊어짐")
                            break
                            
                        parsed = self.parse_state(data)
                        if parsed:
                            with self.lock:
                                self.latest_state = parsed
                            
                            # 송신 스레드 깨움
                            self.new_state_event.set()
                            
                            # UI 업데이트용 큐 전송 (AI 모드일 때는 여기서 상태값 업데이트)
                            # 하지만 AI Tick에서 한꺼번에 보내는 게 나으므로 여기선 생략하거나
                            # 단순히 상태 모니터링용으로 보낼 수도 있음.
                            
                self.log("[수신] 재연결 대기...")
                
        except Exception as e:
            self.log(f"[수신 치명적 오류] {e}")
        finally:
            s.close()

    def thread_send(self):
        plc_ip = self.config.get('plc_ip', '192.168.1.101')
        plc_port = self.config.get('command_port', 2452)
        
        self.log(f"[송신] 시작 (Target: {plc_ip}:{plc_port})")
        
        while self.running:
            # 1. 수신 이벤트 대기
            if not self.new_state_event.wait(timeout=1.0):
                continue
            
            if not self.running: break
            self.new_state_event.clear()
            
            # 2. 데이터 준비
            state = {}
            with self.lock:
                state = self.latest_state.copy()
            
            if not state: continue
            
            # 3. AI 추론
            cmd = self.get_command(state)
            if not cmd: continue
            
            # 4. 패킹
            packet = self.pack_command(cmd)
            if not packet: continue
            
            # 5. [⭐️ 중요] 현장 코드의 "One-Shot Connection" 방식 적용
            s_cmd = None
            try:
                s_cmd = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                
                # SO_LINGER 설정 (현장 코드 유지)
                linger_struct = struct.pack('ii', 1, 1)
                s_cmd.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, linger_struct)
                s_cmd.settimeout(1.0)
                
                s_cmd.connect((plc_ip, plc_port))
                s_cmd.sendall(packet)
                
                # Gentle Close
                try:
                    s_cmd.shutdown(socket.SHUT_WR)
                except:
                    pass
                    
                # UI로 AI 상태 및 지령 전송 (그래프/로그용)
                if self.ui_queue:
                    self.ui_queue.put({
                        "type": "ai_tick",
                        "state": state,
                        "command": cmd
                    })
                
            except Exception as e:
                self.log(f"[송신 오류] {e}")
            finally:
                if s_cmd:
                    s_cmd.close()
            
            # 현장 코드의 0.1초 대기 (너무 빠른 재접속 방지)
            time.sleep(0.1)