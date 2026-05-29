import json
import logging
import os

from boto3 import Session


class LambdaClient:
    """
    Check an Api Key to authenticate access.

    :param aws_session: AWS Session object used to authenticate further lambda invocations
    :param logger: upper scope logger to use in order to keep logging consistent
    """

    def __init__(self, aws_session: Session, logger: logging.Logger) -> None:
        # Initialise le client S3 avec le nom du bucket et les creds
        self.lambda_client = aws_session.client("lambda", region_name=os.getenv('AMAZON_REGION'))
        self.logger = logger

    def invoke_lambda_fire_forget(self, lambda_function_name: str, event_payload: dict,
                                  invocation_type: str = "Event") -> None:
        """
        Invoke given lambda name with payload, in a fire and forget mode as default
        TODO: rename the function to not have 'fire_and_forget' in the name, as it is parameterized

        :param lambda_function_name: AWS Session object used to authenticate further lambda invocations
        :param event_payload: upper scope logger to use in order to keep logging consistent
        :param invocation_type: Can be within 'Event'|'RequestResponse'|'DryRun'. 'Event' is fire and forget,
               'RequestResponse' is classical invoke and await response, I don't know what 'DryRun' does yet.
        """
        self.logger.info(f"Invoking {lambda_function_name} in {invocation_type}.")
        self.lambda_client.invoke(
            FunctionName=lambda_function_name,
            InvocationType=invocation_type,
            Payload=json.dumps(event_payload)
        )

