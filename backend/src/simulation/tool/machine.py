from typing import List, Union, Optional
from datetime import datetime


from src.utils.tools import get_interval
from src.simulation.tool.lot import Lot
from src.simulation.event.breakdown import BreakdownEvent
from src.utils.distribution import UniformDistribution


machine_classes = {}


class Machine:
    def __init__(self, machine_idx: int, machine_info, speed: float):
        self.idx = machine_idx
        self.load_time = non_is_0(
            get_interval(num=machine_info["LTIME"], unit=machine_info["LTUNITS"])
        )
        self.unload_time = non_is_0(
            get_interval(machine_info["ULTIME"], machine_info["ULTUNITS"])
        )
        self.group = machine_info["STNGRP"]

        if self.group not in machine_classes:
            machine_classes[self.group] = len(machine_classes)
        self.machine_classes = machine_classes[self.group]
        self.loc = machine_info["STNFAMLOC"]  # machine family location
        self.family = machine_info["STNFAM"]

        self.cascading = (
            True
            if type(machine_info["STNCAP"]) in [int, float]
            and int(machine_info["STNCAP"]) == 2
            else False
        )
        self.speed = speed
        self.min_setup_time = machine_info["WAKERESRANK"] == "wake_LeastSetupTime"
        self.setuped_time: float = 0
        self.last_setup: str = None

        self.available_from = None
        self.available_to = None
        self.free_since: float = 0

        self.piece_per_maintenance = []
        self.pieces_until_maintenance = []
        self.maintenance_time: List[UniformDistribution] = []
        self.waiting_lots: List[Lot] = []

        self.utilized_time: float = 0
        
        self.pmed_time: float = 0  # time for preventive maintenace
        self.bred_time: float = 0
        self.current_setup = ""

        self.events: List[BreakdownEvent] = []
        self.min_runs_left: int = None
        self.min_runs_setup: int = None
        self.has_min_runs = False

        # RL state space features
        self.pms: List[BreakdownEvent] = []
        self.last_actions = 4 * [999]
        self.last_setup_time = 0
        self.dispatch_failed = 0
        self.next_preventive_maintenance: Optional[Union[datetime, float]] = None
        
    def __hash__(self) -> int:
        return self.idx
    
    def __repr__(self) -> str:
        return f'Machine {self.idx}'


def non_is_0(value):
    return 0 if value is None else value
