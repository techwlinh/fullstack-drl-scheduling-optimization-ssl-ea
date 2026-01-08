from typing import Union, List, Optional

from src.simulation.event.breakdown import BreakdownEvent
from src.simulation.event.machine import MachineDoneEvent
from src.simulation.event.lot import LotDoneEvent


class EventQueue:
    def __init__(self):
        self.event_array: List[BreakdownEvent] = []
        
    @property
    def first(self):
        return self.event_array[0]
    
    @property
    def empty(self):
        return len(self.event_array) == 0
    
    def ordered_insert(self, event):
        if len(self.event_array) == 0 or event.timestamps < self.event_array[0].timestamps:
            self.event_array.insert(0, event)
            
        elif event.timestamps > self.event_array[-1].timestamps:
            self.event_array.append(event)
        
        else:
            lo = 0
            hi = len(self.event_array)
            while lo < hi:
                mid = (lo + hi) // 2
                if event.timestamps < self.event_array[mid].timestamps:
                    hi = mid
                else:
                    lo = mid + 1
            self.event_array.insert(lo, event)
            
    def remove(self, remove):
        self.event_array.remove(remove)
        
    def pop_first(self):
        return self.event_array.pop(0)

    def push(self, item):
        self.event_array.append(item)

    def __len__(self):
        return len(self.event_array)