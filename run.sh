#!/bin/bash

set -e

docker compose build

DEVICES=$(ls /dev/video* 2>/dev/null || echo "")

if [ -z "$DEVICES" ]; then
    echo "AVISO: Nenhum dispositivo /dev/video* encontrado."
    echo "O container será iniciado sem acesso a câmera."
    echo ""
    docker compose run --rm app "$@"
else
    cat > docker-compose.devices.yml <<EOF
services:
  app:
    devices:
$(for dev in $DEVICES; do echo "      - $dev:$dev"; done)
EOF

    echo "Dispositivos de vídeo detectados: $DEVICES"
    echo ""

    docker compose -f docker-compose.yml -f docker-compose.devices.yml run --rm app "$@"
fi