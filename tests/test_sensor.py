"""Test the Google Pollen sensor platform."""

import pytest
from homeassistant.const import STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er


async def test_sensor_setup(
    hass: HomeAssistant,
    mock_google_pollen_api_class,
    mock_config_entry_data,
    mock_subentry_data,
) -> None:
    """Test sensor platform setup."""
    from tests.conftest import create_mock_entry_with_subentry

    config_entry, _ = create_mock_entry_with_subentry(
        hass, mock_config_entry_data, mock_subentry_data
    )

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    # Check that sensors were created
    entity_registry = er.async_get(hass)

    # Get all entities for the integration
    entities = er.async_entries_for_config_entry(entity_registry, config_entry.entry_id)
    # 3 pollen types × 5 sensors each = 15 total
    assert len(entities) == 15

    # Get entity IDs
    entity_ids = [entity.entity_id for entity in entities]

    # Verify sensors exist and have correct values (enabled sensors only have states)
    for entity_id in entity_ids:
        state = hass.states.get(entity_id)
        if state is None:
            # Disabled-by-default sensors won't have a state
            continue
        if "tree_pollen_index" in entity_id:
            assert state.state == "4"
        elif "grass_pollen_index" in entity_id:
            assert state.state == "2"
        elif "weed_pollen_index" in entity_id:
            assert state.state == "1"
        elif "tree_pollen_category" in entity_id:
            assert state.state == "Very high"
        elif "grass_pollen_category" in entity_id:
            assert state.state == "Moderate"
        elif "weed_pollen_category" in entity_id:
            assert state.state == "Low"


@pytest.mark.parametrize("initial_types", [{}, {"tree": {"value": 4}}])
async def test_sensor_missing_data(
    hass: HomeAssistant,
    mock_google_pollen_api_class,
    mock_config_entry_data,
    mock_subentry_data,
    initial_types: dict,
) -> None:
    """Sensors for missing types are registered and update on later refreshes."""
    from custom_components.google_pollen.google_pollen_api import (
        PollenCurrentConditionsData,
    )
    from tests.conftest import create_mock_entry_with_subentry

    complete_data = (
        mock_google_pollen_api_class.async_get_current_conditions.return_value
    )
    mock_google_pollen_api_class.async_get_current_conditions.return_value = (
        PollenCurrentConditionsData(types=initial_types)
    )

    config_entry, subentry_id = create_mock_entry_with_subentry(
        hass, mock_config_entry_data, mock_subentry_data
    )

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    entity_registry = er.async_get(hass)
    entities = er.async_entries_for_config_entry(entity_registry, config_entry.entry_id)
    assert len(entities) == 15
    assert sum(not entity.disabled for entity in entities) == 6
    assert all(entity.config_subentry_id == subentry_id for entity in entities)
    assert len({entity.device_id for entity in entities}) == 1
    assert all(entity.device_id is not None for entity in entities)
    weed_index = next(
        entity
        for entity in entities
        if entity.unique_id.startswith("weed_pollen_index_")
    )
    assert weed_index.unique_id == "weed_pollen_index_37.7749_-122.4194"
    assert not weed_index.disabled
    assert hass.states.get(weed_index.entity_id).state == STATE_UNKNOWN

    mock_google_pollen_api_class.async_get_current_conditions.return_value = (
        complete_data
    )
    coordinator = config_entry.runtime_data.subentries_runtime_data[subentry_id]
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    assert hass.states.get(weed_index.entity_id).state == "1"
    assert (
        len(er.async_entries_for_config_entry(entity_registry, config_entry.entry_id))
        == 15
    )

    mock_google_pollen_api_class.async_get_current_conditions.return_value = (
        PollenCurrentConditionsData(types={})
    )
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    assert hass.states.get(weed_index.entity_id).state == STATE_UNKNOWN
    assert (
        len(er.async_entries_for_config_entry(entity_registry, config_entry.entry_id))
        == 15
    )


async def test_sensor_attributes(
    hass: HomeAssistant,
    mock_google_pollen_api_class,
    mock_config_entry_data,
    mock_subentry_data,
) -> None:
    """Test sensor attributes."""
    from tests.conftest import create_mock_entry_with_subentry

    config_entry, _ = create_mock_entry_with_subentry(
        hass, mock_config_entry_data, mock_subentry_data
    )

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    # Get any sensor and check attributes
    entity_registry = er.async_get(hass)
    entities = er.async_entries_for_config_entry(entity_registry, config_entry.entry_id)
    assert len(entities) > 0

    # Check attribution on first enabled entity
    enabled_entities = [e for e in entities if not e.disabled]
    assert len(enabled_entities) > 0
    state = hass.states.get(enabled_entities[0].entity_id)
    assert state is not None
    assert state.attributes.get("attribution") == "Data provided by Google Pollen"
