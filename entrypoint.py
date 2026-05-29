import json
import traceback

from shared.AWS.init_session_and_clients import *
from shared.AWS.lambda_authentication import check_aws_secret
from shared.Logger.logger import get_logger
from tools.treatment import process_query

logger = get_logger(__name__)
logger.info("Logger initialized successfully.")
aws_session = get_session(logger)
secret_manager_client = get_secret_manager_client(aws_session)

def send_response(status_code, body):
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json'
        },
        'body': json.dumps(body, indent=2, ensure_ascii=False)
    }


def lambda_handler(event, context):

    logger.info("Event: %s", json.dumps(event))
    if context and hasattr(context, '__dict__'):
        logger.info("Context: %s", vars(context))
    else:
        logger.info("Context is None or does not have a __dict__ attribute")

    headers = event.get('headers', {}) # La lambda reçoit le dictionnaire comme un dict, ils sont donc parsés avant ce code
    logger.info("headers: %s", json.dumps(headers))

    headers = {k.lower(): v for k, v in headers.items()}
    if 'api-key' not in headers:
        logger.error("No api-key")
        return send_response(400, {'message': 'api key missing'})

    api_key = headers['api-key']
    check_secret = check_aws_secret(api_key, secret_manager_client, logger)
    if not check_secret:
        logger.error("Bad api-key")
        return send_response(401, {'message': 'Bad api-key'})

    body = json.loads(event.get('body')) # La lambda reçoit le body en dans un string, il faut le load pour avoir un dict
    logger.info("body: %s", json.dumps(body))

    try:
        event_collection_id = body['collection_id']
        event_chat_history = body['chat_history']
        open_search_client = get_open_search_client(body["opensearch_index_name"], logger)
        event_current_filters = []
        if "current_filters" in body and body["current_filters"]:
            event_current_filters = json.loads(body["current_filters"])

        result = process_query(logger, open_search_client, event_collection_id, event_chat_history,
                               event_current_filters)

        return send_response(200, result)

    except Exception as e:
        print(f"ERROR while indexing block in Opensearch : {e}")
        print(f"ERROR args : {e.args}")
        print(f"ERROR stack trace : {traceback.format_exc()}")

        return send_response(500, {'response': 'Il y a eu une erreur lors de la génération de votre réponse.'
                                               'Veuillez réitérer votre question ultérieurement.'})
