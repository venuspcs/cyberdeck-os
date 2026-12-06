# Phone Link

**Status: written for the installer option. Not tested on a phone.**

Phone Link is KDE Connect. It is an optional installer choice and an Install Extras row. It is not preinstalled. Lite stays a live system plus the installer and basic repair tools.

## Android

Install KDE Connect from F-Droid:

https://f-droid.org/packages/org.kde.kdeconnect_tp/

A hosted APK link is not included. The maintainer has to supply that URL before one is added. This image does not host an APK.

Pair from KDE Connect on the desktop and the same app on the phone. Both devices have to be on the same LAN.

## iPhone

The App Store KDE Connect app can do files, clipboard, and media. Bluetooth hands-free calls use BlueZ and PipeWire, which are already in the image. iPhone texts are experimental.

## Firewall

KDE Connect uses TCP and UDP ports 1714-1764. The image opens those ports from private LAN ranges only (10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16, and the local IPv6 ranges). They are not open to the public internet.

This page is licensed under [CC BY 4.0](../../LICENSE-docs).
