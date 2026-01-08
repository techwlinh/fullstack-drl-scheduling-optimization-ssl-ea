from typing import List, Union, Optional
from datetime import datetime

# from src.simulation.instance import Instance
# from src.simulation.tool.machine import Machine

from src.utils.distribution import UniformDistribution


class BreakdownEvent:
    def __init__(
        self,
        timestamps: float,
        length: UniformDistribution,
        repeat_interval: UniformDistribution,
        machine,
        is_breakdown: bool,
    ):
        self.timestamps = timestamps
        self.machine = machine
        self.machines = []
        self.lots = []
        self.is_breakdown = is_breakdown
        self.repeat_interval: UniformDistribution = repeat_interval
        self.length = length

        if not is_breakdown:
            machine.next_preventive_maintenance = timestamps

    def handle(self, instance):
        length = self.length.sample()
        if self.is_breakdown:
            self.machine.bred_time += length
        else:
            self.machine.pmed_time += length

        instance.handle_breakdown(self.machine, delay=length)
        instance.add_event(
            BreakdownEvent(
                timestamps=self.timestamps + length + self.repeat_interval.sample(),
                length=self.length,
                repeat_interval=self.repeat_interval,
                machine=self.machine,
                is_breakdown=self.is_breakdown,
            )
        )
