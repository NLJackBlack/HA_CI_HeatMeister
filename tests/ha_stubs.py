"""Minimal offline substitutes; never used in CI's real-HA test run."""
import sys
from types import ModuleType, SimpleNamespace
from enum import StrEnum


def install():
    def module(name, **attrs):
        mod = ModuleType(name)
        mod.__dict__.update(attrs)
        sys.modules[name] = mod
        if '.' in name:
            parent, child = name.rsplit('.', 1)
            if parent not in sys.modules:
                module(parent)
            setattr(sys.modules[parent], child, mod)
        return mod

    class CoordinatorEntity:
        @classmethod
        def __class_getitem__(cls, item):
            return cls

        def __init__(self, coordinator):
            self.coordinator = coordinator

    class DataUpdateCoordinator:
        @classmethod
        def __class_getitem__(cls, item):
            return cls

        def __init__(self, *args, **kwargs):
            self.data = None
            self.last_update_success = True

    module('homeassistant.config_entries', ConfigEntry=object)
    module('homeassistant.core', HomeAssistant=object)
    module('homeassistant.loader', async_get_integration=None)
    module('homeassistant.helpers.entity_registry')
    module('homeassistant.helpers.aiohttp_client', async_get_clientsession=None)
    module('homeassistant.helpers.device_registry', DeviceInfo=dict)
    module('homeassistant.helpers.entity_platform', AddConfigEntryEntitiesCallback=object)
    module('homeassistant.helpers.update_coordinator', CoordinatorEntity=CoordinatorEntity,
           DataUpdateCoordinator=DataUpdateCoordinator, UpdateFailed=RuntimeError)
    module('homeassistant.const', EntityCategory=SimpleNamespace(DIAGNOSTIC='diagnostic'),
           UnitOfTemperature=SimpleNamespace(CELSIUS='°C'), UnitOfTime=SimpleNamespace(SECONDS='s'),
           SIGNAL_STRENGTH_DECIBELS_MILLIWATT='dBm', PERCENTAGE='%')
    module('homeassistant.components.sensor', SensorEntity=type('SensorEntity', (), {}),
           SensorDeviceClass=SimpleNamespace(TEMPERATURE='temperature', SIGNAL_STRENGTH='signal_strength',
                                             DURATION='duration', DATA_SIZE='data_size'),
           SensorStateClass=SimpleNamespace(MEASUREMENT='measurement', TOTAL_INCREASING='total_increasing'))
    for domain, cls in [('number', 'NumberEntity'), ('select', 'SelectEntity'),
                        ('switch', 'SwitchEntity'), ('binary_sensor', 'BinarySensorEntity')]:
        module('homeassistant.components.' + domain, **{cls: type(cls, (), {})})
    sys.modules['homeassistant.components.number'].NumberMode = SimpleNamespace(SLIDER='slider')
