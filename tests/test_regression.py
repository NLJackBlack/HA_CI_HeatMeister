"""Regression tests with real HA imports in CI; opt-in offline stubs locally."""
import asyncio
import json
import os
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

if os.environ.get('HEATMEISTER_OFFLINE') == '1':
    from ha_stubs import install
    install()

from custom_components.heatmeister import compat, sensor, number, select, switch, binary_sensor, firmware, diagnostics, api
from custom_components.heatmeister.const import PLATFORMS

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / 'custom_components/heatmeister'


def fixture(version):
    return json.loads((ROOT / 'tests/fixtures' / f'firmware_{version}.json').read_text())


def coordinator(version='2_10_2', existing=(), **updates):
    data = fixture(version)
    data.update(updates)
    c = MagicMock()
    c.data = compat.normalize_status(data)
    c.device_identifier = compat.resolve_identifier(c.data, '192.0.2.10', existing)
    c.existing_entity_ids = set(existing)
    c.api.host = '192.0.2.10'
    c.async_send = AsyncMock()
    c.last_update_success = True
    return c


def setup_sensors(c):
    result = []
    asyncio.run(sensor.async_setup_entry(None, SimpleNamespace(runtime_data=SimpleNamespace(coordinator=c)), result.extend))
    return {e.d.key: e for e in result}


