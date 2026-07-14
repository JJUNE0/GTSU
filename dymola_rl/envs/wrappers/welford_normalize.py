import numpy as np
from typing import (Tuple, SupportsFloat, Any, List)
from envs.base import BaseEnv

class OnlineNormalizedEnv(BaseEnv):
    """
    An environment wrapper that dynamically normalizes observations and rewards
    based on running statistics calculated online.
    """
    def __init__(self, env, gamma: float = 0.99):
        # BaseEnv의 속성을 먼저 초기화합니다.
        self.id = env.id
        self.obs_dim = env.obs_dim
        self.act_dim = env.act_dim
        self.action_bound = env.action_bound
        
        # 래핑할 환경과 내부 변수들을 설정합니다.
        self.env = env
        self.gamma = gamma
        
        # Welford's algorithm states for observations
        self.obs_count = 1e-4
        self.running_obs_mean = np.zeros(self.obs_dim, dtype=np.float64)
        self.obs_M2 = np.zeros(self.obs_dim, dtype=np.float64)

        # Running variance for discounted returns
        self.ret_count = 1e-4
        self.running_ret_mean = 0.0
        self.ret_M2 = 0.0

        self.ep_rewards: List[SupportsFloat] = []
        
        # BaseEnv의 __init__을 마지막에 호출합니다.
        super().__init__()

    # BaseEnv의 시그니처와 정확히 일치시킵니다.
    def seed(self, seed):
        if hasattr(self.env, 'seed'):
            self.env.seed(seed)

    # BaseEnv의 시그니처와 정확히 일치시킵니다.
    def reset(self) -> Tuple[np.ndarray, dict]:
        obs, info = self.env.reset()
        self.ep_rewards = []
        self._update_obs_stats(obs)
        obs = self.normalize_obs(obs)
        # 반환 타입 힌트도 np.ndarray로 명시
        return np.array(obs, dtype=np.float32), info

    # BaseEnv의 시그니처와 정확히 일치시킵니다.
    def step(self, action: np.ndarray) -> Tuple[np.ndarray, SupportsFloat, bool, bool, dict]:
        next_obs, reward, terminated, truncated, info = self.env.step(action)
        info['true_next_obs'] = next_obs
        info['true_reward'] = reward
        self.ep_rewards.append(reward)
        self._update_obs_stats(next_obs)

        if terminated or truncated:
            self._update_ret_stats()

        next_obs = self.normalize_obs(next_obs)
        reward = self.normalize_reward(reward)
        
        # 반환 타입 힌트도 np.ndarray로 명시
        return np.array(next_obs, dtype=np.float32), reward, terminated, truncated, info

    # BaseEnv의 시그니처와 정확히 일치시킵니다.
    def random_action_sample(self) -> np.ndarray:
        # CraneEnv에 random_action_sample이 정의되어 있다면 그대로 호출
        if hasattr(self.env, 'random_action_sample'):
            return self.env.random_action_sample()
        # 없다면 action_space를 이용해 생성
        else:
            return self.env.action_space.sample()

    # --- 내부 헬퍼 함수들 ---
    @property
    def running_obs_var(self) -> np.ndarray:
        return self.obs_M2 / self.obs_count

    @property
    def running_ret_var(self) -> float:
        return self.ret_M2 / self.ret_count

    def _update_obs_stats(self, obs: np.ndarray):
        self.obs_count += 1
        delta = obs - self.running_obs_mean
        self.running_obs_mean += delta / self.obs_count
        delta2 = obs - self.running_obs_mean
        self.obs_M2 += delta * delta2
    
    def _update_ret_stats(self):
        discounted_returns = []
        R = 0.0
        for r in reversed(self.ep_rewards):
            R = float(r) + self.gamma * R
            discounted_returns.insert(0, R)
        
        for ret in discounted_returns:
            self.ret_count += 1
            delta = ret - self.running_ret_mean
            self.running_ret_mean += delta / self.ret_count
            delta2 = ret - self.running_ret_mean
            self.ret_M2 += delta * delta2
        
        self.ep_rewards = []

    def normalize_obs(self, obs: Any) -> Any:
        obs = np.clip(obs, -10, 10)
        return (obs - self.running_obs_mean) / np.sqrt(self.running_obs_var + 1e-8)

    def normalize_reward(self, reward: SupportsFloat) -> SupportsFloat:
        reward = np.clip(reward, -10, 10)
        return float(reward) / np.sqrt(self.running_ret_var + 1e-8)
        
    def render(self):
        self.env.render()