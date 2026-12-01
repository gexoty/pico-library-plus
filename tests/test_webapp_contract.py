import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from patch import ANDROID, OLD, NEW, WEBAPP_PERMISSION, WEBAPP_PROVIDER, permission_mapping, configure_providers
from release import components


def manifest(variant):
    root = ET.fromstring(f'''<manifest xmlns:android="{ANDROID[1:-1]}">
      <permission android:name="{WEBAPP_PERMISSION}" android:protectionLevel="signatureOrSystem"/>
      <application><provider android:name="{WEBAPP_PROVIDER}"
        android:permission="{WEBAPP_PERMISSION}" android:exported="true"
        android:authorities="{OLD}.webapp.provider"/></application></manifest>''')
    package = OLD if variant == 'system' else NEW
    mapping = permission_mapping(root, package)
    mapping[OLD + '.webapp.provider'] = package + '.webapp.provider'
    for element in root.iter():
        for key, value in list(element.attrib.items()):
            if value in mapping:
                element.set(key, mapping[value])
    configure_providers(root.find('application'), variant)
    return root


def xmltree(system):
    package = OLD if system else NEW
    permission = WEBAPP_PERMISSION if system else package + '.permission.WEBAPP'
    return f'''    E: application (line=1)
      E: provider (line=2)
        A: android:name(0x01010003)="{WEBAPP_PROVIDER}"
        A: android:permission(0x01010006)="{permission}"
        A: android:exported(0x01010010)=(type 0x12){'0xffffffff' if system else '0x0'}
        A: android:authorities(0x01010018)="{package}.webapp.provider"
      E: activity (line=3)
        A: android:name(0x01010003)="com.example.Activity"
        A: android:exported(0x01010010)=(type 0x12)0x0
'''


class WebAppContractTests(unittest.TestCase):
    def test_system_keeps_browser_contract_and_protection(self):
        root = manifest('system')
        provider = root.find('application/provider')
        self.assertEqual(provider.get(ANDROID+'permission'), WEBAPP_PERMISSION)
        self.assertEqual(provider.get(ANDROID+'authorities'), OLD+'.webapp.provider')
        self.assertEqual(provider.get(ANDROID+'exported'), 'true')
        self.assertEqual(root.find('permission').get(ANDROID+'name'), WEBAPP_PERMISSION)
        self.assertEqual(root.find('permission').get(ANDROID+'protectionLevel'), 'signatureOrSystem')

    def test_standalone_remains_private_and_isolated(self):
        root = manifest('standalone')
        provider = root.find('application/provider')
        self.assertEqual(provider.get(ANDROID+'permission'), NEW+'.permission.WEBAPP')
        self.assertEqual(provider.get(ANDROID+'authorities'), NEW+'.webapp.provider')
        self.assertEqual(provider.get(ANDROID+'exported'), 'false')

    def test_release_allows_only_expected_webapp_difference(self):
        standalone, system = xmltree(False), xmltree(True)
        self.assertEqual(components(standalone), components(system, system=True))
        for bad in [system.replace('0xffffffff', '0x0'),
                    system.replace(WEBAPP_PERMISSION, OLD+'.permission.WEBAPP'),
                    system.replace(OLD+'.webapp.provider', OLD+'.wrong.provider')]:
            with self.assertRaises(AssertionError):
                components(bad, system=True)
        changed_activity = system.replace('com.example.Activity', 'com.example.OtherActivity')
        self.assertNotEqual(components(standalone), components(changed_activity, system=True))


if __name__ == '__main__':
    unittest.main()
