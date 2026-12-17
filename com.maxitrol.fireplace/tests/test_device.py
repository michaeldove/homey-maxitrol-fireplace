import asyncio
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from maxitrol_g6r_h4t_protocol import Command, build_frame

from homey_test_support import StubDevice, load_app_module


class FakeSignal:
    def __init__(self) -> None:
        self.tx_calls: list[dict[str, object]] = []

    async def tx(
        self,
        payload: list[int],
        *,
        repetitions: int,
        device: object,
    ) -> None:
        self.tx_calls.append(
            {
                "payload": payload,
                "repetitions": repetitions,
                "device": device,
            }
        )


class ConcurrentSignal(FakeSignal):
    def __init__(self) -> None:
        super().__init__()
        self.active = 0
        self.maximum_active = 0

    async def tx(
        self,
        payload: list[int],
        *,
        repetitions: int,
        device: object,
    ) -> None:
        self.active += 1
        self.maximum_active = max(self.maximum_active, self.active)
        await asyncio.sleep(0.01)
        await super().tx(
            payload,
            repetitions=repetitions,
            device=device,
        )
        self.active -= 1


class FakeRF:
    def __init__(self, signals: dict[str, FakeSignal] | None = None) -> None:
        self.signals = signals or {}
        self.requested_signal_ids: list[str] = []

    def get_signal_433(self, signal_id: str) -> FakeSignal:
        self.requested_signal_ids.append(signal_id)
        return self.signals.setdefault(signal_id, FakeSignal())


