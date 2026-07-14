import os
import gymnasium as gym
from gymnasium import spaces
from fmpy import read_model_description, extract
from fmpy.fmi2 import FMU2Slave
import numpy as np
import matplotlib
matplotlib.use('Agg')  
import matplotlib.pyplot as plt 

class CraneEnv(gym.Env):
    metadata = {"render_modes": []}

    def __init__(self, fmu_filename="models/Grab_Dynamic_linux.fmu", id = "CraneEnv-v0"):
        super(CraneEnv, self).__init__()
        
        self.fmu_filename = fmu_filename
        self.model_description = read_model_description(self.fmu_filename)
        self.unzipdir = extract(self.fmu_filename)
        self.fmu = None  

        self.action_space = spaces.Box(
            low=np.array([-3.0, -3.0]),
            high=np.array([3.0, 3.0]),
            dtype=np.float32,
        )
        self.max_trolley_acceleration = 1.0
        # Observation: [theta, theta_dot, xt, vt, target_x, target_y, ...]
        num_states = 8
        self.observation_space = spaces.Box(
            low=-np.inf, high=np.inf, shape=(num_states,), dtype=np.float32
        )

        self.step_size = 0.05  # 시뮬레이션 시간 간격 (10ms)
        self.current_time = 0.0

        self.var_map = {v.name: v.valueReference for v in self.model_description.modelVariables}

        self.vr_outputs = {
            "theta": self.var_map["theta"],
            "xt": self.var_map["xt"],
            "vt": self.var_map["vt"],
            "L" : self.var_map["L"],
            "xg": self.var_map["xg"],
            "yg": self.var_map["yg"]
        }
        
        # 입력 변수 매핑
        self.vr_inputs = {
            "at": self.var_map["at"],
            "dL": self.var_map["dL"]
        }

        self.target_pos = [5.0, -45.0]
        
        self.obs_dim = self.observation_space.shape[0]    # 예: 6
        self.act_dim = self.action_space.shape[0]
        self.action_bound = [self.action_space.low[0], self.action_space.high[0]]
        self.id = "CraneEnv-v0"
        
    def step(self, action):
        target_trolley_vt, winding_dL = action
        current_trolley_vt = self.fmu.getReal([self.vr_outputs["vt"]])[0]
        
        velocity_error = target_trolley_vt - current_trolley_vt

        required_acceleration = velocity_error
        actual_acceleration = np.clip(required_acceleration, 
                                      -self.max_trolley_acceleration, 
                                      self.max_trolley_acceleration)
        
        self.fmu.setReal(
            [self.vr_inputs["at"], self.vr_inputs["dL"]],
            [float(actual_acceleration), float(winding_dL)],
        )

        self.fmu.doStep(currentCommunicationPoint=self.current_time, communicationStepSize=self.step_size)
        self.current_time += self.step_size

        observation = self._get_observation()
        done, truncated = self._check_done(observation)
        reward = self._calculate_reward(observation)

        info = {}
        return observation, reward, done, truncated, info

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)

        # 이전 인스턴스 정리
        if self.fmu:
            self.fmu.terminate()
            self.fmu.freeInstance()

        self.fmu = FMU2Slave(
            guid=self.model_description.guid,
            unzipDirectory=self.unzipdir,
            modelIdentifier=self.model_description.coSimulation.modelIdentifier,
            instanceName="instance1",
        )

        self.fmu.instantiate()
        self.fmu.setupExperiment(startTime=0.0)

        self.fmu.setReal(
            [self.var_map["L0"], self.var_map["theta0"], self.var_map["target_x"], self.var_map["target_y"]],
            [36.0, 0.0, self.target_pos[0], self.target_pos[1]]
        )

        self.fmu.enterInitializationMode()
        self.fmu.exitInitializationMode()

        self.current_time = 0.0

        observation = self._get_observation()
        info = {}
        return observation, info

    def _get_observation(self):
        fmu_outputs = self.fmu.getReal(list(self.vr_outputs.values()))
        target_x = self.fmu.getReal([self.var_map["target_x"]])[0]
        target_y = self.fmu.getReal([self.var_map["target_y"]])[0]
        obs = np.concatenate([fmu_outputs, [target_x], [target_y]])
        return np.array(obs, dtype=np.float32)

    def _calculate_reward(self, obs):
        theta, xt, vt, L, xg, yg, target_x, target_y = obs
        
        distance = np.sqrt((xg - target_x)**2 + (yg - target_y)**2)

        distance_reward = np.exp(-0.1 * distance) 

        time_penalty = 0.1

        reward = distance_reward - time_penalty * 2
        
        if distance < 0.2: 
            reward += 100.0

        if abs(theta) > np.pi / 4:
            reward -= 50.0
        
        if abs(xt) > 6.5:
            reward -= 50.0
        
        return reward

    def random_action_sample(self):
        return self.action_space.sample()

    def _check_done(self, obs):
        theta, xt,vt, L, xg, yg, target_x, target_y = obs
        distance = np.sqrt((xg - target_x)**2 + (yg - target_y)**2)

        done = False
        truncated = False
        if distance < 0.2:
            done = True
        elif abs(theta) > np.pi / 4:
            done = True
        elif abs(xt) > 6.5:
            done = True
        elif self.current_time > 20.0:  
            truncated = True

        return done, truncated

    def close(self):
        if self.fmu:
            self.fmu.terminate()
            self.fmu.freeInstance()
            self.fmu = None

    def plot(self, agent=None, figname=None):
        print("Starting a test episode for plotting...")
        
        obs_history = []
        time_history = []
        
        obs, info = self.reset()
        obs_history.append(obs)
        time_history.append(self.current_time)
        
        terminated = False
        truncated = False
        while not (terminated or truncated):
            if agent:
                action, _ = agent.get_action(obs, eval=True)
            else:
                action = self.action_space.sample()
            
            obs, reward, terminated, truncated, info = self.step(action)
            obs_history.append(obs)
            time_history.append(self.current_time)
            
        print(f"Episode finished after {self.current_time:.2f} seconds.")
        
        obs_history = np.array(obs_history)
        time_history = np.array(time_history)
        
        theta_history = obs_history[:, 0]
        xt_history = obs_history[:, 1]
        vt_history = obs_history[:, 2]
        L_history = obs_history[:, 3]
        xg_history = obs_history[:, 4]
        yg_history = obs_history[:, 5]
        target_x, target_y = obs_history[-1, 6], obs_history[-1, 7]

        vx = np.gradient(xg_history, time_history)
        vy = np.gradient(yg_history, time_history)
        grab_speed = np.sqrt(vx**2 + vy**2)

        plt.style.use('seaborn-v0_8-whitegrid')
        fig1, ax1 = plt.subplots(figsize=(12, 10))
        
        from matplotlib.collections import LineCollection
        from matplotlib.colors import Normalize

        points = np.array([xg_history, yg_history]).T.reshape(-1, 1, 2)
        segments = np.concatenate([points[:-1], points[1:]], axis=1)

        norm = Normalize(grab_speed.min(), grab_speed.max())
        cmap = plt.get_cmap('viridis')

        lc = LineCollection(segments, cmap=cmap, norm=norm)
        lc.set_array(grab_speed)
        lc.set_linewidth(2)
        line = ax1.add_collection(lc)
        fig1.colorbar(line, ax=ax1, label='Grab Speed (m/s)')
        
        ax1.plot(xg_history[0], yg_history[0], 'go', markersize=12, label='Start')
        ax1.plot(xg_history[-1], yg_history[-1], 'ro', markersize=12, label='End')
        ax1.plot(target_x, target_y, 'kx', markersize=15, markeredgewidth=3, label='Target')
        
        agent_type = "Trained Agent" if agent else "Random Agent"
        ax1.set_title(f"Crane Grab Trajectory ({agent_type})")
        ax1.set_xlabel("X-position (m)")
        ax1.set_ylabel("Y-position (m)")
        ax1.legend()
        ax1.set_aspect('equal', adjustable='box')
        
        # <<< ===== 2. 모든 상태 변수를 하나의 시계열 플롯으로 변경 ===== >>>
        fig2, ax2 = plt.subplots(figsize=(12, 6))

        # 모든 변수를 동일한 ax2에 그립니다.
        ax2.plot(time_history, theta_history * 180 / np.pi, label='Theta (degrees)')
        ax2.plot(time_history, xt_history, label='XT (Trolley Position, m)')
        ax2.plot(time_history, L_history, label='L (Rope Length, m)')
        ax2.plot(time_history, vt_history, label='VT (Trolley Velocity, m/s)')

        ax2.set_xlabel('Time (s)')
        ax2.set_ylabel('Value') # 여러 단위를 포함하므로 일반적인 이름으로 설정
        ax2.set_title(f'State Variables over Time ({agent_type})')
        ax2.grid(True, which='both', linestyle=':')
        ax2.legend() # 범례를 자동으로 생성
        
        # --- 3. 플롯 저장 또는 표시 ---
        if figname:
            # 궤적 플롯 저장
            fig1.savefig(figname)
            print(f"Trajectory plot saved to {figname}")

            # 시계열 플롯 파일 이름 생성 및 저장
            base, ext = os.path.splitext(figname)
            states_figname = f"{base}_states{ext}"
            fig2.savefig(states_figname)
            print(f"States plot saved to {states_figname}")
        else:
            plt.show()
        
        plt.close(fig1)
        plt.close(fig2)
