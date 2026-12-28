"""A battery that cannot be read now and then (#1022): its energy, the house's and the solar's are counted over each short dropout
as if it had been read, checked against the power that really flowed."""
import _home  # noqa: F401 - first: sets the import path

import asyncio
import random
import time
from dataclasses import replace

import custom_components.homepower.coordinator as coordinator
from custom_components.homepower.core.models import Actual
from homeassistant.util import dt as dt_util


async def main() -> None:
    h = await _home.Home().start(batteries=("a", "b"))
    coord, rng = h.coord, random.Random(1)
    coordinator.BRIEF_S = 0.0005
    real, off, now_w, down = time.time, 0.0, {"a": -500.0, "b": -900.0}, False
    time.time = lambda: real() + off
    try:
        for a in coord.adapters:
            async def read(did=a.config.device_id):
                if did == "b" and down:
                    await asyncio.sleep(0.001)
                    return Actual(online=False)
                return Actual(online=True, soc=50.0, power_w=now_w[did], pv_w=300.0 if did == "b" else None, temp_c=20.0)
            a.read = read
        coord._grid_w = lambda *_a, **_k: 200.0
        coord.sockets = [{"socket_id": "s", "parent": "b", "name": "S"}]             # 100 W on the port of the one that drops out
        coord.socket_readings = {"s": {"w": 100.0}}
        coord._read_sockets = lambda *_a, **_k: None
        await coord.async_refresh()
        keys = ("bat:a_out", "bat:b_out", "load_in", "pv_in", "pv_used_in", "ports_in")
        start, true, left, missed = {k: coord.meter.get(k) for k in keys}, dict.fromkeys(keys, 0.0), 0, 0
        for i in range(400):
            if left <= 0:
                down = not down and i < 390
                left = rng.choice((1, 2, 5)) if down else rng.randint(4, 30)
            left -= 1
            missed += down
            off += 10
            await coord.async_refresh()
            kwh = 10 / 3.6e6
            true["bat:a_out"] += 500 * kwh
            true["bat:b_out"] += 900 * kwh
            true["pv_in"] += 300 * kwh
            true["pv_used_in"] += 300 * kwh
            true["ports_in"] += 100 * kwh
            true["load_in"] += (200 + 500 + 900 + 300 - 100) * kwh
        got = {k: coord.meter.get(k) - start[k] for k in keys}
        assert missed > 25, missed
        for k in keys:
            assert abs(got[k] / true[k] - 1) < 0.005, (k, got[k], true[k], missed)
        # a command sent since the grid was read: the house is worked out from the readings that go with the grid's
        st = coord._snap.devices["a"]
        actuals = {did: s.actual for did, s in coord._snap.devices.items()}
        st.actual = replace(st.actual, power_w=3000.0)
        was, off = coord.meter.get("load_in"), off + 10
        coord._account(dt_util.now(), time.time(), actuals, 200.0, None)
        assert abs((coord.meter.get("load_in") - was) / (1800 * 10 / 3.6e6) - 1) < 0.05
    finally:
        time.time = real
    await h.stop()
    print("dropout energy: ok")


asyncio.run(main())
