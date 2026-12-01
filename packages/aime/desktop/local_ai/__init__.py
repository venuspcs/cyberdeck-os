"""Local AI tool catalog, hardware probe, per-user installer, and wiring."""
from .hardware import probe
from .catalog import offerings
from .install import install_selected, Installed
from .wire import wire_installed
