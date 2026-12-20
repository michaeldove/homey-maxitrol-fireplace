# Maxitrol G6R H4T 433.92 MHz RF Protocol

## Status

This document describes a 433.92 MHz over-the-air profile in the Maxitrol G6R
H4T fireplace handset protocol family. The timings and frame contents were
observed from a `G6R-H4T5-Z19` handset paired with a `G6R-R4AU` receiver.

Older handsets, manuals, and community integrations may use the former
**Mertik Maxitrol** name. [Maxitrol consolidated the brand worldwide in
2020](https://www.maxitrol.com/2020/12/maxitrol-one-name-worldwide/).

The base frame contents and command values below are based on 45 clean captured
bursts. Light control is additionally based on 141 clean light-on frames and
154 clean light-off frames captured from a `G6R-H4TV21-Z22`. Field meanings
marked **inferred** are strongly supported by the
captured button combinations and by existing G6R integrations, but have not
been confirmed by a manufacturer protocol specification. Compatibility beyond
the verified handset and receiver is therefore stated in tiers.

The issue #4 source archive is `maxitrol-light-off.sub.zip`, SHA-256
`592c41247752f61fcef7db10a2d230d01436763e1c647e2ce5bfda36230e2dd9`.

## Scope

| Item | Value |
|---|---|
| Verified handset | `G6R-H4T5-Z19` |
| Verified receiver | `G6R-R4AU` |
| Captured profile | G6R H4T5 |
| Protocol family | Maxitrol G6R H4T 433 MHz |
| Region/frequency | 433.92 MHz |
| Direction covered | Handset to receiver |

The `Z19` suffix appears to identify an OEM or application configuration. No
public definition for the suffix has been found, and the captured RF format
matches the established G6R H4T family.

## Compatibility Boundaries

Maxitrol supplies the G6R/GV60 control system as an OEM component. A fireplace
may therefore use this protocol even when the appliance carries another
manufacturer's brand. Compatibility should be determined from the handset and
receiver model labels rather than the fireplace badge.

| Tier | Models or systems | Status |
|---|---|---|
| Verified | `G6R-H4T5-Z19` with `G6R-R4AU` | Power and flame commands captured and tested with Homey and RTL-SDR |
| Community verified | `G6R-H4TV21-Z22` (receiver not provided) | [@tjoepatjoep](https://github.com/tjoepatjoep) confirmed base operation in [issue #1](https://github.com/michaeldove/homey-maxitrol-fireplace/issues/1). [@ramr0m](https://github.com/ramr0m) supplied the light captures and [confirmed light control in v0.2.0](https://github.com/michaeldove/homey-maxitrol-fireplace/issues/4#issuecomment-7869917562). |
| Strong candidates | `G6R-H4T5-*`, `G6R-H4TB`, `G6R-H4T`, `G6R-H4T21-Z22` | Grouped in the same RF family by existing integrations; not tested here |
| Related variants | `G6R-H4T1`, `G6R-H4TD`, `G6R-H4T16`, `G6R-H3T1`, `G6R-H4S` | May use another G6R protocol subtype; unsupported until captured |
| Excluded | B6R/Symax/myfire bidirectional systems; 315 MHz or 868 MHz handsets | Different generation, directionality, or carrier frequency |

Use of 433.92 MHz OOK/PWM alone does not establish compatibility. A candidate
must also match this profile's 22-bit frame, 18-bit handset address, command
nibble, pulse timings, and repeat cadence.

## RF and Timing

### Base commands (power and flame)

| Parameter | Observed value |
|---|---|
| Carrier frequency | Approximately 433.92 MHz |
| Modulation | OOK/ASK envelope, PWM encoded |
| Carrier-on short duration | Approximately 308 µs |
| Carrier-on long duration | Approximately 609 µs |
| Carrier-off long duration | Approximately 624 µs |
| Carrier-off short duration | Approximately 323 µs |
| Nominal symbol duration | Approximately 0.933 ms |
| Symbols per frame | 22 |
| Frame duration | Approximately 21.14 ms |
| Start-to-start repeat cadence | Approximately 43 ms |
| Approximate inter-frame idle time | 21.86 ms |
| Clean candidate bursts captured | 45 |

Each bit is represented by one short and one long interval:

```text
Symbol A: short, long
Symbol B: long, short
```

Testing with a Homey Pro confirmed the logical-to-physical mapping:

```text
Logical 0: carrier on for about 308 µs, then off for about 624 µs
Logical 1: carrier on for about 609 µs, then off for about 323 µs
```

When these two words were initially reversed, Homey repeatedly decoded the
exact bitwise inverse of the expected Flame Down frame. Swapping the words
produced the expected logical mapping.

A same-receiver RTL-SDR comparison identified a terminal carrier-on pulse of
approximately 609 µs after the 22 data symbols. The transmitter then remains
off for approximately 21.86 ms before the next frame. The terminal pulse is
not part of the 22-bit payload.

The Homey implementation therefore uses `0 = [308, 624]`,
`1 = [609, 323]`, followed by the end-of-frame pulse `[609]`. The
approximately 21.86 ms carrier-off gap is configured separately with
`interval = 21860`. Together, the payload, terminal pulse, and interval
produce the approximately 43,000 µs start-to-start cadence.

### Auxiliary light timing profile

The `G6R-H4TV21-Z22` light captures use the same carrier, symbols, frame width,
18-bit address and `1000` command payload for both states.
The terminal pulse consistently differs between the recordings:

| Action | Clean frames | Terminal carrier-on pulse | Following idle interval | Start-to-start cadence |
|---|---:|---:|---:|---:|
| Light on | 141 of 142 candidates | 603 µs median (609 µs canonical) | 31,754 µs median | 52,704 µs median |
| Light off | 154 of 155 candidates | 293 µs median (308 µs canonical) | 31,995 µs median | 52,601 µs median |

Homey models the final pulse as a fixed `eof` per signal, so the app uses two
transmit-only profiles. Another interpretation is a 23rd bit whose low
period merges with the idle gap: 18 address bits and a five-bit command
(`10001` for light on, `10000` for light off). The recordings alone cannot
resolve this distinction. Both interpretations describe the same waveform.
The counts are repeated frames, not independent button presses.

### Homey light RF verification

With the fireplace receiver powered off, an RTL-SDR tuned to 433.92 MHz
at 250 kS/s recorded one Homey device-button press per action. Each press
produced 10 frames. All 20 decoded to the paired handset's 18-bit address
followed by `1000`. The address was checked against Homey's pairing data,
not the address in the issue #4 handset recordings.

| Homey action | Terminal pulse (median and range) | Median frame duration | Median idle gap | Median start-to-start cadence |
|---|---:|---:|---:|---:|
| Light on | 624 µs (612–632 µs) | 21.128 ms | 31.744 ms | 52.872 ms |
| Light off | 320 µs (312–332 µs) | 20.824 ms | 31.984 ms | 52.808 ms |

The terminal pulse ranges did not overlap. Homey reproduced the handset's
long pulse for on and short pulse for off. Its median repeat intervals were
about 0.32% and 0.39% longer, respectively, than the handset medians above.
These are measured timings, not new encoder settings. The SDR test verified
RF output only.

### Community light test

In a separate [test on a fireplace](https://github.com/michaeldove/homey-maxitrol-fireplace/issues/4#issuecomment-7869917562),
@ramr0m confirmed that the v0.2.0 Test build's configuration, separate
Light On and Light Off buttons and Flow cards worked as expected. The
handset was a `G6R-H4TV21-Z22`. The receiver model was not reported, so
this result applies to that setup, not to all G6R receivers.

## Frame Format

Homey encodes a 22-bit payload, sent left to right, then a terminal pulse:

```text
Bit index:  0                 17 18       21
            +------------------+-----------+
Frame:      |  Handset ID      | Command   |
            |  18 bits         | 4 bits    |
            +------------------+-----------+
```

In compact form:

```text
AAAAAAAAAAAAAAAAAA CCCC
```

| Field | Width | Description |
|---|---:|---|
| `A` | 18 bits | Fixed handset address/signature |
| `C` | 4 bits | Active-low button state, inferred |

No counter, rolling-code field, or checksum is visible in the captured frames.
The address stays fixed per handset. For lights, the four command bits alone
do not distinguish the two actions.

## Command Field

These examples use synthetic 18-bit addresses: `0x12345` for base commands
and `0x2A5A5` for lights. Homey uses one learned address for all actions on
a given device.

| Action | Example 22-bit payload | Command | Terminal pulse |
|---|---|---|---|
| Ignition / ON | `0100100011010001011001` | `1001` | Long |
| OFF | `0100100011010001011011` | `1011` | Long |
| Flame up | `0100100011010001011101` | `1101` | Long |
| Flame down | `0100100011010001011110` | `1110` | Long |
| Light on | `1010100101101001011000` | `1000` | Long |
| Light off | `1010100101101001011000` | `1000` | Short |

### Active-low button interpretation

The command nibble behaves as an active-low button bitmap:

```text
Command bit:   C3   C2    C1    C0
Meaning:       ?    OFF   UP    DOWN
Pressed state:      0
Released state:     1
```

| Command | Inferred button state |
|---|---|
| `1111` | No relevant button pressed |
| `1110` | DOWN pressed |
| `1101` | UP pressed |
| `1011` | OFF pressed |
| `1001` | OFF and UP pressed simultaneously |

The ignition frame provides strong evidence for this interpretation. Normal
G6R ignition is initiated by pressing OFF and the large-flame/UP button
together; its `1001` command clears exactly the OFF and UP bits.

The light mask `1000` clears `C2`, `C1`, and `C0`. The meaning of `C3`, which
remains set in all captures, is unknown. Treat the light mask as a selector,
not as evidence that three buttons were pressed.

## Repetition and Button Behaviour

Base commands repeat about every 43 ms. Light commands repeat every
52.6–52.7 ms on the recorded handset and 52.8–52.9 ms on Homey.

Recommended emulation:

- For a momentary base command, start with 10 identical repetitions. This occupies
  approximately 430 ms and agrees with an older working G6R Homey integration.
- For flame adjustment, continue sending the flame-up or flame-down frame at
  the captured cadence while the virtual button remains held.
- For light control, use the `1000` command with the long terminal pulse for on
  or the short terminal pulse for off, at the approximately 52.6 ms cadence.
- The app sends a bounded burst for ignition. It receives no acknowledgement.
- Stop transmission cleanly between commands; do not concatenate frames
  without the captured inter-frame idle period.

The fireplace receiver and valve must remain responsible for ignition proving,
flame supervision, and shutdown safety. A radio implementation must not bypass
those controls.

## Pairing

Homey listens for the existing handset while the user holds Flame Down.
It requires three matching addresses and does not put the receiver in learn
mode. Light controls are opt-in and use the same address without re-pairing.

## Decoder Outline

1. Tune the receiver to approximately 433.92 MHz and demodulate the OOK/ASK
   envelope.
2. Classify carrier-on interval lengths into short (about 308 µs) and long
   (about 609 µs), with corresponding carrier-off intervals of about 624 µs
   and 323 µs.
3. Convert each short/long pair into one logical bit using the polarity observed
   in the original capture.
4. Accept frames containing 22 decoded bits.
5. Split the frame into an 18-bit address and 4-bit command.
6. Match the address to the learned handset.
7. For `1000`, retain the terminal pulse: long suggests light on, short suggests
   light off. Without it, report only the light command family.
8. Group identical repeats by profile: about 43 ms for base commands and
   about 53 ms for lights.

## Encoder Outline

1. Select the 18-bit address learned during pairing.
2. Append the four-bit command.
3. Encode each bit with the measured short/long pulse pair and correct carrier
   polarity.
4. Emit one 22-bit frame.
5. Emit the command-specific terminal carrier pulse: approximately 609 µs for
   base commands and light on, or approximately 308 µs for light off.
6. Remain idle for the command-specific interval: approximately 21.86 ms for
   base commands, 31.754 ms for light on, or 31.995 ms for light off.
7. Repeat for the desired button-hold duration.

## Open Questions

- Whether additional thermostat, timer, auxiliary burner, or pairing frames
  exist for the `Z19` configuration.
- Which G6R H4T variants use this exact 22-bit profile without timing or
  command differences.
- Minimum reliable repetition count for each receiver operation.
- Receiver tolerance for pulse duration and repeat-cadence variation.

## References

- [Maxitrol: One Name Worldwide](https://www.maxitrol.com/2020/12/maxitrol-one-name-worldwide/)
- [Maxitrol GV60 installation and operating manual](https://fcc.report/FCC-ID/RTDG6RH/2534187.pdf)
- [RFXCOM RFXtrx user guide and G6R compatibility list](https://www.rfxcom.com/WebRoot/StoreNL2/Shops/78165469/MediaGallery/Downloads/RFXtrx_User_Guide.pdf)
- [Legacy Mertik Maxitrol Homey G6R signal definition](https://github.com/nlrb/com.mertik.maxitrol/blob/master/app.json)
- [Legacy Mertik Maxitrol Homey G6R command implementation](https://github.com/nlrb/com.mertik.maxitrol/blob/master/drivers/fireplace/driver.js)
