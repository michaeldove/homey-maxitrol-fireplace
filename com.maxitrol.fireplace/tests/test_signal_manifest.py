import json
from pathlib import Path
import unittest

from maxitrol_g6r_h4t_protocol import Command, build_frame

APP_ROOT = Path(__file__).resolve().parents[1]
SIGNAL_PATH = (
    APP_ROOT
    / ".homeycompose"
    / "signals"
    / "433"
    / "maxitrol_g6r_h4t_433.json"
)
LIGHT_ON_SIGNAL_PATH = SIGNAL_PATH.with_name(
    "maxitrol_g6r_h4t_433_light_on.json"
)
LIGHT_OFF_SIGNAL_PATH = SIGNAL_PATH.with_name(
    "maxitrol_g6r_h4t_433_light_off.json"
)
LIGHT_CAPTURE_PATH = APP_ROOT / "tests" / "fixtures" / (
    "g6r_h4tv21_z22_light_capture.json"
)


class SignalManifestTests(unittest.TestCase):
    def setUp(self) -> None:
        self.signal = json.loads(SIGNAL_PATH.read_text(encoding="utf-8"))
        self.light_on_signal = json.loads(
            LIGHT_ON_SIGNAL_PATH.read_text(encoding="utf-8")
        )
        self.light_off_signal = json.loads(
            LIGHT_OFF_SIGNAL_PATH.read_text(encoding="utf-8")
        )
        self.light_capture = json.loads(
            LIGHT_CAPTURE_PATH.read_text(encoding="utf-8")
        )

    def test_rf_parameters_match_verified_handset_capture(self) -> None:
        self.assertEqual(self.signal["carrier"], 433_920_000)
        self.assertEqual(self.signal["words"], [[308, 624], [609, 323]])
        self.assertEqual(self.signal["eof"], [609])
        self.assertEqual(self.signal["interval"], 21_860)
        self.assertEqual(self.signal["repetitions"], 10)
        self.assertEqual(self.signal["minimalLength"], 22)
        self.assertEqual(self.signal["maximalLength"], 22)
        self.assertEqual(self.signal["sensitivity"], 0.4)

    def test_flame_down_frame_has_verified_duration_and_cadence(self) -> None:
        frame = build_frame(0x12345, Command.FLAME_DOWN)
        words = self.signal["words"]
        eof = self.signal["eof"]

        payload_duration_us = sum(sum(words[bit]) for bit in frame)
        on_air_frame_us = payload_duration_us + eof[0]
        start_to_start_us = (
            payload_duration_us + sum(eof) + self.signal["interval"]
        )

        self.assertEqual(payload_duration_us, 20_504)
        self.assertEqual(on_air_frame_us, 21_113)
        self.assertEqual(start_to_start_us, 42_973)

    def test_generated_manifest_contains_the_same_signal(self) -> None:
        generated_manifest = json.loads(
            (APP_ROOT / "app.json").read_text(encoding="utf-8")
        )
        packaged_signals = generated_manifest["signals"]["433"]
        self.assertEqual(
            packaged_signals["maxitrol_g6r_h4t_433"],
            self.signal,
        )
        self.assertEqual(
            packaged_signals["maxitrol_g6r_h4t_433_light_on"],
            self.light_on_signal,
        )
        self.assertEqual(
            packaged_signals["maxitrol_g6r_h4t_433_light_off"],
            self.light_off_signal,
        )

    def test_light_controls_are_opt_in_and_cards_target_the_fireplace(self) -> None:
        manifest = json.loads((APP_ROOT / "app.json").read_text(encoding="utf-8"))
        driver = next(d for d in manifest["drivers"] if d["id"] == "fireplace")
        settings = {s["id"]: s for s in driver["settings"]}
        option = settings["enable_light_controls"]
        self.assertEqual(option["type"], "checkbox")
        self.assertIs(option["value"], False)
        cards = {card["id"]: card for card in manifest["flow"]["actions"]}
        for action in ("light_on", "light_off"):
            capability = f"button.{action}"
            self.assertNotIn(capability, driver["capabilities"])
            self.assertEqual(
                driver["capabilitiesOptions"][capability]["title"]["en"],
                action.replace("_", " ").capitalize(),
            )
            self.assertEqual(cards[action]["args"][0]["filter"], "driver_id=fireplace")
            self.assertTrue(cards[action]["title"]["en"].endswith(action.split("_")[1]))

    def test_synthetic_payload_uses_captured_light_mask(self) -> None:
        capture = self.light_capture
        self.assertEqual(capture["carrier"], 433_920_000)
        self.assertEqual(capture["commandBits"], "1000")
        self.assertEqual(
            "".join(
                str(bit)
                for bit in build_frame(capture["syntheticAddress"], Command.LIGHT)
            ),
            capture["examplePayloadBits"],
        )

    def test_light_signal_profiles_match_attached_capture(self) -> None:
        capture = self.light_capture
        cases = (
            ("lightOn", self.light_on_signal, 609),
            ("lightOff", self.light_off_signal, 308),
        )

        for capture_key, signal, canonical_eof_us in cases:
            with self.subTest(profile=capture_key):
                evidence = capture[capture_key]
                self.assertEqual(signal["carrier"], capture["carrier"])
                self.assertEqual(signal["words"], self.signal["words"])
                self.assertEqual(signal["eof"], [canonical_eof_us])
                self.assertEqual(signal["interval"], evidence["intervalMedianUs"])
                self.assertEqual(signal["repetitions"], 10)
                self.assertEqual(signal["minimalLength"], 22)
                self.assertEqual(signal["maximalLength"], 22)
                self.assertTrue(signal["txOnly"])
                self.assertGreater(evidence["cleanFrames"], 100)

                eof_error = abs(
                    canonical_eof_us - evidence["eofMedianUs"]
                ) / evidence["eofMedianUs"]
                self.assertLess(eof_error, 0.06)

                frame = build_frame(capture["syntheticAddress"], Command.LIGHT)
                payload_duration_us = sum(
                    sum(signal["words"][bit]) for bit in frame
                )
                cadence_us = (
                    payload_duration_us
                    + canonical_eof_us
                    + signal["interval"]
                )
                cadence_error = abs(
                    cadence_us - evidence["cadenceMedianUs"]
                ) / evidence["cadenceMedianUs"]
                self.assertLess(cadence_error, 0.01)
