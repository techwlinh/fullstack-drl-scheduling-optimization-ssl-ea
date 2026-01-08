from typing import Dict, Tuple, Any, Optional, List
from collections import defaultdict

import torch
import torch.nn as nn

from src.simulation.tool.machine import Machine
from src.simulation.tool.lot import Lot
from src.simulation.instance import Instance
from src.simulation.dispatching.dispatcher import dispatcher_map, Dispatchers
from src.simulation.dispatching.batch import build_batch
from src.config import Settings

settings = Settings()


def get_lots_to_dispatch_by_lot(
    instance: Instance,
    current_time: int,
    tools_type: list,
    net: nn.Module,
    last_sort_time: float,
):
    if last_sort_time != current_time:
        if len(instance.usable_lots) > 1:
            priority_jobs = get_lot_priority(
                lots=instance.usable_lots,
                instance=instance,
                current_time=current_time,
                tools_type=tools_type,
                net=net,
            )
            for lot, associated_priority in zip(instance.usable_lots, priority_jobs):
                lot.ptuple = (
                    0 if lot.cqt_waiting else 1,
                    -lot.priority,
                    associated_priority,
                )
            instance.usable_lots.sort(key=lambda x: x.ptuple)
        last_sort_time = current_time

    lots = instance.usable_lots
    min_set_time_for_machine = float("inf")
    setup_machine, setup_batch = None, None
    family_lock = None

    for i in range(len(lots)):
        lot: Lot = lots[i]
        if family_lock is None or family_lock == lot.actual_step.family:
            family_lock = lot.actual_step.family

            if lot.actual_step.setup_needed == "":
                most_waiting_machine_no_setup = (-1, float("inf"))
                most_waiting_machine = (-1, float("inf"))

                for machine_idx, machine in enumerate(lot.waiting_machines):
                    machine: Machine

                    if machine.current_setup == "":
                        if most_waiting_machine_no_setup[1] > machine.free_since:
                            most_waiting_machine_no_setup = (
                                machine_idx,
                                machine.free_since,
                            )
                        if most_waiting_machine[1] > machine.free_since:
                            most_waiting_machine = (machine_idx, machine.free_since)

                if most_waiting_machine_no_setup[0] != -1:
                    return (
                        lot.waiting_machines[most_waiting_machine_no_setup[0]],
                        build_batch(lot, lots[i + 1 :]),
                        last_sort_time,
                    )
                else:
                    return (
                        lot.waiting_machines[most_waiting_machine[0]],
                        build_batch(lot, lots[i + 1 :]),
                        last_sort_time,
                    )

            else:
                for machine in lot.waiting_machines:
                    machine: Machine
                    if lot.actual_step.setup_needed == machine.current_setup:
                        return machine, build_batch(lot, lots[i + 1 :]), last_sort_time
                    else:
                        setup_time_for_machine = Dispatchers.get_setup(
                            new_setup=lot.actual_step.setup_needed,
                            machine=machine,
                            actual_step_setup_time=lot.actual_step.setup_time,
                            setups=instance.setups,
                        )
                        if setup_machine is None:
                            setup_machine = machine
                            setup_batch = i
                        if machine.min_runs_left is None:
                            if min_set_time_for_machine > setup_time_for_machine:
                                min_set_time_for_machine = setup_time_for_machine
                                setup_machine = machine
                                setup_batch = i
    return (
        setup_machine,
        build_batch(lots[setup_batch], lots[setup_batch + 1 :]),
        last_sort_time,
    )


def get_lot_priority(
    lots: List[Lot],
    instance: Instance,
    current_time: int,
    tools_type: list,
    net: nn.Module,
):
    with torch.no_grad():
        percent_processed = []
        left_to_deadline = []
        total_waiting = []
        waiting_last_step = []
        lot_to_lens = []
        priorities = []
        remaining_times = []
        min_setup_times = []
        current_op_mean = []
        nb_machine_set_up = []
        min_batching = []
        max_batching = []

        free_tools_type = []
        for lot in lots:
            percent_processed.append(
                (lot.full_time - lot.remaining_time) / lot.full_time
            )
            left_to_deadline.append(lot.deadline_at - current_time)
            total_waiting.append(lot.waiting_time)
            waiting_last_step.append(current_time - lot.free_since)
            lot_to_lens.append(len(lot.dedications))
            priorities.append(lot.priority)
            remaining_times.append(lot.remaining_time)
            current_op_mean.append(lot.actual_step.processing_time.avg())

            min_setup_time, tmp_nb = get_min_setup_time(lot, instance)
            min_setup_times.append(min_setup_time)
            min_batching.append(lot.actual_step.batch_min)
            max_batching.append(lot.actual_step.batch_max)

            free_tools_type.append(lot.waiting_machines[0].group)
            nb_machine_set_up.append(tmp_nb)

        percent_processed = torch.FloatTensor(percent_processed).reshape(-1, 1)
        left_to_deadline = torch.FloatTensor(left_to_deadline).reshape(-1, 1)
        total_waiting = torch.FloatTensor(total_waiting).reshape(-1, 1)
        waiting_last_step = torch.FloatTensor(waiting_last_step).reshape(-1, 1)
        lot_to_lens = torch.FloatTensor(lot_to_lens).reshape(-1, 1)
        priorities = torch.FloatTensor(priorities).reshape(-1, 1)
        remaining_times = torch.FloatTensor(remaining_times).reshape(-1, 1)
        min_setup_times = torch.FloatTensor(min_setup_times).reshape(-1, 1)
        current_op_mean = torch.FloatTensor(current_op_mean).reshape(-1, 1)
        nb_machine_set_up = torch.FloatTensor(nb_machine_set_up).reshape(-1, 1)
        min_batching = torch.FloatTensor(min_batching).reshape(-1, 1)
        max_batching = torch.FloatTensor(max_batching).reshape(-1, 1)

        lots_rep = torch.hstack(
            (
                percent_processed,
                left_to_deadline,
                total_waiting,
                waiting_last_step,
                lot_to_lens,
                priorities,
                remaining_times,
                min_setup_times,
                current_op_mean,
                nb_machine_set_up,
                min_batching,
                max_batching,
            )
        )
        free_tools_type = [
            (
                tools_type.index(x)
                if not x.startswith("Delay_")
                else tools_type.index("Delay")
            )
            for x in free_tools_type
        ]

        priority_jobs = net(lots_rep, torch.LongTensor(free_tools_type)).view(-1)
        return priority_jobs


def get_min_setup_time(lot: Lot, instance: Instance) -> Tuple[float, float]:
    min_setup_time = float("inf")
    tmp_nb = 0
    if lot.actual_step.setup_needed != "":
        machine: Machine
        for machine in lot.waiting_machines:
            if machine.current_setup != lot.actual_step.setup_needed:
                if lot.actual_step.setup_time:
                    min_setup_time = min(min_setup_time, lot.actual_step.setup_time)
                elif (
                    machine.current_setup,
                    lot.actual_step.setup_needed,
                ) in instance.setups:
                    min_setup_time = min(
                        min_setup_time,
                        instance.setups[
                            (machine.current_setup, lot.actual_step.setup_needed)
                        ],
                    )
                elif ("", lot.actual_step.setup_needed) in instance.setups:
                    min_setup_time = min(
                        min_setup_time,
                        instance.setups[("", lot.actual_step.setup_needed)],
                    )
                else:
                    min_setup_time = 0

            else:
                min_setup_time = 0
                tmp_nb += 1

    else:
        min_setup_time = 0
        tmp_nb = len(lot.waiting_machines)

    return min_setup_time, tmp_nb
