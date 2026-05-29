import json
import os
import requests


class OpensearchClient:
    def __init__(self, index_name, logger):
        self.open_search_auth = os.getenv('OPEN_SEARCH_AUTH')
        if index_name == "":
            index_name = os.getenv('OPEN_SEARCH_INDEX')
        self.index_name = index_name
        self.opensearch_url = f"{os.getenv('OPEN_SEARCH_URL')}"
        self.base_opensearch_url = f"{os.getenv('OPEN_SEARCH_URL')}/{index_name}"
        self.requests_headers = {
            'Authorization': 'Basic ' + self.open_search_auth,
            'Content-Type': 'application/json'
        }
        self.logger = logger

    def push_to_opensearch(self, dict_to_push):
        push_url = self.base_opensearch_url + "/_doc"

        response = requests.post(push_url, headers=self.requests_headers, data=json.dumps(dict_to_push))
        if response.status_code != 200 and response.status_code != 201:
            raise Exception(f"OpenSearch error response status {response.status_code}. Error : {response.text}")

        self.logger.info(f"OpenSearch response code : {response.status_code}")

    def execute_opensearch_search_query(self, query):
        self.logger.info(f"Sending search query to OpenSearch : {json.dumps(query)}")

        query_url = self.base_opensearch_url + "/_search"
        query = json.dumps(query)
        response = requests.get(url=query_url, headers=self.requests_headers, data=query)
        response = response.json()

        if "error" in response:
            return {"error": True, "message": response["error"]["root_cause"]}
        elif "aggregations" in response.keys():
            return response
        else:
            return response["hits"]["hits"]

    def bulk_index_documents(self, documents):
        """
        Indexe un lot de documents JSON dans OpenSearch en une seule requête bulk.

        :param documents: Liste de dictionnaires JSON à indexer.
        :raises: Exception si OpenSearch renvoie une erreur.
        """
        bulk_url = self.base_opensearch_url + "/_bulk"
        bulk_operations = ""

        for doc in documents:
            # Ajouter l'action pour chaque document avec son ID
            meta_data = {
                "index": {
                    "_index": self.index_name,
                }
            }

            # Si un ID personnalisé est fourni, l'ajouter aux métadonnées
            if 'custom_id' in doc:
                meta_data["index"]["_id"] = doc['custom_id']

            # Ajouter chaque action et document au bulk payload
            bulk_operations += json.dumps(meta_data) + "\n"  # Métadonnées
            bulk_operations += json.dumps(doc) + "\n"  # Document réel

        # Envoyer la requête bulk à OpenSearch
        response = requests.post(bulk_url, headers=self.requests_headers, data=bulk_operations)

        # Vérification du statut de la réponse
        if response.status_code != 200 and response.status_code != 201:
            self.logger.error(f"Bulk indexing error: {response.status_code}, {response.text}")
            raise Exception(f"OpenSearch bulk error response status {response.status_code}. Error: {response.text}")

        bulk_result = response.json()
        if bulk_result.get("errors"):
            # Renvoyer les erreurs détaillées s'il y en a
            items_with_errors = [item for item in bulk_result["items"] if "error" in item]
            self.logger.error(f"Erreur(s) détectée(s) lors du bulk : {items_with_errors}")
            raise Exception(f"Certaines indexations ont échoué : {items_with_errors}")

        self.logger.info(f"Tous les documents ont été indexés avec succès en bulk : {len(documents)} documents")