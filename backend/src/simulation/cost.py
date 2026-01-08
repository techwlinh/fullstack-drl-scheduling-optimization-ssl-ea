from collections import defaultdict

from src.config import Settings


class CostFunction:
    def __init__(self):
        self.cost: float = 0
        self.lot_type_cost = defaultdict(float)
        self.lot_type_cost_nb = defaultdict(float)
        self.lot_type_priority = defaultdict(float)
        self.act_sum = defaultdict(float)

        self.avg_cycle_time = defaultdict(float)

        self.settings = Settings()

    def cal_cost(self, instance):
        """
        Calculate the total cost and performance metrics for manufacturing lots.

        This method computes costs based on lot completion times, deadline violations,
        and priorities. It also generates summary statistics for reporting.

        The cost calculation is performed in two phases:
        1. Process completed lots (done_lots) that finished after one year
        2. Process active lots (active_lots) still in progress

        Args:
            instance: A simulation instance object containing:
                - done_lots: List of completed lot objects
                - active_lots: List of active/in-progress lot objects
                - current_time: Current simulation time

        Updates:
            self.cost: Accumulated total cost based on priority-weighted penalties
            self.lot_type_cost: Dict mapping lot names to their cost values
            self.lot_type_cost_nb: Dict counting lots per type
            self.lot_type_priority: Dict mapping lot names to their priorities
            self.act_sum: Dict accumulating actual processing times per lot type
            self.avg_cycle_time: Dict of average cycle times per lot type (in days)
            self.done_lots: Total count of completed lots
            self.output: Tuple containing (total_cost, labels, rows) for reporting

        Cost Components:
            - Deadline violation penalty: 10 points per lot that misses deadline
            - Tardiness penalty: Days overdue (continuous)
            - All costs are weighted by lot priority

        Output Format:
            Generates a summary table with columns:
            - lot name
            - in progress (count)
            - completed (count)
            - completed on time (count)
            - on time percent
            - average cycle time (days)
            - theoretical processing time (days)

        Note:
            - Only lots completed after 1 year (3600 * 24 * 365 seconds) are included
            - Times are converted from seconds to days for reporting
            - Resets lot_type_cost and lot_type_cost_nb after processing done_lots
        """
        for lot in instance.done_lots:
            if lot.done_at > self.settings.simulation_greedy.run_to_greedy:
                self.lot_type_cost_nb[lot.name] += 1
                self.lot_type_cost[lot.name] += (
                    10 if lot.deadline_at < lot.done_at else 0
                )
                self.lot_type_cost[lot.name] += max(
                    0, lot.done_at - lot.deadline_at
                ) / (3600 * 24)
                self.lot_type_priority[lot.name] = lot.priority
                self.act_sum[lot.name] += lot.done_at - lot.release_at

        for lot_name in self.lot_type_cost:
            self.cost += self.lot_type_priority[lot_name] * (
                self.lot_type_cost[lot_name] / self.lot_type_cost_nb[lot_name]
            )
            self.avg_cycle_time[lot_name] = round(
                self.act_sum[lot_name] / self.lot_type_cost_nb[lot_name] / 3600 / 24, 2
            )

        self.lot_type_cost = defaultdict(float)
        self.lot_type_cost_nb = defaultdict(float)
        for lot in instance.active_lots:
            self.lot_type_cost_nb[lot.name] += 1
            lot.deadline_at = (
                lot.deadline_at - self.avg_cycle_time[lot.name] * lot.remaining_time
            )
            self.lot_type_cost[lot.name] += (
                10 if lot.deadline_at < instance.current_time else 0
            )
            self.lot_type_cost[lot.name] += max(
                0, instance.current_time - lot.deadline_at
            ) / (3600 * 24)

        for lot_name in self.lot_type_cost:
            self.cost += self.lot_type_priority[lot_name] * (
                self.lot_type_cost[lot_name] / self.lot_type_cost_nb[lot_name]
            )

        self.done_lots = len(instance.done_lots)

        columns = [
            "lot name",
            "in progress",
            "completed",
            "completed on time",
            "on time percent",
            "average cycle time",
            "theoretical processing time",
        ]
        groups = defaultdict(lambda: defaultdict(lambda: 0.0))
        for lot in instance.active_lots:
            groups[lot.name]["in progress"] += 1

        for lot in instance.done_lots:
            if lot.done_at > 3600 * 24 * 365:
                groups[lot.name]["completed"] += 1
                if lot.done_at <= lot.deadline_at:
                    groups[lot.name]["completed on time"] += 1
                groups[lot.name]["on time percent"] = round(
                    groups[lot.name]["completed on time"]
                    / groups[lot.name]["completed"]
                    * 100,
                    2,
                )
                groups[lot.name]["act_sum"] += lot.done_at - lot.release_at
                groups[lot.name]["average cycle time"] = round(
                    groups[lot.name]["act_sum"]
                    / groups[lot.name]["completed"]
                    / 3600
                    / 24,
                    2,
                )
                groups[lot.name]["theoretical processing time"] = round(
                    lot.full_time / 3600 / 24, 2
                )

        rows = []
        for k, v in groups.items():
            r = [k]
            for c in columns[1:]:
                r.append(v[c])
            rows.append(r)
        rows.sort(key=lambda k: k[0])
        labels = [rows[i][0] for i in range(len(rows))]
        rows = [rows[i][1:] for i in range(len(rows))]
        self.output = (self.cost, labels, rows)
