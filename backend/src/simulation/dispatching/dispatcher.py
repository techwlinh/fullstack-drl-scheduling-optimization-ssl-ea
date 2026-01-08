from typing import Optional, Dict, Tuple, Any


from src.simulation.tool.lot import Lot
from src.simulation.tool.machine import Machine

import logging

logger = logging.getLogger(__name__)


class Dispatchers:
    """
    Dispatching rules (priority rules). Speically, when machine becomes free and multiple lots are waiting,
    a dispatcher decides which lot should be processed next.

    Dispatching rules follow hierarchical dispatching strategy in SMT2020:
        1. Critic queue time (CQT) from previous operation
        2. Lot priority (super -> hot -> regular)
        3. Setup avoidance
        4. Generic heuristic
    """

    @staticmethod
    def get_setup(new_setup, machine, actual_step_setup_time, setups):
        if new_setup != "" and machine.current_setup != new_setup:
            if actual_step_setup_time is not None:
                return actual_step_setup_time
            elif (machine.current_setup, new_setup) in setups:
                return setups[(machine.current_setup, new_setup)]
            elif ("", new_setup) in setups:
                return setups[("", new_setup)]
        return 0

    @staticmethod
    def fifo_ptuple_for_lot(
        lot: Lot,
        time: float,
        machine: Machine,
        setups: Optional[Dict[Tuple[Any, Any], int]] = None,
    ) -> Tuple[int, int, int, int]:
        """
        Calculate a priority tuple for a lot using FIFO (First In, First Out) dispatching logic.
        This function generates a tuple that determines the priority of a lot for scheduling.
        The tuple is used to sort lots, with lower values indicating higher priority.
        Args:
            lot (Lot): The lot to calculate the priority tuple for.
            time (float): The current simulation time.
            machine (Machine): The machine being considered for processing the lot. Can be None.
            setups (Optional[Dict[Tuple[Any, Any], int]], optional): A dictionary mapping setup
                transitions to their durations. Defaults to None.
        Returns:
            tuple: A priority tuple used for sorting lots. The structure varies based on whether
                a machine is provided:
                With machine:
                    - (cqt_waiting_flag, -priority, min_runs_compatibility, avg_processing_time, deadline)
                Without machine:
                    - (cqt_waiting_flag, -priority, avg_processing_time, deadline)
                Where:
                    - cqt_waiting_flag: 0 if lot is waiting in CQT, 1 otherwise
                    - -priority: Negative lot priority (higher priority lots get lower values)
                    - min_runs_compatibility: 0 if compatible with machine's min runs setup, 1 otherwise
                    - avg_processing_time: Average processing time for the current step
                    - deadline: Lot's deadline timestamp
                Returns empty tuple () if the lot has no actual step.
        Note:
            The function caches the result in lot.ptuple when a machine is provided.
            Logs an error if the lot's actual_step is None.
        """
        if lot.actual_step:
            if machine:
                lot.ptuple = (
                    0 if lot.cqt_waiting else 1,
                    -lot.priority,
                    (
                        0
                        if machine.min_runs_left is None
                        or machine.min_runs_setup == lot.actual_step.setup_needed
                        else 1
                    ),
                    lot.actual_step.processing_time.avg(),
                    lot.deadline_at,
                )
                return lot.ptuple
            else:
                return (
                    0 if lot.cqt_waiting else 1,
                    -lot.priority,
                    lot.actual_step.processing_time.avg(),
                    lot.deadline_at,
                )
        else:
            logger.error(f"Actual step in lot is None")
            raise

    @staticmethod
    def cr_ptuple_for_lot(lot: Lot, time, machine: Machine = None, setups=None):
        if machine:
            lot.ptuple = (
                0 if lot.cqt_waiting else 1,
                -lot.priority,
                (
                    0
                    if machine.min_runs_left is None
                    or machine.min_runs_setup == lot.actual_step.setup_needed
                    else 1
                ),
                Dispatchers.get_setup(
                    new_setup=lot.actual_step.setup_needed,
                    machine=machine,
                    actual_step_setup_time=lot.actual_step.setup_time,
                    setups=setups,
                ),
                lot.cr(time),
            )
            return lot.ptuple
        else:
            return 0 if lot.cqt_waiting else 1, -lot.priority, lot.cr(time)


dispatcher_map = {
    "fifo": Dispatchers.fifo_ptuple_for_lot,
    "cr": Dispatchers.cr_ptuple_for_lot,
    # "random": Dispatchers.random_ptuple_for_lot,
}
