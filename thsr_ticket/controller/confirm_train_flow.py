import json
from typing import List, Tuple
import re

from requests.models import Response

from thsr_ticket.remote.http_request import HTTPRequest
from thsr_ticket.view_model.avail_trains import AvailTrains
from thsr_ticket.configs.web.param_schema import Train, ConfirmTrainModel


# class ConfirmTrainFlow:
#     def __init__(self, client: HTTPRequest, book_resp: Response, book_model):
#         self.client = client
#         self.book_resp = book_resp
#         self.book_model = book_model
#
#     def run(self) -> Tuple[Response, ConfirmTrainModel]:
#         trains = AvailTrains().parse(self.book_resp.content)
#         if not trains:
#             raise ValueError('No available trains!')
#
#         selected_train = self.select_train_by_time(trains, self.book_model.outbound_time)
#         confirm_model = ConfirmTrainModel(selected_train=selected_train)
#         json_params = confirm_model.json(by_alias=True)
#         dict_params = json.loads(json_params)
#         resp = self.client.submit_train(dict_params)
#         return resp, confirm_model
#
#     def select_train_by_time(self, trains: List[Train], outbound_time: str) -> Train:
#         # 檢查時間格式，若不符則改用人工選擇
#         if not re.match(r'^\d{2}:\d{2}$', outbound_time):
#             print(f'出發時間格式錯誤：{outbound_time}，請手動選擇車次')
#             return self.select_available_trains(trains)
#         def time_to_minutes(t):
#             h, m = map(int, t.split(':'))
#             return h * 60 + m
#         target = time_to_minutes(outbound_time)
#         trains_sorted = sorted(trains, key=lambda t: abs(time_to_minutes(t.depart) - target))
#         return trains_sorted[0].form_value

class ConfirmTrainFlow:
    def __init__(self, client: HTTPRequest, confirm_model: ConfirmTrainModel):
        self.client = client
        self.confirm_model = confirm_model

    def run(self) -> Tuple[Response, ConfirmTrainModel]:
        # trains = AvailTrains().parse(self.book_resp.content)
        # if not trains:
        #     raise ValueError('No available trains!')

        # confirm_model = ConfirmTrainModel(
        #     selected_train=self.select_available_trains(trains),
        # )
        json_params = self.confirm_model.json(by_alias=True)
        dict_params = json.loads(json_params)
        resp = self.client.submit_train(dict_params)
        return resp, self.confirm_model

    def select_available_trains(self, trains: List[Train], default_value: int = 1) -> Train:
        for idx, train in enumerate(trains, 1):
            print(
                f'{idx}. {train.id:>4} {train.depart:>3}~{train.arrive} {train.travel_time:>3} '
                f'{train.discount_str}'
            )
        selection = int(input(f'輸入選擇（預設：{default_value}）：') or default_value)
        return trains[selection-1].form_value
