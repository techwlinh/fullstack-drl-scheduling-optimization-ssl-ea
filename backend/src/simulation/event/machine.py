class MachineDoneEvent:

    def __init__(self, timestamps, machines):
        self.timestamps = timestamps
        self.machines = machines
        self.lots = []

    def handle(self, instance):
        instance.free_up_machines(self.machines)