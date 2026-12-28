"""A battery edited while HomePower holds it (#1012): the one held until now is handed back when its commands go elsewhere, and
what was saved from it is never written to another battery."""
import _home
import asyncio

from custom_components.homepower.core.models import Desired, Mode


async def main():
    h = await _home.Home().start(batteries=("a", "spare"))
    mgr, coord, first, second = h.mgr, h.coord, h.fakes["a"], h.fakes["spare"]
    try:
        at_spare = dict(mgr.devices["spare"]["connection"])
        await mgr.delete_device("spare")
        raw, held = dict(mgr.devices["a"]), lambda dev: dev.hold[10064] != 0

        async def hold():
            coord.set_override(["a"], Desired(Mode.CHARGE, 900), 30)
            await coord.async_refresh()

        await hold()
        assert held(first) and "a" in mgr.forced and mgr.ecoflow_orig.get("a")
        # a change that sends the commands nowhere else: stays held
        await mgr.save_device({**raw, "name": "Attic"})
        await coord.async_refresh()
        assert held(first) and "a" in mgr.forced
        print("renamed  : stays held")

        # another battery at another address: the first handed back, the second then held with its own settings saved
        moved = {**raw, "connection": at_spare}
        await mgr.save_device(moved)
        assert not held(first), "the battery replaced was left forced"
        await coord.async_refresh()
        await coord.async_refresh()
        assert held(second) and not held(first)
        print("replaced : the old one is on its own control, the new one held")

        # the one held no longer answers (it got a new address): its saved settings go with it
        kept = dict(mgr.ecoflow_orig["a"])
        coord._snap.devices["a"].actual = type(coord._snap.devices["a"].actual)(online=False)
        coord.clear_override()
        asked = len(second.writes) if hasattr(second, "writes") else None
        await mgr._let_go(mgr.devices["a"], raw)
        assert mgr.ecoflow_orig["a"] == kept and "a" in mgr.forced and held(second)
        assert asked is None or len(second.writes) == asked
        print("moved    : its saved settings are kept")

        # read another way, or another serial number: what was saved means nothing there
        mgr.confirmed.add("a")
        await mgr._let_go(mgr.devices["a"], {**raw, "kind": "sungrow_sh", "driver": "sungrow", "connection": {"host": "10.0.0.5"}})
        assert "a" not in mgr.ecoflow_orig and "a" not in mgr.confirmed
        print("make     : another make never gets them")

        # a restored backup with another address
        coord._snap.devices["a"].actual = type(coord._snap.devices["a"].actual)(online=True)
        got = await mgr.import_all({"homepower_export": 1, "devices": [raw]}, h.entry)
        assert not held(second) and mgr.devices["a"]["connection"]["port"] == raw["connection"]["port"], got
        print("restored : handed back first")
    finally:
        await h.stop()


asyncio.run(main())
print("battery swapped ok")
