"""Predictable order observations. Only started in demo mode."""
import uuid
from .monitor import OUTLETS


def batch(monitor, now, scenario="incident", count=25):
    run = uuid.uuid4().hex[:8]
    for code in OUTLETS:
        for i in range(count):
            fault = scenario == "incident" and i % 10 == 0
            data = dict(outlet=code, operation="order", paise=42500 + i * 350,
                        status=503 if fault and code == "K03" else 201,
                        ms=1860 if fault and code == "K09" else 140 + (i * 41 + int(code[1:]) * 7) % 250)
            monitor.record(data, now - (count - i - 1) * 0.01, f"demo-{run}-{code}-{i:02d}")
