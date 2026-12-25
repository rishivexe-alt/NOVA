#!/usr/bin/env bash
# Installs ROS 2 Jazzy into /opt/ros/jazzy. Needs your sudo password.
# Does not edit ~/.bashrc and stops if apt wants to remove anything.
set -eo pipefail
. /etc/os-release
[ "$VERSION_CODENAME" = noble ] || { echo "This needs Ubuntu 24.04"; exit 1; }

echo "== 1/3 Add the official ROS 2 package source =="
if ! apt-cache show ros-jazzy-ros-base >/dev/null 2>&1; then
  sudo apt-get update
  sudo apt-get install -y curl ca-certificates software-properties-common
  sudo add-apt-repository -y universe
  V=$(curl -fsS https://api.github.com/repos/ros-infrastructure/ros-apt-source/releases/latest \
      | grep -F '"tag_name"' | cut -d'"' -f4)
  [ -n "$V" ] || { echo "Could not find the ros-apt-source version"; exit 1; }
  # If this fails in WSL, see "Stalled GitHub downloads" in docs/setup.md.
  curl -fL --connect-timeout 20 --max-time 120 -o /tmp/ros2-apt-source.deb \
    "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${V}/ros2-apt-source_${V}.noble_all.deb"
  sudo dpkg -i /tmp/ros2-apt-source.deb
fi
sudo apt-get update

PKGS="ros-jazzy-ros-base ros-jazzy-vision-msgs ros-jazzy-foxglove-bridge
      python3-colcon-common-extensions python3-venv python3-pytest"
echo "== 2/3 Check that nothing would be removed =="
PLAN=$(apt-get -s install $PKGS)
if grep '^Remv' <<<"$PLAN"; then
  echo "STOP: apt wants to remove the packages above. Nothing was installed."; exit 1
fi
echo "== 3/3 Install =="
sudo apt-get install -y $PKGS
. /opt/ros/jazzy/setup.bash
echo "ROS_DISTRO=$ROS_DISTRO"; which ros2
echo "STEP 1 OK"
