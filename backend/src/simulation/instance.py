from typing import List, Dict, Tuple, Set, Union, Any
from collections import defaultdict

from src.simulation.tool.machine import Machine
from src.simulation.tool.route import Route
from src.simulation.tool.lot import Lot
from src.simulation.event.breakdown import BreakdownEvent
from src.simulation.dispatching.l4m import Lot4MachineDispatchingManager
from src.simulation.dispatching.m4l import Machine4LotDispatchManager

from src.simulation.cost import CostFunction
from src.simulation.event.event_queue import EventQueue
from src.simulation.event.machine import MachineDoneEvent
from src.simulation.event.lot import LotDoneEvent
from src.simulation.event.release import ReleaseEvent

from src.config import Settings

import logging

logging.basicConfig(
    level=logging.DEBUG,  # Set the default logging level
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)  # Set the minimum level for this specific logger

settings = Settings()


class Instance:
    def __init__(
        self,
        machines: List[Machine],
        routes: Dict[str, Route],
        lots: List[Lot],
        setups: Dict[Tuple[Any, Any], int],
        setup_min_run: Dict[str, int],
        breakdowns: List[BreakdownEvent],
        lot_for_machines: bool,
        cost_function: CostFunction,
    ):
        self.cost_function = cost_function
        self.lot_waiting_at_machine: Dict[str, Tuple[float, float]] = defaultdict(
            lambda: (0, 0)
        )

        self.machines = machines
        self.free_machines: List[bool] = []
        self.usable_machines: Set[Machine] = set()
        self.family_machines: Dict[str, List[Machine]] = defaultdict(lambda: [])
        for machine in self.machines:
            self.family_machines[machine.family].append(machine)

        self.usable_lots: List[Lot] = []
        self.routes = routes
        self.setups = setups
        self.setup_min_run = setup_min_run

        self.dispatching_manager = (
            Lot4MachineDispatchingManager()
            if lot_for_machines
            else Machine4LotDispatchManager()
        )
        self.dispatching_manager.init(self)

        self.dispatchable_lots: List[Lot] = lots
        self.dispatchable_lots.sort(key=lambda x: x.release_at)
        self.active_lots: List[Lot] = []
        self.done_lots: List[Lot] = []

        self.events = EventQueue()

        self.current_time = 0
        self.free_up_machines(self.machines)
        for breakdown in breakdowns:
            self.add_event(breakdown)

        self.printed_days = -1
        self.history = []

    def free_up_machines(self, machines: List[Machine]):
        for machine in machines:
            machine.events.clear()
            machine.free_since = self.current_time
            self.dispatching_manager.free_up_machines(self, machine=machine)

    def free_up_lots(self, lots: List[Lot]):
        for lot in lots:
            lot.free_since = self.current_time
            step_found = False

            while len(lot.remaining_steps) > 0:
                old_step = None
                if lot.actual_step:
                    lot.processed_steps.append(lot.actual_step)
                    old_step = lot.actual_step

                if lot.actual_step and lot.actual_step.has_to_rework(lot.idx):
                    rework_step = lot.actual_step.rework_step
                    removed = lot.processed_steps[rework_step - 1 :]
                    lot.processed_steps = lot.processed_steps[: rework_step - 1]
                    lot.remaining_steps = removed + lot.remaining_steps

                lot.actual_step, lot.remaining_steps = (
                    lot.remaining_steps[0],
                    lot.remaining_steps[1:],
                )

                if lot.actual_step.has_to_perform():
                    self.dispatching_manager.free_up_lots(self, lot)
                    step_found = True
                    break

            if not step_found:
                assert len(lot.remaining_steps) == 0
                lot.actual_step = None  # type: ignore
                lot.done_at = self.current_time
                self.active_lots.remove(lot)
                self.done_lots.append(lot)

    def add_event(self, event: Union[BreakdownEvent, MachineDoneEvent, LotDoneEvent]):
        self.events.ordered_insert(event)

    @property
    def done(self):
        return len(self.dispatchable_lots) == 0 and len(self.active_lots) == 0

    def finalize(self):
        self.cost_function.cal_cost(instance=self)
        return self.cost_function.output

    def next_decision_point(self):
        return self.dispatching_manager.next_decision_point(self)

    def next_step(self):
        process_until = []  # time until breakdown happen
        if len(self.events) > 0:
            process_until.append(max(0, self.events.first.timestamps))
        if len(self.dispatchable_lots) > 0:
            process_until.append(max(0, self.dispatchable_lots[0].release_at))

        if len(process_until) == 0:
            return

        process_until = min(process_until)

        while len(self.events) > 0 and self.events.first.timestamps <= process_until:
            event = self.events.pop_first()
            self.current_time = max(0, event.timestamps, self.current_time)
            event.handle(self)
        ReleaseEvent.handle(self, process_until)

    def handle_breakdown(self, machine: Machine, delay: float):
        ta: List[BreakdownEvent] = []
        for event in machine.events:
            if event in self.events.event_array:
                ta.append(event)
                self.events.remove(event)

        for event in ta:
            event.timestamps += delay
            self.add_event(event)

    def print_progress_in_days(self):
        if int(self.current_time_days) > self.printed_days:
            self.printed_days = int(self.current_time_days)

            if self.printed_days > 0:
                logger.info(
                    f"\rDay {self.printed_days}/{settings.simulation_greedy.run_to_greedy / 24 / 3600} ==== Throughput: "
                    f"{round(len(self.done_lots) / self.printed_days)}/day"
                    f" - Done lots: {len(self.done_lots)}/{len(self.dispatchable_lots)} lots ===="
                )

    @property
    def current_time_days(self):
        return self.current_time / 3600 / 24

    def dispatch(self, machine: Machine, lots: List[Lot]) -> Tuple[float, float]:
        self.reverse_machine_lot(lots=lots, machine=machine)

        lwam = self.lot_waiting_at_machine[machine.family]
        self.lot_waiting_at_machine[machine.family] = (
            lwam[0] + len(lots),
            lwam[1] + sum([self.current_time - l.free_since for l in lots]),
        )

        for lot in lots:
            lot.waiting_time += self.current_time - lot.free_since
            if lot.actual_step.batch_max > 1:
                lot.waiting_time_batching += self.current_time - lot.free_since
            if lot.actual_step.cqt_for_step and lot.actual_step.cqt_time:
                lot.cqt_waiting = lot.actual_step.cqt_for_step
                lot.cqt_deadline = lot.actual_step.cqt_time
            if lot.actual_step.order == lot.cqt_waiting:
                lot.cqt_deadline = None
                lot.cqt_waiting = None

        # %% compute time for lot and machine, based on distribution
        lot_time, machine_time, setup_time = self.get_time(lots, machine, self.setups)

        # %% compute per-piece preventive maintenance requirement
        for i in range(len(machine.pieces_until_maintenance)):
            machine.pieces_until_maintenance[i] -= sum([l.pieces for l in lots])

            if machine.pieces_until_maintenance[i] <= 0:
                s = machine.maintenance_time[i].sample()
                machine_time += s
                machine.pieces_until_maintenance[i] = machine.piece_per_maintenance[i]
                machine.pmed_time += s

        # %% special for dedicated lot
        for lot in lots:
            if lot.actual_step.lot_to_lens_dedication:
                lot.dedications[lot.actual_step.lot_to_lens_dedication] = machine.idx

        # %% decrease min runs requireed before next setup
        if machine.min_runs_left:
            machine.min_runs_left -= len(lots)
            if machine.min_runs_left <= 0:
                machine.min_runs_left = None
                machine.min_runs_setup = None

        # %% add events
        machine_done = self.current_time + machine_time + setup_time
        lot_done = self.current_time + lot_time + setup_time
        event1 = MachineDoneEvent(timestamps=machine_done, machines=[machine])
        event2 = LotDoneEvent(timestamps=lot_done, machines=[machine], lots=lots)
        self.add_event(event1)
        self.add_event(event2)
        machine.events += [event1, event2]

        self.history.append(
            {
                "machine_idx": machine.idx,
                "machine_name": str(machine.idx),
                "lot_ids": [lot.idx for lot in lots],
                "lot_names": [lot.name for lot in lots],
                "lot_colors": [lot.color for lot in lots],
                "start_time": self.current_time,
                "end_time": machine_done,
                "setup_time": setup_time,
                "step_name": (
                    lots[0].actual_step.step_name if lots[0].actual_step else "Unknown"
                ),
            }
        )

        return machine_done, lot_done

    def get_time(
        self, lots: List[Lot], machine: Machine, setups: Dict[Tuple[Any, Any], int]
    ) -> Tuple[float, float, float]:

        # sample processing time for all lot
        processing_timestamp = lots[0].actual_step.processing_time.sample()
        lot_time = processing_timestamp + machine.load_time + machine.unload_time
        for lot in lots:
            lot.processing_time += lot_time

        # sample transport time for all lot
        if len(lots[0].remaining_steps) > 0:
            tt = lots[0].remaining_steps[0].transport_time.sample()
            lot_time += tt
            for lot in lots:
                lot.transport_time += tt

        if lots[0].actual_step.processing_time == lots[0].actual_step.cascading_time:
            cascade_timestamp = processing_timestamp
        else:
            cascade_timestamp = lots[0].actual_step.cascading_time.sample()

        machine_time = cascade_timestamp + (
            machine.load_time + machine.unload_time if not machine.cascading else 0
        )

        # get setup time
        new_setup = lots[0].actual_step.setup_needed
        if new_setup != "" and machine.current_setup != new_setup:
            if lots[0].actual_step.setup_time:
                setup_time = lots[0].actual_step.setup_time
            elif (machine.current_setup, new_setup) in self.setups:
                setup_time = self.setups[(machine.current_setup, new_setup)]
            elif ("", new_setup) in self.setups:
                setup_time = self.setups[("", new_setup)]
            else:
                setup_time = 0
        else:
            setup_time = 0

        if new_setup in self.setup_min_run:
            machine.min_runs_left = self.setup_min_run[new_setup]
            machine.min_runs_setup = new_setup
            machine.has_min_runs = True

        if setup_time > 0:
            machine.last_setup_time = setup_time
        machine.utilized_time += machine_time
        machine.setuped_time += setup_time
        machine.last_setup = machine.current_setup
        machine.current_setup = new_setup

        return lot_time, machine_time, setup_time

    def reverse_machine_lot(self, lots: List[Lot], machine: Machine):
        self.dispatching_manager.reverse(self, lots, machine)
        
    def get_tools_type(self) -> list:
        return list(set([
            x.group if not x.group.startswith('Delay_') else 'Delay' for x in self.machines
        ]))
