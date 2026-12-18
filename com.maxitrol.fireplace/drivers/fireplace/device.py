import asyncio
from typing import Any

from homey.device import Device as HomeyDevice

from ...maxitrol_g6r_h4t_protocol import (
    AUX_COMMANDS,
    Command,
    build_frame,
    repetitions_for_duration,
)

SIGNAL_ID = "maxitrol_g6r_h4t_433"
AUX_SIGNAL_ID = "maxitrol_g6r_h4t_433_aux"
DEFAULT_REPETITIONS = 10
# AUX switching was physically verified with 30 repetitions (about 1.3 s).
AUX_REPETITIONS = 30
AUX_CAPABILITIES = ("button.aux_on", "button.aux_off")


class MaxitrolFireplaceDevice(HomeyDevice):
    handset_address: int
    _transmit_lock: asyncio.Lock

    async def on_init(self) -> None:
        await super().on_init()

        data = self.get_data()
        self.handset_address = int(data["address"])
        self._transmit_lock = asyncio.Lock()
        self._signal = self.homey.rf.get_signal_433(SIGNAL_ID)
        self._aux_signal = self.homey.rf.get_signal_433(AUX_SIGNAL_ID)

        # Homey does not add new capabilities to devices paired before an
        # update. Adding a button capability transmits nothing.
        for capability in AUX_CAPABILITIES:
            if not self.has_capability(capability):
                await self.add_capability(capability)

        self.register_capability_listener("onoff", self._on_onoff)
        self.register_capability_listener("button.flame_up", self._on_flame_up)
        self.register_capability_listener("button.flame_down", self._on_flame_down)
        self.register_capability_listener("button.aux_on", self._on_aux_on)
        self.register_capability_listener("button.aux_off", self._on_aux_off)

        self.log(
            f"Initialized G6R H4T 433 MHz fireplace at address "
            f"0x{self.handset_address:05X}"
        )

    async def _on_onoff(self, value: bool, **kwargs: Any) -> None:
        await self._transmit(Command.ON if value else Command.OFF)

    async def _on_flame_up(self, value: bool, **kwargs: Any) -> None:
        await self.increase_flame()

    async def _on_flame_down(self, value: bool, **kwargs: Any) -> None:
        await self.decrease_flame()

    async def _on_aux_on(self, value: bool, **kwargs: Any) -> None:
        await self.set_secondary_burner(True)

    async def _on_aux_off(self, value: bool, **kwargs: Any) -> None:
        await self.set_secondary_burner(False)

    async def set_secondary_burner(self, enabled: bool) -> None:
        await self._transmit(Command.AUX_ON if enabled else Command.AUX_OFF)

    async def increase_flame(self, duration_ms: int | None = None) -> None:
        await self._transmit(Command.FLAME_UP, duration_ms=duration_ms)

    async def decrease_flame(self, duration_ms: int | None = None) -> None:
        await self._transmit(Command.FLAME_DOWN, duration_ms=duration_ms)

    async def _transmit(
        self,
        command: Command,
        *,
        duration_ms: int | None = None,
    ) -> None:
        is_aux = command in AUX_COMMANDS
        repetitions = repetitions_for_duration(
            duration_ms,
            default_repetitions=AUX_REPETITIONS if is_aux else DEFAULT_REPETITIONS,
        )
        frame = build_frame(self.handset_address, command)
        signal = self._aux_signal if is_aux else self._signal

        async with self._transmit_lock:
            self.log(
                f"Transmitting {command.value} to 0x{self.handset_address:05X} "
                f"({repetitions} repetitions)"
            )
            await signal.tx(
                frame,
                repetitions=repetitions,
                device=self,
            )


homey_export = MaxitrolFireplaceDevice
