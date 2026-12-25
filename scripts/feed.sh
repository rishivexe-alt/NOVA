#!/usr/bin/env bash
# Terminal 4: switch the feed.  feed.sh 0 = standby   feed.sh 1 = action
case "$1" in 0|1) ;; *) echo "Usage: feed.sh 0|1"; exit 1;; esac
. "$(dirname "$0")/env.sh"
timeout 20 ros2 topic pub --once /drone/video_feed_select std_msgs/msg/Int32 "{data: $1}" ||
  { echo "No answer: is run_nova.sh running?"; exit 1; }
