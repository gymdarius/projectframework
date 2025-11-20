from setuptools import setup, find_packages

setup(
    name="arkservicepy",
    version="0.1.0",
    description="ArkService Python Interface",
    author="ArkLiu",
    packages=find_packages(),
    install_requires=[
        "zmq",
        "protobuf",
    ],
    python_requires=">=3.6",
)
