w#!/bin/bash

# Fonte do ROS2
source /opt/ros/humble/setup.bash 2>/dev/null || true

SESSION="manometer"

# Mata a sessão se já existir
tmux kill-session -t "$SESSION" 2>/dev/null || true

# Cria nova sessão (janela 0)
tmux new-session -d -s "$SESSION" -n "services"

# Painel superior: cam_bridge
tmux send-keys -t "$SESSION":0.0 "python3 src/cam_bridge.py" C-m

# Divide horizontalmente (cria painel inferior)
tmux split-window -v -t "$SESSION":0

# Painel do meio: manometer-detection
tmux send-keys -t "$SESSION":0.1 "sleep 1 && python3 src/manometer-detection.py" C-m

# Divide novamente (cria mais um painel inferior)
tmux split-window -v -t "$SESSION":0

# Painel inferior: stream.py
tmux send-keys -t "$SESSION":0.2 "sleep 2 && python3 src/stream.py" C-m

# Ajusta layout para empilhamento uniforme
tmux select-layout -t "$SESSION":0 even-vertical

# Atacha à sessão
tmux attach-session -t "$SESSION"