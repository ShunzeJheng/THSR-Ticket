import io
import json
import re
import time
from PIL import Image, ImageOps, ImageFilter
from typing import Tuple
from datetime import date, timedelta

from bs4 import BeautifulSoup
from requests.models import Response

from thsr_ticket.model.db import Record
from thsr_ticket.remote.http_request import HTTPRequest
from thsr_ticket.configs.web.param_schema import BookingModel
from thsr_ticket.configs.web.parse_html_element import BOOKING_PAGE
from thsr_ticket.configs.web.enums import StationMapping, TicketType
from thsr_ticket.configs.common import (
    AVAILABLE_TIME_TABLE,
    DAYS_BEFORE_BOOKING_AVAILABLE,
    MAX_TICKET_NUM,
)
from thsr_ticket.view_model.avail_trains import AvailTrains
from thsr_ticket.configs.web.param_schema import Train, ConfirmTrainModel

class FirstPageFlow:
    def __init__(self, client: HTTPRequest, record: Record = None) -> None:
        self.client = client
        self.record = record

    def run(self) -> ConfirmTrainModel:
        # First page. Booking options
        print('正在連線高鐵訂票首頁...', flush=True)
        book_page = self.client.request_booking_page().content
        print('正在下載驗證碼圖片...', flush=True)
        img_resp = self.client.request_security_code_img(book_page).content
        page = BeautifulSoup(book_page, features='html.parser')

        book_model = BookingModel(
            start_station=self.select_station('啟程'),
            dest_station=self.select_station('到達', default_value=StationMapping.Zuouing.value),
            outbound_date=self.select_date('出發'),
            outbound_time=self.select_time('啟程'),
            adult_ticket_num=self.select_ticket_num(TicketType.ADULT),
            seat_prefer=_parse_seat_prefer_value(page),
            types_of_trip=_parse_types_of_trip_value(page),
            search_by=_parse_search_by(page),
            security_code=_input_security_code(img_resp),
        )
        max_attempts = 50
        attempt = 0
        outbound_time = book_model.outbound_time
        json_params = book_model.json(by_alias=True)
        dict_params = json.loads(json_params)
        # resp = self.client.submit_booking_form(dict_params)
        # trains = AvailTrains().parse(resp.content)
        # if not trains:
        #     raise ValueError('No available trains!')
        hhmm_outbound = convert_to_hhmm(outbound_time)
        target_hour = int(hhmm_outbound.split(':')[0])
        target_min = time_to_minutes(hhmm_outbound)
        while attempt < max_attempts:
            resp = self.client.submit_booking_form(dict_params)
            trains = AvailTrains().parse(resp.content)
            for idx, train in enumerate(trains, 1):
                print(
                    f'{idx}. {train.id:>4} {train.depart:>3}~{train.arrive} {train.travel_time:>3} '
                    f'{train.discount_str}'
                )
            filtered_trains = [train for train in trains if int(train.depart.split(':')[0]) == target_hour]
            if filtered_trains:
                selected_train = min(filtered_trains, key=lambda t: abs(time_to_minutes(t.depart) - target_min))
                idx = trains.index(selected_train) + 1
                print(f'已自動選擇符合時間的車次：{idx}. {selected_train.id} {selected_train.depart}~{selected_train.arrive}')
                confirm_model = ConfirmTrainModel(
                    selected_train=trains[idx-1].form_value,
                )
                return confirm_model
            attempt += 1
            print('尚未找到符合時間的車次，3分鐘後重試...')
            time.sleep(180)
        # return resp, book_model

    def select_station(self, travel_type: str, default_value: int = StationMapping.Taipei.value) -> int:
        if (
            self.record
            and (
                station := {
                    '啟程': self.record.start_station,
                    '到達': self.record.dest_station,
                }.get(travel_type)
            )
        ):
            return station

        print(f'選擇{travel_type}站：')
        for station in StationMapping:
            print(f'{station.value}. {station.name}')

        return int(
            input(f'輸入選擇(預設: {default_value})：')
            or default_value
        )

    def select_date(self, date_type: str) -> str:
        today = date.today()
        last_avail_date = today + timedelta(days=DAYS_BEFORE_BOOKING_AVAILABLE)
        print(f'選擇{date_type}日期（{today}~{last_avail_date}）（預設為今日）：')
        return input() or str(today)

    def select_time(self, time_type: str, default_value: int = 10) -> str:
        if self.record and (
            time_str := {
                '啟程': self.record.outbound_time,
                '回程': None,
            }.get(time_type)
        ):
            return time_str

        print('選擇出發時間：')
        for idx, t_str in enumerate(AVAILABLE_TIME_TABLE):
            t_int = int(t_str[:-1])
            if t_str[-1] == "A" and (t_int // 100) == 12:
                t_int = "{:04d}".format(t_int % 1200)  # type: ignore
            elif t_int != 1230 and t_str[-1] == "P":
                t_int += 1200
            t_str = str(t_int)
            print(f'{idx+1}. {t_str[:-2]}:{t_str[-2:]}')

        selected_opt = int(input(f'輸入選擇（預設：{default_value}）：') or default_value)
        return AVAILABLE_TIME_TABLE[selected_opt-1]

    def select_ticket_num(self, ticket_type: TicketType, default_ticket_num: int = 1) -> str:
        if self.record and (
            ticket_num_str := {
                TicketType.ADULT: self.record.adult_num,
                TicketType.CHILD: None,
                TicketType.DISABLED: None,
                TicketType.ELDER: None,
                TicketType.COLLEGE: None,
            }.get(ticket_type)
        ):
            return ticket_num_str

        ticket_type_name = {
            TicketType.ADULT: '成人',
            TicketType.CHILD: '孩童',
            TicketType.DISABLED: '愛心',
            TicketType.ELDER: '敬老',
            TicketType.COLLEGE: '大學生',
        }.get(ticket_type)

        print(f'選擇{ticket_type_name}票數（0~{MAX_TICKET_NUM}）（預設：{default_ticket_num}）')
        ticket_num = int(input() or default_ticket_num)
        return f'{ticket_num}{ticket_type.value}'


def convert_to_hhmm(time_str):
    match = re.match(r'^(\d{1,4})([APN])$', time_str)
    if not match:
        return time_str
    num, period = match.groups()
    num = num.zfill(4)
    hour = int(num[:-2])
    minute = int(num[-2:])
    if period == 'A':
        if hour == 12:
            hour = 0
    elif period == 'P':
        if hour != 12:
            hour += 12
    elif period == 'N':
        hour = 12
    return f'{hour:02d}:{minute:02d}'


def time_to_minutes(t):
    h, m = map(int, t.split(':'))
    return h * 60 + m


def _parse_seat_prefer_value(page: BeautifulSoup) -> str:
    options = page.find(**BOOKING_PAGE["seat_prefer_radio"])
    preferred_seat = options.find_next(selected='selected')
    return preferred_seat.attrs['value']


def _parse_types_of_trip_value(page: BeautifulSoup) -> int:
    options = page.find(**BOOKING_PAGE["types_of_trip"])
    tag = options.find_next(selected='selected')
    return int(tag.attrs['value'])


def _parse_search_by(page: BeautifulSoup) -> str:
    candidates = page.find_all('input', {'name': 'bookingMethod'})
    tag = next((cand for cand in candidates if 'checked' in cand.attrs))
    return tag.attrs['value']


def _input_security_code(img_resp: bytes) -> str:
    print('輸入驗證碼：')
    image = Image.open(io.BytesIO(img_resp))
    image.show()
    return input()
# def _input_security_code(img_resp: bytes) -> str:
#     image = Image.open(io.BytesIO(img_resp))
#     image.show()
#     image = ImageOps.grayscale(image)
#     image = image.filter(ImageFilter.MedianFilter())  # 去雜訊
#     image = image.point(lambda x: 0 if x < 160 else 255, '1')  # 調整閾值
#     image.show()
#     code = pytesseract.image_to_string(
#         image, config='--psm 7 --oem 3 -c tessedit_char_whitelist=0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ', lang='eng'
#     ).strip()
#     print(f'自動辨識驗證碼：{code}')
#     return code
