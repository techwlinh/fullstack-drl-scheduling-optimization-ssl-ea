import cloudpickle
import os
from pathlib import Path

import torch
import torch.nn as nn
from torch.utils.data import TensorDataset, DataLoader
from tqdm import tqdm

from src.models.ssl.lot import get_lot_representation
from src.models.normalizer import Normalizer
from src.models.ssl.model import SelfSupervision


from src.simulation.cost import CostFunction
from src.simulation.instance import Instance
from src.config import Settings

import logging

logger = logging.getLogger(__name__)

device = "mps"


def open_pkl_simulation(dataset_name: str = "hvlm") -> Instance:
    with open(f"data/365days_{dataset_name.upper()}.pkl", mode="rb") as file:
        return cloudpickle.load(file, fix_imports=True)


def run_self_supervision():
    settings = Settings()

    # Create cache directory
    cache_dir = Path("data/cache")
    cache_dir.mkdir(exist_ok=True)

    data_cache_path = cache_dir / "ssl_training_data.pt"
    normalizer_path = Path("src/models/weights/normalizer.pt")

    # Check if cached data exists
    if data_cache_path.exists():
        logger.info("Loading cached training data...")
        cached_data = torch.load(data_cache_path)
        lot_representation_self = cached_data["representations"]
        targets_lot = cached_data["targets"]
        tools_type = cached_data["tools_type"]
        logger.info(f"Loaded {len(lot_representation_self)} samples from cache")
    else:
        logger.info("Cache not found. Running simulation to collect data...")
        sim_instance = open_pkl_simulation(dataset_name="hvlm")

        cost_function = CostFunction()
        tools_type = list(
            set(
                [
                    x.group if not x.group.startswith("Delay_") else "Delay"
                    for x in sim_instance.machines
                ]
            )
        )

        lot_representation_self = []
        targets_lot = []
        last_sort_time = -1
        while not sim_instance.done:
            done = sim_instance.next_decision_point()
            sim_instance.print_progress_in_days()

            if done or sim_instance.current_time > settings.simulation_greedy.run_to:
                break

            machine, lots, last_sort_time = get_lot_representation(
                instance=sim_instance,
                current_time=sim_instance.current_time,
                tools_type=tools_type,
                last_sort_time=last_sort_time,
                lot_ref_self=lot_representation_self,
                targets_lot=targets_lot,
            )
            if lots is None:
                sim_instance.usable_lots.clear()
                sim_instance.next_step()
            else:
                sim_instance.dispatch(machine, lots)

        sim_instance.finalize()

        # %% get normalizer
        with torch.no_grad():
            lot_representation_self = torch.cat(lot_representation_self)
            lot_mean = torch.mean(lot_representation_self, dim=0)
            lot_std = torch.std(lot_representation_self, dim=0)

            normalizer = Normalizer(input_dim=12)
            normalizer.mean = nn.Parameter(lot_mean)
            normalizer.std = nn.Parameter(lot_std)
            lot_representation_self = normalizer(lot_representation_self)
            torch.save(normalizer.state_dict(), normalizer_path)

        targets_lot = torch.cat(targets_lot)

        # Cache the processed data
        logger.info("Saving processed data to cache...")
        torch.save(
            {
                "representations": lot_representation_self,
                "targets": targets_lot,
                "tools_type": tools_type,
            },
            data_cache_path,
        )

    # Sample data
    perm = torch.randperm(lot_representation_self.size(0))
    idx = perm[:200000]

    # %% create dataset
    dataset = TensorDataset(lot_representation_self[idx], targets_lot[idx])
    dataloader = DataLoader(dataset, batch_size=64, num_workers=0, pin_memory=True)

    # %% training
    master_neural_net = SelfSupervision(input_dim=12, embedding_len=len(tools_type)).to(
        device
    )
    optim = torch.optim.Adam(params=master_neural_net.parameters(), lr=1e-4)
    loss_fn = torch.nn.CrossEntropyLoss(label_smoothing=0.1)
    l1_weight = 0.2

    for i in range(20):
        total_loss = 0
        mini_batch_count = 0
        correct = 0
        total = 0

        for X, y in tqdm(dataloader):
            X, y = X.to(device), y.to(device)
            optim.zero_grad()
            y_prime = master_neural_net(X, y)
            loss = loss_fn(y_prime, y)
            l1_penalty = l1_weight * torch.norm(
                master_neural_net.embedding.embedding, 2
            )
            loss = loss + l1_penalty
            loss.backward()
            optim.step()

            total_loss += loss.item()
            mini_batch_count += 1
            _, predicted = torch.max(y_prime, 1)
            total += y.size(0)
            correct += (predicted == y).sum().item()

        logger.info(
            f"Loss {total_loss / mini_batch_count} --- Accuracy = {correct / total}"
        )
    torch.save(
        master_neural_net.embedding.state_dict(), "src/models/weights/embedding.pt"
    )
