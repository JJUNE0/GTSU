from algorithms import SAC, TD3
from .runner import Runner

import torch

from typing import Any
import numpy as np

from utils.utils import _get_default

class Trainer:
    def __init__(self, env, eval_env, config):
        
        self.env = env
        self.eval_env = eval_env
        self.algorithm = config.algorithm
        self.config = config
        
        seed = _get_default(getattr(config, "seed", None), 0) 
        np.random.seed(seed)
        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
        
        # Check CUDA environment
        if config['device'] == 'cuda' and not torch.cuda.is_available():
            config['device'] = 'cpu'
            

        if self.algorithm.name in ['sac', 'SAC']:
            algorithm = SAC(env, config)
        elif self.algorithm.name in ['td3', 'TD3']:
            algorithm = TD3(env, config)

        else:
            print("Choose an algorithm in {'td3', 'sac'}.")
            raise NameError
        
        self.runner = Runner(env, eval_env, algorithm, config)
    
    def run(self):
        self.runner.run()
        return
    
    def stop(self):
        self.runner.stop()
        return