import ray
import numpy as np

import torch
import torch.nn as nn

from src.models.agent.model import Network
from src.models.agent.remote import one_pop_iter

from src.config import Settings

import logging

logging.basicConfig(
    level=logging.DEBUG,  # Set the default logging level
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)  # Set the minimum level for this specific logger


def run_rl(tools_type: list):
    settings = Settings()

    rl_net = Network(
        input_dim=12,  # number of features for training
        embedding_len=len(tools_type),
        normalizer_state_dict_path=settings.weight_path.normalizer,
        embedding_state_dict_path=settings.weight_path.embedding,
    )

    optim = torch.optim.Adam(
        params=rl_net.inner_net.parameters(), lr=settings.training_args.lr_rl, eps=1e-4
    )

    population = [
        Network(
            input_dim=12,
            embedding_len=len(tools_type),
            normalizer_state_dict_path=settings.weight_path.normalizer,
            embedding_state_dict_path=settings.weight_path.embedding,
        )
        for _ in range(settings.training_args.population_size)
    ]

    # Initialize population with rl_net full state (including normalizer & embedding)
    for pop_member in population:
        pop_member.load_state_dict(rl_net.state_dict())
        pop_member.train()

    best_solution = float("inf")
    for idx in range(settings.training_args.training_epochs):
        normal = torch.distributions.normal.Normal(
            loc=0, scale=settings.training_args.sigma
        )
        optim.zero_grad()

        # %% adding noise for population parameters
        with torch.no_grad():
            mean = nn.utils.parameters_to_vector(rl_net.inner_net.parameters())
            noises = normal.sample(
                [settings.training_args.population_size, mean.shape[0]]
            )
            half = len(noises) // 2
            noises[-half:] = -1 * noises[:half]
            pop_params = mean + noises
            for n in range(settings.training_args.population_size):
                nn.utils.vector_to_parameters(
                    vec=pop_params[n], parameters=population[n].inner_net.parameters()
                )

        # %% running population to get reward
        output_iter = ray.get(
            [
                one_pop_iter.remote(population[n])
                for n in range(settings.training_args.population_size)
            ]
        )
        output_iter = np.array(output_iter, dtype=float)
        best_pop = np.argmin(output_iter)
        if output_iter[best_pop] < best_solution:
            best_solution = output_iter[best_pop]
        mean_result = np.mean(output_iter)
        std_result = np.std(output_iter)
        advantage = torch.from_numpy(
            rank_transformation(rewards=output_iter)
        ).unsqueeze(0)
        logger.info(
            f"Iteration {idx + 1} best solution found "
            f"{output_iter[best_pop]} with a mean of {round(mean_result, 2)} +- {round(std_result, 2)} "
            f"running for {settings.simulation_greedy.run_to_training /3600 / 24} days"
        )

        grad: torch.Tensor = (
            torch.mm(advantage, noises)
            / (
                settings.training_args.population_size
                * 2
                * settings.training_args.sigma
            )
        ).squeeze(0)
        index = 0
        for param in rl_net.inner_net.parameters():
            num_param = param.numel()
            param.grad = grad[index : index + num_param].view_as(param).data
            param.grad.data.clamp_(-1.0, 1.0)
            index += num_param
        optim.step()

        # %% evaluate main rl_net after update
        main_net_cost = ray.get(one_pop_iter.remote(rl_net))
        logger.info(
            f"Main RL net evaluation: {round(main_net_cost, 2)} "
            f"(best pop: {round(output_iter[best_pop], 2)}, "
            f"improvement: {round(best_solution - main_net_cost, 2)})"
        )

        logger.info(f"Saving model weights for epoch {idx + 1}...")
        torch.save(rl_net.state_dict(), "src/models/weights/rlnet.pt")
        torch.save(optim.state_dict(), "src/models/weights/optim.pt")

        settings.training_args.sigma *= 0.975


def _center_function(population_size):
    centers = np.arange(0, population_size, dtype=np.float32)
    centers = centers / (population_size - 1)
    centers -= 0.5
    return centers


def _compute_ranks(rewards):
    rewards = np.array(rewards)
    ranks = np.empty(rewards.size, dtype=int)
    ranks[rewards.argsort()] = np.arange(rewards.size)
    return ranks


def rank_transformation(rewards):
    ranks = _compute_ranks(rewards)
    values = _center_function(rewards.size)
    return values[ranks]
