# Design decisions

The interesting part of NOVA is less the code than the reasons behind it.

## Arming is not takeoff
`arming_state == 2` means the motors may spin, not that the drone has left the ground. PX4's land detector
answers that question, so the gate needs `landed`, `maybe_landed` and `ground_contact` to be clear together.

## Entering and leaving flight use different rules
Takeoff needs all three ground flags to be clear. Landing needs `landed` itself, held for half a second.
This asymmetry is deliberate: a brief `ground_contact` flicker in the air must not blind the vision system.

## Every interruption starts from zero
After lost telemetry, a failsafe or a landing, the state machine forgets the flight and asks for a fresh,
debounced takeoff. Without that, telemetry returning after a landing could switch the AI on while parked.

## Timeouts follow simulation speed
PX4 sends vehicle status at least every 0.5 s of *simulated* time. At half speed that is a full second of
real time, so a one-second timeout makes the gate flicker. The defaults allow about three missed messages.

## One vision process
Decoding, switching, inference and drawing share one process. Splitting them would copy every raw frame
between nodes and gain nothing on a four-core laptop. The logic still lives in separate, testable modules.

## Newest frame wins
Inference is slower than video. A queue would keep every frame and drift further behind; a one-slot mailbox
keeps the picture current.

## Detections never switch the feed
If seeing a person changed the feed, the new feed would change the detections, and the loop could
oscillate. Only an operator request changes the feed, and only while the gate is open.

## Message definitions come from the PX4 checkout
PX4 versions its messages, and a mismatch fails quietly. The build script copies the definitions from the
local PX4 source and stops if the status version does not match the configured topic.

## Logic without ROS
`flight_logic.py` and `vision_logic.py` import nothing from ROS. The rules that matter can be tested in
milliseconds, on any machine and in CI.
