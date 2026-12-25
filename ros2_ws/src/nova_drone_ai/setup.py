from setuptools import find_packages, setup

name = 'nova_drone_ai'

setup(
    name=name,
    version='1.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + name]),
        ('share/' + name, ['package.xml']),
        ('share/' + name + '/launch', ['launch/nova_system.launch.py']),
        ('share/' + name + '/config', ['config/nova.yaml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Rishi',
    maintainer_email='you@example.com',
    description='Telemetry-gated person detection for a simulated PX4 drone',
    license='MIT',
    entry_points={'console_scripts': [
        'flight_gate = nova_drone_ai.flight_gate_node:main',
        'vision = nova_drone_ai.vision_node:main',
    ]},
)
