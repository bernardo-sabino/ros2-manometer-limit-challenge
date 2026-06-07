FROM ros:humble-ros-base

ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3-pip \
    python3-dev \
    python3-numpy \
    gstreamer1.0-tools \
    gstreamer1.0-plugins-base \
    gstreamer1.0-plugins-good \
    gstreamer1.0-plugins-bad \
    gstreamer1.0-plugins-ugly \
    libgstreamer1.0-dev \
    libgstreamer-plugins-base1.0-dev \
    libopencv-dev \
    python3-opencv \
    v4l-utils \
    usbutils \
    tmux \
    && rm -rf /var/lib/apt/lists/*

RUN apt-get update && apt-get install -y --no-install-recommends \
    ros-humble-cv-bridge \
    ros-humble-sensor-msgs \
    ros-humble-std-srvs \
    ros-humble-std-msgs \
    ros-humble-compressed-image-transport \
    && rm -rf /var/lib/apt/lists/*

# NOTA: cv_bridge do ROS2 Humble foi compilado com NumPy 1.x
# Por isso é essencial fixar numpy<2 para evitar incompatibilidade
RUN pip3 install --no-cache-dir \
    ultralytics \
    flask \
    'numpy<2'

RUN echo "source /opt/ros/humble/setup.bash" >> /root/.bashrc
ENV ROS_DOMAIN_ID=0

WORKDIR /workspace

CMD ["bash"]
