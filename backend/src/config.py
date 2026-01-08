from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings


class DatasetSettings(BaseSettings):
    dataset_name: str = Field(
        default="SMT2020_HVLM", description="Dataset name: HVLM / LVHM"
    )


class SimulationGreedy(BaseSettings):
    run_to_greedy: int = Field(
        default=3600 * 24 * 10, description="Run-to setting for greedy create pkl file"
    )
    run_to_training: int = Field(
        default=3600 * 24 * 30, description="Run-to for training RL agent"
    )

    l4m_strategy: bool = Field(
        default=False,
        description="Job assignment strategy including lot-to-machine and machine-to-lot",
    )
    dispatching_rule: str = Field(
        default="fifo",
        description="Dispatching rule after all priority jobs are processed",
    )


class TrainingArgs(BaseSettings):
    training_epochs: int = Field(default=30)
    population_size: int = Field(
        default=10, description="Number of particle for reward searching for RL agent"
    )
    lr_rl: float = Field(default=0.001, description="Learning rate for RL agent")
    sigma: float = Field(default=0.005, description="Distribution sigma")


class WeightPath(BaseSettings):
    normalizer: str = Field(
        default="src/models/weights/normalizer.pt",
        description="Pretrained weights of Normalizer",
    )
    embedding: str = Field(default="src/models/weights/embedding.pt")


class Settings(BaseModel):
    dataset: DatasetSettings = Field(default_factory=DatasetSettings)
    simulation_greedy: SimulationGreedy = Field(default_factory=SimulationGreedy)

    weight_path: WeightPath = Field(default_factory=WeightPath)
    training_args: TrainingArgs = Field(default_factory=TrainingArgs)
