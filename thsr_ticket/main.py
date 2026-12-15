import sys
sys.path.append("./")

from requests.exceptions import ConnectionError, HTTPError, RequestException, Timeout
from thsr_ticket.controller.booking_flow import BookingFlow


def main():
    try:
        flow = BookingFlow()
        flow.run()
    except Timeout:
        print('連線高鐵網站逾時。請先用瀏覽器確認訂票頁能否開啟，再重試。', file=sys.stderr)
        sys.exit(1)
    except HTTPError as error:
        status = error.response.status_code if error.response is not None else '未知'
        print(f'高鐵網站回傳 HTTP {status}，請用瀏覽器確認網站狀態。', file=sys.stderr)
        sys.exit(1)
    except ConnectionError:
        print('無法連線高鐵網站，請檢查網路、DNS 或代理伺服器設定。', file=sys.stderr)
        sys.exit(1)
    except RequestException:
        print('高鐵網站請求失敗，請用瀏覽器確認網站狀態。', file=sys.stderr)
        sys.exit(1)
    except ValueError as error:
        print(f'訂票已停止：{error}', file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print('\n已中止訂票。', file=sys.stderr)
        sys.exit(130)


if __name__ == "__main__":
    main()
