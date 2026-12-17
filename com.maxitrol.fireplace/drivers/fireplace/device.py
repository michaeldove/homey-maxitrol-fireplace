import asyncio
from typing import Any

from homey.device import Device as HomeyDevice

from ...maxitrol_g6r_h4t_protocol import (
    Command,
    build_frame,
    repetitions_for_duration,
)

SIGNAL_ID = "maxitrol_g6r_h4t_433"
LIGHT_ON_SIGNAL_ID = "maxitrol_g6r_h4t_433_light_on"
LIGHT_OFF_SIGNAL_ID = "maxitrol_g6r_h4t_433_light_off"
LIGHT_SETTING = "enable_light_controls"
LIGHT_CAPABILITIES = ("button.light_on", "button.light_off")
DEFAULT_REPETITIONS = 10


class MaxitrolFireplaceDevice(HomeyDevice):
    handset_address: int
    _transmit_lock: asyncio.Lock

    async def on_init(self) -> None:
        await super().on_init()

        data = self.get_data()
        self.handset_address = int(data["address"])
        self._transmit_lock = asyncio.Lock()
        self._signal = self.homey.rf.get_signal_433(SIGNAL_ID)
        self._light_signals: dict[str, Any] = {}

        self.register_capability_listener("onoff", self._on_onoff)
        self.register_capability_listener("button.flame_up", self._on_flame_up)
        self.register_capability_listener("button.flame_down", self._on_flame_down)
        self.log("Initialized G6R H4T 433 MHz fireplace")

        try:
            await self._configure_lights(self.get_settings().get(LIGHT_SETTING) is True)
        except Exception as error:
            self.error("Optional fireplace light controls unavailable", error)

    async def on_settings(
        self,
        old_settings: dict[str, Any],
        new_settings: dict[str, Any],
        changed_keys: tuple[str, ...],
    ) -> None:
        if LIGHT_SETTING in changed_keys:
            await self._configure_lights(new_settings.get(LIGHT_SETTING) is True)

    async def _configure_lights(self, enabled: bool) -> None:
        # Block stale Flow actions immediately, even if button removal fails.
        self._light_signals = {}
        if not enabled:
            await self._remove_light_buttons()
            return

        try:
            signals = {
                key: self.homey.rf.get_signal_433(key)
                for key in (LIGHT_ON_SIGNAL_ID, LIGHT_OFF_SIGNAL_ID)
            }
            for capability in LIGHT_CAPABILITIES:
                if not self.has_capability(capability):
                    await self.add_capability(capability)
            self.register_capability_listener("button.light_on", self._on_light_on)
            self.register_capability_listener("button.light_off", self._on_light_off)
            self._light_signals = signals
        except Exception:
            await self._remove_light_buttons()
            raise

    async def _remove_light_buttons(self) -> None:
        for capability in LIGHT_CAPABILITIES:
            try:
                if self.has_capability(capability):
                    await self.remove_capability(capability)
            except Exception as error:
                self.error(f"Could not remove {capability}", error)

    async def _on_onoff(self, value: bool, **kwargs: Any) -> None:
        await self._transmit(Command.ON if value else Command.OFF)

    async def _on_flame_up(self, value: bool, **kwargs: Any) -> None:
        await self.increase_flame()

    async def _on_flame_down(self, value: bool, **kwargs: Any) -> None:
        await self.decrease_flame()

    async def _on_light_on(self, value: bool, **kwargs: Any) -> None:
        await self.turn_light_on()

    async def _on_light_off(self, value: bool, **kwargs: Any) -> None:
        await self.turn_light_off()

    async def increase_flame(self, duration_ms: int | None = None) -> None:
        await self._transmit(Command.FLAME_UP, duration_ms=duration_ms)

    async def decrease_flame(self, duration_ms: int | None = None) -> None:
        await self._transmit(Command.FLAME_DOWN, duration_ms=duration_ms)

    async def turn_light_on(self) -> None:
        await self._transmit(Command.LIGHT, light_profile=LIGHT_ON_SIGNAL_ID)

    async def turn_light_off(self) -> None:
        await self._transmit(Command.LIGHT, light_profile=LIGHT_OFF_SIGNAL_ID)

    async def _transmit(
        self,
        command: Command,
        *,
        duration_ms: int | None = None,
        light_profile: str | None = None,
    ) -> None:
        repetitions = repetitions_for_duration(
            duration_ms,
            default_repetitions=DEFAULT_REPETITIONS,
        )
        frame = build_frame(self.handset_address, command)

        async with self._transmit_lock:
            target_signal = self._signal
            if command is Command.LIGHT:
                # Recheck after waiting for other transmissions to finish.
                if light_profile not in self._light_signals:
                    raise RuntimeError(
                        "Fireplace light controls unavailable. Check Advanced settings."
                    )
                target_signal = self._light_signals[light_profile]
            action = light_profile or command.value
            self.log(f"Transmitting {action} ({repetitions} repetitions)")
            await target_signal.tx(
                frame,
                repetitions=repetitions,
                device=self,
            )


homey_export = MaxitrolFireplaceDevice
