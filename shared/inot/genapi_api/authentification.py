import dateparser
from datetime import timedelta, date

def save_access_token(auth_data, tenantId, access_token, expires_in):
    days = expires_in / (60 * 60 * 24)
    EndDate = date.today() + timedelta(days=days)
    auth_data[tenantId] = {
        "access_token": access_token,
        "expires_in": str(EndDate)
    }
    return auth_data

def ckeck_if_token_expired(auth_data, tenantId):
    access_token = None
    date_today = str(date.today())
    if(tenantId in auth_data):
        expires_in = auth_data[tenantId]['expires_in']
        response = dateparser.parse(date_today) > dateparser.parse(expires_in)
        if(not response):
            access_token = auth_data[tenantId]["access_token"]

    return access_token