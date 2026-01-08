from typing import Optional, Dict, Any, Tuple, List, Union
from datetime import datetime

from src.simulation.tool.route import Route, Step
# from src.simulation.tool.machine import Machine


class Lot:
    def __init__(
        self,
        idx: int,
        route: Route,
        priority: int,
        release: float,
        relative_deadline: float,
        lot_info: Dict[str, Any],
    ):
        self.idx = idx
        self.remaining_steps = [step for step in route.steps]
        self.actual_step: Step = None
        self.processed_steps = []
        self.priority = priority
        self.release_at = release
        self.deadline_at = self.release_at + relative_deadline
        self.name: str = lot_info["LOT"]
        self.part_name: str = lot_info["PART"]
        self.remaining_times = route.remaining_times  # 

        if "Init_" in self.name:
            self.name = self.name[self.name.index("_") + 1 : self.name.rindex("_")]
        if "CURSTEP" in lot_info:
            current_step = lot_info["CURSTEP"]
            self.processed_steps, self.remaining_steps = (
                self.remaining_steps[: current_step - 1],
                self.remaining_steps[current_step - 1 :],
            )
        self.pieces = lot_info["PIECES"]
        self.waiting_machines = []

        self.done_at: float = None
        self.free_since: float = None
        self.remaining_steps_last = -1
        self.remaining_time_last = 0

        self.dedications = {}
        self.waiting_time: float = 0
        self.waiting_time_batching: float = 0
        self.processing_time: float = 0
        self.transport_time: float = 0

        self.cqt_waiting: float | None = None
        self.cqt_deadline: float | None = None
        self.ptuple: tuple = None
        self.lot_idx = idx
        self.color = self._generate_color()

    def _generate_color(self) -> str:
        import hashlib
        # Use lot_idx for deterministic color as names might not be unique
        hash_object = hashlib.md5(str(self.lot_idx).encode())
        hash_hex = hash_object.hexdigest()
        # Use first 4 chars of md5 for a stable hue
        hue = int(hash_hex[:4], 16) % 360
        return f"hsl({hue}, 65%, 55%)"

    def __hash__(self) -> int:
        return self.idx

    def __repr__(self) -> str:
        return f"Lot {self.idx}"

    def cr(self, time):
        return (
            (self.deadline_at - time) / self.remaining_time
            if self.remaining_times
            else 1
        )

    @property
    def remaining_time(self):
        self.remaining_steps_last = len(self.remaining_steps)
        return self.remaining_times[self.remaining_steps_last]

    @property
    def full_time(self):
        return self.remaining_times[-1]