class CompatibilityTests(unittest.TestCase):
    def test_new_fixture(self):
        c = coordinator()
        self.assertEqual(c.data['TEMP_DELTA'], 2.99)
        entities = setup_sensors(c)
        self.assertEqual(len(entities), 15)
        self.assertNotIn('TEMP_CHIP', entities)
        self.assertEqual(entities['FAN_CONTROL_STATE'].native_value, 'Idle')
        self.assertEqual(entities['AMBIENTCONTROL_TEMP_TRIM'].native_value, 0)
        self.assertEqual(entities['DEMAND_TRIM'].native_value, 0)
        self.assertAlmostEqual(entities['TEMP_AMBIENT'].native_value, 17.78)
        self.assertEqual(entities['WIFI_TEST_RSSI'].native_value, -59)

    def test_legacy_fixture(self):
        c = coordinator('2_8_8')
        entities = setup_sensors(c)
        self.assertEqual(len(entities), 15)
        self.assertEqual(entities['TEMP_CHIP'].native_value, 35.2)
        self.assertEqual(entities['FAN_CONTROL_STATE'].native_value, 0)
        self.assertEqual(entities['TEMP_DELTA'].native_value, 1.02)
        self.assertEqual(entities['WIFI_TEST_RSSI'].native_value, -59)
        self.assertNotIn('DEMAND_TRIM', entities)

    def test_aliases_and_precedence(self):
        raw = {'T_AMB': '18', 'T_IN': '22', 'TEMP_DELTA': 0, 'TEMP_DELTA_IO': 3}
        norm = compat.normalize_status(raw)
        self.assertEqual(norm['TEMP_AMBIENT'], '18')
        self.assertEqual(norm['TEMP_INLET'], '22')
        self.assertEqual(norm['TEMP_DELTA'], 0)
        self.assertNotIn('TEMP_AMBIENT', raw)
        with self.assertRaises(ValueError):
            compat.normalize_status([])

    def test_rssi_precedence_and_fallback(self):
        for rssi, expected in [(-42, -42), ('-44', -44), (None, -59), ('invalid', -59), (0, -59), (float('nan'), -59)]:
            with self.subTest(rssi=rssi):
                self.assertEqual(setup_sensors(coordinator(RSSI=rssi))['WIFI_TEST_RSSI'].native_value, expected)

    def test_unknown_numeric_sensor(self):
        for value in (None, '', 'bad', float('nan'), float('inf')):
            self.assertIsNone(setup_sensors(coordinator(TEMP_AMBIENT=value))['TEMP_AMBIENT'].native_value)

    def test_existing_optional_entities_and_identifier(self):
        c = coordinator(existing=['test-device_temp_chip', 'test-device_fan_speed_control'])
        entities = setup_sensors(c)
        self.assertEqual(c.device_identifier, 'test-device')
        self.assertEqual(entities['TEMP_CHIP']._attr_unique_id, 'test-device_temp_chip')
        self.assertIsNone(entities['TEMP_CHIP'].native_value)
        self.assertEqual(entities['WIFI_TEST_RSSI']._attr_unique_id, 'test-device_wifi_test_rssi')
        self.assertEqual(entities['TEMP_CHIP'].device_info['identifiers'], {('heatmeister', 'test-device')})
        c.data['WIFI_HOSTNAME'] = 'renamed'
        self.assertEqual(entities['TEMP_CHIP'].device_info['identifiers'], {('heatmeister', 'test-device')})
        old = coordinator('2_8_8', existing=['test-device_demand_trim'])
        self.assertIsNone(setup_sensors(old)['DEMAND_TRIM'].native_value)

    def test_identifier_multiple_devices(self):
        self.assertNotEqual(coordinator().device_identifier, coordinator(WIFI_HOSTNAME='other').device_identifier)
        self.assertEqual(compat.resolve_identifier({'NODE_NAME':'new'}, 'host', ['a_temp_chip','b_temp_chip']), 'new')

    def test_boolean_inputs(self):
        for value in (1, True, 'true', 'on', 'enabled'):
            self.assertIs(compat.numeric_bool(value), True)
        for value in (0, False, 'false', 'off', 'disabled'):
            self.assertIs(compat.numeric_bool(value), False)
        for value in (None, '', 3, 'bad', []):
            self.assertIsNone(compat.numeric_bool(value))

    def test_control_states(self):
        c = coordinator()
        mode = select.HeatMeisterFanMode(c)
        boost = switch.HeatMeisterBoostSwitch(c)
        ambient = switch.HeatMeisterAmbientControlSwitch(c)
        self.assertEqual(mode.current_option, 'Auto')
        self.assertIs(boost.is_on, False)
        self.assertIs(ambient.is_on, False)
        c.data.update(FAN_BOOSTMODE=1, FAN_CONTROLMODE=None)
        self.assertEqual(mode.current_option, 'Boost')
        c.data.update(FAN_BOOSTMODE=0, FAN_CONTROLMODE=1)
        self.assertEqual(mode.current_option, 'Manual')
        c.data.update(FAN_BOOSTMODE=None, FAN_CONTROLMODE=0, AMBIENTCONTROL_ENABLE='bad')
        self.assertIsNone(mode.current_option)
        self.assertIsNone(boost.is_on)
        self.assertIsNone(ambient.is_on)

    def test_all_unique_id_suffixes(self):
        c = coordinator(existing=['stable_temp_chip'])
        fw = MagicMock()
        entities = list(setup_sensors(c).values()) + [number.HeatMeisterFanSpeed(c), number.HeatMeisterSetpoint(c),
            switch.HeatMeisterBoostSwitch(c), switch.HeatMeisterAmbientControlSwitch(c), select.HeatMeisterFanMode(c),
            binary_sensor.HeatMeisterNewFirmwareAvailable(c, fw)]
        ids = [e._attr_unique_id for e in entities]
        self.assertEqual(len(ids), 22)
        self.assertEqual(set(ids), {'stable_' + suffix for suffix in (
            'temp_ambient','temp_inlet','temp_outlet','temp_delta','temp_inlet_rate','fan_speed',
            'fw_version','wifi_test_rssi','temp_chip','runtime','wifi_reconnects','fan_control_state',
            'operating_mode','heap_free','ambientcontrol_temp_trim','demand_trim','fan_speed_control',
            'target_temperature','boost','ambient_control','fan_mode','new_firmware_available')})
        self.assertEqual(len(set(ids)), len(ids))

    def test_metadata(self):
        manifest = json.loads((COMPONENT/'manifest.json').read_text())
        self.assertEqual(manifest['version'], '0.4.2')
        self.assertEqual(set(PLATFORMS), {'sensor','number','select','switch','binary_sensor'})
        for platform in PLATFORMS:
            self.assertTrue((COMPONENT/f'{platform}.py').exists())
        for file in ('fan.py','README.md','CHANGELOG.md'):
            self.assertFalse((COMPONENT/file).exists())
        en = json.loads((COMPONENT/'translations/en.json').read_text())
        nl = json.loads((COMPONENT/'translations/nl.json').read_text())
        self.assertEqual(json.loads((COMPONENT/'strings.json').read_text()), en)
        def paths(value):
            if not isinstance(value, dict): return set()
            return {(key,) + sub for key, v in value.items() for sub in (paths(v) or {()})}
        self.assertEqual(paths(en), paths(nl))


