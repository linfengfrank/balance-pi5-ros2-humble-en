from setuptools import setup
from glob import glob
package_name='balance_uwb'
setup(name=package_name,version='0.1.0',packages=[package_name],data_files=[('share/ament_index/resource_index/packages',['resource/'+package_name]),('share/'+package_name,['package.xml']),('share/'+package_name+'/launch',glob('launch/*.py')),('share/'+package_name+'/config',glob('config/*.yaml'))],install_requires=['setuptools'],zip_safe=True,maintainer='Robot Lab',maintainer_email='maintainer@example.org',description='UWB global localization for balancing car',license='Apache-2.0',entry_points={'console_scripts':['uwb_localizer=balance_uwb.uwb_localizer:main']})
