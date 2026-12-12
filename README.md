# AUX Home for Home Assistant (experimental)

This custom integration is an initial Python port of the AUX Home cloud protocol used by the Homey project [GijsZwegers/com.zwegersit.auxairco](https://github.com/GijsZwegers/com.zwegersit.auxairco).

It uses the AUX cloud API (`eu-smthome-api.aux-global.com`), not the local TCP 12416 protocol. It is therefore intended to test AUX Home accounts and devices that are shared with a guest account.

## Installation (manual test)

1. Copy `custom_components/aux_home` into `/config/custom_components/`.
2. Restart Home Assistant.
3. Go to **Settings → Devices & services → Add integration** and search for **AUX Home**.
4. Enter the email and password of the AUX Home guest account that can see the shared air conditioners.

The integration detects the country from the Home Assistant timezone. `Europe/Brussels` maps to `BEL`.

## Current scope

- Cloud login using the AUX public-key/RSA and AES account-field flow from the Homey implementation.
- Device discovery from `/app/user_device?getStatus=1`.
- Climate entities for each discovered device.
- Off, auto, cool, dry, heat and fan-only modes.
- Setpoint in 0.5 °C increments.
- Fan commands: low, medium, high, mute, auto, turbo, medium-low and medium-high.
- Polling every 60 seconds.

## Important limitations

This is an experimental first port, not yet validated against a live AUX Home account or the user's 71069 module. The AUX cloud API may reject requests or differ by account region/firmware. The status payload currently exposes only the standard wire fan levels; advanced fan modes may not be reflected exactly when reading state. Swing, louvre direction and special modes are not implemented. Credentials are stored in the Home Assistant config entry in the same way as other custom integrations; use a dedicated guest account.

Do not publish your password, token, or API responses containing account details. If setup fails, share the relevant redacted Home Assistant log lines only.
