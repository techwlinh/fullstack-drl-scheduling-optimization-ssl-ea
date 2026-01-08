from typing import Dict, Any, Optional, Tuple, List
from collections import defaultdict

import cloudpickle

from src.config import Settings
from src.simulation.cost import CostFunction
from src.simulation.file_instance import FileInstance
from src.simulation.dispatching.dispatcher import dispatcher_map
from src.simulation.tool.machine import Machine
from src.simulation.tool.lot import Lot

import logging
logger = logging.getLogger(__name__)

last_sort_time = -1


class GreedySimulation:
    def __init__(self, files: Dict[str, Any]):
        self.settings = Settings()
        self.sim_settings = self.settings.simulation_greedy

        self.cost_function = CostFunction()
        self.instance = FileInstance(
            files=files,
            run_to=self.sim_settings.run_to_greedy,
            l4m_strategy=self.sim_settings.l4m_strategy,
            cost_fn=self.cost_function,
        )
        logger.info(f'Finished initialize FileInstance')

        self.dispatcher = dispatcher_map[self.sim_settings.dispatching_rule]

    def dispatch(self):
        while not self.instance.done:
            done = self.instance.next_decision_point()
            self.instance.print_progress_in_days()

            if done or self.instance.current_time > self.sim_settings.run_to_greedy:
                with open("data/365days_HVLM.pkl", mode="wb") as file:
                    cloudpickle.dump(self.instance, file)
                break

            if self.sim_settings.l4m_strategy:
                machine, lots = self.get_lots_to_dispatch_by_machine()
                if not lots:
                    self.instance.usable_machines.remove(machine)
                else:
                    self.instance.dispatch(machine, lots)
                    
            else:
                machine, lots = self.get_lots_to_dispatch_by_lot()
                if not lots:
                    self.instance.usable_lots.clear()
                    self.instance.next_step()
                else:
                    self.instance.dispatch(machine, lots)
                
                    
        output = self.instance.finalize()
        print(self.instance.current_time_days, ' days simulated in ')
        print(f'Cost after {self.settings.simulation_greedy.run_to_greedy} days is {output}')

    def dispatching_combined_per_machine(
        self, machine: Machine, time: float, setups: Dict[Tuple[Any, Any], int]
    ):
        """
        Assign priority tuples to all waiting lots for a specific machine using the dispatcher.

        This method processes all lots currently waiting at a machine and calculates their
        priority tuples based on the dispatching logic. The priority tuples are used to
        determine the order in which lots should be processed.

        Args:
            machine (Machine): The machine object whose waiting lots need priority assignment.
            time (float): The current simulation time used for priority calculations.
            setups (Dict[Tuple[Any, Any], int]): A dictionary mapping setup transitions
                (from_state, to_state) to their corresponding setup times.

        Returns:
            None: This method modifies the lots in-place by setting their ptuple attribute.

        Side Effects:
            - Updates the `ptuple` attribute of each lot in `machine.waiting_lots`
        """
        for lot in machine.waiting_lots:
            lot.ptuple = self.dispatcher(
                lot=lot, time=time, machine=machine, setups=setups
            )

    def get_lots_to_dispatch_by_machine(self, machine: Optional[Machine] = None):
        time = self.instance.current_time
        if not machine:
            machine = next(iter(self.instance.usable_machines))
        self.dispatching_combined_per_machine(
            machine=machine, time=time, setups=self.instance.setups
        )

        wl = sorted(
            machine.waiting_lots, key=lambda x: x.ptuple if x.ptuple is not None else ()
        )
        lot = wl[0]

        if lot.actual_step is None:
            raise ValueError(f"Lot has no actual step")

        if lot.actual_step.batch_max > 1:
            lot_m = defaultdict(lambda: [])

            for w in wl:
                if w.actual_step is None:
                    raise ValueError(f"Lot w has no actual step")
                else:
                    lot_m[w.actual_step.step_name].append(w)

            lot_l = sorted(
                list(lot_m.values()),
                key=lambda x: (
                    x[0].ptuple[0],  # cqt priority
                    x[0].ptuple[1],  # min run setup
                    -min(1, len(x) / x[0].actual_step.batch_max),
                    0 if len(x) >= x[0].actual_step.batch_min else 1,
                    *(x[0].ptuple[2:]),
                ),
            )

            lots: Optional[List[Lot]] = lot_l[0]
            if len(lots) > lots[0].actual_step.batch_max:
                lots = lots[: lots[0].actual_step.batch_max]
            if len(lots) < lots[0].actual_step.batch_max:
                lots = None

        else:
            lots = [lot]

        if lots and machine.current_setup != lots[0].actual_step.setup_needed:
            m: Machine
            for m in self.instance.family_machines[machine.family]:
                if (
                    m in self.instance.usable_machines
                    and m.current_setup == lots[0].actual_step.setup_needed
                ):
                    machine = m
                    break

        if (
            lots
            and machine.dispatch_failed < 5
            and machine.min_runs_left
            and machine.min_runs_setup != lots[0].actual_step.setup_needed
        ):
            machine.dispatch_failed += 1
            lots = None

        if lots:
            machine.dispatch_failed = 0
        return machine, lots

    def get_lots_to_dispatch_by_lot(self):
        global last_sort_time
        if last_sort_time != self.instance.current_time:
            for lot in self.instance.usable_lots:
                lot.ptuple = self.dispatcher(lot, self.instance.current_time, None)
            last_sort_time = self.instance.current_time
            self.instance.usable_lots.sort(key=lambda k: k.ptuple)
        lots = self.instance.usable_lots
        setup_machine, setup_batch = None, None
        min_run_break_machine, min_run_break_batch = None, None
        family_lock = None
        for i in range(len(lots)):
            lot: Lot = lots[i]
            if family_lock is None or family_lock == lot.actual_step.family:
                family_lock = lot.actual_step.family
                assert len(lot.waiting_machines) > 0
                if lot.actual_step.setup_needed == '':
                    for machine in lot.waiting_machines:
                        if machine.current_setup == '':
                            return machine, build_batch(lot, lots[i + 1:])
                for machine in lot.waiting_machines:
                    if lot.actual_step.setup_needed == '' or lot.actual_step.setup_needed == machine.current_setup:
                        return machine, build_batch(lot, lots[i + 1:])
                    else:
                        if setup_machine is None and machine.min_runs_left is None:
                            setup_machine = machine
                            setup_batch = i
                        if min_run_break_machine is None:
                            min_run_break_machine = machine
                            min_run_break_batch = i
        if setup_machine is not None:
            return setup_machine, build_batch(lots[setup_batch], lots[setup_batch + 1:])
        return min_run_break_machine, build_batch(lots[min_run_break_batch], lots[min_run_break_batch + 1:])

def build_batch(lot, nexts):
    batch = [lot]
    if lot.actual_step.batch_max > 1:
        for bo_lot in nexts:
            if lot.actual_step.step_name == bo_lot.actual_step.step_name:
                batch.append(bo_lot)
            if len(batch) == lot.actual_step.batch_max:
                break
    return batch