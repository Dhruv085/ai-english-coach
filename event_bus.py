import queue
import json
import logging

logger = logging.getLogger("EventBus")

class EventBus:
    def __init__(self):
        self.clients = []

    def subscribe(self):
        q = queue.Queue(maxsize=100)
        self.clients.append(q)
        return q

    def unsubscribe(self, q):
        if q in self.clients:
            self.clients.remove(q)

    def publish(self, event_type: str, data: dict):
        if event_type == "state":
            import time
            from profiler import SessionTimelineLogger
            print(f"[{time.strftime('%H:%M:%S')}] [STATE] -> {data}", flush=True)
            logger.info("[STATE] -> %s", data)
            SessionTimelineLogger.log("STATE", str(data))
        msg = f"event: {event_type}\ndata: {json.dumps(data)}\n\n"
        for q in self.clients:
            try:
                q.put_nowait(msg)
            except queue.Full:
                logger.warning("Event bus queue full for a client. Dropping events.")

# Global singleton
bus = EventBus()
