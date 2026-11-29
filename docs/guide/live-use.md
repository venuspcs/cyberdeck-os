# Live use

**Status: written for Beta 2 (Harrow).**

The live user is `cyberdeck` with password `cyberdeck`. The boot menu prints that password. The account can use sudo without a password. SDDM shows Cyberdeck, not "Debian Live user", and logs in by itself. On an NVIDIA GPU the session is Plasma on X11. Wayland stays in the session menu. AMD and Intel stay on Wayland. The installed account cannot. The live desktop shows **Cyberdeck OS Manual** and **Install Cyberdeck OS**. Install Extras and Project Nomad Setup are on the installed desktop, and in the menu during the live session. Nomad Setup does not auto-start on the live desktop.

The desktop uses Daybreak or Nightwatch from the clock. The manual icon is on the desktop. **Support Cyberdeck OS** is in the application menu. The Conky HUD shows CPU, battery, and network when those devices exist. System sounds use the Ocean theme. On AC the power profile is Performance, on battery it is Balanced, and on low battery it is Power Saver.

The live firewall drops incoming traffic and allows outgoing traffic. Chrome installs itself when the network is up. The larger Alpha 3 apps install from **Install Extras** or the background timer.

This guide is licensed under [CC BY 4.0](../../LICENSE-docs).
