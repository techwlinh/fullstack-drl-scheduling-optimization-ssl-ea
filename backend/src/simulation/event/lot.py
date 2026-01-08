class LotDoneEvent:

    def __init__(self, timestamps, machines, lots):
        self.timestamps = timestamps
        self.machines = machines
        self.lots = lots

    def handle(self, instance):
        instance.free_up_lots(self.lots)