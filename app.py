import json
import sys
import pydevd_pycharm
import tornado.ioloop

from tornado.web import RequestHandler

from shared.AWS.init_session_and_clients import *
from shared.AWS.lambda_authentication import check_aws_secret
from shared.Logger.logger import get_logger
from tools.treatment import process_query

"""----------------This line is use to debbug check README for more details--------------------------"""
sys.path.append("./debug/pydevd-pycharm.egg")
pydevd_pycharm.settrace('host.docker.internal', port=5681, stdoutToServer=True, stderrToServer=True)
"""--------------------------------------------------------------------------------------------------"""

logger = get_logger(__name__)
logger.info("Logger initialized successfully")
aws_session = get_session(logger)
secret_manager_client = get_secret_manager_client(aws_session)


class DevEntrypoint(RequestHandler):
    def post(self):
        self.set_header('Content-type', 'application/json')

        event = {"body": self.request.body, "headers": self.request.headers}

        body = event.get('body')
        headers = event.get('headers', {})

        # Convertir les clés d'en-tête en minuscules pour éviter les problèmes de casse
        headers = {k.lower(): v for k, v in headers.items()}

        if 'api-key' not in headers:
            self.prepare_response(400, {'message': 'API key missing'})
            return

        api_key = headers['api-key']
        check_secret = check_aws_secret(api_key, secret_manager_client, logger)
        if not check_secret:
            self.prepare_response(401, {'message': 'Bad API key'})
            return

        request_body = json.loads(body)
        opensearch_client = get_open_search_client(request_body["opensearch_index_name"], logger)
        request_collection_id = request_body["collection_id"]
        request_chat_history = request_body["chat_history"]
        request_current_filters = []
        if "current_filters" in request_body and request_body["current_filters"]:
            request_current_filters = json.loads(request_body["current_filters"])

        result = process_query(logger, opensearch_client, request_collection_id, request_chat_history,
                               request_current_filters)
        self.prepare_response(200, result)
        return

    def prepare_response(self, status_code, body):
        self.set_status(status_code)
        self.write(json.dumps(body, indent=2))


if __name__ == "__main__":
    app = tornado.web.Application([
        (r"/", DevEntrypoint),
    ], )
    app.listen(os.getenv('PORT_EXPOSED', 6586))

    tornado.ioloop.IOLoop.current().start()
