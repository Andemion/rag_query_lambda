import logging
import os
import boto3

from boto3 import Session
from botocore.client import BaseClient

from shared.AWS.s3 import S3Client
from shared.AWS.service_kinesis import KinesisClient
from shared.AWS.service_lambda import LambdaClient
from shared.AWS.service_opensearch import OpensearchClient
from shared.AWS.service_opensearch_v2 import OpensearchClientV2
from shared.AWS.textract import TextractClient
from shared.AWS.service_sqs import SQSClient
from shared.AWS.service_ecs import ECSClient
from shared.AWS.service_sns import SNSClient
from shared.AWS.service_dynamo_db import DynamoDB
from shared.AWS.service_step_function import StepFunctionsClient


def get_session(logger: logging.Logger) -> Session:
    # Create a Session to authenticate calls
    if os.getenv("LOCAL_ENVIRONMENT"):
        # We use an Api-Key when code in run in development environment
        logger.info("Using local environment")
        return boto3.session.Session(
            aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID'),
            aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY'),
            region_name=os.getenv('AMAZON_REGION')
        )
    else:
        logger.info("Using default environment")
        # Otherwise, it is the lambda execution role that will carry permissions
        return boto3.session.Session()

def get_secret_manager_client(session: Session) -> BaseClient:
    return session.client(service_name='secretsmanager', region_name=os.getenv('AMAZON_REGION'))


def get_kinesis_client(session: Session, logger: logging.Logger) -> KinesisClient:
    return KinesisClient(session, logger)

def get_sqs_client(session: Session, logger: logging.Logger) -> SQSClient:
    return SQSClient(session, logger)

def get_textract_client(session: Session, logger: logging.Logger) -> TextractClient:
    return TextractClient(session, logger)


def get_s3_client(session: Session, logger: logging.Logger) -> S3Client:
    return S3Client(session, logger)


def get_lambda_client(session: Session, logger: logging.Logger) -> LambdaClient:
    return LambdaClient(session, logger)


def get_open_search_client(es_index: str, logger: logging.Logger) -> OpensearchClient:
    return OpensearchClient(es_index, logger)

def get_ecs_client(session: Session, logger: logging.Logger) -> ECSClient:
    """
    Retourne une instance du client ECS pour interagir avec AWS ECS.

    :param session: Objet de session AWS.
    :param logger: Logger pour capturer les informations de journalisation.
    :return: Une instance de ECSClient.
    """
    return ECSClient(session, logger)

def get_sns_client(session: Session, logger: logging.Logger) -> SNSClient:
    """
    Retourne une instance du client SNS pour interagir avec AWS SNS.

    :param session: Objet de session AWS.
    :param logger: Logger pour capturer les informations de journalisation.
    :return: Une instance de SNSClient.
    """
    return SNSClient(session, logger)

def get_open_search_client_v2(es_index: str, logger: logging.Logger) -> OpensearchClientV2:
    return OpensearchClientV2(es_index, logger)


def get_dynamo_db_client(session: Session, logger: logging.Logger) -> DynamoDB:
    return DynamoDB(session, logger)

def get_step_functions_client(session: Session, logger: logging.Logger) -> StepFunctionsClient:
    return StepFunctionsClient(session, logger)