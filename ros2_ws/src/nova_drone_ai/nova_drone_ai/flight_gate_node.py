"""PX4 telemetry in, normalized flight state and AI gate out."""
import time

import rclpy
from px4_msgs.msg import VehicleLandDetected, VehicleStatus
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import Bool, String

from .flight_logic import FlightStateMachine, LandSample, StatusSample


class FlightGate(Node):
    def __init__(self):
        super().__init__('flight_gate')

        def param(name, default):
            return self.declare_parameter(name, default).value

        self.fsm = FlightStateMachine(
            status_timeout_s=param('status_timeout_s', 3.0),
            land_timeout_s=param('land_timeout_s', 6.0),
            airborne_debounce_s=param('airborne_debounce_s', 0.5),
            landed_debounce_s=param('landed_debounce_s', 0.5))
        status_topic = param('status_topic', '/fmu/out/vehicle_status_v4')
        land_topic = param('land_topic', '/fmu/out/vehicle_land_detected')

        # PX4 publishes best-effort, so the subscriptions must be too.
        self.create_subscription(VehicleStatus, status_topic, self.on_status,
                                 qos_profile_sensor_data)
        self.create_subscription(VehicleLandDetected, land_topic, self.on_land,
                                 qos_profile_sensor_data)
        self.state_pub = self.create_publisher(String, '/drone/flight_state', 10)
        self.gate_pub = self.create_publisher(Bool, '/drone/ai_enable', 10)
        self.last = None
        # Repeats the outputs, and notices when telemetry stops arriving.
        self.create_timer(0.1, self.evaluate)
        self.get_logger().info(f'Waiting for {status_topic} and {land_topic}')

    def on_status(self, m):
        self.fsm.on_status(
            StatusSample(m.arming_state, m.nav_state, m.failsafe),
            time.monotonic())
        self.evaluate()

    def on_land(self, m):
        self.fsm.on_land(
            LandSample(m.landed, m.maybe_landed, m.ground_contact, m.in_descend),
            time.monotonic())
        self.evaluate()

    def evaluate(self):
        out = self.fsm.tick(time.monotonic())
        now = (out.state, out.ai_enable, out.fault)
        if now != self.last:
            self.last = now
            text = f'{out.state.value} | AI {"ON" if out.ai_enable else "OFF"}'
            if out.fault:
                self.get_logger().warning(f'{text} | {out.fault}')
            else:
                self.get_logger().info(text)
        self.state_pub.publish(String(data=out.state.value))
        self.gate_pub.publish(Bool(data=out.ai_enable))


def main(args=None):
    rclpy.init(args=args)
    node = FlightGate()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
