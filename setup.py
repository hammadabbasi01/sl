from setuptools import setup, find_packages

with open("requirements.txt") as f:
	install_requires = f.read().strip().split("\n")

# get version from __version__ variable in sl/__init__.py
from sl import __version__ as version

setup(
	name="sl",
	version=version,
	description="SL",
	author="hammad",
	author_email="hammad@srp.ai",
	packages=find_packages(),
	zip_safe=False,
	include_package_data=True,
	install_requires=install_requires
)
