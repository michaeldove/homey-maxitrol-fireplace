# Maxitrol Fireplace for Homey

A community-developed Homey app for Maxitrol G6R H4T 433.92 MHz fireplace
controls. It runs locally on Homey using the Python Homey Apps SDK and has been
physically verified for power and flame control with a `G6R-H4T5-Z19` handset, `G6R-R4AU` receiver, and
Homey Self-Hosted Server with a Homey Bridge.

The app learns the unique 18-bit identity of the existing handset during
pairing, then uses that identity for every transmission. It provides:

- Fireplace on and off control
- Flame-up and flame-down device buttons
- Flame-up and flame-down Flow actions with optional duration
- Optional Light on and Light off buttons and Flow actions
- Automatic handset-ID learning from the original remote

## Optional fireplace light

Light control is off by default. If your fireplace has a compatible
independent light, select **Advanced
settings → Enable fireplace light controls** on the device. No re-pairing
is required. Disabling the setting removes the buttons and blocks light
commands, including those in existing Flows.

An [RTL-SDR test](MAXITROL_G6R_H4T_433_PROTOCOL.md#homey-light-rf-verification)
confirmed that Homey sends the learned handset ID and distinct final pulses
for Light On and Light Off. [@ramr0m](https://github.com/ramr0m)
[tested v0.2.0 on a fireplace with a `G6R-H4TV21-Z22` handset](https://github.com/michaeldove/homey-maxitrol-fireplace/issues/4#issuecomment-7869917562)
and confirmed that the setting, separate light buttons and Flow cards work.

## Compatibility

Maxitrol supplies the G6R/GV60 control system to multiple fireplace
manufacturers. Compatibility therefore depends on the handset and receiver
model labels rather than the brand shown on the fireplace.

| Component | Supported or verified configuration |
|---|---|
| Handset | `G6R-H4T5-Z19` |
| Receiver | `G6R-R4AU` |
| Radio | 433.92 MHz |
| Homey software | 13.0.0 or later |
| Built-in 433 MHz | Homey Pro (Early 2023 or later) with 433 MHz support |
| Requires Homey Bridge for 433 MHz | Homey Pro mini or Homey Self-Hosted Server |

Homey Pro (2016–2019), including Early 2019, cannot run this app.
[Homey’s Python runtime is unavailable on these models](https://github.com/athombv/node-homey/blob/master/lib/AppPython.js#L42-L46),
even if they have a 433 MHz radio.

Community compatibility evidence: GitHub user
[@tjoepatjoep](https://github.com/tjoepatjoep) reports that the app works with
a `G6R-H4TV21-Z22` handset in
[issue #1](https://github.com/michaeldove/homey-maxitrol-fireplace/issues/1).
Neither community report identified the receiver model.

Other G6R H4T variants may share the protocol but are not yet claimed as
verified. B6R/Symax/myfire systems, Wi-Fi controllers, 315 MHz and 868 MHz
handsets, and unrelated 433 MHz remotes are not supported.

Communication is transmit-only. Homey cannot observe changes made with the
original handset and displays the last command sent through Homey.

## Repository layout

| Path | Contents |
|---|---|
| [`com.maxitrol.fireplace/`](com.maxitrol.fireplace/) | Homey app source, tests, Store assets, and development documentation |
| [`MAXITROL_G6R_H4T_433_PROTOCOL.md`](MAXITROL_G6R_H4T_433_PROTOCOL.md) | Reverse-engineered RF protocol specification and compatibility boundaries |

See the [app development guide](com.maxitrol.fireplace/README.md) for pairing,
RF implementation details, and the complete local development workflow.

## Development

The app requires Node.js 24 or newer, Homey CLI 4.4.1 or newer, Python 3.14,
and Docker for running the Python app through Homey CLI.

```shell
cd com.maxitrol.fireplace
homey app validate --level=publish
python3 -m unittest discover -s tests -v
```

To run the branch-coverage suite:

```shell
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m coverage run --branch -m unittest discover -s tests
.venv/bin/python -m coverage report -m
```

To install a development build on a selected Homey:

```shell
homey login
homey select
homey app run
```

## Safety

This app only emulates transmissions from the original handset. The Maxitrol
receiver, valve, ignition proving, flame supervision, and shutdown controls
must remain installed and operational.

Do not automate ignition while the fireplace is unattended. Confirm
compatibility and correct operation on the actual appliance before relying on
Homey control.

This is an independent community integration and is not an official Maxitrol
product.

## License

This project is available under the [MIT License](LICENSE).
