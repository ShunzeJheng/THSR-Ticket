from typing import Mapping, Any, Tuple

import requests
from requests.adapters import HTTPAdapter
from requests.models import Response
from bs4 import BeautifulSoup

from thsr_ticket.configs.web.http_config import HTTPConfig
from thsr_ticket.configs.web.parse_html_element import BOOKING_PAGE


class HTTPRequest:
    def __init__(self, max_retries: int = 0, timeout: Tuple[float, float] = (10, 20)) -> None:
        self.sess = requests.Session()
        self.sess.mount("https://", HTTPAdapter(max_retries=max_retries))
        self.timeout = timeout

        self.common_head_html: dict = {
            "Host": HTTPConfig.HTTPHeader.BOOKING_PAGE_HOST,
            "User-Agent": HTTPConfig.HTTPHeader.USER_AGENT,
            "Accept": HTTPConfig.HTTPHeader.ACCEPT_HTML,
            "Accept-Language": HTTPConfig.HTTPHeader.ACCEPT_LANGUAGE,
            "Accept-Encoding": HTTPConfig.HTTPHeader.ACCEPT_ENCODING
        }

    def request_booking_page(self) -> Response:
        return self._request('GET', HTTPConfig.BOOKING_PAGE_URL, allow_redirects=True)

    def request_security_code_img(self, book_page: bytes) -> Response:
        img_url = parse_security_img_url(book_page)
        return self._request('GET', img_url)

    def submit_booking_form(self, params: Mapping[str, Any]) -> Response:
        url = HTTPConfig.SUBMIT_FORM_URL.format(self.sess.cookies["JSESSIONID"])
        return self._request('POST', url, params=params, allow_redirects=True)

    def submit_train(self, params: Mapping[str, Any]) -> Response:
        return self._request(
            'POST',
            HTTPConfig.CONFIRM_TRAIN_URL,
            params=params,
            allow_redirects=True
        )

    def submit_ticket(self, params: Mapping[str, Any]) -> Response:
        return self._request(
            'POST',
            HTTPConfig.CONFIRM_TICKET_URL,
            params=params,
            allow_redirects=True
        )

    def _request(self, method: str, url: str, **kwargs: Any) -> Response:
        response = self.sess.request(
            method, url, headers=self.common_head_html, timeout=self.timeout, **kwargs
        )
        response.raise_for_status()
        return response


def parse_security_img_url(html: bytes) -> str:
    page = BeautifulSoup(html, features="html.parser")
    element = page.find(**BOOKING_PAGE["security_code_img"])
    if element is None or not element.attrs.get('src'):
        raise ValueError('訂票頁未包含預期的驗證碼圖片，可能是網站改版或回傳了攔截頁。')
    return HTTPConfig.BASE_URL + element["src"]
