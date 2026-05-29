import os
import json
import requests


class OpenSearchException(Exception):
    """Base exception for OpenSearch-related errors."""
    pass


class OpenSearchConnectionError(OpenSearchException):
    """Exception for connection-related issues."""
    pass


class OpenSearchAuthenticationError(OpenSearchException):
    """Exception for authentication-related issues."""
    pass


class OpenSearchRequestError(OpenSearchException):
    """Exception for request/response-related errors."""
    pass


def generate_id_doc(item):
    return f'id:{item["id"]}_tenantId:{item["tenantId"]}'


class OpensearchClientV2:
    DOC_ENDPOINT = "/_doc"
    SEARCH_ENDPOINT = "/_search"
    UPDATE_ENDPOINT = "/_update"

    def __init__(self, index_name=None, logger=None):
        """
        Initialise une instance du client OpenSearch.

        :param index_name: Le nom de l'index (optionnel, peut être ajouté plus tard).
        :param logger: L'instance de logger pour enregistrer les logs.
        """
        self.logger = logger
        self.open_search_auth = os.getenv('OPEN_SEARCH_AUTH')

        if not self.open_search_auth:
            raise OpenSearchAuthenticationError("OpenSearch authentication token not found.")

        # Initialiser le nom de l'index s'il est fourni, sinon différer cette attribution
        self.index_name = index_name
        self.base_opensearch_url = None
        if self.index_name:
            self._initialize_base_url()

        self.headers = {
            'Authorization': f'Basic {self.open_search_auth}',
            'Content-Type': 'application/json',
        }

    def _initialize_base_url(self):
        """Initialise l'URL de base pour l'index si `index_name` est défini."""
        if not self.index_name:
            raise ValueError("Index name must be defined before using OpenSearch client.")
        self.base_opensearch_url = f"{os.getenv('OPEN_SEARCH_URL')}/{self.index_name}"

    def set_index_name(self, index_name):
        """
        Définit ou change le nom de l'index après l'initialisation.

        :param index_name: Le nom de l'index à définir.
        """
        if not index_name:
            raise ValueError("Index name cannot be empty.")
        self.index_name = index_name
        self._initialize_base_url()
        if self.logger:
            self.logger.info(f"Index name set to: {self.index_name}")

    def _send_request(self, method, endpoint, data=None):
        """Generic method to send HTTP requests and handle responses."""
        if not self.index_name or not self.base_opensearch_url:
            raise ValueError("Index name must be defined before making requests.")
        url = self.base_opensearch_url + endpoint
        try:
            response = requests.request(method, url, headers=self.headers, data=json.dumps(data) if data else None)

            # Log request details for debugging
            self.logger.debug(f"Sending {method} request to {url} with data: {data}")

            # Raise an exception on HTTP error responses
            if response.status_code == 401:
                raise OpenSearchAuthenticationError(f"Authentication failed: {response.text}")
            if response.status_code == 403:
                raise OpenSearchRequestError(f"Permission denied: {response.text}")
            if response.status_code >= 500:
                raise OpenSearchConnectionError(f"OpenSearch server error: {response.text}")
            if response.status_code >= 400:
                raise OpenSearchRequestError(f"Client error: {response.text}")

            self.logger.info(f"Request to {url} succeeded with status code {response.status_code}.")
            return response.json() if response.content else {}

        except requests.exceptions.Timeout as e:
            self.logger.error(f"Timeout error during request to {url}: {str(e)}")
            raise OpenSearchConnectionError(f"Timeout error during connection to OpenSearch: {str(e)}")
        except requests.exceptions.ConnectionError as e:
            self.logger.error(f"Connection error during request to {url}: {str(e)}")
            raise OpenSearchConnectionError(f"Connection error during request to OpenSearch: {str(e)}")
        except requests.exceptions.RequestException as e:
            self.logger.error(f"Request failed to {url}: {str(e)}")
            raise OpenSearchRequestError(f"Unexpected request error: {str(e)}")

    def push_document(self, document):
        """Add a document to the OpenSearch index."""
        if not document:
            raise ValueError("Document to push cannot be empty.")
        try:
            self._send_request("POST", self.DOC_ENDPOINT, document)
        except OpenSearchException as e:
            self.logger.error(f"Failed to push document: {str(e)}")
            raise

    def search_documents(self, query):
        """Search for documents in the OpenSearch index."""
        if not query:
            raise ValueError("Search query cannot be empty.")
        try:
            return self._send_request("POST", self.SEARCH_ENDPOINT, data=query)
        except OpenSearchException as e:
            self.logger.error(f"Failed to search documents: {str(e)}")
            raise

    def search_all_documents(self, query=None, size=1000):
        """Retrieve all documents from an OpenSearch index using the scroll API."""
        endpoint = f"/{self.index_name}/_search?scroll=1m"

        payload = {
            "size": size,
            "query": query if query else {"match_all": {}}
        }

        response = self._send_request("POST", endpoint, payload)

        if "hits" not in response or "_scroll_id" not in response:
            self.logger.error("Unexpected response format from OpenSearch.")
            return []

        documents = [hit['_source'] for hit in response['hits']['hits']]
        scroll_id = response['_scroll_id']

        # Fetch remaining documents using scrolling
        while scroll_id:
            scroll_endpoint = "/_search/scroll"
            scroll_payload = {"scroll": "1m", "scroll_id": scroll_id}
            scroll_response = self._send_request("POST", scroll_endpoint, scroll_payload)

            if "hits" not in scroll_response or not scroll_response['hits']['hits']:
                break

            documents.extend([hit['_source'] for hit in scroll_response['hits']['hits']])
            scroll_id = scroll_response.get('_scroll_id')

        return documents

    def upsert_document(self, document):
        """Upsert a document in the OpenSearch index using the provided ID."""
        if not document:
            raise ValueError("Document to upsert cannot be empty.")

        if "_id" not in document:
            doc_id = generate_id_doc(document)
            if not doc_id:
                raise ValueError("Document ID cannot be empty.")
        else:
            doc_id = document["_id"]

        try:
            url = f"{self.UPDATE_ENDPOINT}/{doc_id}?retry_on_conflict=5"
            script_source = """
                if (ctx.op == 'create') {
                    ctx._source.documentIdToFilterMax = 0;  // Initialisation uniquement si le document est créé
                } else if (ctx._source.documentIdToFilterMax == null) {
                    ctx._source.documentIdToFilterMax = 0;  // Prévention si le champ est manquant
                }
            """
            for key in document:
                script_source += f"ctx._source.{key} = params.{key};\n"

            for key, value in document.items():
                script_source += f"ctx._source.{key} = params.{key};\n"

            body = {
                "scripted_upsert": True,
                "script": {
                    "source": script_source,
                    "params": document,
                },
                "upsert": document
            }
            self._send_request("POST", endpoint=url, data=body)
        except OpenSearchException as e:
            self.logger.error(f"Failed to upsert document {doc_id}: {str(e)}")
            raise

    def bulk_index_documents(self, documents):
        """
        Effectue un upsert en bulk avec un script pour chaque document JSON dans OpenSearch.

        :param documents: Liste de dictionnaires JSON à indexer ou mettre à jour.
        :raises: Exception si OpenSearch renvoie une erreur.
        """
        bulk_url = self.base_opensearch_url + "/_bulk"
        bulk_operations = ""

        for doc in documents:
            doc_id = generate_id_doc(doc)  # Construire l'ID personnalisé

            # Action pour l'upsert avec _update
            meta_data = {
                "update": {
                    "_index": self.index_name,
                    "_id": doc_id
                }
            }

            # Script d'upsert
            script_source = """
                if (ctx.op == 'create') {
                    ctx._source.documentIdToFilterMax = 0;
                }
            """
            # Ajout dynamique des champs du document
            for key in doc.keys():
                script_source += f"ctx._source.{key} = params.{key};\n"

            update_body = {
                "scripted_upsert": True,
                "script": {
                    "source": script_source,
                    "lang": "painless",  # Ajout du langage
                    "params": doc
                },
                "upsert": doc  # Insère si le document n'existe pas
            }

            # Ajouter l'action et le document dans la requête bulk
            bulk_operations += json.dumps(meta_data) + "\n"
            bulk_operations += json.dumps(update_body) + "\n"

        # Envoyer la requête bulk à OpenSearch
        response = requests.post(bulk_url, headers=self.headers, data=bulk_operations)

        # Vérification du statut de la réponse
        if response.status_code not in [200, 201]:
            self.logger.error(f"Bulk scripted upsert error: {response.status_code}, {response.text}")
            raise Exception(f"OpenSearch bulk error response status {response.status_code}. Error: {response.text}")

        bulk_result = response.json()
        if bulk_result.get("errors"):
            items_with_errors = [item for item in bulk_result["items"] if "error" in item]
            self.logger.error(f"Erreur(s) détectée(s) lors du bulk scripted upsert : {items_with_errors}")
            raise Exception(f"Certaines upserts ont échoué : {items_with_errors}")

        self.logger.info(f"Tous les documents ont été upsertés avec succès en bulk : {len(documents)} documents")

    def get_document_by_id(self, _id):
        """Search for documents in the OpenSearch index."""
        if not _id:
            raise ValueError("_id cannot be empty.")
        try:
            url = f"/_doc/{_id}"
            return self._send_request("GET", url, data=None).get('_source')
        except OpenSearchException as e:
            self.logger.error(f"Failed to search documents: {str(e)}")
            raise

    def execute_query_by_url(self, url):

        self.set_index_name(url)
        self.logger.info(f"Sending search url to OpenSearch : {json.dumps(self.base_opensearch_url)}")

        response = requests.get(url=self.base_opensearch_url, headers=self.headers,)
        response = response.json()

        if "error" in response:
            self.logger.error(f"Error in Elasticsearch with url : {url}")
            response = {"error": True, "message": response["error"]}

        if not response["found"]:
            self.logger.error(f"No data found in Elasticsearch with url : {url}")
            response = {"error": True, "message": f"No data found in Elasticsearch with url : {url}"}

        if not response["_source"]:
            self.logger.error(f"No data found in _source for this object : {response}")
            response = {"error": True, "message": f"No data found in _source for this object : {response}"}
        else:
            response = response["_source"]

        return response

    def search_first_batch_of_documents(self, query=None, size=1000):
        """Retrieve all documents from an OpenSearch index using the scroll API."""
        endpoint = f"{self.SEARCH_ENDPOINT}?scroll=10m"

        payload = {
            "size": size,
            "query": query if query else {"match_all": {}}
        }

        response = self._send_request("POST", endpoint, payload)

        if "hits" not in response or "_scroll_id" not in response:
            self.logger.error("Unexpected response format from OpenSearch.")
            return []

        documents = [hit['_source'] for hit in response['hits']['hits']]
        scroll_id = response['_scroll_id']

        return documents, scroll_id

    def search_following_batches_of_document(self, scroll_id, scroll_duration="5m"):
        """
        Continuer la récupération des documents dans OpenSearch en utilisant un scroll_id existant.

        :param scroll_id: ID de scroll pour récupérer les documents suivants.
        :param scroll_duration: Durée pendant laquelle le scroll reste actif.
        :return: Un tuple contenant les documents et un nouveau scroll_id pour les prochaines requêtes.
        :raises ValueError: Si le scroll_id est vide ou invalide.
        """
        if not scroll_id:
            raise ValueError("Scroll ID cannot be empty.")

        base_url = os.getenv("OPEN_SEARCH_URL")  # URL de base sans index
        scroll_url = "/_search/scroll"
        url = base_url + scroll_url  # URL globale (indépendant de l'index)

        scroll_payload = {
            "scroll": scroll_duration,
            "scroll_id": scroll_id
        }

        try:
            # Faire une requête POST avec le scroll_id existant
            scroll_response = requests.post(url, headers=self.headers, data=json.dumps(scroll_payload))
            if scroll_response.status_code != 200:
                self.logger.error(f"Erreur lors du défilement : {scroll_response.status_code} {scroll_response.text}")
                raise OpenSearchRequestError(f"Scroll request failed with status: {scroll_response.status_code}")

            scroll_data = scroll_response.json()
            hits = scroll_data['hits']['hits']

            # Extrait les documents et met à jour le scroll_id
            documents = [hit['_source'] for hit in hits]
            new_scroll_id = scroll_data.get('_scroll_id')

            # Retourne un tuple contenant les documents et le nouveau scroll_id
            return documents, new_scroll_id

        except requests.exceptions.RequestException as e:
            self.logger.error(f"Erreur lors de la requête scroll : {str(e)}")
            raise OpenSearchRequestError(f"Erreur inattendue dans la requête scroll : {str(e)}")
