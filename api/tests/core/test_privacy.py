"""GET /privacy: which outside services the privacy notice names right now. Each flag follows the switch the sending
code itself checks (COM-280 I1-I3): Anthropic while noora.ai or one of the automatic check's switches (forum, shared
notes, library uploads: each its own line) is on for anyone and the hub has a key; AI apps while "Connect an AI app"
is on, or while an active admin can connect one anyway."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.orm import Session

from app.models import User, UserStatus
from tests.core.conftest import SetOption
from tests.core.helpers import API

NONE = {"nooraAnswers": False, "forumCheck": False, "notesCheck": False, "libraryCheck": False, "aiApps": False}


@pytest.fixture
def everything_off(set_feature: Callable[..., None]) -> None:
    for f in ("noora", "noora.ai", "forum", "forum.auto-check", "notes.auto-check", "library.auto-check", "mcp"):
        set_feature(f, "off")


@pytest.mark.usefixtures("everything_off")
def test_a_guest_reads_which_services_handle_data(client: TestClient) -> None:
    r = client.get(f"{API}/privacy")
    assert (r.status_code, r.json()) == (200, NONE)


@pytest.mark.usefixtures("everything_off")
def test_anthropic_counts_only_with_its_switches_and_a_key(
    client: TestClient, set_feature: Callable[..., None], set_option: SetOption
) -> None:
    set_feature("noora", "everyone")
    set_feature("noora.ai", "roles", ["admin"])  # on for some roles is on: those people's questions go to Anthropic
    set_feature("forum", "everyone")
    set_feature("forum.auto-check", "everyone")
    assert client.get(f"{API}/privacy").json() == NONE  # no key: nothing is sent
    set_option("anthropic_api_key", SecretStr("sk-test"))
    assert client.get(f"{API}/privacy").json() == {**NONE, "nooraAnswers": True, "forumCheck": True}
    set_feature("noora.ai", "off")
    set_feature("forum.auto-check", "off")  # a queued check is dropped unsent once this is off
    assert client.get(f"{API}/privacy").json() == NONE


@pytest.mark.usefixtures("everything_off")
def test_parent_switches_off_still_count_because_sending_ignores_them(
    client: TestClient, set_feature: Callable[..., None], set_option: SetOption
) -> None:
    """POST /noora/ask checks only noora.ai, and the forum checker only forum.auto-check (it keeps working through a
    queue after the forum is switched off). So the notice follows those two switches, not their parents (I1, I2)."""
    set_option("anthropic_api_key", SecretStr("sk-test"))
    set_feature("noora.ai", "everyone")
    set_feature("forum.auto-check", "everyone")
    assert client.get(f"{API}/privacy").json() == {**NONE, "nooraAnswers": True, "forumCheck": True}


@pytest.mark.usefixtures("everything_off")
def test_each_surface_the_check_reads_has_its_own_line(
    client: TestClient, set_feature: Callable[..., None], set_option: SetOption
) -> None:
    """Shared notes and library uploads go to Anthropic only while their own switch is on, whatever notes, sharing or
    the library are set to (the checker reads only notes.auto-check and library.auto-check)."""
    set_option("anthropic_api_key", SecretStr("sk-test"))
    set_feature("notes.auto-check", "roles", ["admin"])
    assert client.get(f"{API}/privacy").json() == {**NONE, "notesCheck": True}
    set_feature("library.auto-check", "everyone")
    assert client.get(f"{API}/privacy").json() == {**NONE, "notesCheck": True, "libraryCheck": True}
    set_feature("notes.auto-check", "off")
    set_feature("library.auto-check", "off")
    assert client.get(f"{API}/privacy").json() == NONE


@pytest.mark.usefixtures("everything_off")
def test_ai_apps_count_while_their_switch_is_on(client: TestClient, set_feature: Callable[..., None]) -> None:
    set_feature("mcp", "roles", ["admin"])
    assert client.get(f"{API}/privacy").json() == {**NONE, "aiApps": True}


@pytest.mark.usefixtures("everything_off")
def test_ai_apps_count_while_an_active_admin_can_connect_one(client: TestClient, admin: User, db: Session) -> None:
    """Active admins keep "Connect an AI app" while it is off (ADMINS_FOLLOW_SWITCH leaves mcp out), so the notice
    names AI apps while one exists (I3). A suspended admin can't connect anything."""
    assert client.get(f"{API}/privacy").json() == {**NONE, "aiApps": True}
    admin.status = UserStatus.suspended
    db.flush()
    assert client.get(f"{API}/privacy").json() == NONE
