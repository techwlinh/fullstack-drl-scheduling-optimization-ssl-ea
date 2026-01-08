from typing import List, Optional, Union, Dict, Any
import random

from src.utils.tools import get_interval, default, alt
from src.utils.distribution import (
    get_distribution,
    UniformDistribution,
    ConstantDistribution,
    ExponentialDistribution,
)


class Step:
    """
    Represents a single processing step in a production route.

    Attributes:
        idx (int): The unique index of the step.
        order (str): The step order identifier.
        step_name (str): Description of the step.
        family (str): The machine family required for this step.
        setup_needed (bool): Whether a setup is required.
        setup_time (Optional[float]): Time required for setup.
        processing_time (Optional[Distribution]): Distribution of processing time.
        cascading_time (Optional[Distribution]): Distribution of cascading time.
        transport_time (Optional[Distribution]): Distribution of transport time to this step.
    """

    def __init__(self, step_idx: int, pieces_per_lot: int, step_info: Dict[str, Any]):
        self.idx = step_idx
        self.order = step_info["STEP"]
        self.step_name = step_info["DESC"]
        self.family = step_info["STNFAM"]

        self.setup_needed = step_info["SETUP"]
        self.setup_time = (
            get_interval(step_info["STIME"], step_info["STUNITS"])
            if type(step_info["STIME"]) is int
            else None
        )
        self.rework_step = step_info["RWKSTEP"]
        assert len(self.family) > 0, f"Step should only have 1 family"

        self.cascading = False
        if type(step_info["PartInterval"]) in [float, int]:
            assert step_info["PTPER"] == "per_piece"
            per_piece = get_interval(
                step_info["PartInterval"], step_info["PartIntUnits"]
            )
            self.processing_time = get_distribution(
                step_info["PDIST"],
                step_info["PTUNITS"],
                step_info["PTIME"],
                step_info["PTIME2"],
            )
            if isinstance(self.processing_time, UniformDistribution):
                self.processing_time.m += per_piece * (pieces_per_lot - 1)
            self.cascading_time = ConstantDistribution(c=per_piece * pieces_per_lot)
            self.cascading = True
        else:
            if step_info["PTPER"] == "per_piece":
                m = pieces_per_lot
            else:
                m = 1
            self.processing_time = get_distribution(
                default(step_info, "PDIST", "constant"),
                step_info["PTUNITS"],
                step_info["PTIME"],
                step_info["PTIME2"],
                multiplier=m,
            )

            if type(step_info["BatchInterval"]) in [float, int]:
                self.cascading_time = get_distribution(
                    "constant", step_info["BatchIntUnits"], step_info["BatchInterval"]
                )
                self.cascading = True
            else:
                self.cascading_time = self.processing_time

        self.batching = step_info["PTPER"] == "per_batch"
        self.batch_min = (
            1
            if step_info["BATCHMN"] == ""
            else int(step_info["BATCHMN"] / pieces_per_lot)
        )
        self.batch_max = (
            1
            if step_info["BATCHMX"] == ""
            else int(step_info["BATCHMX"] / pieces_per_lot)
        )
        self.sampling_percent = (
            100
            if step_info["StepPercent"] in ["", None]
            else float(step_info["StepPercent"])
        )
        self.rework_percent = (
            0 if step_info["REWORK"] in ["", None] else float(step_info["REWORK"])
        )
        self.cqt_for_step = step_info["STEP_CQT"] if "STEP_CQT" in step_info else None
        self.cqt_time = (
            get_interval(step_info["CQT"], step_info["CQTUNITS"])
            if self.cqt_for_step
            else None
        )

        self.lot_to_lens_dedication = (
            step_info["FORSTEP"] if step_info["SVESTN"] == "yes" else None
        )
        self.family_location = ""
        self.transport_time: Union[
            UniformDistribution, ConstantDistribution, ExponentialDistribution
        ] = ConstantDistribution(0)
        self.reworked = {}
        
    def has_to_rework(self, lot_id: int):
        if self.rework_percent == 0 or lot_id in self.reworked:
            return False
        self.reworked[lot_id] = True
        return random.uniform(0, 100) <= self.rework_percent
    
    def has_to_perform(self):
        if self.sampling_percent == 100:
            return True
        return random.uniform(0, 100) <= self.sampling_percent


class Route:
    """
    Represents a production route consisting of multiple steps.

    Attributes:
        idx (str): The unique identifier for the route.
        steps (List[Step]): The sequence of steps in the route.
    """

    def __init__(
        self, route_idx: str, pieces_per_lot: int, route_info: List[Dict[str, Any]]
    ):
        self.idx: str = route_idx
        self.steps: List[Step] = [
            Step(step_idx, pieces_per_lot, step_info)
            for step_idx, step_info in enumerate(route_info)
        ]

        self.remaining_times = [0]
        for step in self.steps[::-1]:
            if isinstance(step.processing_time, UniformDistribution) or isinstance(
                step.processing_time, ConstantDistribution
            ):
                self.remaining_times.append(
                    step.processing_time.avg() + self.remaining_times[-1]
                )
        self.remaining_times = self.remaining_times[1:]
