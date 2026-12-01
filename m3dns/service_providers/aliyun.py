"""Aliyun DNS API implementation."""

import logging
from typing import Tuple, Union, TextIO

from alibabacloud_alidns20150109 import models as alidns_models
from alibabacloud_alidns20150109.client import Client as AlidnsClient
from alibabacloud_tea_openapi import utils_models

from .base import BaseDdnsService
from ..utils.utils import get_record_type


def load_access_token(path: Union[str, TextIO]) -> Tuple[str, str]:
    """Load Aliyun access credentials from a CSV token file.

    Only the second row is read; columns 3 and 4 are used as
    AccessKeyId and AccessKeySecret respectively.
    """
    if isinstance(path, str):
        with open(path, 'r') as f:
            second_line = f.readlines()[1].strip()
    else:
        second_line = path.readlines()[1].strip()
    key_id, secret = second_line.split(',')[2:]
    return key_id, secret


class Aliyun(BaseDdnsService):
    """Aliyun DNS provider for syncing A/AAAA records."""

    def __init__(
            self,
            domain: str,
            token_file: Union[str, TextIO],
    ):
        super().__init__(domain, token_file)
        self.access_key_id, self.access_secret = load_access_token(self._token_file)
        config = utils_models.Config(
            access_key_id=self.access_key_id,
            access_key_secret=self.access_secret,
            region_id='cn-hangzhou',
            endpoint='alidns.aliyuncs.com',
        )
        self._client = AlidnsClient(config)

    def get_existed_records(self, subname: str, ver4: bool = True):
        request = alidns_models.DescribeSubDomainRecordsRequest(
            domain_name=self._domain,
            sub_domain=subname + '.' + self._domain,
            type=get_record_type(ver4),
        )
        response = self._client.describe_sub_domain_records(request)
        return response.body.to_map()

    def _update(self, record_id, rr, ip, ver4: bool = True):
        request = alidns_models.UpdateDomainRecordRequest(
            record_id=record_id,
            rr=rr,
            type=get_record_type(ver4),
            value=ip,
        )
        self._client.update_domain_record(request)

    def _add(self, rr, ip, ver4: bool = True):
        request = alidns_models.AddDomainRecordRequest(
            domain_name=self._domain,
            rr=rr,
            type=get_record_type(ver4),
            value=ip,
        )
        self._client.add_domain_record(request)

    def _delete(self, rr, ver4: bool = True):
        request = alidns_models.DeleteSubDomainRecordsRequest(
            domain_name=self._domain,
            rr=rr,
            type=get_record_type(ver4),
        )
        self._client.delete_sub_domain_records(request)

    def update_name_records(self, rr: str, ip: str, ver4: bool = True):
        """Sync Aliyun DNS records for the given rr and IP."""
        logging.info(
            'Updating the domain resolution record, DOMAIN:%s.%s, new ip:(%s), type: %s',
            rr, self._domain, ip, get_record_type(ver4),
        )
        domain_list = self.get_existed_records(rr, ver4)
        if domain_list['TotalCount'] == 0:
            logging.info(f'No existed records of {rr}.{self._domain}, adding a new record.')
            self._add(rr, ip, ver4)
            logging.info('Operation succeeded.')
        elif domain_list['TotalCount'] == 1:
            logging.info(f'Detected one existed record of {rr}.{self._domain}')
            if domain_list['DomainRecords']['Record'][0]['Value'].strip() != ip.strip():
                logging.info(
                    f'Old value: {domain_list["DomainRecords"]["Record"][0]["Value"].strip()}, '
                    f'new value: {ip.strip()}, updating the record.'
                )
                self._update(domain_list['DomainRecords']['Record'][0]['RecordId'], rr, ip, ver4)
                logging.info('Operation succeeded.')
            else:
                logging.info(
                    f'Old value({domain_list["DomainRecords"]["Record"][0]["Value"].strip()}) '
                    f'is equal to the new ip, keep the record.'
                )
        elif domain_list['TotalCount'] > 1:
            logging.info(f'Detected more records of {rr}.{self._domain}, deleting the old records.')
            self._delete(rr, ver4)
            logging.info(f'Old records deleted, adding a new record.')
            self._add(rr, ip, ver4)
            logging.info('Operation succeeded.')
