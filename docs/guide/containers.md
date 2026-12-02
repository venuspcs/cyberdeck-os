# Other systems with Distrobox

**Status: written for Beta 3 (Scythe).**

The image includes Distrobox and Podman. Use them when a program is packaged for Ubuntu or Arch.

    distrobox create --name ubuntu --image ubuntu:24.04
    distrobox enter ubuntu

Ollama has no apt repository. The image installs it as a system service on `127.0.0.1:11434` only, which is the backend AIME uses. No model is downloaded until you ask. Project Nomad's Open WebUI uses that same service. The first-boot installer can pull `llama3.2:3b`. Tags containing `-text-` are base models and produce gibberish. Do not select them. DeepSeek R1 remains available if you pull it yourself.

This guide is licensed under [CC BY 4.0](../../LICENSE-docs).
