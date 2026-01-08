import os

from src.config import Settings
from src.data.preprocessing import DataPreprocessing
from src.data.warmup import GreedySimulation

import logging

logging.basicConfig(
    level=logging.DEBUG,  # Set the default logging level
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)  # Set the minimum level for this specific logger


def run_greedy():
    settings = Settings()

    # %% loading dataset
    logger.info(
        f'Loading dataset "{settings.dataset.dataset_name}" for {settings.simulation_greedy.run_to_greedy} days .....'
    )

    data_preprocessing = DataPreprocessing(
        data_dir=os.path.join("data", settings.dataset.dataset_name)
    )
    files = data_preprocessing.read_files()
    
    # %% run simulation warmup to simulate actual scheduling
    greedy = GreedySimulation(files=files)
    greedy.dispatch()

    # %% normalization data