class AsyncTests(unittest.IsolatedAsyncioTestCase):
    async def test_commands_unchanged(self):
        c = coordinator()
        await number.HeatMeisterFanSpeed(c).async_set_native_value(45)
        c.async_send.assert_awaited_with(FAN_SPEED=45,FAN_CONTROLMODE=1,FAN_BOOSTMODE=0)
        await number.HeatMeisterSetpoint(c).async_set_native_value(19.5)
        c.async_send.assert_awaited_with(AMBIENTCONTROL_TEMP='19.50')
        mode = select.HeatMeisterFanMode(c)
        for option, expected in [('Auto',{'FAN_BOOSTMODE':0,'FAN_CONTROLMODE':0}),('Manual',{'FAN_BOOSTMODE':0,'FAN_CONTROLMODE':1}),('Boost',{'FAN_BOOSTMODE':1})]:
            await mode.async_select_option(option)
            c.async_send.assert_awaited_with(**expected)
        for cls, key in [(switch.HeatMeisterBoostSwitch,'FAN_BOOSTMODE'),(switch.HeatMeisterAmbientControlSwitch,'AMBIENTCONTROL_ENABLE')]:
            entity = cls(c)
            await entity.async_turn_on()
            c.async_send.assert_awaited_with(**{key:1})
            await entity.async_turn_off()
            c.async_send.assert_awaited_with(**{key:0})

    async def test_diagnostics(self):
        c = coordinator(PASSWORD='secret', NODE_NAME='private-name', EXTRA='private-value')
        result = await diagnostics.async_get_config_entry_diagnostics(None, SimpleNamespace(runtime_data=SimpleNamespace(coordinator=c,version='0.4.2')))
        self.assertEqual(result['version'], '0.4.2')
        for key in ('IP','WIFI_TEST_IP','WIFI_HOSTNAME','NODE_NAME','PASSWORD','EXTRA'):
            self.assertNotIn(key, result['device_status'])
        self.assertNotIn('secret', json.dumps(result))
        self.assertNotIn('private-value', json.dumps(result))
        self.assertEqual(result['device_status']['TEMP_DELTA'], 2.99)

    async def test_http_status(self):
        session = MagicMock()
        response = MagicMock(status=200)
        response.json = AsyncMock(return_value=fixture('2_10_2'))
        session.get = AsyncMock(return_value=response)
        client = api.HeatMeisterApi('192.0.2.10', session)
        data = await client.async_get_status()
        self.assertEqual(data['TEMP_DELTA'], 2.99)
        response.json.return_value = []
        with self.assertRaises(api.HeatMeisterApiError):
            await client.async_get_status()

    async def test_http_write_ack(self):
        session = MagicMock()
        response = MagicMock(status=200)
        response.text = AsyncMock(return_value='OK')
        session.get = AsyncMock(return_value=response)
        client = api.HeatMeisterApi('192.0.2.10',session)
        await client.async_set_status(FAN_SPEED=45)
        self.assertIn('/setStatus?FAN_SPEED=45', session.get.await_args.args[0])
        response.text.return_value = 'Error'
        with self.assertRaises(api.HeatMeisterApiError):
            await client.async_set_status(FAN_SPEED=45)

    async def test_digest(self):
        session = MagicMock()
        challenge = MagicMock(status=401, headers={'WWW-Authenticate':'Digest realm="test", nonce="abc", qop="auth"'})
        success = MagicMock(status=200)
        success.json = AsyncMock(return_value=fixture('2_10_2'))
        session.get = AsyncMock(side_effect=[challenge,success])
        client = api.HeatMeisterApi('192.0.2.10',session,'admin','test-secret')
        await client.async_get_status()
        header = session.get.await_args.kwargs['headers']['Authorization']
        self.assertTrue(header.startswith('Digest '))
        self.assertIn('uri="/getStatus"', header)
        self.assertNotIn('test-secret', header)

    async def test_firmware_binary_sensor(self):
        c = coordinator()
        fw = SimpleNamespace(data='2.11.0', last_update_success=True, last_error=None, last_successful_check=None)
        entity = binary_sensor.HeatMeisterNewFirmwareAvailable(c,fw)
        self.assertIs(entity.is_on, True)
        fw.data = '2.10.2'
        self.assertIs(entity.is_on, False)
        fw.data = '2.11.0'
        fw.last_update_success = False
        fw.last_error = 'timeout'
        self.assertIsNone(entity.is_on)
        self.assertEqual(entity.extra_state_attributes['latest_version'],'2.11.0')
        self.assertEqual(entity.extra_state_attributes['firmware_check_status'],'error')

    async def test_version_comparison(self):
        self.assertGreater(firmware.version_tuple('v2.10.2'), firmware.version_tuple('2.9.9'))
        self.assertEqual(firmware.version_tuple('2.10.0'), firmware.version_tuple('V2.10'))
        self.assertIsNone(firmware.version_tuple('<html>2.10.2</html>'))
