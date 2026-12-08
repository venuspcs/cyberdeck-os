# Meshtastic

**Status: written for Version 1.0.**

`meshtasticd` is installed from the Meshtastic repository configured for Debian 13. It starts when a USB radio is plugged in, and it stays off (it does not fail boot) when no radio is attached. Its web server listens on port 9443 with a self-signed certificate that is created the first time the service starts. Open https://localhost:9443 and accept that certificate once. The TCP API listens on port 4403. Both ports are reachable from this computer and from the local network, and the firewall drops them from the public internet. The Supply Depot Meshtastic Web container, if you install it, is on port 9445 so it does not take 9443. MeshCore Web is not installed. The registry would not serve that image; a later update will try again. Vaultwarden is left out on purpose.

This guide is licensed under [CC BY 4.0](../../LICENSE-docs).
