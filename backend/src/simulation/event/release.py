# from src.simulation.instance import Instance

import logging
logger = logging.getLogger(__name__)


class ReleaseEvent:

    @staticmethod
    def handle(instance, to_time: float):
        if to_time is None or (
            len(instance.dispatchable_lots) > 0
            and instance.dispatchable_lots[0].release_at <= to_time
        ):
            instance.current_time = max(
                0, instance.dispatchable_lots[0].release_at, instance.current_time
            )

            lot_released = []
            while (
                len(instance.dispatchable_lots) > 0
                and max(0, instance.dispatchable_lots[0].release_at)
                <= instance.current_time
            ):
                lot_released.append(instance.dispatchable_lots[0])
                instance.dispatchable_lots = instance.dispatchable_lots[1:]

            instance.active_lots += lot_released
            instance.free_up_lots(lot_released)
            
            # logger.info('Finished ReleaseEvent')
            return True
        else:
            return False