# Use this code snippet in your app.
# If you need more information about configurations or implementing the sample code, visit the AWS docs:
# https://aws.amazon.com/developers/getting-started/python/
import json
import logging
import os

from botocore.exceptions import ClientError  # Import de ClientError
from botocore.client import BaseClient


def check_aws_secret(request_secret: str, secret_manager_client: BaseClient, logger: logging.Logger) -> bool:
    """
    Check an Api Key to authenticate access.

    :param request_secret: api key needing to be verified
    :param secret_manager_client: secret manager client used to verify the key
    :param logger: upper scope logger to use in order to keep logging consistent
    :return: a boolean indicating whether the key is valid
    """

    secret_name = os.getenv('AWS_SECRETMANAGER_NAME')
    secret_key = os.getenv('AWS_SECRETMANAGER_KEY')

    # In this sample we only handle the specific exceptions for the 'GetSecretValue' API.
    # See https://docs.aws.amazon.com/secretsmanager/latest/apireference/API_GetSecretValue.html
    # We rethrow the exception by default

    try:
        get_secret_value_response = secret_manager_client.get_secret_value(
            SecretId=secret_name
        )

        if 'SecretString' in get_secret_value_response:
            secret_response = json.loads(get_secret_value_response['SecretString'])

            if secret_key in secret_response:
                if secret_response[secret_key] == request_secret:
                    logger.info(f'Secret key ok')
                    return True

            return False

    except ClientError as e:
        if e.response['Error']['Code'] == 'DecryptionFailureException':
            # Secrets Manager can't decrypt the protected secret text using the provided KMS key.
            # Deal with the exception here, and/or rethrow at your discretion.
            logger.error("SECRETMANAGER: error = %s", e)
            raise e
        elif e.response['Error']['Code'] == 'InternalServiceErrorException':
            # An error occurred on the server side.
            # Deal with the exception here, and/or rethrow at your discretion.
            logger.error("SECRETMANAGER: error = %s", e)
            raise e
        elif e.response['Error']['Code'] == 'InvalidParameterException':
            # You provided an invalid value for a parameter.
            # Deal with the exception here, and/or rethrow at your discretion.
            logger.error("SECRETMANAGER: error = %s", e)
            raise e
        elif e.response['Error']['Code'] == 'InvalidRequestException':
            # You provided a parameter value that is not valid for the current state of the resource.
            # Deal with the exception here, and/or rethrow at your discretion.
            logger.error("SECRETMANAGER: error = %s", e)
            raise e
        elif e.response['Error']['Code'] == 'ResourceNotFoundException':
            # We can't find the resource that you asked for.
            # Deal with the exception here, and/or rethrow at your discretion.
            logger.error("SECRETMANAGER: error = %s", e)
            raise e
