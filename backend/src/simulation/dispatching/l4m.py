from typing import List

# from src.simulation.instance import Instance
from src.simulation.tool.lot import Lot
from src.simulation.tool.machine import Machine

import logging

logger = logging.getLogger(__name__)


class Lot4MachineDispatchingManager:
    """
    A manager class that handles the dispatching logic for the Lot-for-Machine (L4M) scheduling strategy.
    This class provides static methods to manage the relationship between lots and machines,
    tracking which machines are available and which lots are waiting for processing.
    """

    @staticmethod
    def init(instance):
        instance.free_machines = [False for _ in instance.machines]
        instance.usable_machines = set()

    @staticmethod
    def free_up_lots(instance, lot: Lot):
        """
        Add a lot to the waiting queues of compatible machines and update usable machines.

        This function makes a lot available for processing by adding it to the waiting_lots
        queue of all compatible machines in the lot's current step family. It also adds the
        corresponding machines to the lot's waiting_machines list. If any of these machines
        are currently free, they are added to the instance's usable_machines set.

        Args:
            instance (Instance): The simulation instance containing machine and lot information.
            lot (Lot): The lot to be made available for processing. Must have an actual_step
                attribute that specifies the current processing step.

        Note:
            - Only processes lots that have a non-None actual_step.
            - Respects dedication constraints: only adds the lot to machines it is dedicated to
            (if dedications exist for the current step) or to all family machines (if no
            dedication exists).
            - Updates both the machine's waiting_lots queue and the lot's waiting_machines list.
            - Adds free machines to instance.usable_machines for immediate processing consideration.
        """
        if lot.actual_step is not None:
            for machine in instance.family_machines[lot.actual_step.family]:
                di = lot.actual_step.order

                if di not in lot.dedications or machine.idx == lot.dedications[di]:
                    machine.waiting_lots.append(lot)
                    lot.waiting_machines.append(machine)

                    if instance.free_machines[machine.idx]:
                        instance.usable_machines.add(machine)

    @staticmethod
    def free_up_machines(instance, machine: Machine):
        """
        Free up a machine and mark it as available for scheduling.

        This function marks a machine as free and adds it to the set of usable machines
        if there are lots waiting to be processed on that machine.

        Args:
            instance (Instance): The simulation instance containing machine availability state
                and the set of usable machines.
            machine (Machine): The machine to be freed up. Must currently be marked as busy
                (free_machines[machine.idx] must be False).

        Raises:
            AssertionError: If the machine is already marked as free.

        Side Effects:
            - Sets instance.free_machines[machine.idx] to True
            - Adds the machine to instance.usable_machines if machine.waiting_lots is not empty
        """
        assert not instance.free_machines[machine.idx]

        instance.free_machines[machine.idx] = True
        if len(machine.waiting_lots) > 0:
            instance.usable_machines.add(machine)

    @staticmethod
    def next_decision_point(instance):
        while len(instance.usable_machines) == 0 and not instance.done:
            instance.next_step()
        return instance.done

    @staticmethod
    def reverse(instance, lots: List[Lot], machine: Machine):
        """
        Reverse the dispatching of lots to a machine by freeing the machine and clearing lot-machine associations.

        This function undoes the effects of dispatching lots to a machine by:
        1. Marking the machine as unavailable (not free)
        2. Removing the machine from the usable machines list
        3. Removing lots from their waiting machines' waiting lists
        4. Removing machines from usable list if they have no waiting lots
        5. Clearing the waiting machines list for each lot

        Args:
            instance (Instance): The scheduling instance containing machine and lot state information
            lots (List[Lot]): List of lots that were dispatched to the machine
            machine (Machine): The machine to which the lots were dispatched

        Returns:
            None

        Side Effects:
            - Modifies instance.free_machines dictionary
            - Modifies instance.usable_machines list
            - Modifies waiting_lots lists for machines associated with the lots
            - Clears waiting_machines lists for all lots
        """
        instance.free_machines[machine.idx] = False
        instance.usable_machines.remove(machine)

        for lot in lots:
            for mx in lot.waiting_machines:
                mx.waiting_lots.remove(lot)
                if len(mx.waiting_lots) == 0 and mx in instance.usable_machines:
                    instance.usable_machines.remove(mx)
            lot.waiting_machines.clear()
