from typing import Dict, Any, List, Tuple
from datetime import datetime

from src.simulation.instance import Instance
from src.simulation.tool.machine import Machine
from src.simulation.tool.route import Route
from src.simulation.tool.lot import Lot
from src.simulation.event.breakdown import BreakdownEvent

from src.simulation.cost import CostFunction

from src.utils.distribution import get_distribution
from src.utils.tools import get_interval, date_time_parse


class FileInstance(Instance):
    """
    A simulation instance initialized from a set of data files.

    This class handles the parsing and setup of machines, routes, and other
    simulation components from raw file data.
    """

    def __init__(
        self,
        files: Dict[str, List[Dict[str, Any]]],
        run_to: int,
        l4m_strategy: bool,
        cost_fn: CostFunction,
    ):
        self.files = files
        self.run_to = run_to
        self.l4m_strategy = l4m_strategy
        self.cost_function = cost_fn

        self.family_location = {}
        self.pieces = max(
            a["PIECES"] for a in self.files["order.txt"] + self.files["WIP.txt"]
        )
        self.parts = {
            part["PART"]: part["ROUTEFILE"] for part in self.files["part.txt"]
        }
        self.setups = {
            (s["CURSETUP"], s["NEWSETUP"]): get_interval(s["STIME"], s["STUNITS"])
            for s in self.files["setup.txt"]
        }
        self.setup_min_run = {
            s["SETUP"]: s["MINRUN"] for s in self.files["setupgrp.txt"]
        }

        self.machines = self._init_machines()
        self.routes = self._init_routes()
        self.lots = self._init_lots()
        self.breakdowns = self._init_breakdown()
        super(FileInstance, self).__init__(
            machines=self.machines,
            routes=self.routes,
            lots=self.lots,
            setups=self.setups,
            setup_min_run=self.setup_min_run,
            breakdowns=self.breakdowns,
            lot_for_machines=self.l4m_strategy,
            cost_function=cost_fn,
        )

    def _init_machines(self) -> List[Machine]:
        """
        Initializes the machines for the simulation instance.

        Iterates through the 'tool.txt.1l' file to create Machine objects based on
        the specified station quantities. It also populates the family_location mapping.

        Returns:
            List[Machine]: A list of initialized Machine objects.
        """
        machines = []
        machine_id = 0

        for machine_info in self.files["tool.txt.1l"]:
            for i in range(int(machine_info["STNQTY"])):
                speed = 1
                machine = Machine(
                    machine_idx=machine_id, machine_info=machine_info, speed=speed
                )
                machines.append(machine)
                self.family_location[machine.family] = machine.loc
                machine_id += 1

        return machines

    def _init_routes(self) -> Dict[str, Route]:
        """
        Initializes the routes for the simulation instance.

        This method:
        1. Parses transport time distributions from 'fromto.txt'.
        2. Determines the maximum pieces per lot from 'order.txt' and 'WIP.txt'.
        3. Creates Route objects for each route file found in the input files.
        4. Assigns family locations and transport times to each step in the routes.

        Returns:
            Dict[str, Route]: A dictionary mapping route identifiers to Route objects.
        """
        from_to = {
            (a["FROMLOC"], a["TOLOC"]): get_distribution(
                a["DDIST"], a["DUNITS"], a["DTIME"], a["DTIME2"]
            )
            for a in self.files["fromto.txt"]
        }

        routes = {}
        route_keys = [key for key in self.files.keys() if "route" in key]
        for route_key in route_keys:
            route = Route(
                route_idx=route_key,
                pieces_per_lot=self.pieces,
                route_info=self.files[route_key],
            )
            last_loc = None

            for step in route.steps:
                step.family_location = self.family_location[step.family]
                key = (last_loc, step.family_location)
                if last_loc is not None and key in from_to:
                    step.transport_time = from_to[key]
                last_loc = step.family_location
            routes[route_key] = route

        return routes

    def _init_lots(self) -> List[Lot]:
        lots = []
        idx = 0
        lot_pre = {}

        # %% add order to lots
        for order in self.files["order.txt"]:
            assert self.pieces == order["PIECES"]
            first_release = 0.0
            release_interval = get_interval(
                order["REPEAT"], order["RUNITS"]
            )  # repeat units (min)
            
            relative_deadline = (
                date_time_parse(order["DUE"]) - date_time_parse(order["START"])
            ).total_seconds()

            for i in range(order["RPT#"]):
                relative_time: float = first_release + i * release_interval
                lot = Lot(
                    idx=idx,
                    route=self.routes[self.parts[order["PART"]]],
                    priority=order["PRIOR"],
                    release=relative_time,
                    relative_deadline=relative_deadline,
                    lot_info=order,
                )
                lots.append(lot)
                lot_pre[lot.name] = relative_deadline
                idx += 1
                if relative_deadline > self.run_to:
                    break

        # %% add wip to lots
        for wip in self.files["WIP.txt"]:
            assert self.pieces == wip["PIECES"]
            first_release = 0
            relative_deadline = (
                date_time_parse(wip["DUE"]) - date_time_parse(wip["START"])
            ).total_seconds()

            if wip["CURSTEP"] < len(self.routes[self.parts[wip["PART"]]].steps) - 1:
                lot = Lot(
                    idx=idx,
                    route=self.routes[self.parts[wip["PART"]]],
                    priority=wip["PRIOR"],
                    release=first_release,
                    relative_deadline=relative_deadline,
                    lot_info=wip,
                )
                lots.append(lot)
                lot.release_at = lot.deadline_at - lot_pre[lot.name]
                lot.processing_time = sum(
                    step.processing_time.avg() for step in lot.processed_steps
                )

            idx += 1
        return lots

    def _init_breakdown(self):
        downcals = {}
        for dc in self.files["downcal.txt"]:
            downcals[dc["DOWNCALNAME"]] = (
                get_distribution(dc["MTTFDIST"], dc["MTTFUNITS"], dc["MTTF"]),
                get_distribution(dc["MTTRDIST"], dc["MTTRUNITS"], dc["MTTR"]),
            )

        pmcals = {}
        for dc in self.files["pmcal.txt"]:
            pmcals[dc["PMCALNAME"]] = (
                get_distribution("constant", dc["MTBPMUNITS"], dc["MTBPM"]),
                get_distribution(
                    dc["MTTRDIST"], dc["MTTRUNITS"], dc["MTTR"], dc["MTTR2"]
                ),
            )

        breakdowns = []
        for a in self.files["attach.txt"]:
            if a["RESTYPE"] == "stngrp":
                machine_break = [m for m in self.machines if m.group == a["RESNAME"]]
            else:
                machine_break = [m for m in self.machines if m.family == a["RESNAME"]]
            distribution = get_distribution(a["FOADIST"], a["FOAUNITS"], a["FOA"])

            if a["CALTYPE"] == "down":
                is_breakdown = True
                ne, br_length = downcals[a["CALNAME"]]
            else:
                is_breakdown = False
                ne, br_length = pmcals[a["CALNAME"]]

            if distribution is None:
                distribution = ne

            if a["FOAUNITS"] == "":
                for m in machine_break:
                    m.piece_per_maintenance.append(ne.c)
                    m.pieces_until_maintenance.append(a["FOA"])
                    m.maintenance_time.append(br_length)
            else:
                for m in machine_break:
                    breakdown_event = BreakdownEvent(
                        timestamps=distribution.sample(),
                        length=br_length,
                        repeat_interval=ne,
                        machine=m,
                        is_breakdown=is_breakdown,
                    )
                    if not is_breakdown:
                        m.pms.append(breakdown_event)
                    breakdowns.append(breakdown_event)
        return breakdowns
