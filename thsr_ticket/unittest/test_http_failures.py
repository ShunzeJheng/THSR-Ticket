"""Offline coverage for bounded requests and startup error reporting."""
from unittest.mock import Mock

import pytest
from requests import Response
from requests.exceptions import ConnectionError, HTTPError, Timeout

from thsr_ticket.remote.http_request import HTTPRequest, parse_security_img_url
from thsr_ticket import main as entry


@pytest.mark.parametrize('method, args', [
    ('request_booking_page', ()),
    ('request_security_code_img', (b'<img id="BookingS1Form_homeCaptcha_passCode" src="/captcha">',)),
    ('submit_booking_form', ({'test': 'value'},)),
    ('submit_train', ({'test': 'value'},)),
    ('submit_ticket', ({'test': 'value'},)),
])
def test_all_booking_requests_have_timeouts_and_check_status(method, args):
    client = HTTPRequest(timeout=(2, 4))
    client.sess.cookies.set('JSESSIONID', 'offline-test')
    response = Mock()
    client.sess.request = Mock(return_value=response)
    assert getattr(client, method)(*args) is response
    assert client.sess.request.call_args.kwargs['timeout'] == (2, 4)
    response.raise_for_status.assert_called_once_with()


def test_default_adapter_does_not_silently_retry():
    assert HTTPRequest().sess.get_adapter('https://irs.thsrc.com.tw').max_retries.total == 0


@pytest.mark.parametrize('status', [403, 429, 503])
def test_http_failures_are_not_parsed_as_booking_pages(status):
    client = HTTPRequest()
    response = Response()
    response.status_code = status
    client.sess.request = Mock(return_value=response)
    with pytest.raises(HTTPError):
        client.request_booking_page()


@pytest.mark.parametrize('html', [b'<html>Access denied</html>', b'<img id="BookingS1Form_homeCaptcha_passCode">'])
def test_unexpected_html_has_actionable_error(html):
    with pytest.raises(ValueError, match='驗證碼圖片'):
        parse_security_img_url(html)


@pytest.mark.parametrize('error, message', [
    (Timeout('sensitive URL'), '逾時'),
    (ConnectionError('sensitive URL'), 'DNS'),
    (ValueError('缺少驗證碼'), '缺少驗證碼'),
])
def test_cli_reports_errors_without_traceback_or_request_url(monkeypatch, capsys, error, message):
    flow = Mock()
    flow.run.side_effect = error
    monkeypatch.setattr(entry, 'BookingFlow', Mock(return_value=flow))
    with pytest.raises(SystemExit) as result:
        entry.main()
    assert result.value.code == 1
    output = capsys.readouterr().err
    assert message in output
    assert 'sensitive URL' not in output
    assert 'Traceback' not in output
