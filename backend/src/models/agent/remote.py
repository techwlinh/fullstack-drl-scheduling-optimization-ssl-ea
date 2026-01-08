import ray
import cloudpickle

import torch
import torch.nn as nn

from src.simulation.instance import Instance
from src.config import Settings

from src.simulation.dispatching.get_lots import get_lots_to_dispatch_by_lot


settings = Settings()


@ray.remote
def one_pop_iter(net: nn.Module):
    with torch.no_grad():

        with open("data/365days_HVLM.pkl", mode="rb") as file:
            instance: Instance = cloudpickle.load(file, fix_imports=True)
        tools_type = instance.get_tools_type()

        last_sort_time = -1

        while not instance.done:
            done = instance.next_decision_point()

            if (
                done
                or instance.current_time > settings.simulation_greedy.run_to_training
            ):
                break

            machine, lots, last_sort_time = get_lots_to_dispatch_by_lot(
                instance=instance,
                current_time=int(instance.current_time),
                tools_type=tools_type,
                net=net,
                last_sort_time=last_sort_time,
            )

            if lots is None:
                instance.usable_lots.clear()
                instance.next_step()
            elif machine is not None:
                instance.dispatch(machine, lots)

        outputs = instance.finalize()
        # print(instance.current_time_days, " days simulated in ")
        # print(f"Cost after {settings.simulation_greedy.run_to_greedy} days is {outputs}")
        return outputs[0]
