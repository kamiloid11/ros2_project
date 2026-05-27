import os
from glob import glob
from setuptools import find_packages, setup

package_name = 'cargo_delivery'

setup(
    name=package_name,
    version='0.0.1',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
         ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'),
         glob('launch/*_launch.py')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Islamov Kamil',
    maintainer_email='kamiloid11@gmail.com',
    description='Cargo delivery project with turtlesim',
    license='Apache-2.0',
    tests_require=['pytest'],
    extras_require={
        'test': ['pytest'],
    },
    entry_points={
        'console_scripts': [
            'cargo_manager = cargo_delivery.cargo_manager:main',
            'delivery_action_server = cargo_delivery.delivery_action_server:main',
            'delivery_client = cargo_delivery.delivery_client:main',
        ],
    },
)
