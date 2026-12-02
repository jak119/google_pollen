"""Test the Google Pollen coordinator."""

from unittest.mock import AsyncMock, MagicMock

import aiohttp
import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.google_pollen.coordinator import GooglePollenUpdateCoordinator
from custom_components.google_pollen.google_pollen_api import (
    GooglePollenApi,
    GooglePollenApiError,
    GooglePollenAuthError,
)


async def test_coordinator_update_success(
    hass: HomeAssistant,
    mock_google_pollen_api,
    mock_config_entry_data,
    mock_subentry_data,
) -> None:
    """Test successful data update."""
    from tests.conftest import create_mock_entry_with_subentry

    config_entry, subentry_id = create_mock_entry_with_subentry(
        hass, mock_config_entry_data, mock_subentry_data
    )

    coordinator = GooglePollenUpdateCoordinator(
        hass, config_entry, subentry_id, mock_google_pollen_api
    )

    await coordinator.async_refresh()

    assert coordinator.data is not None
    assert "tree" in coordinator.data.types
    assert coordinator.data.types["tree"]["value"] == 4


async def test_coordinator_update_failed(
    hass: HomeAssistant,
    mock_google_pollen_api,
    mock_config_entry_data,
    mock_subentry_data,
) -> None:
    """Test failed data update."""
    from tests.conftest import create_mock_entry_with_subentry

    config_entry, subentry_id = create_mock_entry_with_subentry(
        hass, mock_config_entry_data, mock_subentry_data
    )

    mock_google_pollen_api.async_get_current_conditions.side_effect = (
        GooglePollenApiError("API Error")
    )

    coordinator = GooglePollenUpdateCoordinator(
        hass, config_entry, subentry_id, mock_google_pollen_api
    )

    with pytest.raises(UpdateFailed):
        await coordinator.async_refresh()
        await hass.async_block_till_done()
        if coordinator.last_exception:
            raise coordinator.last_exception


async def test_coordinator_malformed_response(
    hass: HomeAssistant,
    mock_config_entry_data: dict,
    mock_subentry_data: dict,
) -> None:
    """Malformed upstream data produces a failed coordinator refresh."""
    from tests.conftest import create_mock_entry_with_subentry

    entry, subentry_id = create_mock_entry_with_subentry(
        hass, mock_config_entry_data, mock_subentry_data
    )
    response = MagicMock(status=200)
    response.json = AsyncMock(return_value={"dailyInfo": [None]})
    session = MagicMock(spec=aiohttp.ClientSession)
    session.get.return_value.__aenter__ = AsyncMock(return_value=response)
    session.get.return_value.__aexit__ = AsyncMock(return_value=None)
    coordinator = GooglePollenUpdateCoordinator(
        hass, entry, subentry_id, GooglePollenApi(session, "secret_api_key")
    )

    await coordinator.async_refresh()

    assert not coordinator.last_update_success
    assert isinstance(coordinator.last_exception, UpdateFailed)
    assert isinstance(coordinator.last_exception.__cause__, GooglePollenApiError)
    assert "secret_api_key" not in str(coordinator.last_exception.__cause__)


async def test_coordinator_interval_update(
    hass: HomeAssistant,
    mock_google_pollen_api,
    mock_config_entry_data,
    mock_subentry_data,
) -> None:
    """Test coordinator can be refreshed multiple times."""
    from tests.conftest import create_mock_entry_with_subentry

    config_entry, subentry_id = create_mock_entry_with_subentry(
        hass, mock_config_entry_data, mock_subentry_data
    )

    coordinator = GooglePollenUpdateCoordinator(
        hass, config_entry, subentry_id, mock_google_pollen_api
    )

    # First refresh
    await coordinator.async_refresh()
    assert mock_google_pollen_api.async_get_current_conditions.call_count == 1

    # Manual second refresh (not testing time-based triggers)
    await coordinator.async_refresh()
    assert mock_google_pollen_api.async_get_current_conditions.call_count == 2


async def test_coordinator_auth_failure(
    hass: HomeAssistant,
    mock_google_pollen_api,
    mock_config_entry_data,
    mock_subentry_data,
) -> None:
    """An invalid key is propagated as an authentication failure."""
    from tests.conftest import create_mock_entry_with_subentry

    entry, subentry_id = create_mock_entry_with_subentry(
        hass, mock_config_entry_data, mock_subentry_data
    )
    mock_google_pollen_api.async_get_current_conditions.side_effect = (
        GooglePollenAuthError("Invalid key")
    )
    coordinator = GooglePollenUpdateCoordinator(
        hass, entry, subentry_id, mock_google_pollen_api
    )
    with pytest.raises(ConfigEntryAuthFailed):
        await coordinator._async_update_data()
