import logging
import os

from requests.auth import HTTPBasicAuth
import requests
import json

#auth_data_path = os.path.join(os.path.dirname(__file__), '/tmp/genapi_api/auth_data.json')
logger = logging.getLogger(__name__)
PASSWORD = os.getenv("GENAPI_PASSWORD")
USERNAME = os.getenv("GENAPI_USERNAME")
AUTH_HOST = os.getenv("AUTH_HOST")
SCOPE = os.getenv("SCOPE")
REQUESTS_HOST = os.getenv("REQUESTS_HOST")
XAPIKEY = os.getenv("X-API-KEY")


class Auth:
    _token = None

    def __init__(self):
        Auth._token = None

    @staticmethod
    def get_token(auth_host, username, password, scope, tenantId):
        logger.info("Attempting to get token for user '%s', with specified scope and tenant ID.", username)
        headers_h = {'Content-Type': 'application/x-www-form-urlencoded'}

        if tenantId is not None:
            headers_h.update({
                'tenantId': str(tenantId),
                'x-api-key': XAPIKEY
            })

        try:
            logger.debug("Sending POST request to '%s/Authorization/OAuth/Token'.", auth_host)
            resp = requests.post(
                auth_host + "/Authorization/OAuth/Token",
                auth=HTTPBasicAuth(username, password),
                data={'grant_type': 'client_credentials', 'scope': scope},
                headers=headers_h
            )
            resp.raise_for_status()  # Raise HTTPError for bad responses
            logger.info("Token request successful.")
            logger.debug("Token response: %s", json.dumps(resp.json(), indent=2))

            Auth._token = resp.json().get('access_token')
            expires_in = resp.json().get('expires_in')

            if Auth._token:
                logger.info("Access token obtained and valid for %s seconds.", expires_in)
            else:
                logger.warning("Access token is missing in the response.")

            return Auth._token, expires_in

        except requests.exceptions.RequestException as e:
            logger.error("Failed to retrieve token: %s", e)
            raise

    @staticmethod
    def token(tenantId):
        logger.info("Retrieving token for tenant ID '%s'.", tenantId)
        return Auth.check_token(os.getenv("AUTH_HOST"), USERNAME, PASSWORD, SCOPE, tenantId)

    @staticmethod
    def headers(tenantId):
        logger.debug("Generating headers for tenant ID '%s'.", tenantId)
        return {
            'Authorization': f'Bearer {Auth.token(tenantId)}',
            'tenantId': tenantId,
            'x-api-key': XAPIKEY,
        }

    @staticmethod
    def headersDocuments(tenantId):
        logger.debug("Generating document headers for tenant ID '%s'.", tenantId)
        return {
            'Authorization': f'Bearer {Auth.token(tenantId)}',
            'tenantId': tenantId,
            'x-api-key': XAPIKEY,
            'Content-Type': 'application/vnd.documentheaderdto.v2021.11.10+json'
        }

    @staticmethod
    def check_token(auth_host, username, password, scope, tenantId):
        logger.info("Validating token with auth host '%s' and username '%s'.", auth_host, username)
        try:
            logger.debug("Calling get_token to retrieve or refresh token.")
            access_token, expires_in = Auth.get_token(auth_host, username, password, scope, tenantId)
            logger.info("Token validated successfully. Expires in %s seconds.", expires_in)
            return access_token
        except Exception as e:
            logger.error("Error during token validation: %s", e)
            raise