class DeviceTests(unittest.IsolatedAsyncioTestCase):
    async def make_device(
        self,
        address: int,
        signal: FakeSignal | None = None,
        existing_capabilities: set[str] | None = None,
        *,
        enabled: bool | None = None,
    ) -> tuple[object, FakeRF, object]:
        module = load_app_module(
            "drivers/fireplace/device.py",
            "drivers.fireplace.device",
        )
        selected_signal = signal or FakeSignal()
        rf = FakeRF({module.SIGNAL_ID: selected_signal})
        device = module.MaxitrolFireplaceDevice()
        device.data = {"address": address}
        if enabled is not None:
            device.settings["enable_light_controls"] = enabled
        if existing_capabilities is not None:
            device.capabilities = existing_capabilities
        device.homey = SimpleNamespace(rf=rf)

        await device.on_init()
        return device, rf, module

    async def test_initialization_uses_persisted_address_and_registers_capabilities(
        self,
    ) -> None:
        address = 0x2A5A5
        device, rf, module = await self.make_device(address)

        self.assertEqual(device.handset_address, address)
        self.assertEqual(
            set(device.capability_listeners),
            {
                "onoff",
                "button.flame_up",
                "button.flame_down",
            },
        )
        self.assertEqual(device.added_capabilities, [])
        self.assertEqual(rf.requested_signal_ids, [module.SIGNAL_ID])
        self.assertNotIn(f"0x{address:05X}", str(device.logs))
        for action in (device.turn_light_on, device.turn_light_off):
            with self.assertRaisesRegex(RuntimeError, "Advanced settings"):
                await action()
        self.assertFalse(rf.signals[module.SIGNAL_ID].tx_calls)

    async def test_existing_light_capabilities_are_not_added_again(self) -> None:
        capabilities = {
            "onoff",
            "button.flame_up",
            "button.flame_down",
            "button.light_on",
            "button.light_off",
        }
        device, _, _ = await self.make_device(
            0x12345,
            existing_capabilities=capabilities,
            enabled=True,
        )

        self.assertEqual(device.added_capabilities, [])
        self.assertEqual(set(device.capability_listeners), capabilities)

    async def test_all_capabilities_transmit_the_learned_address(self) -> None:
        address = 0x2A5A5
        device, rf, module = await self.make_device(address)

        await device.capability_listeners["onoff"](True)
        await device.capability_listeners["onoff"](False)
        await device.capability_listeners["button.flame_up"](True)
        await device.capability_listeners["button.flame_down"](True)

        base_signal = rf.signals[module.SIGNAL_ID]
        expected_base_commands = [
            Command.ON,
            Command.OFF,
            Command.FLAME_UP,
            Command.FLAME_DOWN,
        ]
        self.assertEqual(len(base_signal.tx_calls), len(expected_base_commands))
        for call, command in zip(
            base_signal.tx_calls,
            expected_base_commands,
            strict=True,
        ):
            with self.subTest(command=command):
                self.assertEqual(
                    call["payload"],
                    build_frame(address, command),
                )
                self.assertEqual(call["repetitions"], 10)
                self.assertIs(call["device"], device)

    async def test_each_light_button_uses_only_its_own_profile(self) -> None:
        for action in ("light_on", "light_off"):
            for address in (0x12345, 0x2A5A5):
                with self.subTest(action=action, address=address):
                    device, rf, _ = await self.make_device(address, enabled=True)
                    await device.capability_listeners[f"button.{action}"](True)
                    calls = [
                        (key, call)
                        for key, signal in rf.signals.items()
                        for call in signal.tx_calls
                    ]
                    self.assertEqual(len(calls), 1)
                    key, call = calls[0]
                    self.assertEqual(key, f"maxitrol_g6r_h4t_433_{action}")
                    expected = [int(bit) for bit in f"{address:018b}1000"]
                    self.assertEqual(call["payload"], expected)
                    self.assertEqual(call["repetitions"], 10)
                    self.assertIs(call["device"], device)

    async def toggle(self, device, enabled: bool) -> None:
        settings = {"enable_light_controls": enabled}
        await device.on_settings(device.settings, settings, tuple(settings))
        device.settings = settings

    async def test_opt_in_out_and_reenable_without_pairing(self) -> None:
        device, rf, module = await self.make_device(0x12345, enabled=False)
        base = device.capabilities.copy()
        await device.on_settings({}, {}, ("unrelated",))
        self.assertEqual(rf.requested_signal_ids, [module.SIGNAL_ID])
        for _ in range(2):
            await self.toggle(device, True)
            self.assertEqual(
                device.capabilities, base | {"button.light_on", "button.light_off"}
            )
            stale = device.capability_listeners["button.light_on"]
            await self.toggle(device, False)
            self.assertEqual(device.capabilities, base)
            with self.assertRaises(RuntimeError):
                await stale(True)
        self.assertFalse(any(s.tx_calls for s in rf.signals.values()))

    async def test_failed_second_button_rolls_back_and_preserves_off(self) -> None:
        add = StubDevice.add_capability

        async def fail_second(device, capability):
            if capability == "button.light_off":
                raise RuntimeError("capability unavailable")
            await add(device, capability)

        with patch.object(StubDevice, "add_capability", fail_second):
            device, rf, module = await self.make_device(0x12345, enabled=True)
            self.assertEqual(len(device.errors), 1)
            self.assertEqual(device.added_capabilities, ["button.light_on"])
            self.assertEqual(
                device.capabilities, {"onoff", "button.flame_up", "button.flame_down"}
            )
            with self.assertRaises(RuntimeError):
                await device.turn_light_on()
            await device.capability_listeners["onoff"](False)
            self.assertEqual(
                rf.signals[module.SIGNAL_ID].tx_calls[0]["payload"],
                build_frame(0x12345, Command.OFF),
            )
        await self.toggle(device, True)
        await device.turn_light_off()
        self.assertEqual(len(rf.signals[module.LIGHT_OFF_SIGNAL_ID].tx_calls), 1)

    async def test_removal_failure_cannot_leave_transmission_enabled(self) -> None:
        device, rf, _ = await self.make_device(0x12345, enabled=True)
        with patch.object(device, "remove_capability", side_effect=RuntimeError):
            await self.toggle(device, False)
        self.assertEqual(len(device.errors), 2)
        with self.assertRaises(RuntimeError):
            await device.turn_light_off()
        self.assertFalse(any(s.tx_calls for s in rf.signals.values()))

    async def test_failed_opt_in_does_not_enable_flow_or_break_flame(self) -> None:
        device, rf, module = await self.make_device(0x12345, enabled=False)
        with patch.object(rf, "get_signal_433", side_effect=RuntimeError("RF error")):
            with self.assertRaisesRegex(RuntimeError, "RF error"):
                await self.toggle(device, True)
        self.assertFalse(device.settings["enable_light_controls"])
        with self.assertRaises(RuntimeError):
            await device.turn_light_on()
        await device.capability_listeners["button.flame_down"](True)
        self.assertEqual(len(rf.signals[module.SIGNAL_ID].tx_calls), 1)

    async def test_restart_without_opt_in_cleans_up_stale_button(self) -> None:
        device, rf, module = await self.make_device(
            0x12345,
            existing_capabilities={
                "onoff", "button.flame_up", "button.flame_down", "button.light_on"
            },
        )
        self.assertNotIn("button.light_on", device.capabilities)
        self.assertEqual(rf.requested_signal_ids, [module.SIGNAL_ID])

    async def test_opt_out_blocks_queued_light_command(self) -> None:
        device, rf, _ = await self.make_device(0x12345, enabled=True)
        async with device._transmit_lock:
            pending = asyncio.create_task(device.turn_light_on())
            await asyncio.sleep(0)
            self.assertFalse(pending.done())
            await self.toggle(device, False)
        with self.assertRaises(RuntimeError):
            await pending
        self.assertFalse(any(s.tx_calls for s in rf.signals.values()))

    async def test_duration_controls_repetition_count(self) -> None:
        device, rf, module = await self.make_device(0x12345)

        await device.increase_flame(duration_ms=86)
        await device.decrease_flame(duration_ms=44)

        signal = rf.signals[module.SIGNAL_ID]
        self.assertEqual(
            [call["repetitions"] for call in signal.tx_calls],
            [2, 2],
        )

    async def test_transmissions_are_serialized(self) -> None:
        signal = ConcurrentSignal()
        device, _, module = await self.make_device(0x12345, signal)

        await asyncio.gather(
            device._transmit(module.Command.ON),
            device._transmit(module.Command.OFF),
        )

        self.assertEqual(signal.maximum_active, 1)
        self.assertEqual(len(signal.tx_calls), 2)
