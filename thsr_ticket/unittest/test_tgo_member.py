"""Synthetic passenger forms: these tests do not contact THSR or book tickets."""
import pytest
from bs4 import BeautifulSoup

from thsr_ticket.controller.tgo_member import (
    MEMBER_GROUP,
    build_member_params,
    normalize_member_account,
    prompt_member_params,
)


@pytest.fixture
def passenger_page():
    prefix = 'TicketMemberSystemInputPanel:TakerMemberSystemDataView:'
    return BeautifulSoup(f'''
        <input type="radio" name="{MEMBER_GROUP}" value="guest" checked>
        <input id="memberSystemCheckBox" type="checkbox"
            name="{prefix}memberSystemCheckBox1" value="1">
        <input id="memberSystemRadio1" type="radio"
            name="{MEMBER_GROUP}" value="dynamic-tgo-value" disabled>
        <input id="msNumber" type="text"
            name="{MEMBER_GROUP}:memberShipNumber" disabled>
        <input id="memberShipCheckBox" type="checkbox"
            name="{MEMBER_GROUP}:memberSystemShipCheckBox" disabled>
        <label for="memberShipCheckBox">會員資料使用條款</label>
    ''', 'html.parser')


@pytest.mark.parametrize('account, expected', [
    (' a123456789 ', 'A123456789'),
    ('1234567890123456', '1234567890123456'),
    ('0912345678', '0912345678'),
])
def test_normalize_supported_account_identifiers(account, expected):
    assert normalize_member_account(account) == expected


@pytest.mark.parametrize('account', ['', ' ', 'Ａ123456789', 'abc&agree=on', 'a-b', 'A' * 33])
def test_reject_invalid_account_characters(account):
    with pytest.raises(ValueError):
        normalize_member_account(account)


def test_payload_selects_tgo_and_includes_account_and_consent(passenger_page):
    params = build_member_params(passenger_page, ' a123456789 ')
    prefix = 'TicketMemberSystemInputPanel:TakerMemberSystemDataView:'
    assert params == {
        prefix + 'memberSystemCheckBox1': '1',
        MEMBER_GROUP: 'dynamic-tgo-value',
        MEMBER_GROUP + ':memberShipNumber': 'A123456789',
        MEMBER_GROUP + ':memberSystemShipCheckBox': 'on',
    }
    # Building a payload does not change the source form or submit a request.
    assert passenger_page.find('input', value='guest').has_attr('checked')


@pytest.mark.parametrize('element_id', [
    'memberSystemCheckBox', 'memberSystemRadio1', 'msNumber', 'memberShipCheckBox',
])
def test_missing_member_controls_stop_instead_of_falling_back(passenger_page, element_id):
    passenger_page.find('input', id=element_id).decompose()
    with pytest.raises(ValueError, match='停止送出'):
        build_member_params(passenger_page, 'A123456789')


def test_radio_value_is_read_from_response(passenger_page):
    passenger_page.find('input', id='memberSystemRadio1')['value'] = 'radio987'
    assert build_member_params(passenger_page, 'A123456789')[MEMBER_GROUP] == 'radio987'


@pytest.mark.parametrize('attribute, value', [
    ('name', 'enterprise-members'), ('value', ''), ('type', 'checkbox'),
])
def test_unrecognized_member_radio_is_rejected(passenger_page, attribute, value):
    passenger_page.find('input', id='memberSystemRadio1')[attribute] = value
    with pytest.raises(ValueError, match='停止送出'):
        build_member_params(passenger_page, 'A123456789')


def test_unrelated_input_cannot_receive_member_account(passenger_page):
    passenger_page.find('input', id='msNumber')['name'] = 'dummyId'
    with pytest.raises(ValueError, match='停止送出'):
        build_member_params(passenger_page, 'A123456789')


def test_blank_account_preserves_guest_flow(monkeypatch):
    monkeypatch.setattr('builtins.input', lambda _: '')
    # Guest flow does not require the membership controls to be present.
    assert prompt_member_params(BeautifulSoup('', 'html.parser')) == {}


def test_prompt_retries_invalid_account_and_displays_terms(passenger_page, monkeypatch, capsys):
    answers = iter(['bad&account', ' a123456789 ', 'YES'])
    monkeypatch.setattr('builtins.input', lambda _: next(answers))
    params = prompt_member_params(passenger_page)
    assert params[MEMBER_GROUP + ':memberShipNumber'] == 'A123456789'
    assert '會員資料使用條款' in capsys.readouterr().out


@pytest.mark.parametrize('answer', ['', 'n', 'no', 'unexpected'])
def test_no_membership_submission_without_explicit_consent(passenger_page, monkeypatch, answer):
    answers = iter(['A123456789', answer])
    monkeypatch.setattr('builtins.input', lambda _: next(answers))
    with pytest.raises(ValueError, match='未同意'):
        prompt_member_params(passenger_page)
