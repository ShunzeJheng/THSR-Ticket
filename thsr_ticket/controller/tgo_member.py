"""Build TGo accrual fields from the passenger form (no password login)."""
import re
from typing import Dict

from bs4 import BeautifulSoup
from bs4.element import Tag


MEMBER_GROUP = 'TicketMemberSystemInputPanel:TakerMemberSystemDataView:memberSystemRadioGroup'


def normalize_member_account(account: str) -> str:
    """Accept account identifiers without guessing their server-side validity."""
    account = account.strip().upper()
    if not re.fullmatch(r'[A-Z0-9]{1,32}', account):
        raise ValueError('TGo 帳號請輸入身分證字號、會員卡號或已認證手機號碼（英數字）。')
    return account


def _member_input(page: BeautifulSoup, element_id: str, input_type: str) -> Tag:
    element = page.find('input', id=element_id)
    if (
        element is None
        or element.attrs.get('type', '').lower() != input_type
        or not element.attrs.get('name', '').startswith('TicketMemberSystemInputPanel:')
    ):
        raise ValueError('無法辨識官網 TGo 會員欄位，已停止送出訂位資料。')
    return element


def build_member_params(page: BeautifulSoup, account: str) -> Dict[str, str]:
    """Read field names and radio values from HTML instead of hardcoding radio IDs.

    Some fields are initially disabled by the non-member selection. Selecting
    TGo in the website enables these controls; include them in the HTTP payload.
    The caller must obtain the user's consent before submitting these fields.
    """
    account = normalize_member_account(account)
    enable = _member_input(page, 'memberSystemCheckBox', 'checkbox')
    radio = _member_input(page, 'memberSystemRadio1', 'radio')
    number = _member_input(page, 'msNumber', 'text')
    consent = _member_input(page, 'memberShipCheckBox', 'checkbox')
    if radio.attrs['name'] != MEMBER_GROUP or not radio.attrs.get('value'):
        raise ValueError('無法辨識官網 TGo 會員選項，已停止送出訂位資料。')
    return {
        enable.attrs['name']: enable.attrs.get('value', 'on'),
        MEMBER_GROUP: radio.attrs['value'],
        number.attrs['name']: account,
        consent.attrs['name']: consent.attrs.get('value', 'on'),
    }


def prompt_member_params(page: BeautifulSoup) -> Dict[str, str]:
    """Ask for opt-in and consent before returning the membership payload."""
    while True:
        account = input('輸入 TGo 會員帳號（身分證／會員卡號／已認證手機；Enter 不累點）：\n').strip()
        if not account:
            return {}
        try:
            account = normalize_member_account(account)
        except ValueError as error:
            print(error)
            continue
        break

    params = build_member_params(page, account)
    label = page.find('label', attrs={'for': 'memberShipCheckBox'})
    if label is not None:
        print(label.get_text(' ', strip=True))
    consent = input('是否同意官網 TGo 會員累點之資料使用條款？[y/N]：').strip().lower()
    if consent not in ('y', 'yes'):
        raise ValueError('未同意 TGo 會員累點條款，已停止送出訂位資料。')
    return params
