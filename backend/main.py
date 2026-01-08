import ray
import cloudpickle

from script.run_greedy import run_greedy
from script.run_ssl import run_self_supervision
from script.run_rl import run_rl

from src.simulation.instance import Instance

# Initialize Ray with runtime environment that excludes large files
ray.init(
    runtime_env={
        "working_dir": ".",
        "excludes": [
            "data/cache/",
            "__pycache__/",
            "**/__pycache__/",
            ".venv/",
            "*.pyc",
            ".git/",
            ".gitignore",
            "*.ipynb_checkpoints/",
        ],
    },
    logging_level="WARNING",
    _metrics_export_port=None,  # Disable metrics export
)

with open("data/365days_HVLM.pkl", mode="rb") as file:
    instance: Instance = cloudpickle.load(file, fix_imports=True)

tools_type = instance.get_tools_type()

# run_greedy()
# run_self_supervision()
run_rl(tools_type)
